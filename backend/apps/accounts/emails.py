"""Emails for password reset and invites."""

from django.conf import settings
from django.core.mail import send_mail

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


def send_link_email(member: Member, purpose: str, raw_token: str) -> None:
    if not member.email:  # PIN-only field employee: nothing to send to
        return
    invite = purpose == OneTimeToken.Purpose.INVITE
    path = "accept-invite" if invite else "reset-password"
    link = f"{_base_url(member)}/{path}?token={raw_token}"
    name = member.label
    if invite:
        subject = "You're invited to Soteria Forge"
        lead = "You've been invited to Soteria Forge. Set your password to get started."
    else:
        subject = "Reset your Soteria Forge password"
        lead = "Someone asked to reset the password for your Soteria Forge account."
    body = (
        f"Hi {name},\n\n{lead}\n\n{link}\n\n"
        "This link works once and expires soon. If you didn't expect this email, "
        "you can ignore it and your password will stay the same.\n"
    )
    send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [member.email], fail_silently=False)


def send_sign_in_code_email(email: str, code: str, minutes: int) -> None:
    """The 6-digit code for signing in to the mobile app with a work email."""
    body = (
        f"Your Soteria Forge sign-in code is {code}\n\n"
        f"Type it in the app to sign in. It works once and expires in {minutes} minutes.\n\n"
        "If you didn't ask for this, you can ignore this email. Nobody can sign in "
        "without the code.\n"
    )
    send_mail(
        f"{code} is your Soteria Forge sign-in code",
        body,
        settings.DEFAULT_FROM_EMAIL,
        [email],
        fail_silently=False,
    )


def send_use_password_email(email: str) -> None:
    """Sent instead of a code when the only accounts for an email are staff accounts."""
    body = (
        "Someone asked for a Soteria Forge sign-in code for this email.\n\n"
        "Your account is a staff account, which signs in with your password (and "
        "authenticator app) on the admin site, not with an emailed code.\n\n"
        "If you didn't ask for this, you can ignore this email.\n"
    )
    send_mail(
        "Sign in to Soteria Forge with your password",
        body,
        settings.DEFAULT_FROM_EMAIL,
        [email],
        fail_silently=False,
    )


def send_use_company_sign_in_email(email: str) -> None:
    """Sent instead of a code when the organization requires its company sign-in."""
    body = (
        "Someone asked for a Soteria Forge sign-in code for this email.\n\n"
        "Your organization signs in to Soteria Forge with its company account "
        "(Microsoft, Google or similar). Open your organization's Soteria Forge page "
        "and choose the company sign-in button.\n\n"
        "If you didn't ask for this, you can ignore this email.\n"
    )
    send_mail(
        "Sign in to Soteria Forge with your company account",
        body,
        settings.DEFAULT_FROM_EMAIL,
        [email],
        fail_silently=False,
    )
