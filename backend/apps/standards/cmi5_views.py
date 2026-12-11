"""HTTP surface for cmi5 / Unity lessons. Two callers, two kinds of credential:

- the learner app (a signed-in member) launches a lesson and polls its session;
- the Assignable Unit (holding only a session token) fetches its token, reads
  `LMS.LaunchData` and sends xAPI statements.
"""

import json
from urllib.parse import parse_qs, urlsplit

from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import authentication, exceptions, serializers
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import BasePermission
from rest_framework.response import Response

from apps.audit.models import record as audit
from apps.games import sim
from apps.learning.access import Conflict, acting_tenant, get_lesson, require_enrollment
from apps.learning.models import (
    AU_CONTENT_TYPES,
    Enrollment,
    Lesson,
    LessonProgress,
    PublishStatus,
)
from apps.learning.progress import complete_lesson, lock_enrollment
from apps.library import presentation
from apps.tenants import rls

from . import cmi5
from .models import AuSession, Scenario
from .serializers import AuLaunchSerializer, AuSessionSerializer
from .views import PrivateView, StaffView


# --- learner app -----------------------------------------------------------------
class AuLaunchView(PrivateView):
    @extend_schema(request=None, responses={201: AuLaunchSerializer})
    def post(self, request, lesson_id):
        lesson = get_lesson(request, lesson_id)
        if lesson.content_type not in AU_CONTENT_TYPES or hasattr(lesson, "binding"):
            raise Conflict("This lesson is not a cmi5 or Unity lesson.")
        if lesson.module.course.status != PublishStatus.PUBLISHED:
            raise Conflict("Publish this course before launching.")
        au_url = cmi5.au_url_for(lesson, request)
        scenario = cmi5.scenario_for(lesson)
        challenge_day = None
        if isinstance(request.data, dict) and request.data.get("challenge") == "daily":
            from apps.arcade import registry

            challenge_day = registry.today()
            daily = registry.daily_game(challenge_day)
            if scenario is None or daily is None or daily.key != lesson.content_key:
                raise Conflict("This lesson isn't today's arcade challenge.")
        enrollment = require_enrollment(request, lesson.module.course)
        with transaction.atomic():
            enrollment = lock_enrollment(enrollment)
            session, secret = cmi5.start(
                enrollment=enrollment,
                lesson=lesson,
                au_url=au_url,
                scenario=scenario,
                presentation=lesson.sim_scenario.presentation if scenario is not None else None,
                challenge_day=challenge_day,
            )
        return Response(
            {
                "id": str(session.pk),
                "auUrl": au_url,
                "endpoint": request.build_absolute_uri("/api/standards/xapi/"),
                "fetch": request.build_absolute_uri(
                    f"/api/standards/cmi5/fetch/{session.pk}/{secret}"
                ),
                "actor": json.dumps(cmi5.actor_for(request.user.pk)),
                "registration": str(enrollment.pk),
                "activityId": cmi5.activity_id(lesson.pk),
                "expiresAt": session.expires_at.isoformat(),
            },
            status=201,
        )


class AuSessionView(PrivateView):
    """What the AU has reported so far, so the learner app can show the result."""

    @extend_schema(responses=AuSessionSerializer)
    def get(self, request, session_id):
        session = get_object_or_404(
            AuSession,
            pk=session_id,
            tenant=acting_tenant(request),
            enrollment__member=request.user,
        )
        return Response(
            {
                "id": str(session.pk),
                "active": not session.revoked and session.terminated_at is None,
                "initialized": session.initialized_at is not None,
                "completed": session.completed_at is not None,
                "success": session.success,
                "terminated": session.terminated_at is not None,
                "score": session.score,
                "completion": session.completion,
                "arcade": session.arcade,
                **dict(zip(("events", "verdict"), cmi5.debrief_for(session), strict=True)),
            }
        )


