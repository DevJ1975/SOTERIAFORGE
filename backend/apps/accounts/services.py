"""Member administration shared by the REST admin views and the MCP admin tools.

Callers run inside a transaction, as a tenant admin (or superadmin) acting in `tenant`,
and have already checked that role. Errors are DRF exceptions, which both the REST
views and the MCP tool runner turn into a readable error.
"""

import logging

from django.db import IntegrityError, transaction
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.audit.models import record
from apps.tenants.models import Tenant

from . import tokens
from .emails import _base_url, send_link_email
from .models import ASSIGNABLE_ROLES, Member, OneTimeToken

log = logging.getLogger(__name__)


def invite(
    actor: Member, tenant: Tenant, *, email: str, role: str, display_name: str = ""
) -> tuple[Member, str]:
    """Add `email` to `tenant` as an invited member; returns it and the raw invite token.

    The caller sends the email (`send_invite`) once the transaction has committed.
    """
    if role not in ASSIGNABLE_ROLES:
        raise ValidationError({"role": [f"Role must be one of: {', '.join(ASSIGNABLE_ROLES)}."]})
    try:
        with transaction.atomic():
            member = Member.objects.create(
                tenant=tenant,
                email=email,
                role=role,
                display_name=display_name,
                status=Member.Status.INVITED,
            )
    except IntegrityError as exc:
        raise ValidationError({"email": ["This email already has an account here."]}) from exc
    raw = tokens.issue_one_time(member, OneTimeToken.Purpose.INVITE)
    record(action="member.invited", actor=actor, tenant=tenant, target=member, role=member.role)
    return member, raw


def invite_link(member: Member, raw: str) -> str:
    return f"{_base_url(member)}/accept-invite?token={raw}"


def send_invite(member: Member, raw: str) -> None:
    """Email the invite link; a delivery failure is logged, not raised."""
    try:
        send_link_email(member, OneTimeToken.Purpose.INVITE, raw)
    except Exception:
        log.exception("Could not send invite email")


def set_role(actor: Member, tenant: Tenant, target: Member, new_role: str) -> Member:
    """Change `target`'s role (audited). Superadmin is never assignable here."""
    if new_role not in ASSIGNABLE_ROLES:
        raise ValidationError({"role": [f"Role must be one of: {', '.join(ASSIGNABLE_ROLES)}."]})
    if target.pk == actor.pk:
        raise PermissionDenied("You can't change your own role.")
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
    if new_status not in (Member.Status.ACTIVE, Member.Status.DEACTIVATED):
        raise ValidationError({"status": ["Status must be active or deactivated."]})
    if target.pk == actor.pk:
        raise PermissionDenied("You can't change your own status.")
    if new_status == Member.Status.ACTIVE and not target.password:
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
