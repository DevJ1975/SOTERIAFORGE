"""Crew games API (Forge Immersive phase 7). Game content is kept in game sets (built in
the Mac studio or by Claude); a host starts one in a live session and runs its rounds;
learners move from their devices. Everyone reads the game from the session state."""

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import PermissionDenied
from rest_framework.views import APIView

from apps.audit.models import record

from . import crew_games, sessions
from .models import Attendance, CrewGame, GameSet, HazardBoard
from .serializers import (
    CrewGameMoveSerializer,
    CrewGameRoundSerializer,
    CrewGameStartSerializer,
    GameSetSerializer,
    SessionStateSerializer,
)
from .views import Conflict, HostView, StaffView, private, session_for, state_of, tenant_of


class GameSetListView(StaffView):
    """The tenant's crew game sets."""

    @extend_schema(responses=GameSetSerializer(many=True))
    def get(self, request):
        items = GameSet.objects.filter(tenant=tenant_of(request))
        return private([crew_games.set_out(i) for i in items])

    @extend_schema(request=GameSetSerializer, responses={201: GameSetSerializer})
    def post(self, request):
        body = GameSetSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        spec = crew_games.normalize(data["kind"], data["title"], data["spec"])
        with transaction.atomic():
            item = GameSet.objects.create(
                tenant=tenant_of(request),
                kind=data["kind"],
                title=data["title"],
                spec=spec,
                created_by=request.user,
            )
            record(
                action="engage.game_set.created",
                actor=request.user,
                tenant=request.tenant,
                target=item,
            )
        return private(crew_games.set_out(item), status=201)


class GameSetDetailView(StaffView):
    def _get(self, request, set_id) -> GameSet:
        return get_object_or_404(GameSet, pk=set_id, tenant=tenant_of(request))

    @extend_schema(responses=GameSetSerializer)
    def get(self, request, set_id):
        return private(crew_games.set_out(self._get(request, set_id)))

    @extend_schema(request=GameSetSerializer, responses=GameSetSerializer)
    def put(self, request, set_id):
        item = self._get(request, set_id)
        body = GameSetSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        if data["kind"] != item.kind:
            raise Conflict("A game set keeps its kind. Make a new one instead.")
        item.title = data["title"]
        item.spec = crew_games.normalize(item.kind, data["title"], data["spec"])
        item.save(update_fields=["title", "spec", "updated_at"])
        return private(crew_games.set_out(item))

    @extend_schema(request=None, responses={204: None})
    def delete(self, request, set_id):
        self._get(request, set_id).delete()  # games keep their own copy
        return private(status=204)


def playing(session) -> CrewGame:
    game = crew_games.current_game(session)
    if game is None:
        raise Conflict("No crew game is being played in this session.")
    return game


class CrewGameStartView(HostView):
    """Start a crew game from a game set, or a Hazard Board as Tug-of-War."""

    @extend_schema(request=CrewGameStartSerializer, responses=SessionStateSerializer)
    def post(self, request, session_id):
        body = CrewGameStartSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        with transaction.atomic():
            session = session_for(request, session_id, live=True)
            game_set = None
            if "gameSetId" in data:
                game_set = get_object_or_404(GameSet, pk=data["gameSetId"], tenant=request.tenant)
                kind, spec = game_set.kind, game_set.spec
            else:
                item = get_object_or_404(HazardBoard, pk=data["boardId"], tenant=request.tenant)
                kind, spec = GameSet.Kind.TUG_OF_WAR, crew_games.from_board(item)
            crew_games.start(session, kind=kind, spec=spec, game_set=game_set)
            sessions.bump(session)
        return state_of(request, session)


class CrewGameRoundView(HostView):
    """Open the next round (Hazard Bingo: call the next hazard)."""

    @extend_schema(request=CrewGameRoundSerializer, responses=SessionStateSerializer)
    def post(self, request, session_id):
        body = CrewGameRoundSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        with transaction.atomic():
            session = session_for(request, session_id, live=True)
            game = CrewGame.objects.select_for_update().get(pk=playing(session).pk)
            crew_games.next_round(game, body.validated_data["seconds"])
            game.save(update_fields=["round", "revealed", "round_opens_at", "round_closes_at"])
            sessions.bump(session)
        return state_of(request, session)


class CrewGameRevealView(HostView):
    @extend_schema(request=None, responses=SessionStateSerializer)
    def post(self, request, session_id):
        with transaction.atomic():
            session = session_for(request, session_id, live=True)
            game = CrewGame.objects.select_for_update().get(pk=playing(session).pk)
            crew_games.reveal(game, request.tenant)
            game.save(update_fields=["revealed"])
            sessions.bump(session)
        return state_of(request, session)


class CrewGameFinishView(HostView):
    @extend_schema(request=None, responses=SessionStateSerializer)
    def post(self, request, session_id):
        with transaction.atomic():
            session = session_for(request, session_id, live=True)
            game = CrewGame.objects.select_for_update().get(pk=playing(session).pk)
            crew_games.finish(game, request.tenant)
            game.save(update_fields=["status", "revealed"])
            sessions.bump(session)
        return state_of(request, session)


class CrewGameMoveView(APIView):
    """Answer the open round, or mark a bingo square. The first move in a slot stands."""

    @extend_schema(request=CrewGameMoveSerializer, responses=SessionStateSerializer)
    def post(self, request, session_id):
        body = CrewGameMoveSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        with transaction.atomic():
            session = session_for(request, session_id, live=True)
            if Attendance.objects.filter(
                session=session, member=request.user, removed_at__isnull=False
            ).exists():
                raise PermissionDenied("The host removed you from this session.")
            # Lock the game so a bingo winner's place is decided once.
            game = CrewGame.objects.select_for_update().get(pk=playing(session).pk)
            crew_games.move(
                game,
                request.user,
                request.tenant,
                option=data.get("optionId"),
                cell=data.get("cell"),
                now=timezone.now(),
            )
            sessions.bump(session, ping=False)
        return state_of(request, session)
