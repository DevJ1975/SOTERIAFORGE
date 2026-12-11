"""Best-effort emails about tickets. The ticket page is the record: a lost email
never loses a reply, so sending never blocks or fails the request."""

import logging

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction

from apps.accounts.emails import _base_url
from apps.accounts.models import Member, Role
from apps.tenants import rls

from .models import Ticket

log = logging.getLogger(__name__)


def _send(subject: str, body: str, to: list[str]) -> None:
    to = sorted({t for t in to if t})
    if not to:
        return

    def go() -> None:
        try:
            send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, to, fail_silently=False)
        except Exception:  # noqa: BLE001 - a lost notice must not break the ticket
            log.warning("support email not sent", exc_info=True)

    transaction.on_commit(go)


def _staff_emails(ticket: Ticket) -> list[str]:
    """The platform support desk, plus the tenant's admins if that is switched on."""
    emails = list(settings.SUPPORT_NOTIFY_EMAILS)
    if not settings.SUPPORT_NOTIFY_TENANT_ADMINS:
        return emails
    with rls.bypass():
        emails += list(
            Member.objects.filter(
                tenant_id=ticket.tenant_id, role=Role.TENANT_ADMIN, status=Member.Status.ACTIVE
            )
            .exclude(email="")
            .values_list("email", flat=True)
        )
    return emails


def staff_about(ticket: Ticket, lead: str, body: str) -> None:
    """Tell whoever answers tickets that the learner wrote."""
    # The superadmin app answers every tenant's tickets.
    admin = f"https://app.{settings.ROOT_DOMAIN}/support/{ticket.number}"
    _send(
        f"[{ticket.number}] {ticket.subject}",
        f"{lead}\n\n{body}\n\nAnswer it here: {admin}\n",
        _staff_emails(ticket),
    )


def requester_about(ticket: Ticket, lead: str, body: str) -> None:
    """Tell the learner support answered (PIN-only learners see it in the portal)."""
    member = ticket.requester
    if not member.email:
        return
    link = f"{_base_url(member)}/support/{ticket.number}"
    _send(
        f"[{ticket.number}] {ticket.subject}",
        f"Hi {member.label},\n\n{lead}\n\n{body}\n\n"
        f"Read it and reply here: {link}\n\n"
        "Please reply in the portal, not to this email.\n",
        [member.email],
    )
