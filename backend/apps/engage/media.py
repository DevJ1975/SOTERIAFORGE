"""The media server side of Forge Engage (self-hosted LiveKit).

Forge's live classroom splits the work in two (docs/forge-live-classroom.md):

- the media server only moves audio and video and enforces the publish rights Forge
  hands it;
- Forge decides everything else (who is admitted, who may talk or share, breakout rooms,
  games, scores, credit) in Postgres, with the pure rules in the `forge-live` Rust crate.

So this module is deliberately small. It is the whole contract a media server has to meet,
and a future Forge-built Rust media server would only need to provide these calls:

- `join_credentials`: a short-lived token for one person in one room, with the sources
  they may publish.
- `set_publish_rights`: change what someone may publish while they are in the room (mute
  all that sticks, "let Maria share her screen").
- `mute` / `remove`: moderation.
  (Room control in engage/room.py is built only on `set_publish_rights`.)
- `notify`: a tiny "state changed, refetch" ping to the room.
- `connection_check_credentials`: a throwaway private room for the site connection check.

Nothing about crews, answers or scores ever travels through the media server, and
learners are never allowed to publish data on it.
"""

import json
import logging
import secrets
from datetime import timedelta
from urllib.parse import urlsplit

from aiohttp import ClientError, ClientTimeout
from asgiref.sync import async_to_sync
from django.conf import settings
from livekit import api
from rest_framework.exceptions import APIException

from apps.accounts.models import Member

from .models import MAX_PARTICIPANTS, Classroom

logger = logging.getLogger(__name__)


class MediaUnavailable(APIException):
    status_code = 503
    default_detail = "Video classrooms are unavailable. Please contact your instructor."


def check_configuration() -> None:
    if not all(
        [
            settings.LIVEKIT_URL,
            settings.LIVEKIT_API_URL,
            settings.LIVEKIT_API_KEY,
            settings.LIVEKIT_API_SECRET,
        ]
    ):
        logger.error("Engage LiveKit configuration is incomplete")
        raise MediaUnavailable()
    browser_url = urlsplit(settings.LIVEKIT_URL)
    if browser_url.scheme not in {"ws", "wss"} or not browser_url.hostname:
        logger.error("LIVEKIT_URL must be an absolute WebSocket URL")
        raise MediaUnavailable()
    if not settings.DEBUG and browser_url.scheme != "wss":
        logger.error("LIVEKIT_URL must use wss in production")
        raise MediaUnavailable()
    if not settings.DEBUG and (
        settings.LIVEKIT_API_KEY == "devkey" or len(settings.LIVEKIT_API_SECRET.encode()) < 32
    ):
        logger.error("Production LiveKit requires a non-development key and a strong secret")
        raise MediaUnavailable()


async def ensure_room(classroom: Classroom) -> None:
    async with api.LiveKitAPI(
        settings.LIVEKIT_API_URL,
        settings.LIVEKIT_API_KEY,
        settings.LIVEKIT_API_SECRET,
        timeout=ClientTimeout(total=10),
    ) as client:
        await client.room.create_room(
            api.CreateRoomRequest(
                name=classroom.room_name,
                max_participants=MAX_PARTICIPANTS,
                empty_timeout=300,
                departure_timeout=30,
            )
        )


def join_credentials(
    classroom: Classroom, member: Member, *, sources: list[str], role: str
) -> dict:
    """A five-minute token for one person in one classroom.

    `sources` is what they may publish (room.sources_for works it out from the class
    rules); `role` travels as participant metadata so every screen can tell trainers
    from learners and show an Observer badge, without Forge sending the room a roster.
    """
    check_configuration()
    try:
        async_to_sync(ensure_room)(classroom)
    except (api.TwirpError, ClientError, TimeoutError):
        logger.warning("LiveKit room provisioning failed for classroom %s", classroom.pk)
        raise MediaUnavailable() from None

    unknown = set(sources) - set(SOURCES)
    if unknown:
        raise ValueError(f"Unknown media sources: {sorted(unknown)}")
    token = (
        api.AccessToken(settings.LIVEKIT_API_KEY, settings.LIVEKIT_API_SECRET)
        .with_identity(str(member.pk))
        .with_name(member.display_name or "Class participant")
        .with_ttl(timedelta(minutes=5))
        .with_metadata(json.dumps({"role": role}))
        .with_room_config(
            api.RoomConfiguration(
                max_participants=MAX_PARTICIPANTS,
                empty_timeout=300,
                departure_timeout=30,
            )
        )
        .with_grants(
            api.VideoGrants(
                room_join=True,
                room=classroom.room_name,
                # An observer (no sources) joins listen-only.
                can_publish=bool(sources),
                can_subscribe=True,
                can_publish_data=False,
                can_publish_sources=list(sources),
                can_update_own_metadata=False,
                room_admin=False,
            )
        )
        .to_jwt()
    )
    return {
        "serverUrl": settings.LIVEKIT_URL,
        "token": token,
        "canScreenShare": "screen_share" in sources,
    }


def _client() -> api.LiveKitAPI:
    return api.LiveKitAPI(
        settings.LIVEKIT_API_URL,
        settings.LIVEKIT_API_KEY,
        settings.LIVEKIT_API_SECRET,
        timeout=ClientTimeout(total=5),
    )


TOPIC = "forge-engage"


