"""Forge Immersive in Engage sessions: the lesson a class follows, the pointer, join
codes, and the event stream (tickets, the SSE endpoint and LISTEN/NOTIFY)."""

import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from django.db import connection

from apps.accounts.models import Role
from apps.builder import deck as rules
from apps.builder.models import Deck, DeckVersion
from apps.engage import events, media
from apps.engage.models import Attendance, Classroom, Session
from apps.gamification.models import Cohort, Crew, CrewMembership, Section
from apps.learning.models import Lesson
from conftest import client_for, make_member, sign_in
from tests.content import build_course

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.skipif(
        rules.forge_deck is None or not hasattr(rules.forge_deck, "lesson_learner"),
        reason="forge_deck wheel with Forge Immersive not installed",
    ),
]
API = "/api/engage"
FIXTURE = (
    Path(__file__).resolve().parents[2]
    / "rust/forge-deck/tests/fixtures/immersive/forklift-preop.lesson.json"
)


@pytest.fixture(autouse=True)
def media_stub(settings, monkeypatch):
    settings.LIVEKIT_URL = "wss://media.example.com"
    settings.LIVEKIT_API_URL = "https://media.example.com"
    settings.LIVEKIT_API_KEY = "test-key"
    settings.LIVEKIT_API_SECRET = "classroom-test-secret-at-least-32-characters"
    monkeypatch.setattr("apps.engage.media.ensure_room", AsyncMock())
    monkeypatch.setattr(media, "notify", lambda *a, **k: None)


@pytest.fixture
def published(monkeypatch):
    """Every event `bump` publishes, as (sessionId, version, pointer)."""
    sent = []
    monkeypatch.setattr(
        events, "publish", lambda sid, version, pointer: sent.append((str(sid), version, pointer))
    )
    return sent


@pytest.fixture
def world(lakewood):
    teacher = make_member(lakewood, "teacher", Role.INSTRUCTOR)
    cohort = Cohort.objects.create(tenant=lakewood, name="Cohort 1")
    section = Section.objects.create(tenant=lakewood, cohort=cohort, name="A")
    crew = Crew.objects.create(tenant=lakewood, cohort=cohort, section=section, name="Alpha")
    for uid in ("ann", "bo"):
        CrewMembership.objects.create(
            tenant=lakewood, cohort=cohort, crew=crew, member=make_member(lakewood, uid)
        )
    make_member(lakewood, "outsider")
    content = build_course(lakewood, teacher)
    lesson = Lesson.objects.create(
        tenant=lakewood,
        module=content.module,
        title="Forklift pre-op",
        order=4,
        content_type="slides",
    )
    doc = json.loads(FIXTURE.read_text())
    deck = Deck.objects.create(
        tenant=lakewood, lesson=lesson, draft=doc, format_version=2, updated_by=teacher
    )
    version = DeckVersion.objects.create(
        tenant=lakewood,
        deck=deck,
        number=1,
        doc=doc,
        format_version=2,
        sha256="0" * 64,
        published_by=teacher,
    )
    deck.published = version
    deck.save(update_fields=["published"])
    room = Classroom.objects.create(
        tenant=lakewood, created_by=teacher, title="Bay 3", cohort=cohort
    )
    return {"room": room, "lesson": lesson, "version": version}


def as_(uid):
    return client_for(sign_in(uid))


def start(world, **body):
    response = as_("teacher").post(
        f"{API}/classrooms/{world['room'].pk}/sessions", body, format="json"
    )
    assert response.status_code == 201, response.content
    return response.json()


def start_lesson(world):
    return start(world, lessonId=str(world["lesson"].pk))


def move(sid, uid="teacher", **body):
    return as_(uid).post(f"{API}/sessions/{sid}/pointer", body, format="json")


# --- Starting a session on a lesson -------------------------------------------------
def test_a_session_can_follow_a_published_lesson(world):
    state = start_lesson(world)
    pointer = state["pointer"]
    assert pointer["lessonId"] == str(world["lesson"].pk)
    assert pointer["deckVersionId"] == str(world["version"].pk)
    assert pointer["sceneId"] == "intro" and pointer["beatIndex"] == 0
    assert pointer["followMode"] == "follow" and pointer["seq"] == 0
    assert pointer["beatStartedAt"]


def test_a_plain_session_has_no_pointer_but_has_a_join_code(world):
    state = start(world)
    assert state["pointer"] is None
    assert len(state["joinCode"]) == 6


