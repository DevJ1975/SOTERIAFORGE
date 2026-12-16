"""Two-step sign-in with an authenticator app (TOTP, RFC 6238) and recovery codes.

SOC 2 CC6.1: privileged roles (`FORGE_MFA_REQUIRED_ROLES`, superadmins and tenant
admins by default) must enrol before the API serves them anything but enrolment.

- The TOTP secret is encrypted at rest with Fernet under `FORGE_FIELD_ENCRYPTION_KEY`
  (derived from `DJANGO_SECRET_KEY` when unset).
- A code is accepted one step either side of now, and never twice (`last_step`).
- Recovery codes are random, stored only as SHA-256 hashes, and single-use.
- After a correct password the API hands out a short-lived signed *challenge* instead
  of tokens; `/api/auth/mfa/verify` trades it plus a code for the token pair.
"""

import base64
import hashlib
import hmac
import io
import secrets
import struct
import time
from functools import cache
from urllib.parse import quote, urlencode

import segno
from cryptography.fernet import Fernet, MultiFernet
from django.conf import settings
from django.core import signing
from django.utils import timezone

from .models import Member, MfaFactor, MfaRecoveryCode

ISSUER = "Soteria Forge"
STEP_SECONDS = 30
DIGITS = 6
DRIFT_STEPS = 1
RECOVERY_CODE_COUNT = 10
CHALLENGE_SALT = "forge.mfa-challenge.v1"
CHALLENGE_TTL = 300


# --- encryption at rest ----------------------------------------------------------
@cache
def _fernet() -> MultiFernet:
    """Encrypts with FORGE_FIELD_ENCRYPTION_KEY when set; still decrypts values written
    under the key derived from DJANGO_SECRET_KEY, so setting the key later strands
    no enrolled authenticator."""
    digest = hashlib.sha256(f"forge.field-encryption:{settings.SECRET_KEY}".encode()).digest()
    keys = [Fernet(base64.urlsafe_b64encode(digest))]
    if settings.FIELD_ENCRYPTION_KEY:
        keys.insert(0, Fernet(settings.FIELD_ENCRYPTION_KEY.encode()))
    return MultiFernet(keys)


def encrypt(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt(token: str) -> str:
    return _fernet().decrypt(token.encode()).decode()


# --- TOTP ------------------------------------------------------------------------
def new_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def _hotp(secret: str, counter: int) -> str:
    key = base64.b32decode(secret + "=" * (-len(secret) % 8), casefold=True)
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return str(value % 10**DIGITS).zfill(DIGITS)


def current_step(now: float | None = None) -> int:
    return int((time.time() if now is None else now) // STEP_SECONDS)


def code_at(secret: str, step: int) -> str:
    return _hotp(secret, step)


def _matching_step(secret: str, code: str, after: int) -> int | None:
    """The time step `code` belongs to (within the drift window, later than `after`)."""
    code = "".join(code.split())
    if len(code) != DIGITS or not code.isdigit():
        return None
    now = current_step()
    for step in range(now - DRIFT_STEPS, now + DRIFT_STEPS + 1):
        if step > after and hmac.compare_digest(_hotp(secret, step), code):
            return step
    return None


def provisioning_uri(member: Member, secret: str) -> str:
    account = member.email or member.username
    label = quote(f"{ISSUER}:{account}")
    query = urlencode(
        {"secret": secret, "issuer": ISSUER, "digits": DIGITS, "period": STEP_SECONDS}
    )
    return f"otpauth://totp/{label}?{query}"


def qr_svg(uri: str) -> str:
    buffer = io.BytesIO()
    segno.make(uri, error="m").save(
        buffer, kind="svg", scale=4, border=2, xmldecl=False, svgns=True, title="QR code"
    )
    return buffer.getvalue().decode()


# --- policy ----------------------------------------------------------------------
def factor(member: Member) -> MfaFactor | None:
    return MfaFactor.objects.filter(member=member).first()


def is_enabled(member: Member) -> bool:
    return MfaFactor.objects.filter(member=member, confirmed_at__isnull=False).exists()


def is_required(member: Member) -> bool:
    # Demo testers only see a made-up demo tenant's data; an authenticator app would
    # stand between a prospect and the demo.
    return member.role in settings.MFA_REQUIRED_ROLES and not member.demo_tester


def enrolment_pending(member: Member) -> bool:
    """The member must enrol before using the API (enforcement on and not enrolled)."""
    return settings.MFA_ENFORCED and is_required(member) and not is_enabled(member)


# --- enrolment -------------------------------------------------------------------
def begin_setup(member: Member) -> str:
    """Start (or restart) enrolment; returns the new plain secret."""
    secret = new_secret()
    MfaFactor.objects.update_or_create(
        member=member,
        defaults={"secret": encrypt(secret), "confirmed_at": None, "last_step": 0},
    )
    return secret


def confirm_setup(member: Member, code: str) -> list[str] | None:
    """Turn the pending factor on if `code` matches; returns fresh recovery codes."""
    pending = MfaFactor.objects.select_for_update().filter(member=member).first()
    if pending is None or pending.confirmed_at is not None:
        return None
    step = _matching_step(decrypt(pending.secret), code, pending.last_step)
    if step is None:
        return None
    pending.confirmed_at = timezone.now()
    pending.last_step = step
    pending.save(update_fields=["confirmed_at", "last_step"])
    return issue_recovery_codes(member)


def disable(member: Member) -> None:
    MfaFactor.objects.filter(member=member).delete()
    MfaRecoveryCode.objects.filter(member=member).delete()


# --- recovery codes --------------------------------------------------------------
def _hash(code: str) -> str:
    normal = "".join(code.split()).replace("-", "").lower()
    return hashlib.sha256(normal.encode()).hexdigest()


def issue_recovery_codes(member: Member) -> list[str]:
    """Replace the member's recovery codes; the plain codes are shown once."""
    MfaRecoveryCode.objects.filter(member=member).delete()
    codes = []
    for _ in range(RECOVERY_CODE_COUNT):
        raw = base64.b32encode(secrets.token_bytes(5)).decode().lower()  # 8 chars
        codes.append(f"{raw[:4]}-{raw[4:]}")
    MfaRecoveryCode.objects.bulk_create(
        MfaRecoveryCode(member=member, code_hash=_hash(c)) for c in codes
    )
    return codes


def recovery_codes_left(member: Member) -> int:
    return MfaRecoveryCode.objects.filter(member=member, used_at__isnull=True).count()


# --- sign-in ---------------------------------------------------------------------
def verify(member: Member, code: str) -> str | None:
    """Check a sign-in code. Returns "totp" or "recovery_code" on success, else None."""
    enabled = (
        MfaFactor.objects.select_for_update()
        .filter(member=member, confirmed_at__isnull=False)
        .first()
    )
    if enabled is None:
        return None
    step = _matching_step(decrypt(enabled.secret), code, enabled.last_step)
    if step is not None:
        enabled.last_step = step
        enabled.save(update_fields=["last_step"])
        return "totp"
    used = MfaRecoveryCode.objects.filter(
        member=member, code_hash=_hash(code), used_at__isnull=True
    ).update(used_at=timezone.now())
    return "recovery_code" if used else None


def issue_challenge(member: Member, fingerprint: str) -> str:
    return signing.dumps({"m": str(member.id), "pw": fingerprint}, salt=CHALLENGE_SALT)


def read_challenge(token: str) -> dict | None:
    try:
        data = signing.loads(token, salt=CHALLENGE_SALT, max_age=CHALLENGE_TTL)
    except signing.BadSignature:
        return None
    return data if isinstance(data, dict) and "m" in data else None
