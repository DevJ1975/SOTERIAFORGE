"""Member administration shared by the REST admin views and the MCP admin tools.

Callers run inside a transaction, as a tenant admin (or superadmin) acting in `tenant`,
and have already checked that role. Errors are DRF exceptions, which both the REST
views and the MCP tool runner turn into a readable error.
"""

import logging
import re
import secrets

from django.db import IntegrityError, transaction
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.audit.models import record
from apps.tenants.models import Tenant

from . import guard, tokens
from .emails import _base_url, send_link_email
from .models import (
    ASSIGNABLE_ROLES,
    PIN_LENGTH,
    USERNAME_RE,
    Member,
    OneTimeToken,
    Role,
    pin_problem,
)

log = logging.getLogger(__name__)

DEMO_TESTER_MESSAGE = (
    "Demo testers can look around and try everything, but can't add, change or remove people."
)


def forbid_demo_tester(actor: Member | None) -> None:
    """People admin is off for demo testers: the demo's sign-in sheet has to keep working."""
    if actor is not None and actor.demo_tester:
        raise PermissionDenied(DEMO_TESTER_MESSAGE)


def invite(
    actor: Member,
    tenant: Tenant,
    *,
    email: str,
    role: str,
    display_name: str = "",
    email_language: str = "",
) -> tuple[Member, str]:
    """Add `email` to `tenant` as an invited member; returns it and the raw invite token.

    The caller sends the email (`send_invite`) once the transaction has committed.
    """
    forbid_demo_tester(actor)
    if role not in ASSIGNABLE_ROLES:
        raise ValidationError({"role": [f"Role must be one of: {', '.join(ASSIGNABLE_ROLES)}."]})
    try:
        with transaction.atomic():
            member = Member.objects.create(
                tenant=tenant,
                email=email,
                role=role,
                display_name=display_name,
                email_language=email_language if email_language in ("en", "es") else "",
                status=Member.Status.INVITED,
            )
    except IntegrityError as exc:
        raise ValidationError({"email": ["This email already has an account here."]}) from exc
    raw = tokens.issue_one_time(member, OneTimeToken.Purpose.INVITE)
    record(action="member.invited", actor=actor, tenant=tenant, target=member, role=member.role)
    return member, raw


def invite_link(member: Member, raw: str) -> str:
    return f"{_base_url(member)}/accept-invite?token={raw}"


def send_invite(member: Member, raw: str) -> str:
    """Email the invite link; returns what happened, never raises.

    "sent" (it left the server), "queued" (the mail queue will retry it),
    "not_configured" (no mail host yet: the copied link is the way in) or
    "no_email" (nothing to send to).
    """
    from apps.mailer import outbox

    if not member.email:
        return "no_email"
    try:
        # Without a mail host it still goes through the queue (and prints to the log
        # in development), but nobody receives it.
        sent = send_link_email(member, OneTimeToken.Purpose.INVITE, raw)
    except Exception:  # the link still works; they can pass it on by hand
        log.exception("Could not send invite email")
        return "queued"
    if not outbox.delivers():
        return "not_configured"
    return "sent" if sent is not None and sent.status == "sent" else "queued"


def last_invite_email(member: Member) -> dict | None:
    """The newest invite email to this person: {status, at, error}, or None.

    Shown next to invited people in the admin People page and the console, so an admin
    can see whether the email went out before chasing the person.
    """
    from apps.mailer.models import OutboundEmail
    from apps.tenants import rls

    # Email rows carry the tenant, but a superadmin reads them from the console.
    with rls.bypass():
        row = (
            OutboundEmail.objects.filter(member=member, kind="invite")
            .order_by("-created_at")
            .values("status", "created_at", "sent_at", "last_error")
            .first()
        )
    if row is None:
        return None
    return {
        "status": row["status"],
        "at": row["sent_at"] or row["created_at"],
        "error": row["last_error"],
    }


def set_role(actor: Member, tenant: Tenant, target: Member, new_role: str) -> Member:
    """Change `target`'s role (audited). Superadmin is never assignable here."""
    forbid_demo_tester(actor)
    if new_role not in ASSIGNABLE_ROLES:
        raise ValidationError({"role": [f"Role must be one of: {', '.join(ASSIGNABLE_ROLES)}."]})
    if target.pk == actor.pk:
        raise PermissionDenied("You can't change your own role.")
    if new_role != Role.LEARNER and not target.email:
        # Staff sign in with a password set from an emailed link; a PIN is learners-only.
        raise ValidationError({"role": ["Only learners can sign in without an email."]})
    old_role = target.role
    if old_role != new_role:
        target.role = new_role
        target.save(update_fields=["role", "updated_at"])
        record(
            action="member.role.set",
            actor=actor,
            tenant=tenant,
            target=target,
            old=old_role,
            new=new_role,
        )
    return target