def test_only_the_host_sees_the_join_code(world):
    sid = start_lesson(world)["id"]
    assert as_("teacher").get(f"{API}/sessions/{sid}/state").json()["joinCode"]
    assert as_("ann").get(f"{API}/sessions/{sid}/state").json()["joinCode"] is None


def test_a_lesson_without_a_published_deck_is_refused(world):
    Deck.objects.filter(pk=world["version"].deck_id).update(published=None)
    response = as_("teacher").post(
        f"{API}/classrooms/{world['room'].pk}/sessions",
        {"lessonId": str(world["lesson"].pk)},
        format="json",
    )
    assert response.status_code == 400
    assert not Session.objects.exists()


def test_another_tenants_lesson_is_refused(world, acme):
    other = make_member(acme, "wile", Role.TENANT_ADMIN)
    content = build_course(acme, other)
    lesson = Lesson.objects.create(
        tenant=acme, module=content.module, title="X", order=1, content_type="slides"
    )
    response = as_("teacher").post(
        f"{API}/classrooms/{world['room'].pk}/sessions",
        {"lessonId": str(lesson.pk)},
        format="json",
    )
    assert response.status_code == 400


def test_hosts_list_the_lessons_a_session_can_follow(world):
    rows = as_("teacher").get(f"{API}/lessons").json()
    assert rows == [
        {
            "lessonId": str(world["lesson"].pk),
            "title": "Forklift pre-op",
            "courseTitle": world["lesson"].module.course.title,
            "deckVersion": 1,
            "format": 2,
        }
    ]
    assert as_("ann").get(f"{API}/lessons").status_code == 403


# --- The lesson devices download ----------------------------------------------------
def test_hosts_get_the_full_lesson_and_learners_the_learner_copy(world):
    sid = start_lesson(world)["id"]
    full = as_("teacher").get(f"{API}/sessions/{sid}/lesson")
    copy = as_("ann").get(f"{API}/sessions/{sid}/lesson")
    assert full.status_code == copy.status_code == 200
    assert full["Cache-Control"] == "no-store"
    assert full.json()["full"] is True and copy.json()["full"] is False
    assert copy.json()["deckVersion"] == 1
    assert '"targets": ["leak"' in json.dumps(full.json()["lesson"])
    learner = json.dumps(copy.json()["lesson"])
    assert '"targets": []' in learner
    # The hazards themselves are answers: they are not in the learner copy either.
    assert '"pedestrian"' not in learner and '"leak"' not in learner


def test_no_lesson_is_a_404(world):
    sid = start(world)["id"]
    assert as_("ann").get(f"{API}/sessions/{sid}/lesson").status_code == 404


def test_another_cohort_cannot_download_the_lesson(world):
    sid = start_lesson(world)["id"]
    assert as_("outsider").get(f"{API}/sessions/{sid}/lesson").status_code == 403


# --- Moving the pointer -------------------------------------------------------------
def test_the_host_moves_the_class_and_every_move_is_published(world, published):
    state = start_lesson(world)
    sid, started = state["id"], state["pointer"]["beatStartedAt"]
    response = move(sid, sceneId="preop", beatIndex=2)
    assert response.status_code == 200, response.content
    pointer = response.json()["pointer"]
    assert (pointer["sceneId"], pointer["beatIndex"], pointer["seq"]) == ("preop", 2, 1)
    assert pointer["beatStartedAt"] > started
    assert published[-1][0] == sid and published[-1][2] == pointer
    assert as_("ann").get(f"{API}/sessions/{sid}/state").json()["pointer"] == pointer


def test_changing_follow_mode_keeps_the_beat_clock(world):
    sid = start_lesson(world)["id"]
    moved = move(sid, sceneId="preop", beatIndex=1).json()["pointer"]
    eyes = move(sid, sceneId="preop", beatIndex=1, followMode="eyes_up").json()["pointer"]
    assert eyes["followMode"] == "eyes_up" and eyes["seq"] == moved["seq"] + 1
    assert eyes["beatStartedAt"] == moved["beatStartedAt"]


@pytest.mark.parametrize(
    "body",
    [
        {"sceneId": "nowhere", "beatIndex": 0},
        {"sceneId": "preop", "beatIndex": 5},
        {"sceneId": "intro", "beatIndex": 1},
        {"sceneId": "preop", "followMode": "chaos"},
    ],
)
def test_moves_off_the_lesson_are_refused(world, body):
    sid = start_lesson(world)["id"]
    assert move(sid, **body).status_code == 400
    assert Session.objects.get(pk=sid).pointer_seq == 0