def notify(room_name: str, session_id, version: int, identities: list[str] | None = None) -> None:
    """Tell clients in the room that the session state changed, so they refetch it.

    Best effort: clients also poll, so a failed ping only delays an update. Nothing but
    the session id and version travels over the media server.
    """

    async def send() -> None:
        async with _client() as client:
            await client.room.send_data(
                api.SendDataRequest(
                    room=room_name,
                    data=json.dumps({"sessionId": str(session_id), "version": version}).encode(),
                    kind=api.DataPacket.Kind.RELIABLE,
                    topic=TOPIC,
                    destination_identities=identities or [],
                )
            )

    try:
        check_configuration()
        async_to_sync(send)()
    except (api.TwirpError, ClientError, TimeoutError, MediaUnavailable):
        logger.info("Engage state ping not delivered for session %s", session_id)


def mute(room_name: str, identity: str) -> None:
    """Mute a participant's microphone. They can unmute themselves again."""

    async def run() -> None:
        async with _client() as client:
            who = api.RoomParticipantIdentity(room=room_name, identity=identity)
            participant = await client.room.get_participant(who)
            for track in participant.tracks:
                if track.type == api.TrackType.AUDIO and not track.muted:
                    await client.room.mute_published_track(
                        api.MuteRoomTrackRequest(
                            room=room_name, identity=identity, track_sid=track.sid, muted=True
                        )
                    )

    _moderate(run)


def remove(room_name: str, identity: str) -> None:
    """Disconnect a participant from the room."""

    async def run() -> None:
        async with _client() as client:
            await client.room.remove_participant(
                api.RoomParticipantIdentity(room=room_name, identity=identity)
            )

    _moderate(run)


# LiveKit's names for the sources a participant can publish. Kept as plain strings so the
# rest of Forge (and the forge-live crate, which uses the same snake_case names) never
# imports LiveKit types.
SOURCES = ("camera", "microphone", "screen_share", "screen_share_audio")
_TRACK_SOURCE = {
    "camera": api.TrackSource.CAMERA,
    "microphone": api.TrackSource.MICROPHONE,
    "screen_share": api.TrackSource.SCREEN_SHARE,
    "screen_share_audio": api.TrackSource.SCREEN_SHARE_AUDIO,
}


def set_publish_rights(
    room_name: str, identity: str, sources: list[str], *, role: str | None = None
) -> None:
    """Change what one person may publish, while they are in the room.

    This is what makes "mute all" stick: `mute` only switches a microphone off once and
    the learner can switch it back on, but once the microphone is not in their allowed
    sources the media server refuses to let them publish it at all. When a right is taken
    away, LiveKit also stops the track they were publishing.

    The rest of the participant's permissions stay as `join_credentials` issued them:
    they can still hear and see the class, and they still cannot publish data. When
    `role` is given (someone made co-host or observer), their metadata changes with it
    so every screen updates their badge.
    """
    unknown = set(sources) - set(SOURCES)
    if unknown:
        raise ValueError(f"Unknown media sources: {sorted(unknown)}")

    async def run() -> None:
        async with _client() as client:
            await client.room.update_participant(
                api.UpdateParticipantRequest(
                    room=room_name,
                    identity=identity,
                    metadata=json.dumps({"role": role}) if role else "",
                    permission=api.ParticipantPermission(
                        can_subscribe=True,
                        can_publish=bool(sources),
                        can_publish_data=False,
                        can_publish_sources=[_TRACK_SOURCE[s] for s in sources],
                    ),
                )
            )

    _moderate(run)


# How long a connection-check token lives. The check takes well under a minute; a short
# life keeps a leaked token from being useful as a free relay for long.
CHECK_TOKEN_TTL = timedelta(minutes=2)


def connection_check_credentials(member: Member) -> dict:
    """Credentials for the site connection check (Engage > "Check this device").

    The check joins a throwaway private room of one, publishes a few seconds of camera
    and microphone, and tries the TURN relay on port 443, so a plant's IT person can see
    whether live classes will work on their network before a trainer books one. The room
    name is random, so two checks never meet, and LiveKit closes it once it is empty.
    """
    check_configuration()
    room_name = f"forge-check-{secrets.token_hex(8)}"

    async def create() -> None:
        # Created here rather than on join, the same way classrooms are (ensure_room),
        # so this keeps working if the media server is ever set not to create rooms on
        # join. A room of one that closes 30 seconds after it empties.
        async with _client() as client:
            await client.room.create_room(
                api.CreateRoomRequest(
                    name=room_name, max_participants=1, empty_timeout=30, departure_timeout=5
                )
            )

    try:
        async_to_sync(create)()
    except (api.TwirpError, ClientError, TimeoutError):
        logger.warning("LiveKit connection-check room could not be created")
        raise MediaUnavailable() from None
    token = (
        api.AccessToken(settings.LIVEKIT_API_KEY, settings.LIVEKIT_API_SECRET)
        .with_identity(str(member.pk))
        .with_name("Connection check")
        .with_ttl(CHECK_TOKEN_TTL)
        .with_room_config(
            api.RoomConfiguration(max_participants=1, empty_timeout=30, departure_timeout=5)
        )
        .with_grants(
            api.VideoGrants(
                room_join=True,
                room=room_name,
                can_publish=True,
                can_subscribe=True,
                can_publish_data=False,
                can_publish_sources=["camera", "microphone"],
                can_update_own_metadata=False,
                room_admin=False,
            )
        )
        .to_jwt()
    )
    return {"serverUrl": settings.LIVEKIT_URL, "token": token}


def _moderate(run) -> None:
    check_configuration()
    try:
        async_to_sync(run)()
    except api.TwirpError as error:
        if error.code == "not_found":
            return  # already gone
        logger.warning("LiveKit moderation call failed: %s", error.code)
        raise MediaUnavailable() from None
    except (ClientError, TimeoutError):
        logger.warning("LiveKit moderation call failed")
        raise MediaUnavailable() from None
