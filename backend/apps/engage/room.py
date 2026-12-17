"""Room control for a live class: who may talk, show their camera or share, and who is
let in.

The trainer sets class-wide rules on the session (mics open / hands only / off, cameras
allowed or off, who may share) and can make an exception for one person. This module
turns those rules into the exact list of sources each person may publish, and hands that
list to the media server (media.set_publish_rights). Because the media server enforces
the list, "mute all" really takes the microphone away instead of muting once and hoping
nobody unmutes.

`allowed_sources` is a line-for-line mirror of the forge-live Rust crate
(rust/forge-live/src/policy.rs). Until the crate ships as a Python wheel, both sides run
the same case table (rust/forge-live/tests/vectors/policy.json) in their tests, so they
cannot drift apart.
"""

import logging

from django.db import transaction
from django.utils import timezone

from . import media
from .models import Attendance, CameraPolicy, MicPolicy, ScreenPolicy, SeatRole, Session

logger = logging.getLogger(__name__)

# The same order the Rust `Source` enum sorts in, so both sides return identical lists.
ORDER = ("camera", "microphone", "screen_share", "screen_share_audio")
EVERYTHING = list(ORDER)

# A heartbeat arrives every 30 s; anyone seen within this window counts as in the room.
PRESENT_WINDOW = 90


def allowed_sources(policy: dict, role: str, override: dict, called_on: bool) -> list[str]:
    """The sources one person may publish right now, sorted, without repeats.

    `policy` is {"mic", "camera", "screen"} (missing keys take the defaults), `role` is
    host / cohost / observer / learner, `override` holds per-person True/False/None, and
    `called_on` is True while the trainer has this person on the floor.

    1. Hosts and co-hosts may always publish everything: a trainer can never lock
       themselves out.
    2. Observers never publish. To let one speak, the trainer changes their role, which
       the class can see.
    3. Learners follow the class rules, then a per-person override wins. Screen-share
       audio always travels with screen share.
    """
    if role in ("host", SeatRole.COHOST):
        return list(EVERYTHING)
    if role == SeatRole.OBSERVER:
        return []
    mic_rule = policy.get("mic", MicPolicy.OPEN)
    class_mic = mic_rule == MicPolicy.OPEN or (mic_rule == MicPolicy.HANDS_ONLY and called_on)
    class_camera = policy.get("camera", CameraPolicy.ALLOWED) == CameraPolicy.ALLOWED
    class_screen = policy.get("screen", ScreenPolicy.TRAINERS_ONLY) == ScreenPolicy.EVERYONE

    def pick(key: str, class_value: bool) -> bool:
        value = override.get(key)
        return class_value if value is None else value

    allowed = set()
    if pick("camera", class_camera):
        allowed.add("camera")
    if pick("mic", class_mic):
        allowed.add("microphone")
    if pick("screen", class_screen):
        allowed.update({"screen_share", "screen_share_audio"})
    return [source for source in ORDER if source in allowed]


def policy_of(session: Session) -> dict:
    return {
        "mic": session.mic_policy,
        "camera": session.camera_policy,
        "screen": session.screen_policy,
    }


def override_of(seat: Attendance | None) -> dict:
    if seat is None:
        return {}
    return {
        "mic": seat.mic_override,
        "camera": seat.camera_override,
        "screen": seat.screen_override,
    }


def role_of(member, seat: Attendance | None) -> str:
    """Host comes from the account; everyone else's part is stored on their seat."""
    from .sessions import is_host  # sessions imports this module

    if is_host(member):
        return "host"
    return seat.role if seat else SeatRole.LEARNER


def sources_for(session: Session, member, seat: Attendance | None) -> list[str]:
    return allowed_sources(
        policy_of(session),
        role_of(member, seat),
        override_of(seat),
        session.called_on_id == member.pk,
    )


def can_run(member, session: Session, seat: Attendance | None = None) -> bool:
    """Hosts and this session's co-hosts run the room."""
    from .sessions import is_host

    if is_host(member):
        return True
    if seat is None:
        seat = Attendance.objects.filter(session=session, member=member).first()
    return bool(seat and seat.role == SeatRole.COHOST and not seat.removed_at)


def is_present(seat: Attendance, now=None) -> bool:
    now = now or timezone.now()
    return (now - seat.last_seen_at).total_seconds() <= PRESENT_WINDOW


def apply_rights(session: Session, members=None) -> None:
    """Once the change commits, send each person's new sources to the media server.

    `members` limits it to some people (a per-person change); None means everyone with
    a seat. Hosts are skipped: they always have everything. Someone who has left is not
    in the media room, and the media server's "not found" is ignored; they get the right
    sources in their token when they come back.

    Best effort per call: if the media server is down, the first failure is logged and
    the rest are skipped. The rules are already saved, so the next join or change puts
    everyone right.
    """
    if session.video_provider != "livekit":
        return
    seats = Attendance.objects.filter(
        session=session, removed_at__isnull=True, admitted=True
    ).select_related("member")
    if members is not None:
        seats = seats.filter(member__in=list(members))
    room_name = session.classroom.room_name
    # Work out the lists now, inside the transaction, so they match what was saved.
    plan = [
        (str(seat.member_id), sources_for(session, seat.member, seat), role_of(seat.member, seat))
        for seat in seats
    ]
    plan = [entry for entry in plan if entry[2] != "host"]

    def send() -> None:
        for identity, sources, role in plan:
            try:
                media.set_publish_rights(room_name, identity, sources, role=role)
            except media.MediaUnavailable:
                logger.warning("Publish rights not sent for session %s", session.pk)
                return

    transaction.on_commit(send)