class HeadsetLessonsView(PrivateView):
    """The VR lessons a signed-in headset may start (docs/quest-headset.md).

    A headset app is one piece of content (`?app=fire`): its lessons are the Unity lessons
    whose content key starts with `<app>-vr/`, in published courses the learner is
    enrolled in. The headset launches one with the normal `lessons/<id>/cmi5/launch`
    and plays it as a cmi5 Assignable Unit, so results, the server's replay and the
    arcade work exactly as for the browser build.
    """

    @extend_schema(
        parameters=[OpenApiParameter("app", OpenApiTypes.STR, required=True)],
        responses={200: None},
    )
    def get(self, request):
        app = (request.query_params.get("app") or "").strip().lower()
        if not app or not app.replace("-", "").isalnum() or len(app) > 40:
            raise ValidationError({"app": "Name the headset app, for example ?app=fire."})
        tenant = acting_tenant(request)
        enrollments = {
            e.course_id: e for e in Enrollment.objects.filter(tenant=tenant, member=request.user)
        }
        lessons = (
            Lesson.objects.select_related("module__course")
            .filter(
                tenant=tenant,
                module__course_id__in=list(enrollments),
                module__course__status=PublishStatus.PUBLISHED,
                content_type__in=AU_CONTENT_TYPES,
                content_key__startswith=f"{app}-vr/",
            )
            .order_by("module__course__title", "module__order", "order")
        )
        done = set(
            LessonProgress.objects.filter(
                enrollment__in=list(enrollments.values()),
                lesson__in=list(lessons),
                completed_at__isnull=False,
            ).values_list("lesson_id", flat=True)
        )
        rows = []
        for lesson in lessons:
            url = lesson.external_url or lesson.asset_ref
            run = parse_qs(urlsplit(url).query).get("run", [""])[0]
            rows.append(
                {
                    "id": str(lesson.pk),
                    "title": lesson.title,
                    "course": lesson.module.course.title,
                    "courseId": str(lesson.module.course_id),
                    "run": run,
                    "key": lesson.content_key,
                    "scored": hasattr(lesson, "sim_scenario"),
                    "minutes": lesson.estimated_minutes,
                    "completed": lesson.pk in done,
                }
            )
        return Response({"lessons": rows, "member": request.user.label})


# --- course staff ------------------------------------------------------------------
class ScenarioView(StaffView):
    """The simulator scenario a `cmi5` / `unity` lesson is scored against.

    The body is a forge-sim scenario (rust/README.md). Launches already under way keep
    the scenario they started with.
    """

    def _lesson(self, request, lesson_id) -> Lesson:
        return get_object_or_404(Lesson, tenant=acting_tenant(request), pk=lesson_id)

    @extend_schema(
        parameters=[
            OpenApiParameter(
                "full",
                bool,
                description="Wrap the scenario as {scenario, presentation}, the shape PUT takes.",
            )
        ],
        responses=OpenApiTypes.OBJECT,
    )
    def get(self, request, lesson_id):
        scenario = get_object_or_404(Scenario, lesson=self._lesson(request, lesson_id))
        # The admin editor asks for both, so saving the scenario back keeps its labels.
        if request.query_params.get("full") in {"1", "true"}:
            return Response({"scenario": scenario.data, "presentation": scenario.presentation})
        return Response(scenario.data)

    @extend_schema(request=OpenApiTypes.OBJECT, responses=OpenApiTypes.OBJECT)
    def put(self, request, lesson_id):
        lesson = self._lesson(request, lesson_id)
        if lesson.content_type not in AU_CONTENT_TYPES or hasattr(lesson, "binding"):
            raise Conflict("Only cmi5 and Unity lessons take a simulator scenario.")
        if not isinstance(request.data, dict):
            raise ValidationError({"scenario": ["Send the scenario as a JSON object."]})
        # Either a bare scenario, or {"scenario": ..., "presentation": ...} for the
        # data-driven player (apps/library/presentation.py).
        if "scenario" in request.data and "steps" not in request.data:
            data = request.data["scenario"]
            shown = request.data.get("presentation")
            if not isinstance(data, dict):
                raise ValidationError({"scenario": ["Send the scenario as a JSON object."]})
        else:
            data, shown = dict(request.data), None
        sim.validate_scenario(data)
        if shown is not None:
            presentation.validate(shown, data)
        with transaction.atomic():
            Scenario.objects.update_or_create(
                lesson=lesson,
                defaults={
                    "tenant": lesson.tenant,
                    "data": data,
                    "presentation": shown,
                    "updated_by": request.user,
                },
            )
            audit(
                action="standards.scenario.saved",
                actor=request.user,
                tenant=lesson.tenant,
                target=lesson,
                scenario=str(data.get("id", "")),
            )
        return Response(data)

    @extend_schema(responses={204: None})
    def delete(self, request, lesson_id):
        lesson = self._lesson(request, lesson_id)
        with transaction.atomic():
            deleted, _ = Scenario.objects.filter(lesson=lesson).delete()
            if deleted:
                audit(
                    action="standards.scenario.removed",
                    actor=request.user,
                    tenant=lesson.tenant,
                    target=lesson,
                )
        return Response(status=204)