def test_learners_cannot_move_the_class(world):
    sid = start_lesson(world)["id"]
    assert move(sid, "ann", sceneId="preop", beatIndex=1).status_code == 403


def test_a_session_without_a_lesson_has_no_pointer_to_move(world):
    sid = start(world)["id"]
    assert move(sid, sceneId="intro").status_code == 409


def test_an_ended_session_cannot_move(world):
    sid = start_lesson(world)["id"]
    as_("teacher").post(f"{API}/sessions/{sid}/end")
    assert move(sid, sceneId="preop").status_code == 409


# --- Join codes ---------------------------------------------------------------------
def test_learners_join_by_the_code_on_the_big_screen(world):
    state = start_lesson(world)
    code = state["joinCode"]
    typed = f" {code[:3].lower()}-{code[3:]} "
    response = as_("ann").post(f"{API}/join", {"code": typed}, format="json")
    assert response.status_code == 200, response.content
    assert response.json() == {
        "sessionId": state["id"],
        "classroomId": str(world["room"].pk),
        "title": "Bay 3",
        "hasLesson": True,
    }


def test_a_wrong_or_finished_code_finds_nothing(world):
    state = start_lesson(world)
    assert as_("ann").post(f"{API}/join", {"code": "ZZZZZZ"}, format="json").status_code == 404
    as_("teacher").post(f"{API}/sessions/{state['id']}/end")
    gone = as_("ann").post(f"{API}/join", {"code": state["joinCode"]}, format="json")
    assert gone.status_code == 404


def test_a_code_does_not_let_another_cohort_in(world):
    code = start_lesson(world)["joinCode"]
    assert as_("outsider").post(f"{API}/join", {"code": code}, format="json").status_code == 403


def test_a_code_does_not_reach_across_tenants(world, acme):
    code = start_lesson(world)["joinCode"]
    make_member(acme, "wile")
    other = client_for(sign_in("wile"), tenant="acme")
    assert other.post(f"{API}/join", {"code": code}, format="json").status_code == 404


def test_a_removed_member_cannot_rejoin_by_code(world):
    state = start_lesson(world)
    session = Session.objects.get(pk=state["id"])
    ann = session.tenant.members.get(email="ann@example.com")
    Attendance.objects.create(
        tenant=session.tenant,
        session=session,
        member=ann,
        first_joined_at=session.started_at,
        last_seen_at=session.started_at,
        removed_at=session.started_at,
    )
    response = as_("ann").post(f"{API}/join", {"code": state["joinCode"]}, format="json")
    assert response.status_code == 403


# --- Event stream: tickets and the SSE endpoint -------------------------------------
def test_members_get_a_short_ticket_for_their_session(world):
    sid = start_lesson(world)["id"]
    response = as_("ann").post(f"{API}/sessions/{sid}/events-ticket")
    assert response.status_code == 200
    body = response.json()
    assert body["expiresIn"] == 60 and body["path"].startswith("/api/engage/events?ticket=")
    claims = events.read_ticket(body["ticket"])
    assert claims["s"] == sid and claims["t"] == "lakewood"
    assert as_("outsider").post(f"{API}/sessions/{sid}/events-ticket").status_code == 403


def test_a_tampered_or_expired_ticket_is_rejected(world, settings):
    sid = start_lesson(world)["id"]
    ticket = as_("ann").post(f"{API}/sessions/{sid}/events-ticket").json()["ticket"]
    assert events.read_ticket(ticket + "x") is None
    assert events.read_ticket("") is None
    settings.SECRET_KEY = "another-secret-key-entirely-for-this-test-1234567890"
    assert events.read_ticket(ticket) is None


class FakeHub(events.Hub):
    def __init__(self):
        super().__init__()
        self._ready.set()

    def subscribe(self, session_id):
        queue = asyncio.Queue(maxsize=events.QUEUE_SIZE)
        self._subscribers[session_id].add(queue)
        return queue


async def _stream(path, hub, *, after_ready=None, close_after=2):
    """Run the SSE app; return (status, body text). Disconnects after `close_after`
    frames following `ready`."""
    query = path.split("?", 1)[1] if "?" in path else ""
    scope = {"type": "http", "method": "GET", "path": events.EVENTS_PATH}
    scope["query_string"] = query.encode()
    sent, disconnect = [], asyncio.Event()

    async def receive():
        await disconnect.wait()
        return {"type": "http.disconnect"}

    async def send(message):
        sent.append(message)
        body = b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body")
        if b"event: ready" in body and after_ready:
            after_ready()
        if body.count(b"\n\n") >= close_after + 1:
            disconnect.set()

    await asyncio.wait_for(events.events_app(scope, receive, send, the_hub=hub), 5)
    status = next(m["status"] for m in sent if m["type"] == "http.response.start")
    body = b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body")
    return status, body.decode()


