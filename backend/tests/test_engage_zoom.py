"""Forge Engage on Zoom (ENGAGE_VIDEO_PROVIDER=zoom): the Zoom API client, the Meeting SDK
signature, and who gets which join payload. Zoom itself is an httpx.MockTransport."""

import base64
import json
from urllib.parse import parse_qs, urlsplit

import httpx
import jwt
import pytest

from apps.accounts.models import Role
from apps.engage import media, zoom
from apps.engage.models import Classroom, Session
from apps.gamification.models import Cohort, Crew, CrewMembership, Section
from conftest import client_for, make_member, sign_in

API = "/api/engage"
SDK_ID = "sdk-client-id"
SDK_SECRET = "sdk-client-secret-for-tests-0123456789"


class FakeZoom:
    """Answers the four Zoom calls Forge makes and records every request."""

    def __init__(self):
        self.requests: list[httpx.Request] = []
        self.token_calls = 0
        self.fail: dict[str, int] = {}  # route -> status to answer with
        self.once: dict[str, int] = {}  # route -> status to answer with, one time
        self.next_meeting = 81234567890

    def route(self, request: httpx.Request) -> str:
        path = request.url.path
        if request.url.host == "zoom.us" and path == "/oauth/token":
            return "token"
        if request.method == "POST" and path.endswith("/meetings"):
            return "create"
        if request.method == "PUT" and path.endswith("/status"):
            return "end"
        if request.method == "GET" and path.endswith("/token"):
            return "zak"
        return "unknown"

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        route = self.route(request)
        if route in self.once:
            return httpx.Response(self.once.pop(route))
        if route in self.fail:
            return httpx.Response(self.fail[route], json={"code": 124, "message": "nope"})
        if route == "token":
            self.token_calls += 1
            return httpx.Response(
                200, json={"access_token": f"s2s-{self.token_calls}", "expires_in": 3599}
            )
        if route == "create":
            body = json.loads(request.content)
            number = self.next_meeting
            self.next_meeting += 1
            return httpx.Response(
                201,
                json={
                    "id": number,
                    "password": body["password"],
                    "join_url": f"https://us06web.zoom.us/j/{number}?pwd=encrypted",
                },
            )
        if route == "end":
            return httpx.Response(204)
        if route == "zak":
            return httpx.Response(200, json={"token": "host-zak-token"})
        return httpx.Response(404)

    def calls(self, route: str) -> list[httpx.Request]:
        return [r for r in self.requests if self.route(r) == route]


@pytest.fixture
def fake_zoom(settings, monkeypatch):
    settings.ENGAGE_VIDEO_PROVIDER = "zoom"
    settings.ZOOM_ACCOUNT_ID = "acct-123"
    settings.ZOOM_S2S_CLIENT_ID = "s2s-id"
    settings.ZOOM_S2S_CLIENT_SECRET = "s2s-secret"
    settings.ZOOM_SDK_CLIENT_ID = SDK_ID
    settings.ZOOM_SDK_CLIENT_SECRET = SDK_SECRET
    settings.ZOOM_HOST_USER = "host@example.com"
    settings.ZOOM_HOST_USERS = []
    # LiveKit is deliberately not configured: Zoom mode must never need it.
    settings.LIVEKIT_URL = settings.LIVEKIT_API_KEY = settings.LIVEKIT_API_SECRET = ""
    fake = FakeZoom()
    monkeypatch.setattr(zoom, "_transport", httpx.MockTransport(fake))
    zoom.reset_token_cache()
    pings = []
    monkeypatch.setattr(media, "notify", lambda *args, **kw: pings.append(args))
    fake.pings = pings
    yield fake
    zoom.reset_token_cache()


# --- The Zoom API client -----------------------------------------------------
def test_access_token_uses_account_credentials_and_is_cached(fake_zoom):
    assert zoom.access_token() == "s2s-1"
    assert zoom.access_token() == "s2s-1"
    (call,) = fake_zoom.calls("token")
    assert call.method == "POST"
    assert parse_qs(urlsplit(str(call.url)).query) == {
        "grant_type": ["account_credentials"],
        "account_id": ["acct-123"],
    }
    expected = base64.b64encode(b"s2s-id:s2s-secret").decode()
    assert call.headers["authorization"] == f"Basic {expected}"


