"""Live classroom Phase 1: the trainer controls the room.

Mic/camera/share rules that the media server enforces, mute all that sticks, the lobby
and the lock, co-hosts and observers, calling on a raised hand, spotlight, the class
timer and "eyes up". Each test names the classroom promise it protects.
"""

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import jwt
import pytest

from apps.accounts.models import Member, Role
from apps.audit.models import AuditEntry
from apps.engage import media, room
from apps.engage.models import Attendance, Classroom, Session
from conftest import client_for, make_member, sign_in

pytestmark = pytest.mark.django_db
API = "/api/engage"
SECRET = "classroom-test-secret-at-least-32-characters"
VECTORS = Path(__file__).resolve().parents[2] / "rust/forge-live/tests/vectors/policy.json"


@pytest.fixture(autouse=True)
def media_stub(settings, monkeypatch):
    settings.LIVEKIT_URL = "wss://media.example.com"
    settings.LIVEKIT_API_URL = "https://media.example.com"
    settings.LIVEKIT_API_KEY = "test-key"
    settings.LIVEKIT_API_SECRET = SECRET
    calls = {"rights": [], "removed": [], "muted": []}
    monkeypatch.setattr("apps.engage.media.ensure_room", AsyncMock())
    monkeypatch.setattr(media, "notify", lambda *args, **kwargs: None)
    monkeypatch.setattr(media, "mute", lambda room_name, who: calls["muted"].append(who))
    monkeypatch.setattr(media, "remove", lambda room_name, who: calls["removed"].append(who))

    def rights(room_name, identity, sources, *, role=None):
        calls["rights"].append((identity, list(sources), role))

    monkeypatch.setattr(media, "set_publish_rights", rights)
    # Rights go out once the change commits; tests run inside one transaction, so send
    # them straight away instead.
    monkeypatch.setattr(room, "transaction", SimpleNamespace(on_commit=lambda send: send()))
    return calls


@pytest.fixture
def klass(lakewood):
    """An instructor, three learners and a company admin, in an open classroom."""
    make_member(lakewood, "teacher", Role.INSTRUCTOR)
    for uid in ("ann", "bo", "cy"):
        make_member(lakewood, uid)
    for person in Member.objects.filter(tenant=lakewood):
        person.display_name = person.email.split("@")[0]
        person.save(update_fields=["display_name"])
    return Classroom.objects.create(
        tenant=lakewood, created_by=Member.objects.get(email="teacher@example.com"), title="Lab"
    )


def as_(uid):
    return client_for(sign_in(uid))


def pk(uid) -> str:
    return str(Member.objects.get(email=f"{uid}@example.com").pk)


@pytest.fixture
def live(klass):
    """A live session with ann, bo and cy admitted (they joined and sent a heartbeat)."""
    reply = as_("teacher").post(f"{API}/classrooms/{klass.pk}/sessions", {}, format="json")
    assert reply.status_code == 201, reply.content
    sid = reply.json()["id"]
    for uid in ("ann", "bo", "cy"):
        assert as_(uid).post(f"{API}/sessions/{sid}/heartbeat").status_code == 204
    return sid


def control(sid, uid="teacher", **body):
    return as_(uid).post(f"{API}/sessions/{sid}/room", body, format="json")


def moderate(sid, who, uid="teacher", **body):
    return as_(uid).post(
        f"{API}/sessions/{sid}/participants/{pk(who)}/moderate", body, format="json"
    )


def join(klass, uid):
    return as_(uid).post(f"{API}/classrooms/{klass.pk}/join")


def grants(reply) -> dict:
    claims = jwt.decode(reply.json()["token"], SECRET, algorithms=["HS256"], issuer="test-key")
    return {**claims["video"], "metadata": json.loads(claims.get("metadata") or "{}")}


def state(sid, uid):
    return as_(uid).get(f"{API}/sessions/{sid}/state").json()


# ------------------------------------------------------------------ the rules


def test_django_and_rust_agree_on_every_shared_case():
    cases = json.loads(VECTORS.read_text())["cases"]
    assert len(cases) >= 10
    for case in cases:
        got = room.allowed_sources(
            case["policy"], case["role"], case["override"], case["called_on"]
        )
        assert got == case["sources"], case["name"]


