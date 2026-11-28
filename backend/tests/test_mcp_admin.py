"""Organization admin tools through the real MCP endpoint."""

import pytest
from django.core import mail

from apps.accounts.models import Member, OneTimeToken, RefreshToken, Role
from apps.accounts.tokens import issue_refresh
from apps.audit.models import AuditEntry
from conftest import make_member
from tests.mcp_harness import call, data, error, list_tools, oauth_token

pytestmark = pytest.mark.django_db

WRITE_TOOLS = {
    "forge_update_organization",
    "forge_invite_member",
    "forge_set_member_role",
    "forge_deactivate_member",
    "forge_reactivate_member",
}


@pytest.fixture
def admin(lakewood):
    return make_member(lakewood, "dana", Role.TENANT_ADMIN)


@pytest.fixture
def token(admin, lakewood):
    return oauth_token(admin, lakewood)


def test_write_tools_are_listed(token):
    assert set(list_tools(token)) >= WRITE_TOOLS


def test_invite_emails_a_link_then_role_can_change(
    token, lakewood, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        invited = data(
            call(
                token,
                "forge_invite_member",
                email="New.Hire@Example.com",
                role="learner",
                display_name="New Hire",
            )
        )
    assert invited["status"] == "invited"
    assert invited["email"] == "new.hire@example.com"
    # The link goes to the invitee only, never back through the assistant.
    assert "token" not in str(invited)
    assert len(mail.outbox) == 1 and mail.outbox[0].to == ["new.hire@example.com"]
    assert "/accept-invite?token=" in mail.outbox[0].body
    member = Member.objects.get(pk=invited["id"])
    assert member.tenant_id == "lakewood"
    assert OneTimeToken.objects.filter(member=member, purpose="invite").exists()
    assert AuditEntry.objects.filter(action="member.invited", target_id=invited["id"]).exists()

    changed = data(call(token, "forge_set_member_role", member_id=invited["id"], role="instructor"))
    assert changed["role"] == "instructor"
    entry = AuditEntry.objects.get(action="member.role.set")
    assert entry.details == {"old": "learner", "new": "instructor"}

    assert "already has an account" in error(
        call(token, "forge_invite_member", email="new.hire@example.com", role="learner")
    )


def test_invite_validates_email_and_role(token):
    assert "email" in error(call(token, "forge_invite_member", email="nope", role="learner"))
    assert error(call(token, "forge_invite_member", email="x@example.com", role="superadmin"))
    assert not Member.objects.filter(email="x@example.com").exists()


def test_cant_change_own_role_or_grant_superadmin(token, admin, lakewood):
    assert "own role" in error(
        call(token, "forge_set_member_role", member_id=str(admin.id), role="learner")
    )
    lee = make_member(lakewood, "lee")
    assert error(call(token, "forge_set_member_role", member_id=str(lee.id), role="superadmin"))
    lee.refresh_from_db()
    assert lee.role == Role.LEARNER


def test_deactivate_ends_sessions_and_reactivate_restores(token, lakewood):
    lee = make_member(lakewood, "lee", password="x")
    issue_refresh(lee)
    assert data(call(token, "forge_deactivate_member", member_id=str(lee.id)))["status"] == (
        "deactivated"
    )
    lee.refresh_from_db()
    assert lee.status == Member.Status.DEACTIVATED
    assert not RefreshToken.objects.filter(member=lee, revoked_at__isnull=True).exists()
    assert data(call(token, "forge_reactivate_member", member_id=str(lee.id)))["status"] == (
        "active"
    )
    assert list(
        AuditEntry.objects.filter(action="member.status.set")
        .order_by("created_at")
        .values_list("details__new", flat=True)
    ) == ["deactivated", "active"]


def test_cant_deactivate_self_or_reactivate_an_unaccepted_invite(token, admin, lakewood):
    assert "own status" in error(call(token, "forge_deactivate_member", member_id=str(admin.id)))
    pending = make_member(lakewood, "pending", status=Member.Status.INVITED)
    assert "accepted their invite" in error(
        call(token, "forge_reactivate_member", member_id=str(pending.id))
    )


def test_cant_reach_other_tenants_members(token, acme):
    wile = make_member(acme, "wile")
    for tool in ("forge_deactivate_member", "forge_reactivate_member"):
        assert "No member" in error(call(token, tool, member_id=str(wile.id)))
    assert "No member" in error(
        call(token, "forge_set_member_role", member_id=str(wile.id), role="instructor")
    )
    assert "No member" in error(call(token, "forge_deactivate_member", member_id="not-a-uuid"))
    wile.refresh_from_db()
    assert wile.status == Member.Status.ACTIVE and wile.role == Role.LEARNER


def test_branding_merges_clears_and_validates(token, lakewood):
    lakewood.branding = {
        "colors": {"--assurance-primary": "#000000", "--accent": "#111111"},
        "fontFamily": "Inter, sans-serif",
        "emailFromName": "Old",
    }
    lakewood.save()
    result = data(
        call(
            token,
            "forge_update_organization",
            colors={"--assurance-primary": "#DC481B", "--accent": ""},
            email_from_name="",
            logo_url="https://cdn.example/logo.svg",
        )
    )
    assert result["branding"] == {
        "colors": {"--assurance-primary": "#DC481B"},
        "fontFamily": "Inter, sans-serif",
        "logoUrl": "https://cdn.example/logo.svg",
    }
    for bad in (
        {"logo_url": "http://cdn.example/logo.svg"},
        {"colors": {"--x": "red; background: url(//evil)"}},
        {"colors": {"primary": "#fff"}},
        {"font_family": "x; } body { display:none"},
    ):
        assert error(call(token, "forge_update_organization", **bad)), bad
    lakewood.refresh_from_db()
    assert lakewood.branding == result["branding"]
    assert AuditEntry.objects.filter(action="tenant.branding.set").count() == 1


def test_instructors_and_learners_cant_administer(lakewood):
    lee = make_member(lakewood, "lee")
    for uid, role in (("ana", Role.INSTRUCTOR), ("marcus", Role.LEARNER)):
        token = oauth_token(make_member(lakewood, uid, role), lakewood)
        assert "can't administer" in error(call(token, "forge_list_members"))
        assert "can't administer" in error(
            call(token, "forge_invite_member", email="x@example.com", role="learner")
        )
        assert "can't administer" in error(
            call(token, "forge_deactivate_member", member_id=str(lee.id))
        )
        assert "can't administer" in error(
            call(token, "forge_update_organization", font_family="Inter")
        )
    assert not Member.objects.filter(email="x@example.com").exists()


def test_audit_log_is_tenant_scoped(token, lakewood, acme):
    data(call(token, "forge_update_organization", font_family="Inter, sans-serif"))
    other = oauth_token(make_member(acme, "wile", Role.TENANT_ADMIN), acme)
    assert [e["action"] for e in data(call(token, "forge_audit_log"))["entries"]] == [
        "tenant.branding.set"
    ]
    assert data(call(other, "forge_audit_log"))["entries"] == []