def set_status(actor: Member, tenant: Tenant, target: Member, new_status: str) -> Member:
    """Deactivate a member (ending their sessions) or reactivate them (audited)."""
    forbid_demo_tester(actor)
    if new_status not in (Member.Status.ACTIVE, Member.Status.DEACTIVATED):
        raise ValidationError({"status": ["Status must be active or deactivated."]})
    if target.pk == actor.pk:
        raise PermissionDenied("You can't change your own status.")
    if new_status == Member.Status.ACTIVE and not (target.password or target.pin):
        raise ValidationError("This member hasn't accepted their invite yet.")
    if target.status != new_status:
        old = target.status
        target.status = new_status
        target.save(update_fields=["status", "updated_at"])
        if new_status == Member.Status.DEACTIVATED:
            tokens.revoke_all(target)
        record(
            action="member.status.set",
            actor=actor,
            tenant=tenant,
            target=target,
            old=old,
            new=new_status,
        )
    return target


# --- field employees: username + PIN, no email ----------------------------------
def generate_pin() -> str:
    while True:
        pin = f"{secrets.randbelow(10**PIN_LENGTH):0{PIN_LENGTH}d}"
        if pin_problem(pin) is None:
            return pin


def _checked_pin(pin: str | None) -> str:
    if not pin:
        return generate_pin()
    problem = pin_problem(pin)
    if problem:
        raise ValidationError({"pin": [problem]})
    return pin


def suggest_username(tenant: Tenant, display_name: str) -> str:
    """A free username from the person's name (`jordan.reyes`, then `jordan.reyes2`, ...)."""
    base = re.sub(r"[^a-z0-9]+", ".", display_name.lower()).strip(".")[:50] or "learner"
    if len(base) < 3:
        base = f"{base}.user"
    taken = set(
        Member.objects.filter(tenant=tenant, username__startswith=base).values_list(
            "username", flat=True
        )
    )
    if base not in taken:
        return base
    n = 2
    while f"{base}{n}" in taken:
        n += 1
    return f"{base}{n}"


def add_pin_member(
    actor: Member,
    tenant: Tenant,
    *,
    display_name: str,
    username: str = "",
    pin: str | None = None,
    email: str = "",
) -> tuple[Member, str]:
    """Add a learner who signs in with a username and 4-digit PIN (audited).

    Returns the member and the PIN in plain text; it is shown to the admin once and
    stored only as a hash. `pin` is generated when not given.
    """
    forbid_demo_tester(actor)
    username = (username or suggest_username(tenant, display_name)).strip().lower()
    if not USERNAME_RE.fullmatch(username):
        raise ValidationError(
            {"username": ["3 to 64 lowercase letters, digits, dots, dashes or underscores."]}
        )
    raw_pin = _checked_pin(pin)
    member = Member(
        tenant=tenant,
        email=email,
        username=username,
        display_name=display_name,
        role=Role.LEARNER,
        status=Member.Status.ACTIVE,
    )
    member.set_pin(raw_pin)
    try:
        with transaction.atomic():
            member.save()
    except IntegrityError as exc:
        field = (
            "email"
            if email and Member.objects.filter(tenant=tenant, email__iexact=email).exists()
            else "username"
        )
        raise ValidationError({field: ["This is already taken in this organization."]}) from exc
    record(
        action="member.created",
        actor=actor,
        tenant=tenant,
        target=member,
        role=member.role,
        via="pin",
    )
    return member, raw_pin


def set_pin(
    actor: Member, tenant: Tenant, target: Member, *, pin: str | None = None, username: str = ""
) -> str:
    """Give `target` a new PIN (and a username if they lack one); ends their sessions
    and clears any PIN lock.

    Returns the PIN in plain text for the admin to hand over.
    """
    forbid_demo_tester(actor)
    if target.role != Role.LEARNER:
        raise ValidationError({"pin": ["Only learners can sign in with a PIN."]})
    if not target.username:
        name = target.display_name or target.email.split("@")[0]
        target.username = (username or suggest_username(tenant, name)).strip().lower()
        if not USERNAME_RE.fullmatch(target.username):
            raise ValidationError({"username": ["Pick a different username."]})
    raw_pin = _checked_pin(pin)
    target.set_pin(raw_pin)
    guard.reset_fields(target, guard.PIN)
    try:
        with transaction.atomic():
            target.save()
    except IntegrityError as exc:
        raise ValidationError(
            {"username": ["This is already taken in this organization."]}
        ) from exc
    tokens.revoke_all(target)
    record(action="member.pin.set", actor=actor, tenant=tenant, target=target)
    return raw_pin


def clear_pin(actor: Member, tenant: Tenant, target: Member) -> Member:
    """Turn PIN sign-in off for a member who also has an email (audited)."""
    forbid_demo_tester(actor)
    if not target.email:
        raise ValidationError({"pin": ["This member signs in only with a PIN."]})
    target.pin = ""
    target.save(update_fields=["pin", "updated_at"])
    tokens.revoke_all(target)
    record(action="member.pin.cleared", actor=actor, tenant=tenant, target=target)
    return target