def test_everyone_sees_the_room_rules_but_only_trainers_see_the_people(live):
    learner = state(live, "ann")
    assert learner["room"]["micPolicy"] == "open"
    assert learner["room"]["locked"] is False
    assert learner["me"]["role"] == "learner"
    assert learner["me"]["canRun"] is False
    assert learner["me"]["sources"] == ["camera", "microphone"]
    assert learner["people"] == [] and learner["lobby"] == []

    trainer = state(live, "teacher")
    assert trainer["me"]["role"] == "host" and trainer["me"]["canRun"] is True
    assert {p["name"] for p in trainer["people"]} == {"ann", "bo", "cy"}
    ann = next(p for p in trainer["people"] if p["name"] == "ann")
    assert ann["present"] is True and ann["sources"] == ["camera", "microphone"]


def test_learners_cannot_use_room_controls(live):
    assert control(live, "ann", action="mute_all").status_code == 403
    assert moderate(live, "bo", "ann", action="mute").status_code == 403


# ------------------------------------------------------------------ mute all


def test_mute_all_sticks_and_reaches_the_media_server(live, media_stub):
    moderate(live, "ann", action="set_rights", mic="allow")
    media_stub["rights"].clear()

    reply = control(live, action="mute_all")
    assert reply.status_code == 200, reply.content
    assert reply.json()["room"]["micPolicy"] == "off"
    # Ann's own "allow" goes too: mute all means everyone.
    assert Attendance.objects.get(member__email="ann@example.com").mic_override is None
    sent = {identity: sources for identity, sources, _ in media_stub["rights"]}
    assert sent == {pk(uid): ["camera"] for uid in ("ann", "bo", "cy")}
    assert state(live, "bo")["me"]["sources"] == ["camera"]
    # And a learner who drops and rejoins gets a token without the microphone.
    assert "microphone" not in grants(join(Classroom.objects.get(), "bo"))["canPublishSources"]
    assert AuditEntry.objects.filter(action="engage.room.mute_all").exists()


def test_policy_changes_cameras_and_sharing_for_the_whole_class(live, media_stub):
    reply = control(live, action="policy", cameraPolicy="off", screenPolicy="everyone")
    assert reply.status_code == 200
    assert state(live, "cy")["me"]["sources"] == [
        "microphone",
        "screen_share",
        "screen_share_audio",
    ]
    assert len(media_stub["rights"]) == 3


def test_a_policy_change_needs_a_rule(live):
    assert control(live, action="policy").status_code == 400


# ------------------------------------------------------------------ hand queue


def test_hands_only_lets_just_the_called_on_learner_talk(live, media_stub):
    control(live, action="policy", micPolicy="hands_only")
    as_("ann").post(f"{API}/sessions/{live}/hand", {"raised": True}, format="json")
    media_stub["rights"].clear()

    reply = control(live, action="call_on", memberId=pk("ann"))
    assert reply.status_code == 200
    assert reply.json()["room"]["calledOn"] == {"memberId": pk("ann"), "name": "ann"}
    me = state(live, "ann")["me"]
    assert me["calledOn"] is True and me["handRaised"] is False
    assert me["sources"] == ["camera", "microphone"]
    assert state(live, "bo")["me"]["sources"] == ["camera"]
    assert media_stub["rights"] == [(pk("ann"), ["camera", "microphone"], "learner")]

    media_stub["rights"].clear()
    control(live, action="call_on", memberId=pk("bo"))
    # The floor moves: ann loses the mic, bo gets it.
    assert dict((i, s) for i, s, _ in media_stub["rights"]) == {
        pk("ann"): ["camera"],
        pk("bo"): ["camera", "microphone"],
    }
    control(live, action="clear_call_on")
    assert state(live, "bo")["me"]["sources"] == ["camera"]


def test_you_can_only_call_on_someone_in_the_class(live, lakewood):
    make_member(lakewood, "stranger")
    assert control(live, action="call_on", memberId=pk("stranger")).status_code == 400
    assert control(live, action="spotlight").status_code == 400


# ------------------------------------------------------------------ lobby and lock


def test_the_lobby_holds_newcomers_until_a_trainer_admits_them(klass, live, lakewood):
    make_member(lakewood, "late")
    control(live, action="lobby_on")

    reply = join(klass, "late")
    assert reply.status_code == 200
    assert reply.json()["waiting"] is True and "token" not in reply.json()
    # Asking again while waiting is quiet and changes nothing.
    assert join(klass, "late").json()["waiting"] is True
    # Waiting is not attending.
    as_("late").post(f"{API}/sessions/{live}/heartbeat")
    assert Attendance.objects.get(member__email="late@example.com").seconds == 0
    assert (
        as_("late").post(f"{API}/sessions/{live}/hand", {"raised": True}, format="json").status_code
        == 403
    )

    lobby = state(live, "teacher")["lobby"]
    assert [w["memberId"] for w in lobby] == [pk("late")]
    assert state(live, "late")["me"]["waiting"] is True

    assert moderate(live, "late", action="admit").status_code == 204
    reply = join(klass, "late")
    assert "token" in reply.json() and not reply.json().get("waiting")
    assert state(live, "teacher")["lobby"] == []
    # People already in class never wait.
    assert "token" in join(klass, "ann").json()


