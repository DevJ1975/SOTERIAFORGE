import logging
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.exceptions import APIException, NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response as ApiResponse
from rest_framework.views import APIView

from apps.accounts.models import Member
from apps.accounts.permissions import TENANT_STAFF, HasTenantRole, IsActiveMember
from apps.audit.models import record
from apps.builder.models import Deck
from apps.gamification.awards import award_xp
from apps.gamification.models import Cohort, CrewMembership, XpSource
from apps.notify import push

from . import board, events, immersive, media, room, sessions, zoom
from .media import join_credentials
from .models import (
    POLL_POINTS,
    Activity,
    Attendance,
    BeatAnswer,
    BoardGame,
    Classroom,
    HazardBoard,
    HuddleNote,
    Response,
    SeatRole,
    Session,
    default_stages,
    new_join_code,
)
from .serializers import (
    ActivityCreateSerializer,
    AdvanceSerializer,
    AttendanceRowSerializer,
    BeatAnswerResultSerializer,
    BeatAnswerSerializer,
    BeatResultsSerializer,
    BoardAnswerSerializer,
    BoardClueOpenSerializer,
    BoardStartSerializer,
    ClassroomSerializer,
    ConnectionCheckSerializer,
    EventsTicketSerializer,
    HandSerializer,
    HazardBoardSerializer,
    HeatmapSerializer,
    HuddleSerializer,
    JoinCodeAnswerSerializer,
    JoinCodeSerializer,
    JoinSerializer,
    LiveLessonSerializer,
    ModerateSerializer,
    PointerSerializer,
    RespondSerializer,
    RoomControlSerializer,
    SessionLessonSerializer,
    SessionStartSerializer,
    SessionStateSerializer,
    ZoomJoinSerializer,
)

logger = logging.getLogger(__name__)

# A heartbeat arrives every 30 s; a longer gap is time away, not time present.
HEARTBEAT_GAP = 90


class Conflict(APIException):
    status_code = 409
    default_detail = "That is no longer possible."


def tenant_of(request):
    if request.tenant is None:
        raise PermissionDenied("Select a tenant to use classrooms.")
    return request.tenant


def private(payload=None, status=200) -> ApiResponse:
    response = ApiResponse(payload, status=status)
    response["Cache-Control"] = "no-store"
    return response


def live_session(classroom: Classroom) -> Session | None:
    return classroom.sessions.filter(status=Session.Status.LIVE).first()


def check_configuration() -> None:
    """The configured video provider is ready (ENGAGE_VIDEO_PROVIDER)."""
    if zoom.enabled():
        zoom.check_configuration()
    else:
        media.check_configuration()


def end_zoom_meeting(number: str) -> None:
    """Best effort: the Forge session is over either way, and Zoom ends an empty meeting."""
    try:
        zoom.end_meeting(number)
    except zoom.ZoomUnavailable:
        logger.warning("Zoom meeting for an ended Engage session could not be ended")


class ClassroomListView(APIView):
    permission_classes = [IsActiveMember, HasTenantRole]
    tenant_roles = TENANT_STAFF

    def get_permissions(self):
        if self.request.method == "GET":
            return [IsActiveMember()]
        return super().get_permissions()

    @extend_schema(responses=ClassroomSerializer(many=True))
    def get(self, request):
        tenant_of(request)
        rooms = list(sessions.visible_classrooms(request))
        live = {
            room_id: str(session_id)
            for room_id, session_id in Session.objects.filter(
                classroom__in=rooms, status=Session.Status.LIVE
            ).values_list("classroom_id", "id")
        }
        return ApiResponse(ClassroomSerializer(rooms, many=True, context={"live": live}).data)

    @extend_schema(request=ClassroomSerializer, responses={201: ClassroomSerializer})
    def post(self, request):
        body = ClassroomSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        check_configuration()
        cohort_id = body.validated_data.pop("cohort_id", None)
        cohort = (
            get_object_or_404(Cohort, tenant=request.tenant, pk=cohort_id) if cohort_id else None
        )
        with transaction.atomic():
            room = body.save(tenant=request.tenant, created_by=request.user, cohort=cohort)
            record(
                action="engage.classroom.created",
                actor=request.user,
                tenant=request.tenant,
                target=room,
                cohort=str(cohort.pk) if cohort else None,
            )
        return ApiResponse(ClassroomSerializer(room).data, status=201)


class ClassroomJoinView(APIView):
    """Media credentials for one classroom.

    With a live session the room rules apply: a locked class lets nobody new in, a class
    with the lobby on holds newcomers until a trainer admits them (the reply says
    `waiting` and carries no token), and the token only allows the sources the class
    rules give this person (engage/room.py).
    """

    @extend_schema(request=None, responses=JoinSerializer)
    def post(self, request, classroom_id):
        classroom = get_object_or_404(Classroom, pk=classroom_id, tenant=tenant_of(request))
        if not sessions.may_join(request.user, classroom):
            raise PermissionDenied("This class is for another cohort.")
        session = live_session(classroom)
        if (
            session
            and Attendance.objects.filter(
                session=session, member=request.user, removed_at__isnull=False
            ).exists()
        ):
            raise PermissionDenied("The host removed you from this session.")
        session_id = str(session.pk) if session else None
        host = sessions.is_host(request.user)
        if zoom.enabled():
            # No media credentials yet: the meeting exists only while a session is live,
            # and the browser fetches its join payload from sessions/<id>/zoom.
            zoom.check_configuration()
            return private({"provider": "zoom", "canScreenShare": host, "sessionId": session_id})
        if session is None:
            # Nobody is teaching yet: the room is open, with the default rules.
            role = "host" if host else SeatRole.LEARNER
            sources = room.allowed_sources({}, role, {}, False)
        else:
            seat = Attendance.objects.filter(session=session, member=request.user).first()
            if not room.can_run(request.user, session, seat) and not (seat and seat.admitted):
                # Someone new to this session: the lock and the lobby apply. People
                # already admitted can always come back (a dropped Wi-Fi connection must
                # not lock a learner out of their own class).
                if session.locked:
                    raise PermissionDenied("This class is locked. Ask your trainer to let you in.")
                if session.lobby:
                    wait_in_lobby(request, session, seat)
                    return private(
                        {
                            "provider": "livekit",
                            "waiting": True,
                            "canScreenShare": False,
                            "sessionId": session_id,
                        }
                    )
            role = room.role_of(request.user, seat)
            sources = room.sources_for(session, request.user, seat)
        credentials = join_credentials(classroom, request.user, sources=sources, role=role)
        return private({"provider": "livekit", **credentials, "sessionId": session_id})


