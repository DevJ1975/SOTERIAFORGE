"""Sign-in tokens issued by Django.

- Access token: short-lived, signed (HMAC with SECRET_KEY), carries only the member id
  and a fingerprint of the password hash, so changing the password ends old sessions.
  Role and tenant are always read from Postgres, never trusted from the token.
- Refresh token: random secret, stored only as a SHA-256 hash. Each use rotates it; a
  spent token shown again means it leaked, so its whole family is revoked.
- One-time tokens: emailed links for password reset and invites.
"""

import hashlib
import secrets
import uuid
from datetime import timedelta

from django.conf import settings
from django.core import signing
from django.utils import timezone
from django.utils.crypto import salted_hmac

from .models import Member, OneTimeToken, RefreshToken

ACCESS_SALT = "forge.access.v1"


class InvalidToken(Exception):
    """The presented token is unknown, expired, spent or revoked."""


class Superseded(Exception):
    """The token was rotated a moment ago by a parallel request (another tab).

    Not treated as theft: the browser already holds the replacement cookie, so the
    caller should retry once instead of signing out.
    """


# Two tabs restoring a session at once both send the same cookie; the slower one
# arrives just after the faster one rotated it. Within this window a reused token
# gets no new token but doesn't revoke the family either.
REUSE_GRACE_SECONDS = 15