# --- assignable unit ---------------------------------------------------------------
class AuAuthentication(authentication.BaseAuthentication):
    """Session token from the fetch URL → the learner, scoped to the session's tenant."""

    def authenticate(self, request):
        header = authentication.get_authorization_header(request).decode("latin-1")
        scheme, _sep, token = header.partition(" ")
        parsed = cmi5.read_token(token.strip()) if scheme in {"Basic", "Bearer"} else None
        if parsed is None:
            raise exceptions.AuthenticationFailed("Invalid session token.")
        session_id, secret = parsed
        with rls.bypass():
            session = cmi5.with_relations(AuSession.objects).filter(pk=session_id).first()
        if session is None or not cmi5.token_matches(session, secret):
            raise exceptions.AuthenticationFailed("Invalid session token.")
        # The tenant always comes from the session row, never from the request.
        rls.set_tenant(session.tenant_id)
        request.tenant = session.tenant
        return session.enrollment.member, session

    def authenticate_header(self, request):
        return "Bearer"


class HasAuSession(BasePermission):
    def has_permission(self, request, view) -> bool:
        return isinstance(request.auth, AuSession)


class AuView(PrivateView):
    authentication_classes = [AuAuthentication]
    permission_classes = [HasAuSession]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if not request.headers.get("X-Experience-API-Version", "").startswith("1.0"):
            raise ValidationError("Send X-Experience-API-Version: 1.0.3.")
        cmi5.require_live(request.auth)

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["X-Experience-API-Version"] = cmi5.XAPI_VERSION
        return response


@extend_schema(exclude=True)
class FetchView(PrivateView):
    """cmi5 fetch URL: one POST exchanges it for the session's auth token.

    Errors use the cmi5 body (`error-code` 1 = already used, 2 = security error,
    3 = expired) together with a non-200 status.
    """

    authentication_classes = []
    permission_classes = []

    def post(self, request, session_id, secret):
        def refuse(code: str, text: str):
            return Response({"error-code": code, "error-text": text}, status=403)

        with rls.bypass():
            found = cmi5.with_relations(AuSession.objects).filter(pk=session_id).first()
        if found is None or not cmi5.fetch_matches(found, secret):
            return refuse("2", "Unknown fetch URL.")
        rls.set_tenant(found.tenant_id)
        with transaction.atomic():
            session = cmi5.lock(found)
            if session.fetch_used_at is not None:
                return refuse("1", "This fetch URL was already used.")
            try:
                cmi5.require_live(session)
            except exceptions.PermissionDenied:
                return refuse("3", "This launch has expired. Relaunch the lesson.")
            return Response({"auth-token": cmi5.issue_token(session)})


@extend_schema(exclude=True)
class StatementsView(AuView):
    def _store(self, request, statements, statement_id=None):
        with transaction.atomic():
            lock_enrollment(request.auth.enrollment)
            session = cmi5.lock(request.auth)
            return cmi5.record(cmi5.require_live(session), statements, statement_id)

    def post(self, request):
        body = request.data
        return Response(self._store(request, body if isinstance(body, list) else [body]))

    def put(self, request):
        statement_id = request.query_params.get("statementId")
        if not statement_id:
            raise ValidationError("statementId is required.")
        self._store(request, [request.data], statement_id)
        return Response(status=204)


@extend_schema(exclude=True)
class StateView(AuView):
    """Only the read-only `LMS.LaunchData` document for now; AU-written state
    (saves) arrives with the State API in a later phase."""

    def get(self, request):
        if request.query_params.get("stateId") != cmi5.LAUNCH_DATA:
            raise exceptions.NotFound("No such state document.")
        return Response(cmi5.launch_data(request.auth))


class WaiveSerializer(serializers.Serializer):
    memberId = serializers.UUIDField()
    reason = serializers.CharField(min_length=10, max_length=1000)


class WaiveView(StaffView):
    """Course staff complete a simulator lesson for a learner who can't do it or its text
    version (docs/forklift-sim-plan.md §3.5). Audited with the reason; no score is
    recorded and nothing reaches the arcade."""

    @extend_schema(request=WaiveSerializer, responses={200: OpenApiTypes.OBJECT})
    def post(self, request, lesson_id):
        lesson = get_object_or_404(Lesson, tenant=acting_tenant(request), pk=lesson_id)
        if lesson.content_type not in AU_CONTENT_TYPES:
            raise Conflict("Only cmi5 and Unity lessons are waived; mark others complete.")
        body = WaiveSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        enrollment = get_object_or_404(
            Enrollment,
            tenant=lesson.tenant,
            course=lesson.module.course,
            member_id=body.validated_data["memberId"],
        )
        with transaction.atomic():
            completion = complete_lesson(enrollment, lesson).as_json()
            audit(
                action="standards.lesson.waived",
                actor=request.user,
                tenant=lesson.tenant,
                target=lesson,
                member=str(enrollment.member_id),
                reason=body.validated_data["reason"],
            )
        return Response({"completion": completion})