def wait_in_lobby(request, session: Session, seat: Attendance | None) -> None:
    """Put a newcomer in the lobby and, the first time, tell the trainers someone waits.

    The app asks again every few seconds while it waits, so this must not ping the room
    on every ask: only the request that creates the seat does.
    """
    if seat is not None:
        return  # already waiting
    now = timezone.now()
    with transaction.atomic():
        _, created = Attendance.objects.get_or_create(
            session=session,
            member=request.user,
            defaults={
                "tenant": request.tenant,
                "first_joined_at": now,
                "last_seen_at": now,
                "admitted": False,
                "waiting_since": now,
            },
        )
        if created:
            sessions.bump(session)


class ConnectionCheckView(APIView):
    """Credentials for "Check this device": can this network carry a live class?

    Any active member of the company may run it (an IT person checking a plant's Wi-Fi
    only needs a learner login). It joins a private throwaway room of one, never a
    classroom, so it cannot be used to listen in on a class.
    """

    @extend_schema(request=None, responses=ConnectionCheckSerializer)
    def post(self, request):
        tenant_of(request)
        if zoom.enabled():
            # Zoom classes run on Zoom's own network; Zoom publishes its own tests.
            return private({"provider": "zoom"})
        return private({"provider": "livekit", **media.connection_check_credentials(request.user)})


def free_join_code(tenant) -> str:
    """A code no live session of this tenant is using (the constraint backs this up)."""
    live = Session.objects.filter(tenant=tenant, status=Session.Status.LIVE)
    while True:
        code = new_join_code()
        if not live.filter(join_code=code).exists():
            return code


class HostView(APIView):
    permission_classes = [IsActiveMember, HasTenantRole]
    tenant_roles = TENANT_STAFF


def session_for(request, session_id, *, live: bool = False) -> Session:
    session = get_object_or_404(
        Session.objects.select_related("classroom", "deck_version__deck"),
        pk=session_id,
        tenant=tenant_of(request),
    )
    sessions.require_access(request, session)
    if live and session.status != Session.Status.LIVE:
        raise Conflict("This session has ended.")
    return session


def state_of(request, session: Session) -> ApiResponse:
    session.refresh_from_db()
    return private(sessions.state(session, request.user))


class SessionStartView(HostView):
    """Start a live session in a classroom. One at a time per classroom."""

    @extend_schema(request=SessionStartSerializer, responses={201: SessionStateSerializer})
    def post(self, request, classroom_id):
        room = get_object_or_404(Classroom, pk=classroom_id, tenant=tenant_of(request))
        body = SessionStartSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        title = data.get("title") or room.title
        version = lesson = None
        if "lessonId" in data:
            version = immersive.published_version(request.tenant, data["lessonId"])
            lesson = immersive.full_lesson(version)  # checks it before anyone joins
        meeting = None
        if zoom.enabled():
            if live_session(room):
                raise Conflict("A session is already live in this classroom.")
            meeting = zoom.create_meeting(title)
        try:
            with transaction.atomic():
                session = Session.objects.create(
                    tenant=request.tenant,
                    classroom=room,
                    title=title,
                    started_by=request.user,
                    stages=data.get("stages") or default_stages(),
                    block_count=data["blocks"],
                    stage_started_at=timezone.now(),
                    zoom_meeting_number=meeting["number"] if meeting else "",
                    zoom_passcode=meeting["passcode"] if meeting else "",
                    zoom_join_url=meeting["join_url"] if meeting else "",
                    join_code=free_join_code(request.tenant),
                    deck_version=version,
                    scene_id=immersive.first_scene(lesson) if lesson else "",
                    beat_started_at=timezone.now() if lesson else None,
                )
                record(
                    action="engage.session.started",
                    actor=request.user,
                    tenant=request.tenant,
                    target=session,
                )
                if not meeting:
                    room_name, sid = room.room_name, session.pk
                    transaction.on_commit(lambda: media.notify(room_name, sid, 1))
                if room.cohort_id:
                    # Tell the class on their phones (the host is already here).
                    members = Member.objects.filter(
                        crew_memberships__cohort_id=room.cohort_id, status=Member.Status.ACTIVE
                    ).exclude(pk=request.user.pk)
                    push.class_started(session, members.distinct())
        except IntegrityError:
            # Lost a race with another start: the meeting made for this one is not needed.
            if meeting:
                end_zoom_meeting(meeting["number"])
            raise Conflict("A session is already live in this classroom.") from None
        return private(sessions.state(session, request.user), status=201)


class SessionAdvanceView(HostView):
    """Move to the next stage (and on to the next block), or jump to a given one."""

    @extend_schema(request=AdvanceSerializer, responses=SessionStateSerializer)
    def post(self, request, session_id):
        body = AdvanceSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        with transaction.atomic():
            session = session_for(request, session_id, live=True)
            block = body.validated_data.get("block", session.block)
            stage = body.validated_data.get("stage")
            if stage is None and "block" not in body.validated_data:
                stage = session.stage + 1
                if stage >= len(session.stages):
                    block, stage = block + 1, 0
            stage = stage or 0
            if block > session.block_count or stage >= len(session.stages):
                raise Conflict("That was the last stage. End the session when you are done.")
            session.block, session.stage = block, stage
            session.stage_started_at = timezone.now()
            session.save(update_fields=["block", "stage", "stage_started_at"])
            sessions.bump(session)
        return state_of(request, session)