def test_an_expired_token_is_fetched_again(fake_zoom, monkeypatch):
    zoom.access_token()
    monkeypatch.setattr(zoom, "_token", ("old", 0.0))
    assert zoom.access_token() == "s2s-2"


def test_create_meeting_asks_for_a_locked_down_meeting_for_the_host(fake_zoom):
    meeting = zoom.create_meeting("Lab day")
    (call,) = fake_zoom.calls("create")
    assert call.url.path == "/v2/users/host@example.com/meetings"
    assert call.headers["authorization"] == "Bearer s2s-1"
    body = json.loads(call.content)
    assert body["type"] == 2 and body["topic"] == "Lab day"
    assert body["settings"]["waiting_room"] is True
    assert body["settings"]["join_before_host"] is False
    assert body["settings"]["mute_upon_entry"] is True
    code = body["password"]
    assert len(code) == 10 and code.isalnum()
    assert any(c.isdigit() for c in code) and any(c.isalpha() for c in code)
    assert meeting == {
        "number": "81234567890",
        "passcode": code,
        "join_url": "https://us06web.zoom.us/j/81234567890?pwd=encrypted",
    }


def test_passcodes_differ_between_meetings(fake_zoom):
    assert zoom.create_meeting("a")["passcode"] != zoom.create_meeting("b")["passcode"]


def test_end_meeting_puts_the_end_action(fake_zoom):
    zoom.end_meeting("81234567890")
    (call,) = fake_zoom.calls("end")
    assert call.url.path == "/v2/meetings/81234567890/status"
    assert json.loads(call.content) == {"action": "end"}


def test_ending_a_meeting_that_is_already_gone_is_fine(fake_zoom):
    fake_zoom.fail["end"] = 404
    zoom.end_meeting("1")


def test_host_zak_reads_the_hosts_token(fake_zoom):
    assert zoom.host_zak() == "host-zak-token"
    (call,) = fake_zoom.calls("zak")
    assert call.url.path == "/v2/users/host@example.com/token"
    assert call.url.params["type"] == "zak"


def test_a_revoked_token_is_refreshed_once(fake_zoom):
    zoom.access_token()
    fake_zoom.once["zak"] = 401
    assert zoom.host_zak() == "host-zak-token"
    assert fake_zoom.token_calls == 2
    assert [c.headers["authorization"] for c in fake_zoom.calls("zak")] == [
        "Bearer s2s-1",
        "Bearer s2s-2",
    ]


@pytest.mark.parametrize("route", ["token", "create", "zak"])
def test_zoom_failures_become_a_friendly_503(fake_zoom, route, caplog):
    fake_zoom.fail[route] = 500
    with pytest.raises(zoom.ZoomUnavailable) as raised:
        zoom.create_meeting("x") if route != "zak" else zoom.host_zak()
    assert raised.value.status_code == 503
    assert "s2s-secret" not in caplog.text and SDK_SECRET not in caplog.text


def test_network_errors_and_timeouts_become_a_503(fake_zoom, monkeypatch):
    def boom(request):
        raise httpx.ConnectTimeout("slow", request=request)

    monkeypatch.setattr(zoom, "_transport", httpx.MockTransport(boom))
    with pytest.raises(zoom.ZoomUnavailable):
        zoom.access_token()


def test_missing_configuration_is_a_503_naming_no_values(fake_zoom, settings, caplog):
    settings.ZOOM_S2S_CLIENT_SECRET = ""
    with pytest.raises(zoom.ZoomUnavailable):
        zoom.access_token()
    assert "ZOOM_S2S_CLIENT_SECRET" in caplog.text
    assert fake_zoom.requests == []


