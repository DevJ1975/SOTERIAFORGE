from rest_framework.permissions import BasePermission

from apps.tenants.models import Tenant
from apps.tenants.modules import blocked_module

from .models import Member, Role


def _member(request) -> Member | None:
    user = getattr(request, "user", None)
    return user if isinstance(user, Member) else None


# Served while a privileged member still has to enrol an authenticator app.
def _enrolment_path(path: str) -> bool:
    return path == "/api/me" or path.startswith("/api/auth/")


MFA_ENROLMENT_MESSAGE = "Set up two-step sign-in to continue."


class IsActiveMember(BasePermission):
    """Default for every API view: a signed-in, active member of an active tenant."""

    message = "Sign in with an active Forge account."

    def has_permission(self, request, view) -> bool:
        member = _member(request)
        if member is None or not member.is_active:
            return False
        if not _enrolment_path(request.path) and _enrolment_pending(member):
            self.message = MFA_ENROLMENT_MESSAGE
            self.code = "mfa_enrolment_required"
            return False
        if member.is_superadmin:
            return True
        tenant = getattr(request, "tenant", None)
        if tenant is None or tenant.status != Tenant.Status.ACTIVE:
            return False
        module = blocked_module(request.path, tenant.modules or [])
        if module is not None:
            self.message = f"{module.label} isn't switched on for your organization."
            return False
        return True


def _enrolment_pending(member: Member) -> bool:
    from django.conf import settings

    from apps.tenants import rls

    from . import mfa

    # Cheap checks first: most requests are learners, who never need the database here.
    if not (settings.MFA_ENFORCED and mfa.is_required(member)):
        return False
    with rls.bypass():
        return not mfa.is_enabled(member)


class HasTenantRole(BasePermission):
    """Requires an acting tenant and one of `view.tenant_roles` there (superadmins pass)."""

    message = "Your role can't do this in this tenant."

    def has_permission(self, request, view) -> bool:
        member = _member(request)
        if member is None or getattr(request, "tenant", None) is None:
            return False
        roles = getattr(view, "tenant_roles", ())
        return member.is_superadmin or member.role in roles


TENANT_STAFF = (Role.TENANT_ADMIN, Role.INSTRUCTOR)

# Who may create and run a Forge Engage live class (superadmins pass HasTenantRole
# on their own). Jay's rule, 2026-12-16: a class is run by a trainer, so a tenant
# admin who teaches gets the Instructor role for it. Admins keep read access to
# attendance and can still author the hazard boards and game sets a class plays.
ENGAGE_HOSTS = (Role.INSTRUCTOR,)