class PointerView(HostView):
    """Forge Immersive: move the class to a scene and beat, or change what devices do."""

    @extend_schema(request=PointerSerializer, responses=SessionStateSerializer)
    def post(self, request, session_id):
        body = PointerSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        with transaction.atomic():
            session = session_for(request, session_id, live=True)
            # Lock the row so two quick moves can't share a `seq`.
            session = (
                Session.objects.select_for_update(of=("self",))
                .select_related("classroom", "deck_version__deck")
                .get(pk=session.pk)
            )
            if session.deck_version_id is None:
                raise Conflict("This session isn't following a lesson.")
            lesson = immersive.full_lesson(session.deck_version)
            immersive.check_target(lesson, data["sceneId"], data["beatIndex"])
            moved = (data["sceneId"], data["beatIndex"]) != (session.scene_id, session.beat_index)
            session.scene_id, session.beat_index = data["sceneId"], data["beatIndex"]
            if moved:
                session.beat_started_at = timezone.now()
            session.follow_mode = data.get("followMode", session.follow_mode)
            session.pointer_seq += 1
            session.save(
                update_fields=[
                    "scene_id",
                    "beat_index",
                    "beat_started_at",
                    "follow_mode",
                    "pointer_seq",
                ]
            )
            sessions.bump(session)
        return state_of(request, session)


class LiveLessonsView(HostView):
    """The tenant's lessons with a published deck: what a live session can follow."""

    @extend_schema(responses=LiveLessonSerializer(many=True))
    def get(self, request):
        decks = (
            Deck.objects.filter(tenant=tenant_of(request), published__isnull=False)
            .select_related("published", "lesson__module__course")
            .order_by("lesson__module__course__title", "lesson__title")
        )
        return private(
            [
                {
                    "lessonId": str(deck.lesson_id),
                    "title": deck.lesson.title,
                    "courseTitle": deck.lesson.module.course.title,
                    "deckVersion": deck.published.number,
                    "format": deck.published.format_version,
                }
                for deck in decks
            ]
        )


class SessionLessonView(APIView):
    """The lesson a Forge Immersive session follows, fetched once when a device joins."""

    @extend_schema(responses=SessionLessonSerializer)
    def get(self, request, session_id):
        session = session_for(request, session_id)
        if session.deck_version_id is None:
            raise NotFound("This session isn't following a lesson.")
        host = sessions.is_host(request.user)
        version = session.deck_version
        return private(
            {
                "lessonId": str(version.deck.lesson_id),
                "deckVersionId": str(version.pk),
                "deckVersion": version.number,
                "full": host,
                "lesson": immersive.lesson_for(session, host=host),
            }
        )


class BeatAnswerView(APIView):
    """Forge Immersive: answer the interaction on the beat the class is on (POST), or
    read your answer to a beat (GET ?beatId=). Graded on the server; the first answer
    of a round stands."""

    @extend_schema(request=BeatAnswerSerializer, responses=BeatAnswerResultSerializer)
    def post(self, request, session_id):
        body = BeatAnswerSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = dict(body.validated_data)
        beat_id = data.pop("beatId")
        with transaction.atomic():
            session = session_for(request, session_id, live=True)
            if session.deck_version_id is None:
                raise Conflict("This session isn't following a lesson.")
            if Attendance.objects.filter(
                session=session, member=request.user, removed_at__isnull=False
            ).exists():
                raise PermissionDenied("The host removed you from this session.")
            lesson = immersive.full_lesson(session.deck_version)
            here = immersive.current_beat(lesson, session)
            if here is None or here[1]["id"] != beat_id:
                raise Conflict("The class has moved on from that activity.")
            scene, beat = here
            interaction = beat.get("interaction")
            if not interaction:
                raise Conflict("There's nothing to answer on this beat.")
            now = timezone.now()
            existing = BeatAnswer.objects.filter(
                session=session,
                member=request.user,
                beat_id=beat_id,
                round_started_at=session.beat_started_at,
            ).first()
            if existing is None:
                if not immersive.is_open(session, interaction, now):
                    raise Conflict("Time's up for this activity.")
                answer = {k: v for k, v in data.items() if v is not None}
                result = immersive.grade(session.deck_version, beat_id, answer)
                try:
                    with transaction.atomic():
                        existing = BeatAnswer.objects.create(
                            tenant=request.tenant,
                            session=session,
                            member=request.user,
                            scene_id=scene["id"],
                            beat_id=beat_id,
                            round_started_at=session.beat_started_at,
                            kind=result["kind"],
                            answer=answer,
                            result=result,
                            passed=result.get("passed"),
                            xp=result.get("xp", 0),
                            answered_at=now,
                        )
                except IntegrityError:  # a double submit: the first answer stands
                    existing = BeatAnswer.objects.get(
                        session=session,
                        member=request.user,
                        beat_id=beat_id,
                        round_started_at=session.beat_started_at,
                    )
                else:
                    if existing.xp:
                        award_xp(
                            tenant=request.tenant,
                            member=request.user,
                            amount=existing.xp,
                            source=XpSource.LIVE_BEAT,
                            source_id=f"{session.pk.hex}:{beat_id}",
                            now=now,
                            active_day=False,
                        )
        return private(answer_payload(existing, revealed=False))

    @extend_schema(
        parameters=[OpenApiParameter("beatId", str, required=True)],
        responses=BeatAnswerResultSerializer,
    )
    def get(self, request, session_id):
        session = session_for(request, session_id)
        beat_id = request.query_params.get("beatId", "")
        mine = (
            BeatAnswer.objects.filter(session=session, member=request.user, beat_id=beat_id)
            .order_by("-round_started_at")
            .first()
        )
        if mine is None:
            raise NotFound("You haven't answered that activity.")
        return private(answer_payload(mine, revealed=revealed(session, beat_id)))


