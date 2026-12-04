"""Organization tools for tenant admins: settings and branding, members, the audit log.

Writes go through the same services and serializers as the admin REST API
(`apps.accounts.services`, `apps.tenants.admin_views`), so the rules, invite email,
session revocation and audit entries match the admin app.
"""

from typing import Annotated, Literal

from django.db import transaction
from mcp.server.mcpserver import MCPServer
from pydantic import Field

from apps.accounts import services
from apps.accounts.admin_views import InviteSerializer
from apps.accounts.models import Member, Role
from apps.accounts.serializers import RoleChangeSerializer
from apps.audit.models import AuditEntry
from apps.tenants.admin_views import BrandingSerializer, set_branding
from apps.tenants.models import Tenant

from ..principal import ADMIN_ROLES, Principal, run
from .common import READ, REMOVE, WRITE, checked, given, one

TenantRole = Literal[tuple(r for r in Role.values if r != Role.SUPERADMIN)]  # type: ignore[valid-type]
MemberId = Annotated[str, Field(max_length=64, description="Member id from forge_list_members.")]
Url = Annotated[str, Field(max_length=2048, description='https:// only; "" clears it.')]


def _admin(p: Principal) -> Tenant:
    return p.require_role(ADMIN_ROLES, "administer this organization")


def _member(m: Member) -> dict:
    return {
        "id": str(m.id),
        "email": m.email,
        "username": m.username,
        "displayName": m.display_name,
        "role": m.role,
        "status": m.status,
    }


def _target(tenant: Tenant, member_id: str) -> Member:
    """A member of `tenant`, locked; the error doesn't say whether the id exists elsewhere."""
    return one(Member.objects.select_for_update(), "member", pk=member_id, tenant=tenant)


def register(server: MCPServer) -> None:
    @server.tool(annotations=READ, description="Your organization's settings and branding.")
    async def forge_get_organization() -> dict:
        def go(p: Principal):
            t = _admin(p)
            return {
                "id": t.id,
                "name": t.name,
                "status": t.status,
                "plan": t.plan,
                "customDomain": t.custom_domain,
                "branding": t.branding,
                "memberCount": Member.objects.filter(tenant=t).count(),
            }

        return await run(go)

    @server.tool(
        annotations=WRITE,
        description="Change your organization's branding. Fields you don't pass stay as they "
        'are; pass "" to clear one. `colors` maps CSS tokens (e.g. "--assurance-primary") to '
        'values (e.g. "#DC481B") and is merged into the current colors; a token set to "" is '
        "removed. Learners see the change on their next page load.",
    )
    async def forge_update_organization(
        logo_url: Url | None = None,
        favicon_url: Url | None = None,
        font_family: Annotated[str, Field(max_length=200)] | None = None,
        email_from_name: Annotated[str, Field(max_length=100)] | None = None,
        colors: dict[str, str] | None = None,
    ) -> dict:
        changes = given(
            logoUrl=logo_url,
            faviconUrl=favicon_url,
            fontFamily=font_family,
            emailFromName=email_from_name,
        )

        def go(p: Principal):
            tenant = Tenant.objects.select_for_update().get(pk=_admin(p).pk)
            current = dict(tenant.branding or {})
            merged = {**current, **changes}
            merged["colors"] = {
                name: value
                for name, value in {**(current.get("colors") or {}), **(colors or {})}.items()
                if value != ""
            }
            # Same validation and audit entry as PUT /api/tenants/<id>/branding.
            set_branding(p.member, tenant, checked(BrandingSerializer(data=merged)))
            return {"id": tenant.id, "name": tenant.name, "branding": tenant.branding}

        return await run(go)

    @server.tool(annotations=READ, description="Members of your organization, optionally filtered.")
    async def forge_list_members(
        role: TenantRole | None = None,
        status: Literal["invited", "active", "deactivated"] | None = None,
        search: Annotated[str, Field(max_length=100)] = "",
    ) -> dict:
        def go(p: Principal):
            members = Member.objects.filter(tenant=_admin(p))
            if role:
                members = members.filter(role=role)
            if status:
                members = members.filter(status=status)
            if search:
                members = members.filter(email__icontains=search) | members.filter(
                    display_name__icontains=search
                )
            return {"members": [_member(m) for m in members[:500]]}

        return await run(go)

    @server.tool(
        annotations=WRITE,
        description="Invite someone to your organization by email with a role. Forge emails "
        "them a single-use link to set their password; they show as invited until they do.",
    )
    async def forge_invite_member(
        email: Annotated[str, Field(max_length=254)],
        role: TenantRole,
        display_name: Annotated[str, Field(max_length=200)] = "",
    ) -> dict:
        def go(p: Principal):
            tenant = _admin(p)
            body = checked(
                InviteSerializer(data={"email": email, "role": role, "displayName": display_name})
            )
            member, raw = services.invite(
                p.member,
                tenant,
                email=body["email"],
                role=body["role"],
                display_name=body.get("displayName", ""),
            )
            # The link is a credential: it goes only to the invitee's inbox, never back
            # through the assistant, and only once the invite is committed.
            transaction.on_commit(lambda: services.send_invite(member, raw))
            return _member(member)

        return await run(go)

    @server.tool(
        annotations=WRITE,
        description="Change a member's role. You can't change your own role, and platform "
        "admin can't be granted here.",
    )
    async def forge_set_member_role(member_id: MemberId, role: TenantRole) -> dict:
        def go(p: Principal):
            tenant = _admin(p)
            new_role = checked(RoleChangeSerializer(data={"role": role}))["role"]
            target = _target(tenant, member_id)
            return _member(services.set_role(p.member, tenant, target, new_role))

        return await run(go)

    @server.tool(
        annotations=REMOVE,
        description="Deactivate a member: they are signed out everywhere and can't sign in. "
        "You can't deactivate yourself. Reversible with forge_reactivate_member.",
    )
    async def forge_deactivate_member(member_id: MemberId) -> dict:
        def go(p: Principal):
            tenant = _admin(p)
            target = _target(tenant, member_id)
            return _member(services.set_status(p.member, tenant, target, Member.Status.DEACTIVATED))

        return await run(go)

    @server.tool(
        annotations=WRITE,
        description="Let a deactivated member sign in again. A member who never accepted "
        "their invite can't be reactivated.",
    )
    async def forge_reactivate_member(member_id: MemberId) -> dict:
        def go(p: Principal):
            tenant = _admin(p)
            target = _target(tenant, member_id)
            return _member(services.set_status(p.member, tenant, target, Member.Status.ACTIVE))

        return await run(go)

    @server.tool(annotations=READ, description="Recent audit log entries for your organization.")
    async def forge_audit_log(
        action_prefix: Annotated[
            str, Field(max_length=100, description='e.g. "member." or "learning."')
        ] = "",
        limit: Annotated[int, Field(ge=1, le=200)] = 50,
    ) -> dict:
        def go(p: Principal):
            entries = AuditEntry.objects.filter(tenant=_admin(p)).select_related("actor")
            if action_prefix:
                entries = entries.filter(action__startswith=action_prefix)
            return {
                "entries": [
                    {
                        "at": e.created_at.isoformat(),
                        "action": e.action,
                        "actor": e.actor.email or e.actor.username if e.actor else None,
                        "target": f"{e.target_type}:{e.target_id}" if e.target_type else None,
                        "details": e.details,
                    }
                    for e in entries[:limit]
                ]
            }

        return await run(go)
