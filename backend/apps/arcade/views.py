"""Arcade API. Learners read boards and manage their own handle; tenant admins choose
what their tenant shows. No endpoint maps a handle to a person, including for admins."""

from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.accounts.permissions import HasTenantRole, IsActiveMember
from apps.audit.models import record as audit
from apps.learning.access import acting_tenant
from apps.learning.models import Enrollment, Lesson, PublishStatus
from apps.tenants import rls

from . import boards, handles, registry, scoring
from .models import ArcadeBest, ArcadeGame, ArcadeProfile, ArcadeStanding, TenantArcade

SEASON_HELP = "`current` (default), a month like `2026-11`, or `daily`."


def _season(request) -> str:
    value = request.query_params.get("season", "current")
    if value == "current":
        return registry.season_for()
    if value == "daily":
        return registry.daily_season(registry.today())
    if len(value) == 7 and value[4] == "-" and value.replace("-", "").isdigit():
        return value
    raise ValidationError({"season": [SEASON_HELP]})


class ArcadeView(APIView):
    permission_classes = [IsActiveMember]

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "private, max-age=10"
        return response


class GamesView(ArcadeView):
    """Every arcade game, with the lesson that plays it in this tenant, if any."""

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        tenant = acting_tenant(request)
        season = registry.season_for()
        games = list(ArcadeGame.objects.all())
        lessons = {
            row["content_key"]: row
            for row in Lesson.objects.filter(
                tenant=tenant,
                content_key__in=[g.key for g in games],
                module__course__status=PublishStatus.PUBLISHED,
            ).values("content_key", "id", "module__course_id")
        }
        enrolled = set(
            Enrollment.objects.filter(tenant=tenant, member=request.user).values_list(
                "course_id", flat=True
            )
        )
        bests = {
            b["game_id"]: b
            for b in ArcadeBest.objects.filter(member=request.user, season=season).values(
                "game_id", "score", "clean", "passed", "ranked_attempts"
            )
        }
        daily = registry.daily_game(registry.today())
        out = []
        for game in games:
            lesson = lessons.get(game.key)
            best = bests.get(game.key)
            out.append(
                {
                    "key": game.key,
                    "title": game.title,
                    "category": game.category,
                    "kind": game.kind,
                    "ranked": game.ranked,
                    "daily": daily is not None and daily.key == game.key,
                    "lessonId": str(lesson["id"]) if lesson else None,
                    "courseId": str(lesson["module__course_id"]) if lesson else None,
                    "enrolled": bool(lesson and lesson["module__course_id"] in enrolled),
                    "best": {
                        "score": best["score"],
                        "clean": best["clean"],
                        "passed": best["passed"],
                        "rankedAttempts": best["ranked_attempts"],
                    }
                    if best
                    else None,
                }
            )
        return Response({"season": season, "games": out})


class DailyView(ArcadeView):
    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        day = registry.today()
        game = registry.daily_game(day)
        if game is None:
            return Response({"day": day.isoformat(), "game": None})
        lesson = Lesson.objects.filter(
            tenant=acting_tenant(request),
            content_key=game.key,
            module__course__status=PublishStatus.PUBLISHED,
        ).first()
        season = registry.daily_season(day)
        played = ArcadeBest.objects.filter(game=game, season=season, member=request.user).first()
        return Response(
            {
                "day": day.isoformat(),
                "game": {"key": game.key, "title": game.title, "category": game.category},
                "lessonId": str(lesson.pk) if lesson else None,
                "rankedAttemptUsed": bool(played and played.ranked_attempts),
                "board": boards.game_board(game.key, season, request.user),
            }
        )


class GameBoardView(ArcadeView):
    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request, key):
        get_object_or_404(ArcadeGame, pk=key)
        return Response(boards.game_board(key, _season(request), request.user))


class StandingsView(ArcadeView):
    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        return Response(boards.standings(_season(request), request.user))


class LeagueView(ArcadeView):
    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        return Response(boards.league(_season(request), request.tenant and request.tenant.pk))


class ProfileSerializer(serializers.Serializer):
    handle = serializers.CharField(max_length=16)
    confirmAdult = serializers.BooleanField()


