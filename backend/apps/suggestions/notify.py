"""Emails about ideas, sent through the mail queue (apps.mailer.outbox).

The board is the record: a lost email never loses anything, so sending never blocks or
fails the request. Emails are queued after the commit and the outbox retries them.

Two emails, both short:
- the author hears when an admin changes their idea (status, response, comment,
  merge, hide). Anonymous authors too: the email goes only to them.
- a company's admins hear about each new Safety idea, because a hazard someone took
  the time to write down shouldn't wait for an admin to happen by the board. Other
  categories don't email (an admin can open the board when it suits them). Turn it
  off with FORGE_SUGGESTIONS_SAFETY_EMAIL_ADMINS=false.

What changed is passed as (what, value) pairs, not sentences, so each email can be
worded in its reader's language (see `_line`).
"""

import logging

from django.conf import settings
from django.db import transaction

from apps.accounts.emails import _base_url
from apps.accounts.models import Member, Role
from apps.mailer import content, outbox
from apps.mailer.i18n import lang_for
from apps.tenants import rls

from .models import Category, Status, Suggestion

log = logging.getLogger(__name__)

STATUS_ES = {
    Status.NEW: "Nueva",
    Status.UNDER_REVIEW: "En revisión",
    Status.PLANNED: "Planeada",
    Status.DONE: "Hecha",
    Status.NOT_NOW: "Por ahora no",
}


def _queue(kind: str, to: str, message, idea: Suggestion, member: Member) -> None:
    def go() -> None:
        try:
            outbox.send(kind, to, message, tenant=idea.tenant, member=member)
        except Exception:  # noqa: BLE001 - a lost notice must not break the board
            log.warning("ideas email not queued", exc_info=True)

    transaction.on_commit(go)


def idea_link(member: Member, idea: Suggestion) -> str:
    """The idea on the member's own company portal (the learner app's /ideas page)."""
    return f"{_base_url(member)}/ideas/{idea.id}"


def _line(what: str, value, lang: str) -> str:
    """One change, worded for the author."""
    es = lang == "es"
    if what == "comment":
        return value  # the admin's own words, as written
    if what == "status":
        label = STATUS_ES.get(value, value) if es else Status(value).label
        return f"Su estado ahora es: {label}." if es else f"Its status is now: {label}."
    if what == "response":
        return f"Respuesta: {value}" if es else f"Response: {value}"
    if what == "hidden":
        reason = (f" Motivo: {value}" if es else f" Reason: {value}") if value else ""
        if es:
            return f"Un administrador la quitó del tablero.{reason}"
        return f"An admin took it off the board.{reason}"
    if what == "merged":
        number, title = value
        if es:
            return (
                f"Es la misma idea que #{number} ({title}), así que las unimos. Su voto pasó "
                f"allá; siga #{number} para ver novedades."
            )
        return (
            f"It's the same idea as #{number} ({title}), so we joined them. Your vote "
            f"moved there; follow #{number} for news."
        )
    return str(value)


def author_about(idea: Suggestion, changes: list[tuple[str, object]]) -> None:
    """Tell the person who posted the idea that an admin changed it.

    `changes`: ("comment", text), ("status", new status), ("response", text),
    ("hidden", reason), ("merged", (number, title)).
    """
    if not changes:
        return
    with rls.bypass():  # the author may be invisible to the admin's request scope
        member = Member.objects.filter(pk=idea.author_id).first() if idea.author_id else None
    if member is None or not member.email or member.status != Member.Status.ACTIVE:
        return
    lang = lang_for(member, idea.tenant)
    commented = len(changes) == 1 and changes[0][0] == "comment"
    if commented:
        lead = (
            "Su empresa comentó su idea."
            if lang == "es"
            else "Your company commented on your idea."
        )
    else:
        lead = "Hay novedades sobre su idea." if lang == "es" else "There's news about your idea."
    details = "\n\n".join(_line(what, value, lang) for what, value in changes)
    message = content.idea_update(
        member.label, idea.number, idea.title, lead, details, idea_link(member, idea), lang=lang
    )
    _queue("idea_update", member.email, message, idea, member)


def new_idea(idea: Suggestion) -> None:
    """Email the company's admins about a new Safety idea (see the module docstring)."""
    if idea.category != Category.SAFETY or not settings.SUGGESTIONS_SAFETY_EMAIL_ADMINS:
        return
    with rls.bypass():  # a learner's request: the admins' rows are read for their address
        admins = list(
            Member.objects.filter(
                tenant_id=idea.tenant_id, role=Role.TENANT_ADMIN, status=Member.Status.ACTIVE
            ).exclude(email="")
        )
    for admin in admins:
        lang = lang_for(admin, idea.tenant)
        # Who posted it: a name, or "Someone (anonymous)". Never the anonymous author's name.
        if idea.anonymous:
            who = "Alguien (anónimo)" if lang == "es" else "Someone (anonymous)"
        else:
            who = idea.author_name
        message = content.safety_idea(
            idea.number,
            idea.title,
            who,
            idea.location,
            idea.body,
            idea_link(admin, idea),
            lang=lang,
        )
        _queue("safety_idea", admin.email, message, idea, admin)
