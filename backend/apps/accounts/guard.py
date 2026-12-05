"""Sign-in lockouts and the per-tenant PIN failure budget (audit findings 1-3).

Three ideas keep guessing slow without letting a stranger lock a worker out:

- **Per method.** Wrong PINs lock PIN sign-in only, and wrong passwords lock password
  sign-in only, so PIN guessing can't take away a member's email sign-in.
- **Escalating.** Every lock in a row lasts `AUTH_LOCKOUT_GROWTH` times longer (15 min,
  1 h, 4 h, then 16 h at most), so one account can't be walked a few guesses at a time
  for weeks. A successful sign-in or an admin reset starts over.
- **Known devices.** A browser or app the member has signed in on before carries a
  signed device token (`tokens.issue_device`). Attempts from it skip the lock above
  and count against their own short, non-escalating one. A stranger can lock the
  member out of new devices, but not out of their own phone or the site kiosk.

The per-tenant budget caps failed PIN attempts across all of a tenant's members, which
the per-account lock can't: trying one common PIN on every username. Over budget, PIN
sign-in pauses for that tenant except on known devices, and tenant admins are told.

Counters live in Postgres: API instances share nothing else.
"""

import logging
from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail

from apps.audit.models import AuditEntry, record
from apps.tenants.models import Tenant

from .models import Member, PinFailure, Role

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class _Slot:
    failed: str
    locked_until: str
    lockouts: str | None  # None: the lock doesn't escalate


PASSWORD = _Slot("failed_logins", "locked_until", "lockouts")
PIN = _Slot("pin_failed_logins", "pin_locked_until", "pin_lockouts")
DEVICE = _Slot("device_failed_logins", "device_locked_until", None)


def _slot(method: _Slot, known_device: bool) -> _Slot:
    return DEVICE if known_device else method


def is_locked(member: Member, method: _Slot, known_device: bool, now) -> bool:
    until = getattr(member, _slot(method, known_device).locked_until)
    return bool(until and until > now)


def note_failure(
    member: Member, method: _Slot, known_device: bool, now, action: str = "auth.login.failed"
) -> None:
    """Count a wrong attempt, locking (longer each time in a row) at the threshold.

    `action` names the audit entry (`auth.mfa.failed` for a wrong second-step code); a
    lock also records `auth.lockout`.
    """
    slot = _slot(method, known_device)
    failed = getattr(member, slot.failed) + 1
    fields = [slot.failed, "updated_at"]
    locked = failed >= settings.AUTH_LOCKOUT_ATTEMPTS
    if locked:
        level = getattr(member, slot.lockouts) if slot.lockouts else 0
        seconds = settings.AUTH_LOCKOUT_SECONDS * settings.AUTH_LOCKOUT_GROWTH ** min(
            level, settings.AUTH_LOCKOUT_MAX_STEPS
        )
        setattr(member, slot.locked_until, now + timedelta(seconds=seconds))
        fields.append(slot.locked_until)
        if slot.lockouts:
            setattr(member, slot.lockouts, level + 1)
            fields.append(slot.lockouts)
        failed = 0
    setattr(member, slot.failed, failed)
    member.save(update_fields=fields)
    record(
        action=action,
        actor=None,
        tenant=member.tenant,
        target=member,
        via="pin" if method is PIN else "password",
        knownDevice=known_device,
    )
    if locked:
        record(action="auth.lockout", actor=None, tenant=member.tenant, target=member)


def reset_fields(member: Member, method: _Slot) -> list[str]:
    """Clear `method`'s lock and the known-device lock; returns the fields to save."""
    for slot in (method, DEVICE):
        setattr(member, slot.failed, 0)
        setattr(member, slot.locked_until, None)
        if slot.lockouts:
            setattr(member, slot.lockouts, 0)
    names = [method.failed, method.locked_until, method.lockouts, DEVICE.failed]
    return [*names, DEVICE.locked_until]


# --- per-tenant PIN budget ----------------------------------------------------------
def _window_start(now):
    return now - timedelta(seconds=settings.AUTH_PIN_TENANT_WINDOW)


def tenant_paused(tenant_id: str, now) -> bool:
    """Whether the tenant's failed PIN attempts in the window reached the budget."""
    recent = PinFailure.objects.filter(tenant_id=tenant_id, created_at__gte=_window_start(now))
    return recent.count() >= settings.AUTH_PIN_TENANT_FAILURES


def note_tenant_failure(tenant_id: str, now) -> None:
    """Count one failed PIN attempt (known username or not) against the tenant."""
    # Rows older than the window are never read again.
    PinFailure.objects.filter(tenant_id=tenant_id, created_at__lt=_window_start(now)).delete()
    PinFailure.objects.create(tenant_id=tenant_id)
    if tenant_paused(tenant_id, now):
        _alert_paused(tenant_id, now)


def _alert_paused(tenant_id: str, now) -> None:
    """Audit and email the tenant's admins, once per window."""
    already = AuditEntry.objects.filter(
        tenant_id=tenant_id, action="auth.pin.paused", created_at__gte=_window_start(now)
    ).exists()
    if already:
        return
    minutes = settings.AUTH_PIN_TENANT_WINDOW // 60
    tenant = Tenant.objects.get(pk=tenant_id)
    record(action="auth.pin.paused", tenant=tenant, failures=settings.AUTH_PIN_TENANT_FAILURES)
    admins = list(
        Member.objects.filter(
            tenant_id=tenant_id, role=Role.TENANT_ADMIN, status=Member.Status.ACTIVE
        )
        .exclude(email="")
        .values_list("email", flat=True)
    )
    if not admins:
        return
    body = (
        f"There were {settings.AUTH_PIN_TENANT_FAILURES} or more wrong PINs in your "
        f"organization in the last {minutes} minutes, which can mean someone is guessing.\n\n"
        "PIN sign-in is paused for new devices until the attempts drop off. Workers who "
        "have signed in on this phone or kiosk before can still sign in, and email "
        "sign-in is not affected.\n\n"
        "If this keeps happening, reset the PINs of anyone who may have shared theirs.\n"
    )
    try:
        send_mail(
            "Soteria Forge: PIN sign-in paused after many wrong PINs",
            body,
            settings.DEFAULT_FROM_EMAIL,
            admins,
            fail_silently=False,
        )
    except Exception:
        log.exception("Could not send the PIN pause alert")