def test_a_learner_turned_away_from_the_lobby_cannot_ask_again(klass, live, lakewood):
    make_member(lakewood, "late")
    control(live, action="lobby_on")
    join(klass, "late")
    assert moderate(live, "late", action="deny").status_code == 204
    assert join(klass, "late").status_code == 403


def test_turning_the_lobby_off_lets_everyone_waiting_in(klass, live, lakewood):
    make_member(lakewood, "late")
    control(live, action="lobby_on")
    join(klass, "late")
    control(live, action="lobby_off")
    assert "token" in join(klass, "late").json()


def test_a_locked_class_keeps_newcomers_out_but_lets_its_own_learners_back(klass, live, lakewood):
    make_member(lakewood, "late")
    control(live, action="lock")
    assert join(klass, "late").status_code == 403
    assert "token" in join(klass, "ann").json()  # dropped Wi-Fi must not lock her out
    assert "token" in join(klass, "teacher").json()
    control(live, action="unlock")
    assert "token" in join(klass, "late").json()


# ------------------------------------------------------------------ roles


def test_a_cohost_runs_the_room_but_cannot_change_roles(live):
    assert moderate(live, "bo", action="set_role", role="cohost").status_code == 204
    assert state(live, "bo")["me"]["canRun"] is True
    assert control(live, "bo", action="eyes_up").status_code == 200
    assert moderate(live, "ann", "bo", action="lower_hand").status_code == 204
    assert moderate(live, "ann", "bo", action="set_role", role="observer").status_code == 403
    # Nobody moderates the host.
    assert moderate(live, "teacher", "bo", action="set_rights", mic="block").status_code == 403
    assert moderate(live, "teacher", "bo", action="remove").status_code == 403


def test_only_the_host_removes_a_cohost(live):
    moderate(live, "bo", action="set_role", role="cohost")
    moderate(live, "cy", action="set_role", role="cohost")
    assert moderate(live, "cy", "bo", action="remove").status_code == 403
    assert moderate(live, "cy", action="remove").status_code == 204


def test_an_observer_joins_listen_only_with_a_badge(klass, live, media_stub):
    moderate(live, "cy", action="set_role", role="observer")
    assert media_stub["rights"][-1] == (pk("cy"), [], "observer")
    token = grants(join(klass, "cy"))
    assert token["canPublish"] is False
    assert token["canPublishSources"] == []
    assert token["metadata"] == {"role": "observer"}
    assert grants(join(klass, "teacher"))["metadata"] == {"role": "host"}


def test_a_per_person_exception_beats_the_class_rule_and_can_be_undone(klass, live):
    assert moderate(live, "ann", action="set_rights", screen="allow").status_code == 204
    assert "screen_share" in grants(join(klass, "ann"))["canPublishSources"]
    assert "screen_share" not in grants(join(klass, "bo"))["canPublishSources"]
    moderate(live, "ann", action="set_rights", screen="class")
    assert "screen_share" not in grants(join(klass, "ann"))["canPublishSources"]


def test_set_rights_must_name_a_right(live):
    assert moderate(live, "ann", action="set_rights").status_code == 400


# ------------------------------------------------------------------ show and tell


def test_timer_eyes_up_and_spotlight_show_on_every_screen(live):
    control(live, action="timer", seconds=120, label="Find the hazards")
    control(live, action="eyes_up")
    control(live, action="spotlight", memberId=pk("ann"))
    shown = state(live, "bo")["room"]
    assert shown["timer"]["label"] == "Find the hazards"
    assert shown["eyesUp"] is True
    assert shown["spotlight"]["name"] == "ann"

    control(live, action="clear_timer")
    control(live, action="eyes_down")
    control(live, action="clear_spotlight")
    shown = state(live, "bo")["room"]
    assert shown["timer"] is None and shown["eyesUp"] is False and shown["spotlight"] is None


def test_removing_someone_takes_them_off_the_floor_and_the_spotlight(live):
    control(live, action="spotlight", memberId=pk("ann"))
    control(live, action="call_on", memberId=pk("ann"))
    moderate(live, "ann", action="remove")
    session = Session.objects.get(pk=live)
    assert session.spotlight_id is None and session.called_on_id is None


def test_room_controls_need_a_live_session(live):
    as_("teacher").post(f"{API}/sessions/{live}/end", {}, format="json")
    assert control(live, action="eyes_up").status_code == 409