def test_the_stream_refuses_a_bad_ticket():
    status, body = asyncio.run(_stream("/api/engage/events?ticket=nope", FakeHub()))
    assert status == 401 and "expired" in body


def test_the_stream_sends_ready_then_state_events_for_its_session(world):
    sid = start_lesson(world)["id"]
    path = as_("ann").post(f"{API}/sessions/{sid}/events-ticket").json()["path"]
    hub = FakeHub()
    payload = json.dumps({"sessionId": sid, "version": 7, "pointer": None})
    fired = []

    def push():
        if not fired:
            fired.append(1)
            hub.dispatch(json.dumps({"sessionId": "someone-else", "version": 1}))
            hub.dispatch(payload)

    status, body = asyncio.run(_stream(path, hub, after_ready=push))
    assert status == 200
    assert "event: ready" in body and f"data: {payload}" in body
    assert "someone-else" not in body
    assert not hub._subscribers  # unsubscribed on disconnect


def test_a_slow_device_keeps_only_the_newest_events():
    hub = FakeHub()
    queue = hub.subscribe("s")
    for n in range(events.QUEUE_SIZE + 5):
        hub.dispatch(json.dumps({"sessionId": "s", "version": n}))
    assert queue.qsize() == events.QUEUE_SIZE
    assert json.loads(queue.get_nowait())["version"] == 5


def test_notify_reaches_a_listening_hub(lakewood):
    """Through Postgres: NOTIFY on another connection -> the hub's LISTEN -> subscriber."""
    import psycopg

    async def run():
        hub = events.Hub()
        queue = hub.subscribe("s-1")
        assert await hub.wait_ready()
        payload = json.dumps({"sessionId": "s-1", "version": 3, "pointer": None})
        with psycopg.connect(**events._conninfo(), autocommit=True) as other:
            other.execute("SELECT pg_notify(%s, %s)", [events.CHANNEL, payload])
        got = await asyncio.wait_for(queue.get(), 5)
        hub.unsubscribe("s-1", queue)
        hub._task.cancel()
        return json.loads(got)

    assert asyncio.run(run()) == {"sessionId": "s-1", "version": 3, "pointer": None}


def test_publish_notifies_after_commit(django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks() as callbacks:
        events.publish("s-1", 3, None)
    assert len(callbacks) == 1
    with connection.cursor() as cur:  # the callback runs cleanly on the test connection
        callbacks[0]()
        cur.execute("SELECT 1")


def test_the_asgi_router_sends_the_stream_past_django():
    from forge.asgi import application

    sent = []

    async def receive():
        return {"type": "http.disconnect"}

    async def send(message):
        sent.append(message)

    scope = {
        "type": "http",
        "method": "GET",
        "path": events.EVENTS_PATH,
        "query_string": b"ticket=bad",
        "headers": [],
    }
    asyncio.run(application(scope, receive, send))
    assert sent[0]["status"] == 401


def test_the_demo_seed_publishes_the_lesson_once(lakewood):
    from django.core.management import call_command

    make_member(lakewood, "teacher", Role.INSTRUCTOR)
    for _ in range(2):
        call_command("seed_immersive_demo", tenant="lakewood", author="teacher@example.com")
    lesson = Lesson.objects.get(tenant=lakewood, title="Forklift pre-op walkaround")
    assert lesson.deck.versions.count() == 1 and lesson.deck.published.format_version == 2
    room = Classroom.objects.get(tenant=lakewood, title="Forge Immersive demo room")
    state = as_("teacher").post(
        f"{API}/classrooms/{room.pk}/sessions", {"lessonId": str(lesson.pk)}, format="json"
    )
    assert state.status_code == 201 and state.json()["pointer"]["sceneId"] == "intro"


def test_the_demo_seed_adds_a_hazard_board(lakewood):
    from django.core.management import call_command

    from apps.engage.models import HazardBoard

    make_member(lakewood, "teacher", Role.INSTRUCTOR)
    call_command("seed_immersive_demo", tenant="lakewood", author="teacher@example.com")
    call_command("seed_immersive_demo", tenant="lakewood", author="teacher@example.com")
    board = HazardBoard.objects.get(tenant=lakewood)
    assert len(board.categories) == 3 and board.categories[0]["clues"][0]["correct"] == "b"