def revealed(session: Session, beat_id: str) -> bool:
    """A beat's answers are revealed once the class reaches a beat that reveals it, or
    the session ends."""
    if session.status != Session.Status.LIVE:
        return True
    if session.deck_version_id is None:
        return False
    lesson = immersive.full_lesson(session.deck_version)
    here = immersive.current_beat(lesson, session)
    return bool(here and here[1].get("reveal") == beat_id)


def answer_payload(row: BeatAnswer, *, revealed: bool) -> dict:
    return {
        "beatId": row.beat_id,
        "answeredAt": row.answered_at.isoformat(),
        "revealed": revealed,
        "result": immersive.private_result(row.result, revealed=revealed),
    }


class BeatResultsView(HostView):
    """The class's answers to a beat (counts, no names): the presenter's live panel and
    what the big screen shows at the reveal."""

    @extend_schema(
        parameters=[OpenApiParameter("beatId", str, required=True)],
        responses=BeatResultsSerializer,
    )
    def get(self, request, session_id):
        session = session_for(request, session_id)
        if session.deck_version_id is None:
            raise NotFound("This session isn't following a lesson.")
        lesson = immersive.full_lesson(session.deck_version)
        return private(immersive.results(session, lesson, request.query_params.get("beatId", "")))


class JoinCodeView(APIView):
    """Join a live session by the code on the big screen (typed, or scanned as a QR)."""

    @extend_schema(request=JoinCodeSerializer, responses=JoinCodeAnswerSerializer)
    def post(self, request):
        body = JoinCodeSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        code = "".join(ch for ch in body.validated_data["code"].upper() if ch.isalnum())
        session = (
            Session.objects.select_related("classroom")
            .filter(tenant=tenant_of(request), status=Session.Status.LIVE, join_code=code)
            .first()
            if code
            else None
        )
        if session is None:
            raise NotFound("No live class has that code. Check the code on the big screen.")
        sessions.require_access(request, session)
        if Attendance.objects.filter(
            session=session, member=request.user, removed_at__isnull=False
        ).exists():
            raise PermissionDenied("The host removed you from this session.")
        return private(
            {
                "sessionId": str(session.pk),
                "classroomId": str(session.classroom_id),
                "title": session.title,
                "hasLesson": session.deck_version_id is not None,
            }
        )


class EventsTicketView(APIView):
    """A one-minute ticket for the session's event stream (GET /api/engage/events)."""

    @extend_schema(request=None, responses=EventsTicketSerializer)
    def post(self, request, session_id):
        session = session_for(request, session_id, live=True)
        if Attendance.objects.filter(
            session=session, member=request.user, removed_at__isnull=False
        ).exists():
            raise PermissionDenied("The host removed you from this session.")
        ticket = events.issue_ticket(session, request.user)
        return private(
            {
                "ticket": ticket,
                "path": f"{events.EVENTS_PATH}?ticket={ticket}",
                "expiresIn": events.TICKET_SECONDS,
            }
        )


class SessionEndView(HostView):
    @extend_schema(request=None, responses=SessionStateSerializer)
    def post(self, request, session_id):
        ended_meeting = None
        with transaction.atomic():
            session = session_for(request, session_id)
            if session.status == Session.Status.LIVE:
                ended_meeting = session.zoom_meeting_number
                now = timezone.now()
                session.status, session.ended_at = Session.Status.ENDED, now
                session.save(update_fields=["status", "ended_at"])
                # An open activity closes with the session.
                session.activities.filter(closes_at__gt=now).update(closes_at=now)
                record(
                    action="engage.session.ended",
                    actor=request.user,
                    tenant=request.tenant,
                    target=session,
                )
                sessions.bump(session)
        if ended_meeting:
            end_zoom_meeting(ended_meeting)
        return state_of(request, session)


class ActivityCreateView(HostView):
    """Launch a poll or a Threat Hunt. It opens now and closes after `seconds`."""

    @extend_schema(request=ActivityCreateSerializer, responses={201: SessionStateSerializer})
    def post(self, request, session_id):
        body = ActivityCreateSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        hunt = data["kind"] == Activity.Kind.HUNT
        options = [
            {"id": chr(ord("a") + i), "label": o["label"], "detail": o["detail"]}
            for i, o in enumerate(data["options"])
        ]
        with transaction.atomic():
            session = session_for(request, session_id, live=True)
            now = timezone.now()
            if session.activities.filter(closes_at__gt=now).exists():
                raise Conflict("Close the open activity before starting another.")
            Activity.objects.create(
                tenant=request.tenant,
                session=session,
                kind=data["kind"],
                prompt=data["prompt"],
                options=options,
                correct_option=options[data["correctIndex"]]["id"] if hunt else "",
                xp=data["xp"] if hunt else 0,
                block=session.block,
                opens_at=now,
                closes_at=now + timedelta(seconds=data["seconds"]),
                created_by=request.user,
            )
            sessions.bump(session)
        session.refresh_from_db()
        return private(sessions.state(session, request.user), status=201)


class ActivityCloseView(HostView):
    @extend_schema(request=None, responses=SessionStateSerializer)
    def post(self, request, activity_id):
        with transaction.atomic():
            activity = get_object_or_404(
                Activity.objects.select_related("session__classroom"),
                pk=activity_id,
                tenant=tenant_of(request),
            )
            now = timezone.now()
            if activity.closes_at > now:
                activity.closes_at = now
                activity.save(update_fields=["closes_at"])
                sessions.bump(activity.session)
        return state_of(request, activity.session)


