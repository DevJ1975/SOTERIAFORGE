"""The media-server contract added for Forge's own live classroom (Phase 0).

`set_publish_rights` is what later phases use for "mute all that sticks" and per-person
share rights; the connection check is what a plant's IT person runs before the first
live class. See docs/forge-live-classroom.md.
"""

import json
from unittest.mock import AsyncMock

import jwt
import pytest
from aiohttp import ClientConnectionError
from livekit import api

from apps.accounts.models import Role
from apps.engage import media
from conftest import client_for, make_member, sign_in

pytestmark = pytest.mark.django_db
SECRET = "classroom-test-secret-at-least-32-characters"
CHECK = "/api/engage/connection-check"


@pytest.fixture(autouse=True)
def media_config(settings):
    settings.LIVEKIT_URL = "wss://media.example.com"
    settings.LIVEKIT_API_URL = "https://media.example.com"
    settings.LIVEKIT_API_KEY = "test-key"
    settings.LIVEKIT_API_SECRET = SECRET


@pytest.fixture
def people(lakewood):
    return {
        "teacher": make_member(lakewood, "teacher", Role.INSTRUCTOR),
        "learner": make_member(lakewood, "learner"),
    }


@pytest.fixture
def livekit(monkeypatch):
    """A fake LiveKit API client; tests read the requests Forge sent it."""
    client = AsyncMock()
    client.__aenter__.return_value = client
    monkeypatch.setattr("apps.engage.media.api.LiveKitAPI", lambda *_a, **_kw: client)
    return client


def decode(token):
    return jwt.decode(token, SECRET, algorithms=["HS256"], issuer="test-key")


# --- connection check ---------------------------------------------------------------


def test_any_member_gets_a_private_throwaway_room(people, livekit):
    response = client_for(sign_in("learner")).post(CHECK)
    assert response.status_code == 200
    assert response["Cache-Control"] == "no-store"
    data = response.json()
    assert data["provider"] == "livekit"
    assert data["serverUrl"] == "wss://media.example.com"

    claims = decode(data["token"])
    room = claims["video"]["room"]
    # Never a classroom: a random room of one that the server created and closes fast.
    assert room.startswith("forge-check-")
    created = livekit.room.create_room.call_args.args[0]
    assert created.name == room
    assert created.max_participants == 1
    assert created.empty_timeout == 30
    # Camera and mic only, no data, no admin, short life.
    assert claims["video"]["canPublishSources"] == ["camera", "microphone"]
    assert claims["video"].get("canPublishData") is False
    assert not claims["video"].get("roomAdmin")
    assert claims["exp"] - claims["nbf"] <= 120


def test_two_checks_never_share_a_room(people, livekit):
    first = decode(client_for(sign_in("learner")).post(CHECK).json()["token"])
    second = decode(client_for(sign_in("learner")).post(CHECK).json()["token"])
    assert first["video"]["room"] != second["video"]["room"]


def test_check_needs_a_signed_in_member(livekit):
    assert client_for().post(CHECK).status_code == 401
    livekit.room.create_room.assert_not_awaited()


def test_zoom_classes_have_nothing_to_check(people, livekit, settings):
    settings.ENGAGE_VIDEO_PROVIDER = "zoom"
    response = client_for(sign_in("learner")).post(CHECK)
    assert response.status_code == 200
    assert response.json() == {"provider": "zoom"}
    livekit.room.create_room.assert_not_awaited()


def test_media_server_down_is_a_clean_503(people, livekit):
    livekit.room.create_room.side_effect = ClientConnectionError()
    assert client_for(sign_in("learner")).post(CHECK).status_code == 503


def test_check_refuses_when_media_is_not_configured(people, livekit, settings):
    settings.LIVEKIT_API_SECRET = ""
    assert client_for(sign_in("learner")).post(CHECK).status_code == 503
    livekit.room.create_room.assert_not_awaited()


# --- publish rights -----------------------------------------------------------------


def test_publish_rights_replace_the_allowed_sources(livekit):
    media.set_publish_rights("room-1", "member-1", ["camera", "screen_share"])
    request = livekit.room.update_participant.call_args.args[0]
    assert request.room == "room-1"
    assert request.identity == "member-1"
    assert list(request.permission.can_publish_sources) == [
        api.TrackSource.CAMERA,
        api.TrackSource.SCREEN_SHARE,
    ]
    assert request.permission.can_publish is True
    assert request.permission.can_subscribe is True
    # Learners must never be able to publish data, whatever else changes.
    assert request.permission.can_publish_data is False


def test_a_role_change_updates_the_badge_metadata_and_nothing_else_does(livekit):
    media.set_publish_rights("room-1", "member-1", [], role="observer")
    request = livekit.room.update_participant.call_args.args[0]
    assert json.loads(request.metadata) == {"role": "observer"}
    media.set_publish_rights("room-1", "member-1", ["camera"])
    # Empty metadata means "leave it as it is" to the media server.
    assert livekit.room.update_participant.call_args.args[0].metadata == ""


def test_no_sources_means_listen_only(livekit):
    media.set_publish_rights("room-1", "member-1", [])
    request = livekit.room.update_participant.call_args.args[0]
    assert request.permission.can_publish is False
    assert list(request.permission.can_publish_sources) == []
    assert request.permission.can_subscribe is True


def test_unknown_sources_are_refused_before_calling_the_server(livekit):
    with pytest.raises(ValueError, match="Unknown media sources"):
        media.set_publish_rights("room-1", "member-1", ["microphone", "data"])
    livekit.room.update_participant.assert_not_awaited()


def test_someone_who_already_left_is_not_an_error(livekit):
    livekit.room.update_participant.side_effect = api.TwirpError("not_found", "gone", status=404)
    media.set_publish_rights("room-1", "member-1", ["microphone"])  # no exception


def test_publish_rights_failure_is_a_clean_503(livekit):
    livekit.room.update_participant.side_effect = ClientConnectionError()
    with pytest.raises(media.MediaUnavailable):
        media.set_publish_rights("room-1", "member-1", ["microphone"])
