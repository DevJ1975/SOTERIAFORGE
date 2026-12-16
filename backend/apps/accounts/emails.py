"""Emails for password reset, invites and email sign-in codes.

They go through apps.mailer (queued, retried, in the tenant's branding) as urgent
mail, so they still go out when the hourly sending limit is nearly used up.
"""

from django.conf import settings

from apps.mailer import content, outbox
from apps.mailer.i18n import lang_for

from .models import Member, OneTimeToken


def _base_url(member: Member) -> str:
    if settings.AUTH_LINK_BASE_URL:
        return settings.AUTH_LINK_BASE_URL.rstrip("/")
    tenant = member.tenant
    if tenant is None:
        return f"https://app.{settings.ROOT_DOMAIN}"
    return f"https://{tenant.custom_domain or f'{tenant.id}.{settings.ROOT_DOMAIN}'}"


def pin_sign_in_url(member: Member) -> str:
    """The learner portal's sign-in page for `member`'s tenant, on the PIN tab."""
    return f"{_base_url(member)}/login?mode=pin"


def send_link_email(member: Member, purpose: str, raw_token: str):
    """Queue the link email; returns the queued OutboundEmail (None: no address)."""
    if not member.email:  # PIN-only field employee: nothing to send to
        return None
    invite = purpose == OneTimeToken.Purpose.INVITE
    path = "accept-invite" if invite else "reset-password"
    link = f"{_base_url(member)}/{path}?token={raw_token}"
    lang = lang_for(member)
    if invite:
        org = member.tenant.name if member.tenant else ""
        message, kind = content.invite(member.label, org, link, lang=lang), "invite"
    else:
        message, kind = content.password_reset(member.label, link, lang=lang), "password_reset"
    return outbox.send(
        kind, member.email, message, tenant=member.tenant, member=member, urgent=True
    )


def send_sign_in_code_email(
    email: str, code: str, minutes: int, tenant=None, member: Member | None = None
) -> None:
    """The 6-digit code for signing in to the mobile app with a work email.

    `member` is known when the email matches one account; it picks the language.
    """
    message = content.sign_in_code(code, minutes, lang=lang_for(member, tenant))
    outbox.send("sign_in_code", email, message, tenant=tenant, urgent=True)


def send_use_password_email(email: str) -> None:
    """Sent instead of a code when the only accounts for an email are staff accounts."""
    outbox.send("use_password", email, content.use_password(), urgent=True)