def test_signature_claims(fake_zoom):
    now = 1_800_000_000
    token = zoom.signature("81234567890", 1, now=now)
    assert jwt.get_unverified_header(token)["alg"] == "HS256"
    claims = jwt.decode(
        token, SDK_SECRET, algorithms=["HS256"], options={"verify_exp": False, "verify_iat": False}
    )
    assert claims == {
        "appKey": SDK_ID,
        "sdkKey": SDK_ID,
        "mn": "81234567890",
        "role": 1,
        "iat": now - 30,
        "exp": now - 30 + 7200,
        "tokenExp": now - 30 + 7200,
    }
    with pytest.raises(jwt.InvalidSignatureError):
        jwt.decode(token, "w" * 32, algorithms=["HS256"], options={"verify_exp": False})
    with pytest.raises(ValueError):
        zoom.signature("1", 2)


# --- Sessions on Zoom --------------------------------------------------------
@pytest.fixture
def klass(lakewood):
    teacher = make_member(lakewood, "teacher", Role.INSTRUCTOR, display_name="Teacher T")
    make_member(lakewood, "admin2", Role.TENANT_ADMIN)
    cohort = Cohort.objects.create(tenant=lakewood, name="Cohort 1")
    section = Section.objects.create(tenant=lakewood, cohort=cohort, name="A")
    crew = Crew.objects.create(tenant=lakewood, cohort=cohort, section=section, name="Alpha")
    for uid in ("ann", "bo"):
        CrewMembership.objects.create(
            tenant=lakewood,
            cohort=cohort,
            crew=crew,
            member=make_member(lakewood, uid, display_name=uid.title()),
        )
    make_member(lakewood, "outsider")
    room = Classroom.objects.create(
        tenant=lakewood, created_by=teacher, title="Lab day", cohort=cohort
    )
    return {"room": room}


def as_(uid):
    return client_for(sign_in(uid))


def start(klass, uid="teacher"):
    return as_(uid).post(f"{API}/classrooms/{klass['room'].pk}/sessions", {}, format="json")


def zoom_payload(sid, uid):
    return as_(uid).get(f"{API}/sessions/{sid}/zoom")


def test_starting_a_session_creates_the_meeting_and_the_state_says_zoom(klass, fake_zoom):
    reply = start(klass)
    assert reply.status_code == 201, reply.content
    state = reply.json()
    assert state["provider"] == "zoom"
    session = Session.objects.get(pk=state["id"])
    assert session.zoom_meeting_number == "81234567890"
    assert len(session.zoom_passcode) == 10
    # The passcode is never part of the shared state.
    assert session.zoom_passcode not in json.dumps(state)
    assert session.zoom_join_url not in json.dumps(state)
    assert fake_zoom.pings == []  # no LiveKit room to ping


def test_joining_a_classroom_on_zoom_needs_no_livekit(klass, fake_zoom):
    reply = as_("ann").post(f"{API}/classrooms/{klass['room'].pk}/join")
    assert reply.status_code == 200, reply.content
    assert reply.json() == {"provider": "zoom", "canScreenShare": False, "sessionId": None}
    assert as_("outsider").post(f"{API}/classrooms/{klass['room'].pk}/join").status_code == 403
    sid = start(klass).json()["id"]
    assert as_("ann").post(f"{API}/classrooms/{klass['room'].pk}/join").json()["sessionId"] == sid


def test_creating_a_classroom_on_zoom_checks_zoom_configuration(klass, fake_zoom, settings):
    create = lambda: as_("teacher").post(f"{API}/classrooms", {"title": "Room 2"}, format="json")  # noqa: E731
    assert create().status_code == 201
    settings.ZOOM_SDK_CLIENT_SECRET = ""
    assert create().status_code == 503


def test_a_zoom_outage_at_start_leaves_no_session(klass, fake_zoom):
    fake_zoom.fail["create"] = 429
    reply = start(klass)
    assert reply.status_code == 503
    assert "Zoom" in reply.json()["detail"]
    assert not Session.objects.exists()


def test_a_second_start_is_refused_before_a_meeting_is_made(klass, fake_zoom):
    assert start(klass).status_code == 201
    assert start(klass).status_code == 409
    assert len(fake_zoom.calls("create")) == 1


def second_room(klass):
    room = klass["room"]
    return Classroom.objects.create(
        tenant=room.tenant, created_by=room.created_by, title="Room 2", cohort=room.cohort
    )