class SessionStateView(APIView):
    @extend_schema(responses=SessionStateSerializer)
    def get(self, request, session_id):
        return private(sessions.state(session_for(request, session_id), request.user))


class HeartbeatView(APIView):
    """Attendance: the connected client calls this every 30 seconds."""

    @extend_schema(request=None, responses={204: None})
    def post(self, request, session_id):
        session = session_for(request, session_id, live=True)
        now = timezone.now()
        seat = Attendance.objects.filter(session=session, member=request.user).first()
        gated = session.locked or session.lobby
        if seat is None and gated and not room.can_run(request.user, session):
            # Not let in yet: time in the lobby (or outside a locked class) is not time
            # in class. The join endpoint is the way in.
            return private(status=204)
        created = seat is None
        if created:
            seat, created = Attendance.objects.get_or_create(
                session=session,
                member=request.user,
                defaults={"tenant": request.tenant, "first_joined_at": now, "last_seen_at": now},
            )
        if seat.removed_at:
            raise PermissionDenied("The host removed you from this session.")
        if not seat.admitted:
            return private(status=204)
        if not created:
            gap = (now - seat.last_seen_at).total_seconds()
            if 0 < gap <= HEARTBEAT_GAP:
                seat.seconds += int(gap)
            seat.last_seen_at = now
            seat.save(update_fields=["seconds", "last_seen_at"])
        return private(status=204)


class RespondView(APIView):
    """Answer the open poll or Threat Hunt. The server's receipt time is the answer time."""

    @extend_schema(request=RespondSerializer, responses=SessionStateSerializer)
    def post(self, request, activity_id):
        body = RespondSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        option = body.validated_data["optionId"]
        with transaction.atomic():
            activity = get_object_or_404(
                Activity.objects.select_related("session__classroom"),
                pk=activity_id,
                tenant=tenant_of(request),
            )
            session = activity.session
            sessions.require_access(request, session)
            now = timezone.now()
            if option not in {o["id"] for o in activity.options}:
                raise ValidationError({"optionId": ["That is not one of the options."]})
            existing = Response.objects.filter(activity=activity, member=request.user).first()
            if existing is None:
                if not sessions.is_open(activity, now):
                    raise Conflict("This activity has closed.")
                hunt = activity.kind == Activity.Kind.HUNT
                correct = option == activity.correct_option if hunt else None
                points = (activity.xp if correct else 0) if hunt else POLL_POINTS
                try:
                    with transaction.atomic():
                        answer = Response.objects.create(
                            tenant=request.tenant,
                            activity=activity,
                            member=request.user,
                            option=option,
                            correct=correct,
                            points=points,
                            answered_at=now,
                        )
                except IntegrityError:
                    answer = None  # a double submit: the first answer stands
                if answer and correct and points:
                    award_xp(
                        tenant=request.tenant,
                        member=request.user,
                        amount=points,
                        source=XpSource.ENGAGE_HUNT,
                        source_id=str(activity.pk),
                        now=now,
                        active_day=False,
                    )
                # No ping: every client polls, and a burst of answers must not make
                # the whole room refetch on each one.
                sessions.bump(session, ping=False)
        return state_of(request, session)


class HuddleView(APIView):
    """Your crew's shared notes for the current block."""

    @extend_schema(request=HuddleSerializer, responses=SessionStateSerializer)
    def put(self, request, session_id):
        body = HuddleSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        with transaction.atomic():
            session = session_for(request, session_id, live=True)
            crew = sessions.crew_of(request.user, session)
            if crew is None:
                raise PermissionDenied("Huddle notes belong to a crew, and you are not on one.")
            HuddleNote.objects.update_or_create(
                session=session,
                crew=crew,
                block=session.block,
                defaults={
                    "tenant": request.tenant,
                    "text": body.validated_data["text"],
                    "updated_by": request.user,
                },
            )
            mates = [
                str(pk)
                for pk in crew.memberships.exclude(member=request.user).values_list(
                    "member_id", flat=True
                )
            ]
            sessions.bump(session, identities=mates, ping=bool(mates))
        return state_of(request, session)


class HandView(APIView):
    @extend_schema(request=HandSerializer, responses={204: None})
    def post(self, request, session_id):
        body = HandSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        with transaction.atomic():
            session = session_for(request, session_id, live=True)
            now = timezone.now()
            seat, _ = Attendance.objects.get_or_create(
                session=session,
                member=request.user,
                defaults={"tenant": request.tenant, "first_joined_at": now, "last_seen_at": now},
            )
            if not seat.admitted or seat.removed_at:
                raise PermissionDenied("You are not in this class yet.")
            raised = now if body.validated_data["raised"] else None
            if bool(seat.hand_raised_at) != bool(raised):
                seat.hand_raised_at = raised
                seat.save(update_fields=["hand_raised_at"])
                sessions.bump(session)
        return private(status=204)


