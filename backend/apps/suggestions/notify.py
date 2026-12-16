"""Best-effort emails about ideas. The board is the record: a lost email never loses
anything, so sending never blocks or fails the request (it runs after the commit).

Two emails, both short:
- the author hears when an admin changes their idea (status, response, comment,
  merge, hide). Anonymous authors too: the email goes only to them.
- a company's admins hear about each new Safety idea, because a hazard someone took
  the time to write down shouldn't wait for an admin to happen by the board. Other
  categories don't email (an admin can open the board when it suits them). Turn it
  off with FORGE_SUGGESTIONS_SAFETY_EMAIL_ADMINS=false.
"""

import logging

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction

from apps.accounts.emails import _base_url
from apps.accounts.models import Member, Role
from apps.tenants import rls

from .models import Category, Suggestion

log = logging.getLogger(__name__)


def _send(subject: str, body: str, to: list[str]) -> None:
    to = sorted({t for t in to if t})
    if not to:
        return

    def go() -> None:
        try:
            send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, to, fail_silently=False)
        except Exception:  # noqa: BLE001 - a lost notice must not break the board
            log.warning("ideas email not sent", exc_info=True)

    transaction.on_commit(go)


def idea_link(member: Member, idea: Suggestion) -> str:
    """The idea on the member's own company portal (the learner app's /ideas page)."""
    return f"{_base_url(member)}/ideas/{idea.id}"


def author_about(idea: Suggestion, lead: str, details: str) -> None:
    """Tell the person who posted the idea that an admin changed it."""
    with rls.bypass():
        member = Member.objects.filter(pk=idea.author_id).first() if idea.author_id else None
    if member is None or not member.email or member.status != Member.Status.ACTIVE:
        return
    _send(
        f"[Idea #{idea.number}] {idea.title}",
        f"Hi {member.label},\n\n{lead}\n\n{details}\n\n"
        f"See it here: {idea_link(member, idea)}\n\n"
        "Please reply on the board, not to this email.\n",
        [member.email],
    )


def new_idea(idea: Suggestion) -> None:
    """Email the company's admins about a new Safety idea (see the module docstring)."""
    if idea.category != Category.SAFETY or not settings.SUGGESTIONS_SAFETY_EMAIL_ADMINS:
        return
    with rls.bypass():
        admins = list(
            Member.objects.filter(
                tenant_id=idea.tenant_id, role=Role.TENANT_ADMIN, status=Member.Status.ACTIVE
            ).exclude(email="")
        )
    if not admins:
        return
    # Who posted it: a name, or "Someone (anonymous)". Never the anonymous author's name.
    who = "Someone (anonymous)" if idea.anonymous else idea.author_name
    where = f"\nWhere: {idea.location}" if idea.location else ""
    _send(
        f"[Safety idea #{idea.number}] {idea.title}",
        f"{who} posted a safety idea on your Ideas board.{where}\n\n{idea.body}\n\n"
        f"Read it and answer here: {idea_link(admins[0], idea)}\n\n"
        "If this describes a hazard that could hurt someone now, check on it today.\n",
        [a.email for a in admins],
    )