def test_with_one_host_a_second_class_waits_instead_of_ending_the_first(klass, fake_zoom):
    assert start(klass).status_code == 201
    other = second_room(klass)
    reply = as_("teacher").post(f"{API}/classrooms/{other.pk}/sessions", {}, format="json")
    assert reply.status_code == 409
    assert "Zoom host" in reply.json()["detail"]
    assert len(fake_zoom.calls("create")) == 1  # no meeting that would end the first


def test_several_hosts_let_classes_run_at_once(klass, fake_zoom, settings):
    settings.ZOOM_HOST_USERS = ["classes1@example.com", "classes2@example.com"]
    first = start(klass).json()["id"]
    other = second_room(klass)
    second = as_("teacher").post(f"{API}/classrooms/{other.pk}/sessions", {}, format="json")
    assert second.status_code == 201, second.content
    paths = [r.url.path for r in fake_zoom.calls("create")]
    assert paths == [
        "/v2/users/classes1@example.com/meetings",
        "/v2/users/classes2@example.com/meetings",
    ]
    sessions_ = {str(s.pk): s.zoom_host_user for s in Session.objects.all()}
    assert sessions_[first] == "classes1@example.com"
    # The instructor's ZAK comes from the session's own host.
    zoom_payload(second.json()["id"], "teacher")
    assert fake_zoom.calls("zak")[-1].url.path == "/v2/users/classes2@example.com/token"
    # A third class finds both busy; ending one frees its host.
    third_room = Classroom.objects.create(
        tenant=other.tenant, created_by=other.created_by, title="Room 3", cohort=other.cohort
    )

    def third():
        return as_("teacher").post(f"{API}/classrooms/{third_room.pk}/sessions", {}, format="json")

    assert third().status_code == 409
    assert as_("teacher").post(f"{API}/sessions/{first}/end").status_code == 200
    assert third().status_code == 201
    assert fake_zoom.calls("create")[-1].url.path == "/v2/users/classes1@example.com/meetings"


def test_the_instructor_who_started_it_joins_as_host_with_the_zak(klass, fake_zoom):
    sid = start(klass).json()["id"]
    session = Session.objects.get(pk=sid)
    reply = zoom_payload(sid, "teacher")
    assert reply.status_code == 200, reply.content
    assert reply["Cache-Control"] == "no-store"
    body = reply.json()
    assert body["role"] == 1 and body["zak"] == "host-zak-token"
    assert body["sdkKey"] == SDK_ID
    assert body["meetingNumber"] == session.zoom_meeting_number
    assert body["passcode"] == session.zoom_passcode
    assert body["joinUrl"] == session.zoom_join_url
    assert body["userName"] == "Teacher T" and body["userEmail"] == "teacher@example.com"
    claims = jwt.decode(body["signature"], SDK_SECRET, algorithms=["HS256"])
    assert claims["role"] == 1 and claims["mn"] == session.zoom_meeting_number


def test_an_enrolled_learner_joins_as_participant_without_a_zak(klass, fake_zoom):
    sid = start(klass).json()["id"]
    body = zoom_payload(sid, "ann").json()
    assert body["role"] == 0 and "zak" not in body
    assert body["userName"] == "Ann"
    assert jwt.decode(body["signature"], SDK_SECRET, algorithms=["HS256"])["role"] == 0
    assert fake_zoom.calls("zak") == []


def test_other_staff_join_as_participants(klass, fake_zoom):
    """One Zoom host identity: a second browser on the same ZAK would fight the first."""
    sid = start(klass).json()["id"]
    body = zoom_payload(sid, "admin2").json()
    assert body["role"] == 0 and "zak" not in body


def test_outsiders_get_nothing(klass, fake_zoom, acme):
    sid = start(klass).json()["id"]
    reply = zoom_payload(sid, "outsider")
    assert reply.status_code == 403
    assert "passcode" not in reply.json() and "signature" not in reply.json()
    make_member(acme, "stranger", Role.INSTRUCTOR)
    assert zoom_payload(sid, "stranger").status_code in {403, 404}
    assert client_for().get(f"{API}/sessions/{sid}/zoom").status_code in {401, 403}