class ModerateView(APIView):
    """Trainer controls for one person (see ModerateSerializer for the actions).

    Hosts and this session's co-hosts may use them. Only a host may change someone's
    role, and nobody can moderate a host: hosting comes from the account, so a trainer
    can never be muted, demoted or removed by a co-host.
    """

    @extend_schema(request=ModerateSerializer, responses={204: None})
    def post(self, request, session_id, member_id):
        body = ModerateSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        action = data["action"]
        session = session_for(request, session_id, live=True)
        if not room.can_run(request.user, session):
            raise PermissionDenied("Only the trainers running this class can do that.")
        target = get_object_or_404(Member, pk=member_id)
        room_name = session.classroom.room_name
        on_zoom = session.video_provider == "zoom"
        target_is_host = sessions.is_host(target)
        if action == "set_role" and not sessions.is_host(request.user):
            raise PermissionDenied("Only the host can make co-hosts and observers.")
        if target_is_host and action in ("remove", "set_role", "set_rights", "deny"):
            raise PermissionDenied("Hosts cannot be moderated.")
        if on_zoom and action in ("mute", "set_rights", "set_role", "admit", "deny"):
            raise Conflict("Use Zoom's own host controls for that on a Zoom class.")
        if action == "mute":
            media.mute(room_name, str(target.pk))
        else:
            with transaction.atomic():
                now = timezone.now()
                seat, _ = Attendance.objects.select_for_update().get_or_create(
                    session=session,
                    member=target,
                    defaults={
                        "tenant": request.tenant,
                        "first_joined_at": now,
                        "last_seen_at": now,
                    },
                )
                cohost = seat.role == SeatRole.COHOST
                if action == "remove" and cohost and not sessions.is_host(request.user):
                    raise PermissionDenied("Only the host can remove a co-host.")
                changed = moderate_seat(session, seat, action, data, now)
                seat.save(update_fields=changed)
                if action in ("remove", "deny"):
                    clear_floor(session, target)
                if action in ("set_role", "set_rights"):
                    room.apply_rights(session, [target])
                sessions.bump(session)
            if action == "remove" and not on_zoom:
                # Recorded first: they cannot rejoin even if the media call below fails.
                # On Zoom the learner's client leaves the meeting when it sees the
                # removal, the zoom endpoint refuses them, and the host can also remove
                # them in Zoom itself.
                media.remove(room_name, str(target.pk))
        record(
            action=f"engage.moderation.{action}",
            actor=request.user,
            tenant=request.tenant,
            target=session,
            member=str(target.pk),
            **({"role": data["role"]} if action == "set_role" else {}),
        )
        return private(status=204)


RIGHT_VALUE = {"allow": True, "block": False, "class": None}


def moderate_seat(session: Session, seat: Attendance, action: str, data: dict, now) -> list:
    """Change one seat for a moderation action; returns the fields to save."""
    if action == "lower_hand":
        seat.hand_raised_at = None
        return ["hand_raised_at"]
    if action == "remove":
        seat.hand_raised_at = None
        seat.removed_at = now
        return ["hand_raised_at", "removed_at"]
    if action == "admit":
        seat.admitted, seat.waiting_since = True, None
        return ["admitted", "waiting_since"]
    if action == "deny":
        # Turned away for this session, the same as being removed: they cannot ask again.
        seat.waiting_since, seat.removed_at = None, now
        return ["waiting_since", "removed_at"]
    if action == "set_role":
        seat.role = data["role"]
        return ["role"]
    # set_rights
    fields = []
    for key in ("mic", "camera", "screen"):
        if key in data:
            setattr(seat, f"{key}_override", RIGHT_VALUE[data[key]])
            fields.append(f"{key}_override")
    return fields


def clear_floor(session: Session, member) -> None:
    """Someone leaving for good stops being spotlit or on the floor."""
    fields = []
    if session.spotlight_id == member.pk:
        session.spotlight = None
        fields.append("spotlight")
    if session.called_on_id == member.pk:
        session.called_on = None
        fields.append("called_on")
    if fields:
        session.save(update_fields=fields)


class RoomControlView(APIView):
    """Trainer controls for the whole room (see RoomControlSerializer for the actions).

    Hosts and co-hosts. Media rules, the lock and the lobby belong to Forge's own video;
    a Zoom class uses Zoom's host controls for those, and gets the rest (timer, eyes up,
    spotlight, call on) here.
    """

    MEDIA_ACTIONS = ("policy", "mute_all", "lock", "unlock", "lobby_on", "lobby_off")

    @extend_schema(request=RoomControlSerializer, responses=SessionStateSerializer)
    def post(self, request, session_id):
        body = RoomControlSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        action = data["action"]
        with transaction.atomic():
            session = session_for(request, session_id, live=True)
            # One room change at a time: two trainers pressing at once must not undo
            # each other halfway through.
            Session.objects.select_for_update().get(pk=session.pk)
            session.refresh_from_db()
            if not room.can_run(request.user, session):
                raise PermissionDenied("Only the trainers running this class can do that.")
            if session.video_provider == "zoom" and action in self.MEDIA_ACTIONS:
                raise Conflict("Use Zoom's own host controls for that on a Zoom class.")
            changed = control_room(session, action, data)
            if changed is not None:
                # An empty list means everyone's rights changed.
                room.apply_rights(session, changed or None)
            sessions.bump(session)
            record(
                action=f"engage.room.{action}",
                actor=request.user,
                tenant=request.tenant,
                target=session,
            )
        return state_of(request, session)


