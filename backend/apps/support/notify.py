"""Emails about tickets, sent through the mail queue (apps.mailer.outbox).

The ticket page is the record: a lost email never loses a reply, so sending never
blocks or fails the request. Emails are queued after the commit (so a rolled-back
reply sends nothing) and the outbox retries them; see docs/email.md.

Who hears what:
- the support desk (FORGE_SUPPORT_NOTIFY_EMAIL, plus the tenant's admins when
  FORGE_SUPPORT_NOTIFY_TENANT_ADMINS is on) when a learner opens or answers a ticket;
- the learner when support answers or resolves it (PIN-only learners see it in the
  portal instead).
"""

import logging

from django.conf import settings
from django.db import transaction

from apps.accounts.emails import _base_url
from apps.accounts.models import Member, Role
from apps.mailer import content, outbox
from apps.mailer.i18n import lang_for
from apps.tenants import rls

from . import problems
from .models import Category, Priority, Ticket

log = logging.getLogger(__name__)

# What happened, as the first line of the email.
STAFF_LEADS = {
    "opened": (
        "{who} opened ticket {number} ({category}{urgent}).",
        "{who} abrió el ticket {number} ({category}{urgent}).",
    ),
    "replied": ("{who} replied.", "{who} respondió."),
}
REQUESTER_LEADS = {
    "replied": ("Support replied to your ticket.", "Soporte respondió su ticket."),
    "resolved": (
        "Support marked your ticket resolved.",
        "Soporte marcó su ticket como resuelto.",
    ),
}
URGENT = (", it stops their work", ", le impide trabajar")


def _queue(kind: str, to: str, message, ticket: Ticket, member: Member | None) -> None:
    """Queue after the commit; a mail problem is logged, never raised."""

    def go() -> None:
        try:
            outbox.send(kind, to, message, tenant=ticket.tenant, member=member)
        except Exception:  # noqa: BLE001 - a lost notice must not break the ticket
            log.warning("support email not queued", exc_info=True)

    transaction.on_commit(go)


def _staff(ticket: Ticket) -> list[tuple[str, Member | None]]:
    """(email, member) of whoever answers tickets: the platform desk, plus the tenant's
    admins if that is switched on. The desk's addresses have no member (English)."""
    people: dict[str, Member | None] = {
        e.strip().lower(): None for e in settings.SUPPORT_NOTIFY_EMAILS if e.strip()
    }
    if settings.SUPPORT_NOTIFY_TENANT_ADMINS:
        # Runs inside the learner's request, whose tenant scope can't see other
        # members' rows of every kind; only the admins' addresses are read.
        with rls.bypass():
            admins = Member.objects.filter(
                tenant_id=ticket.tenant_id, role=Role.TENANT_ADMIN, status=Member.Status.ACTIVE
            ).exclude(email="")
            for admin in admins:
                people.setdefault(admin.email.lower(), admin)
    return sorted(people.items())


def staff_about(ticket: Ticket, event: str, body: str, who: str) -> None:
    """Tell whoever answers tickets that the learner wrote (`event`: opened/replied)."""
    # The superadmin console answers every tenant's tickets.
    link = f"https://app.{settings.ROOT_DOMAIN}/support/{ticket.number}"
    for email, member in _staff(ticket):
        lang = lang_for(member, ticket.tenant) if member else "en"
        en, es = STAFF_LEADS[event]
        lead = (es if lang == "es" else en).format(
            who=who,
            number=ticket.number,
            category=Category(ticket.category).label,
            urgent=URGENT[lang == "es"] if ticket.priority == Priority.HIGH else "",
        )
        name = member.label if member else ""
        message = content.support_update(
            name, ticket.number, ticket.subject, lead, body, link, staff=True, lang=lang
        )
        _queue("support_staff", email, message, ticket, member)


def requester_about(ticket: Ticket, event: str, body: str) -> None:
    """Tell the learner support answered (`event`: replied/resolved)."""
    member = ticket.requester
    if not member.email:
        return
    lang = lang_for(member, ticket.tenant)
    en, es = REQUESTER_LEADS[event]
    link = f"{_base_url(member)}/support/{ticket.number}"
    message = content.support_update(
        member.label,
        ticket.number,
        ticket.subject,
        es if lang == "es" else en,
        body,
        link,
        staff=False,
        lang=lang,
    )
    _queue("support_reply", member.email, message, ticket, member)


def problem_reported(ticket: Ticket, note: str, who: str) -> None:
    """Tell the support desk at once that someone reported a problem, with the spot.

    Same people as a new ticket. The email lists course, lesson, slide, content version
    and device, and links both to the ticket and straight to the page it came from,
    so whoever reads it on a phone knows what to fix before opening anything.
    """
    link = f"https://app.{settings.ROOT_DOMAIN}/support/{ticket.number}"
    spot = problems.spot_url(ticket.context, ticket.requester)
    reason = problems.reason_label(ticket.reason)
    for email, member in _staff(ticket):
        lang = lang_for(member, ticket.tenant) if member else "en"
        message = content.problem_report(
            member.label if member else "",
            ticket.number,
            ticket.subject,
            who=who,
            reason=reason,
            note=note,
            details=problems.details(ticket.context),
            spot=spot,
            link=link,
            urgent=ticket.priority == Priority.HIGH,
            lang=lang,
        )
        _queue("support_staff", email, message, ticket, member)