def _hash(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def _password_fingerprint(member: Member) -> str:
    # A new password or PIN ends access tokens issued before it. The inputs are
    # already Django password hashes; a keyed HMAC (not a bare digest) keeps the
    # fingerprint useless to anyone without SECRET_KEY.
    return salted_hmac(
        "forge.access.pw-fingerprint", member.password + member.pin, algorithm="sha256"
    ).hexdigest()[:16]


# --- access ------------------------------------------------------------------
def issue_access(member: Member) -> str:
    return signing.dumps(
        {"m": str(member.id), "pw": _password_fingerprint(member)},
        salt=ACCESS_SALT,
        compress=False,
    )


def read_access(token: str) -> dict | None:
    """The token's payload, or None if it is not one of ours, tampered with, or expired."""
    try:
        data = signing.loads(token, salt=ACCESS_SALT, max_age=settings.AUTH_ACCESS_TTL)
    except signing.BadSignature:  # includes SignatureExpired
        return None
    return data if isinstance(data, dict) and "m" in data else None


def access_matches(member: Member, payload: dict) -> bool:
    return fingerprint_matches(member, payload.get("pw", ""))


def password_fingerprint(member: Member) -> str:
    return _password_fingerprint(member)


def fingerprint_matches(member: Member, fingerprint: str) -> bool:
    return secrets.compare_digest(fingerprint, _password_fingerprint(member))


# --- device ------------------------------------------------------------------
DEVICE_SALT = "forge.device.v1"
# A shared kiosk remembers this many recent members; older ones fall off.
DEVICE_MAX_MEMBERS = 20


def read_device(raw: str | None) -> frozenset[str]:
    """Member ids that signed in on the device holding this token (empty if not ours)."""
    if not raw:
        return frozenset()
    try:
        data = signing.loads(raw, salt=DEVICE_SALT, max_age=settings.AUTH_DEVICE_TTL)
    except signing.BadSignature:
        return frozenset()
    if not isinstance(data, list):
        return frozenset()
    return frozenset(str(m) for m in data)


def issue_device(raw: str | None, member: Member) -> str:
    """A device token that also names `member`, most recent first.

    It proves only that this device signed in as them before; it is never a
    credential. It lets attempts from the device skip the stranger lockout (`guard`).
    """
    previous = []
    if raw and read_device(raw):
        previous = [m for m in signing.loads(raw, salt=DEVICE_SALT) if str(m) != str(member.id)]
    ids = [str(member.id), *previous][:DEVICE_MAX_MEMBERS]
    return signing.dumps(ids, salt=DEVICE_SALT, compress=True)


# --- refresh -----------------------------------------------------------------
def is_privileged(member: Member) -> bool:
    return member.role in settings.AUTH_PRIVILEGED_ROLES


def refresh_ttl(member: Member) -> int:
    """Idle limit: a session unused this long ends (shorter for admins)."""
    return (
        settings.AUTH_PRIVILEGED_REFRESH_TTL if is_privileged(member) else settings.AUTH_REFRESH_TTL
    )


def session_max_age(member: Member) -> int:
    """Absolute limit: a session ends this long after sign-in, however active."""
    return (
        settings.AUTH_PRIVILEGED_SESSION_MAX_AGE
        if is_privileged(member)
        else settings.AUTH_SESSION_MAX_AGE
    )


def issue_refresh(member: Member, family: uuid.UUID | None = None, started_at=None) -> str:
    raw = secrets.token_urlsafe(48)
    now = timezone.now()
    started_at = started_at or now
    expires_at = min(
        now + timedelta(seconds=refresh_ttl(member)),
        started_at + timedelta(seconds=session_max_age(member)),
    )
    RefreshToken.objects.create(
        member=member,
        family=family or uuid.uuid4(),
        token_hash=_hash(raw),
        session_started_at=started_at,
        expires_at=expires_at,
    )
    return raw


def rotate_refresh(raw: str) -> tuple[Member, str] | None:
    """Spend a refresh token and return its member and the replacement token.

    Returns None (rather than raising) when the token is no good, so a caller's
    transaction still commits the revocation that a replayed token triggers. Raises
    `Superseded` for a token spent within the last REUSE_GRACE_SECONDS.
    """
    token = (
        RefreshToken.objects.select_for_update()
        .select_related("member")
        .filter(token_hash=_hash(raw))
        .first()
    )
    now = timezone.now()
    if token is None or token.revoked_at or token.expires_at <= now:
        return None
    if token.used_at:
        if (now - token.used_at).total_seconds() <= REUSE_GRACE_SECONDS:
            raise Superseded()
        # A spent token came back: it leaked. End the chain and say so in the trail.
        from apps.audit.models import record

        revoke_family(token.family)
        member = token.member
        record(action="auth.refresh.reused", actor=None, tenant=member.tenant, target=member)
        return None
    token.used_at = now
    token.save(update_fields=["used_at"])
    started_at = token.session_started_at or token.created_at
    if started_at + timedelta(seconds=session_max_age(token.member)) <= now:
        return None
    return token.member, issue_refresh(token.member, token.family, started_at)


def revoke_family(family: uuid.UUID) -> None:
    RefreshToken.objects.filter(family=family, revoked_at__isnull=True).update(
        revoked_at=timezone.now()
    )


def revoke_by_raw(raw: str) -> Member | None:
    """End the sign-in this refresh token belongs to; returns its member."""
    token = RefreshToken.objects.select_related("member").filter(token_hash=_hash(raw)).first()
    if token:
        revoke_family(token.family)
        return token.member
    return None


def revoke_all(member: Member) -> None:
    RefreshToken.objects.filter(member=member, revoked_at__isnull=True).update(
        revoked_at=timezone.now()
    )


# --- one-time (reset / invite) -----------------------------------------------
def issue_one_time(member: Member, purpose: str) -> str:
    """Create a link token, voiding any earlier unused one for the same purpose."""
    ttl = (
        settings.AUTH_INVITE_TTL
        if purpose == OneTimeToken.Purpose.INVITE
        else settings.AUTH_RESET_TTL
    )
    now = timezone.now()
    OneTimeToken.objects.filter(member=member, purpose=purpose, used_at__isnull=True).update(
        used_at=now
    )
    raw = secrets.token_urlsafe(32)
    OneTimeToken.objects.create(
        member=member,
        purpose=purpose,
        token_hash=_hash(raw),
        expires_at=now + timedelta(seconds=ttl),
    )
    return raw


def consume_one_time(raw: str) -> OneTimeToken:
    """Mark a link token used and return it, or raise InvalidToken."""
    token = (
        OneTimeToken.objects.select_for_update()
        .select_related("member")
        .filter(token_hash=_hash(raw))
        .first()
    )
    now = timezone.now()
    if token is None or token.used_at or token.expires_at <= now:
        raise InvalidToken
    token.used_at = now
    token.save(update_fields=["used_at"])
    return token