def control_room(session: Session, action: str, data: dict):
    """Apply one room action to the session (saved here).

    Returns whose media rights changed: None for nobody, an empty list for everyone, or
    the members affected.
    """
    fields: list[str] = []
    rights = None
    if action == "policy":
        for key, field in (
            ("micPolicy", "mic_policy"),
            ("cameraPolicy", "camera_policy"),
            ("screenPolicy", "screen_policy"),
        ):
            if key in data:
                setattr(session, field, data[key])
                fields.append(field)
        rights = []
    elif action == "mute_all":
        # Sticks: microphones off for learners, and every learner's own mic exception
        # goes too. Opening mics again is a separate, deliberate choice.
        session.mic_policy = "off"
        session.called_on = None
        fields += ["mic_policy", "called_on"]
        Attendance.objects.filter(session=session, mic_override__isnull=False).update(
            mic_override=None
        )
        rights = []
    elif action in ("lock", "unlock"):
        session.locked = action == "lock"
        fields.append("locked")
    elif action in ("lobby_on", "lobby_off"):
        session.lobby = action == "lobby_on"
        fields.append("lobby")
        if not session.lobby:
            # Turning the lobby off lets in everyone who was waiting.
            waiting = Attendance.objects.filter(
                session=session, admitted=False, removed_at__isnull=True
            )
            waiting.update(admitted=True, waiting_since=None)
    elif action in ("eyes_up", "eyes_down"):
        session.eyes_up = action == "eyes_up"
        fields.append("eyes_up")
    elif action == "timer":
        session.timer_ends_at = timezone.now() + timedelta(seconds=data["seconds"])
        session.timer_label = data.get("label", "")
        fields += ["timer_ends_at", "timer_label"]
    elif action == "clear_timer":
        session.timer_ends_at, session.timer_label = None, ""
        fields += ["timer_ends_at", "timer_label"]
    elif action in ("spotlight", "call_on"):
        member = person_in(session, data["memberId"])
        if action == "spotlight":
            session.spotlight = member
            fields.append("spotlight")
        else:
            before = session.called_on
            session.called_on = member
            fields.append("called_on")
            # On the floor answers the raised hand.
            Attendance.objects.filter(session=session, member=member).update(hand_raised_at=None)
            rights = [m for m in (before, member) if m is not None]
    elif action == "clear_spotlight":
        session.spotlight = None
        fields.append("spotlight")
    elif action == "clear_call_on":
        rights = [session.called_on] if session.called_on else None
        session.called_on = None
        fields.append("called_on")
    if fields:
        session.save(update_fields=fields)
    return rights


def person_in(session: Session, member_id) -> Member:
    """Someone in this class: a host, or anyone admitted and not removed."""
    # Not filtered by tenant: a superadmin host belongs to no tenant. The seat check
    # below is what ties a learner to this (tenant-scoped) session.
    member = Member.objects.filter(pk=member_id).first()
    if member is None:
        raise ValidationError({"memberId": ["That person is not in this class."]})
    if sessions.is_host(member):
        return member
    if not Attendance.objects.filter(
        session=session, member=member, admitted=True, removed_at__isnull=True
    ).exists():
        raise ValidationError({"memberId": ["That person is not in this class."]})
    return member


class AttendanceView(HostView):
    @extend_schema(responses=AttendanceRowSerializer(many=True))
    def get(self, request, session_id):
        session = session_for(request, session_id)
        seats = list(session.attendance.select_related("member"))
        crews = dict(
            CrewMembership.objects.filter(member__in=[s.member_id for s in seats])
            .filter(
                **(
                    {"cohort_id": session.classroom.cohort_id}
                    if session.classroom.cohort_id
                    else {}
                )
            )
            .values_list("member_id", "crew__name")
        )
        return private(
            [
                {
                    "memberId": str(seat.member_id),
                    "name": seat.member.label,
                    "crew": crews.get(seat.member_id),
                    "firstJoinedAt": seat.first_joined_at.isoformat(),
                    "lastSeenAt": seat.last_seen_at.isoformat(),
                    "minutes": round(seat.seconds / 60),
                    "removed": bool(seat.removed_at),
                }
                for seat in seats
            ]
        )


class HeatmapView(APIView):
    """The debrief heat map. Staff any time; learners in the debrief stage or afterwards."""

    @extend_schema(responses=HeatmapSerializer)
    def get(self, request, session_id):
        session = session_for(request, session_id)
        if not sessions.is_host(request.user):
            stage = session.stages[session.stage]["key"] if session.stages else ""
            if session.status == Session.Status.LIVE and stage != "debrief":
                raise PermissionDenied("The heat map opens in the debrief.")
        return private(sessions.heatmap(session))


class ZoomJoinView(APIView):
    """The Meeting SDK join payload for a live Zoom session.

    Who may have it follows the same rules as joining the classroom (tenant, cohort,
    not removed). The instructor who started the session joins as the Zoom host with the
    host's ZAK; everyone else, other staff included, joins as a participant (the host can
    make them co-hosts in Zoom). The passcode and ZAK never reach anyone else.
    """

    @extend_schema(responses=ZoomJoinSerializer)
    def get(self, request, session_id):
        session = session_for(request, session_id)
        if not zoom.enabled() or session.video_provider != "zoom":
            raise NotFound("This session does not use Zoom.")
        if session.status != Session.Status.LIVE:
            raise Conflict("This session has ended.")
        if Attendance.objects.filter(
            session=session, member=request.user, removed_at__isnull=False
        ).exists():
            raise PermissionDenied("The host removed you from this session.")
        member = request.user
        host = sessions.is_host(member) and session.started_by_id == member.pk
        role = 1 if host else 0
        payload = {
            "sdkKey": settings.ZOOM_SDK_CLIENT_ID,
            "signature": zoom.signature(session.zoom_meeting_number, role),
            "meetingNumber": session.zoom_meeting_number,
            "passcode": session.zoom_passcode or "",
            "joinUrl": session.zoom_join_url or "",
            "userName": member.display_name or "Class participant",
            "userEmail": member.email or "",
            "role": role,
        }
        if host:
            payload["zak"] = zoom.host_zak()
        return private(payload)


# --- Hazard Board -------------------------------------------------------------------
def board_out(item: HazardBoard) -> dict:
    return {
        "id": str(item.pk),
        "title": item.title,
        "categories": board.as_input(item.categories),
        "updatedAt": item.updated_at.isoformat(),
    }


class BoardListView(HostView):
    """The tenant's Hazard Boards (staff build them here, in the Mac app, or with Claude)."""

    @extend_schema(responses=HazardBoardSerializer(many=True))
    def get(self, request):
        boards = HazardBoard.objects.filter(tenant=tenant_of(request))
        return private([board_out(b) for b in boards])

    @extend_schema(request=HazardBoardSerializer, responses={201: HazardBoardSerializer})
    def post(self, request):
        body = HazardBoardSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        with transaction.atomic():
            item = HazardBoard.objects.create(
                tenant=tenant_of(request),
                title=body.validated_data["title"],
                categories=board.normalize(body.validated_data["categories"]),
                created_by=request.user,
            )
            record(
                action="engage.board.created",
                actor=request.user,
                tenant=request.tenant,
                target=item,
            )
        return private(board_out(item), status=201)