def test_removed_learners_get_nothing_and_mute_is_left_to_zoom(klass, fake_zoom):
    sid = start(klass).json()["id"]
    ann = CrewMembership.objects.get(member__email="ann@example.com").member
    moderate = lambda action: as_("teacher").post(  # noqa: E731
        f"{API}/sessions/{sid}/participants/{ann.pk}/moderate", {"action": action}, format="json"
    )
    assert moderate("mute").status_code == 409
    assert moderate("remove").status_code == 204
    assert zoom_payload(sid, "ann").status_code == 403
    assert as_("ann").get(f"{API}/sessions/{sid}/state").json()["me"]["removed"] is True


def test_ending_the_session_ends_the_meeting_and_the_payload(klass, fake_zoom):
    sid = start(klass).json()["id"]
    reply = as_("teacher").post(f"{API}/sessions/{sid}/end")
    assert reply.status_code == 200 and reply.json()["status"] == "ended"
    (call,) = fake_zoom.calls("end")
    assert call.url.path == "/v2/meetings/81234567890/status"
    assert zoom_payload(sid, "teacher").status_code == 409
    assert zoom_payload(sid, "ann").status_code == 409
    # Ending again does not call Zoom again.
    as_("teacher").post(f"{API}/sessions/{sid}/end")
    assert len(fake_zoom.calls("end")) == 1


def test_a_zoom_outage_at_end_still_ends_the_session(klass, fake_zoom):
    sid = start(klass).json()["id"]
    fake_zoom.fail["end"] = 500
    reply = as_("teacher").post(f"{API}/sessions/{sid}/end")
    assert reply.status_code == 200 and reply.json()["status"] == "ended"


def test_a_zak_outage_is_a_503_for_the_host(klass, fake_zoom):
    sid = start(klass).json()["id"]
    fake_zoom.fail["zak"] = 500
    assert zoom_payload(sid, "teacher").status_code == 503


def test_the_endpoint_is_404_when_the_provider_is_livekit(klass, fake_zoom, settings):
    sid = start(klass).json()["id"]
    settings.ENGAGE_VIDEO_PROVIDER = "livekit"
    assert zoom_payload(sid, "ann").status_code == 404


def test_livekit_sessions_have_no_zoom_payload(klass, settings, monkeypatch):
    settings.ENGAGE_VIDEO_PROVIDER = "livekit"
    monkeypatch.setattr(media, "notify", lambda *args, **kw: None)
    state = start(klass).json()
    assert state["provider"] == "livekit"
    assert Session.objects.get(pk=state["id"]).zoom_meeting_number == ""
    settings.ENGAGE_VIDEO_PROVIDER = "zoom"
    assert zoom_payload(state["id"], "ann").status_code == 404


# --- zoom_check --------------------------------------------------------------
def test_zoom_check_passes_and_creates_no_meeting(fake_zoom, settings):
    from io import StringIO

    from django.core.management import call_command

    settings.ZOOM_HOST_USERS = ["classes1@example.com", "classes2@example.com"]
    out = StringIO()
    call_command("zoom_check", stdout=out)
    text = out.getvalue()
    assert "Zoom is ready" in text and "up to 2 Zoom class(es)" in text
    assert not fake_zoom.calls("create")
    assert len(fake_zoom.calls("zak")) == 2
    assert "s2s-secret" not in text and SDK_SECRET not in text


def test_zoom_check_names_missing_variables_only(fake_zoom, settings):
    from django.core.management import call_command
    from django.core.management.base import CommandError

    settings.ZOOM_SDK_CLIENT_SECRET = ""
    with pytest.raises(CommandError, match="ZOOM_SDK_CLIENT_SECRET"):
        call_command("zoom_check")


def test_zoom_check_fails_for_a_host_zoom_refuses(fake_zoom):
    from django.core.management import call_command
    from django.core.management.base import CommandError

    fake_zoom.fail["zak"] = 404
    with pytest.raises(CommandError, match="host user"):
        call_command("zoom_check")
