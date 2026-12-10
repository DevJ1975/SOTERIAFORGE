"""Who must use company sign-in. Imported by the password and emailed-code sign-ins."""

from apps.accounts.models import Member, Role

SSO_REQUIRED_MESSAGE = (
    "Your organization signs in with its company account. Use the company sign-in button."
)


class SsoRequired(Exception):
    """Raised after a right password when the member must use company sign-in."""


def sso_required_for(member: Member) -> bool:
    """True when the member's tenant requires SSO and the member is covered by it.

    Tenant admins keep their password (break-glass if the provider is down or
    misconfigured), and PIN-only members (no email) are never covered.
    """
    if member.tenant_id is None or not member.email or member.role == Role.TENANT_ADMIN:
        return False
    from .models import DirectorySettings, IdentityProvider

    settings = DirectorySettings.objects.filter(tenant_id=member.tenant_id).first()
    if settings is None or not settings.sso_required:
        return False
    # Only while a provider is switched on: never lock everyone out.
    return IdentityProvider.objects.filter(tenant_id=member.tenant_id, enabled=True).exists()