class BoardDetailView(HostView):
    def _get(self, request, board_id) -> HazardBoard:
        return get_object_or_404(HazardBoard, pk=board_id, tenant=tenant_of(request))

    @extend_schema(responses=HazardBoardSerializer)
    def get(self, request, board_id):
        return private(board_out(self._get(request, board_id)))

    @extend_schema(request=HazardBoardSerializer, responses=HazardBoardSerializer)
    def put(self, request, board_id):
        item = self._get(request, board_id)
        body = HazardBoardSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        item.title = body.validated_data["title"]
        item.categories = board.normalize(body.validated_data["categories"])
        item.save(update_fields=["title", "categories", "updated_at"])
        return private(board_out(item))

    @extend_schema(request=None, responses={204: None})
    def delete(self, request, board_id):
        item = self._get(request, board_id)
        if BoardGame.objects.filter(board=item).exists():
            raise Conflict("This board has been played; it stays for the records.")
        item.delete()
        return private(status=204)


def playing(session: Session) -> BoardGame:
    game = board.current_game(session)
    if game is None or game.status != BoardGame.Status.PLAYING:
        raise Conflict("No Hazard Board is being played in this session.")
    return game


class BoardStartView(HostView):
    """Start a Hazard Board in the session (a game already playing finishes first)."""

    @extend_schema(request=BoardStartSerializer, responses=SessionStateSerializer)
    def post(self, request, session_id):
        body = BoardStartSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        with transaction.atomic():
            session = session_for(request, session_id, live=True)
            item = get_object_or_404(
                HazardBoard, pk=body.validated_data["boardId"], tenant=request.tenant
            )
            BoardGame.objects.filter(session=session, status=BoardGame.Status.PLAYING).update(
                status=BoardGame.Status.FINISHED
            )
            BoardGame.objects.create(
                tenant=request.tenant, session=session, board=item, categories=item.categories
            )
            sessions.bump(session)
        return state_of(request, session)


class BoardClueView(HostView):
    """Open a clue: everyone has `seconds` to answer."""

    @extend_schema(request=BoardClueOpenSerializer, responses=SessionStateSerializer)
    def post(self, request, session_id):
        body = BoardClueOpenSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        with transaction.atomic():
            session = session_for(request, session_id, live=True)
            game = BoardGame.objects.select_for_update().get(pk=playing(session).pk)
            if board.clue_at(game, data["category"], data["index"]) is None:
                raise ValidationError({"index": ["That clue isn't on the board."]})
            if board.clue_key(data["category"], data["index"]) in game.used:
                raise Conflict("That clue has been played.")
            if board.is_open(game):
                raise Conflict("Reveal the open clue first.")
            board.open_clue(game, data["category"], data["index"], data["seconds"])
            game.save(update_fields=["clue", "used"])
            sessions.bump(session)
        return state_of(request, session)


class BoardRevealView(HostView):
    """Show the right answer (and close the clue if time is still running)."""

    @extend_schema(request=None, responses=SessionStateSerializer)
    def post(self, request, session_id):
        with transaction.atomic():
            session = session_for(request, session_id, live=True)
            game = BoardGame.objects.select_for_update().get(pk=playing(session).pk)
            if not game.clue:
                raise Conflict("Open a clue first.")
            game.clue = {**game.clue, "revealed": True}
            game.save(update_fields=["clue"])
            right = list(
                game.answers.filter(
                    clue=board.clue_key(game.clue["category"], game.clue["index"]), correct=True
                )
            )
            for answer in right:
                award_xp(
                    tenant=request.tenant,
                    member=answer.member,
                    amount=board.XP_PER_RIGHT_ANSWER,
                    source=XpSource.HAZARD_BOARD,
                    source_id=f"{game.pk.hex}:{answer.clue}",
                    active_day=False,
                )
            sessions.bump(session)
        return state_of(request, session)


class BoardFinishView(HostView):
    @extend_schema(request=None, responses=SessionStateSerializer)
    def post(self, request, session_id):
        with transaction.atomic():
            session = session_for(request, session_id, live=True)
            game = playing(session)
            game.status = BoardGame.Status.FINISHED
            game.clue = None
            game.save(update_fields=["status", "clue"])
            sessions.bump(session)
        return state_of(request, session)


class BoardAnswerView(APIView):
    """Answer the open clue. The first answer stands; the server's clock decides."""

    @extend_schema(request=BoardAnswerSerializer, responses=SessionStateSerializer)
    def post(self, request, session_id):
        body = BoardAnswerSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        option = body.validated_data["optionId"]
        with transaction.atomic():
            session = session_for(request, session_id, live=True)
            if Attendance.objects.filter(
                session=session, member=request.user, removed_at__isnull=False
            ).exists():
                raise PermissionDenied("The host removed you from this session.")
            game = playing(session)
            now = timezone.now()
            if not game.clue:
                raise Conflict("No clue is open.")
            clue = board.clue_at(game, game.clue["category"], game.clue["index"])
            if option not in {o["id"] for o in clue["options"]}:
                raise ValidationError({"optionId": ["That is not one of the options."]})
            key = board.clue_key(game.clue["category"], game.clue["index"])
            if not game.answers.filter(member=request.user, clue=key).exists():
                if not board.is_open(game, now):
                    raise Conflict("Time's up for this clue.")
                try:
                    with transaction.atomic():
                        board.record_answer(game, request.user, request.tenant, option, now)
                except IntegrityError:
                    pass  # a double submit: the first answer stands
                sessions.bump(session, ping=False)
        return state_of(request, session)