class ProfileView(APIView):
    """The member's own arcade identity. Joining is their choice alone; leaving takes
    them off every board at once (`?erase=1` also deletes their arcade results)."""

    permission_classes = [IsActiveMember]

    def _state(self, request) -> dict:
        tenant = acting_tenant(request)
        settings_row = TenantArcade.objects.filter(tenant=tenant).first()
        profile = ArcadeProfile.objects.filter(member=request.user).first()
        return {
            "handle": profile.handle if profile else None,
            "onBoards": bool(profile and settings_row and settings_row.individuals),
            "tenantAllowsBoards": bool(settings_row and settings_row.individuals),
            "tenantInLeague": bool(settings_row and settings_row.league),
        }

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        return Response(self._state(request))

    @extend_schema(request=ProfileSerializer, responses=OpenApiTypes.OBJECT)
    def put(self, request):
        tenant = acting_tenant(request)
        body = ProfileSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        if not body.validated_data["confirmAdult"]:
            raise ValidationError({"confirmAdult": ["Public boards are for people 18 and over."]})
        handle = handles.check(body.validated_data["handle"], member=request.user)
        # Handles are unique across tenants and RLS hides other tenants' profiles, so ask
        # across all of them, for a yes or no only.
        with rls.bypass():
            taken = (
                ArcadeProfile.objects.filter(handle__iexact=handle)
                .exclude(member=request.user)
                .exists()
            )
        if taken:
            raise ValidationError({"handle": ["That handle is taken."]})
        try:
            with transaction.atomic():
                ArcadeProfile.objects.update_or_create(
                    member=request.user,
                    defaults={
                        "tenant": tenant,
                        "handle": handle,
                        "adult_confirmed_at": timezone.now(),
                    },
                )
                scoring.refresh_visibility(request.user)
        except IntegrityError:  # taken a moment ago, by someone else
            raise ValidationError({"handle": ["That handle is taken."]}) from None
        return Response(self._state(request))

    @extend_schema(responses={204: None})
    def delete(self, request):
        with transaction.atomic():
            ArcadeProfile.objects.filter(member=request.user).delete()
            scoring.refresh_visibility(request.user)
            if request.query_params.get("erase") == "1":
                seasons = set(
                    ArcadeStanding.objects.filter(member=request.user).values_list(
                        "season", flat=True
                    )
                )
                ArcadeBest.objects.filter(member=request.user).delete()
                ArcadeStanding.objects.filter(member=request.user).delete()
                for season in seasons:
                    scoring.rebuild_league(request.user.tenant_id, season)
        return Response(status=204)


class SettingsSerializer(serializers.Serializer):
    league = serializers.BooleanField()
    individuals = serializers.BooleanField()
    showName = serializers.BooleanField()
    alias = serializers.CharField(max_length=60, allow_blank=True, required=False)


class TenantSettingsView(APIView):
    """What a tenant lets the arcade show. Tenant admins only."""

    permission_classes = [IsActiveMember, HasTenantRole]
    tenant_roles = (Role.TENANT_ADMIN,)

    @staticmethod
    def _json(row: TenantArcade | None) -> dict:
        return {
            "league": bool(row and row.league),
            "individuals": bool(row and row.individuals),
            "showName": bool(row and row.show_name),
            "alias": row.alias if row else "",
        }

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        return Response(
            self._json(TenantArcade.objects.filter(tenant=acting_tenant(request)).first())
        )

    @extend_schema(request=SettingsSerializer, responses=OpenApiTypes.OBJECT)
    def put(self, request):
        tenant = acting_tenant(request)
        body = SettingsSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        alias = data.get("alias", "").strip()
        if alias:
            handles.check(alias.replace(" ", "_")[:16] or "x", member=request.user)
        with transaction.atomic():
            row, _ = TenantArcade.objects.update_or_create(
                tenant=tenant,
                defaults={
                    "league": data["league"],
                    "individuals": data["individuals"],
                    "show_name": data["showName"],
                    "alias": alias,
                },
            )
            if not row.individuals:
                ArcadeBest.objects.filter(tenant=tenant).update(handle="", visible=False)
                ArcadeStanding.objects.filter(tenant=tenant).update(handle="", visible=False)
            else:
                for profile in ArcadeProfile.objects.filter(tenant=tenant).select_related("member"):
                    scoring.refresh_visibility(profile.member)
            scoring.rebuild_league(tenant.pk, registry.season_for())
            audit(
                action="arcade.settings.saved",
                actor=request.user,
                tenant=tenant,
                target=row,
                **self._json(row),
            )
        return Response(self._json(row))


class HandleModerationView(APIView):
    """Superadmins remove an offensive handle; its owner is taken off the boards."""

    permission_classes = [IsActiveMember]

    @extend_schema(responses={204: None})
    def delete(self, request, handle):
        if not request.user.is_superadmin:
            raise PermissionDenied("Superadmin only.")
        with rls.bypass(), transaction.atomic():
            profile = get_object_or_404(ArcadeProfile, handle__iexact=handle)
            member = profile.member
            profile.delete()
            scoring.refresh_visibility(member)
            audit(
                action="arcade.handle.removed",
                actor=request.user,
                tenant=member.tenant,
                target=member,
                handle=handle,
            )
        return Response(status=204)
