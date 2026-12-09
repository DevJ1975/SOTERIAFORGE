"""Jay's one superadmin login works in every tenant's learner and admin apps.

A superadmin's member row has no tenant, so row-level security hides it once a request
is scoped to the tenant they are visiting. These walk the learner and admin flows there
with RLS on, and check isolation for everyone else is unchanged.
"""

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import Member, Role
from apps.audit.models import AuditEntry
from conftest import client_for, make_member, sign_in
from tests.content import PASSING, build_course

pytestmark = pytest.mark.django_db

PASSWORD = "platform master passphrase"


@pytest.fixture
def root():
    member = Member.objects.create(tenant=None, email="root@example.com", role=Role.SUPERADMIN)
    member.set_password(PASSWORD)
    member.save()
    return member


def login(email, password, tenant):
    return APIClient().post(
        "/api/auth/login", {"email": email, "password": password, "tenant": tenant}, format="json"
    )


def test_signs_in_on_any_tenants_sign_in_page(root, lakewood, acme):
    for tenant in ("lakewood", "acme"):
        res = login("root@example.com", PASSWORD, tenant)
        assert res.status_code == 200, res.data
        me = client_for(res.data["access"], tenant=tenant).get("/api/me")
        assert me.status_code == 200
        assert me.data["member"]["role"] == "superadmin"
        assert me.data["tenant"]["id"] == tenant


def test_takes_a_course_as_a_learner_inside_a_tenant(root, lakewood):
    teacher = make_member(lakewood, "teacher", Role.INSTRUCTOR)
    content = build_course(lakewood, teacher)
    api = client_for(sign_in("root"), tenant="lakewood")
    assert api.post(f"/api/courses/{content.course.pk}/enroll").status_code == 201
    assert api.post(f"/api/lessons/{content.video.pk}/complete").status_code == 200
    attempt = api.post(
        f"/api/lessons/{content.exam.pk}/attempts", {"responses": PASSING}, format="json"
    )
    assert attempt.status_code == 200, attempt.content
    assert api.put("/api/me/avatar", {"preset": "hard-hat"}, format="json").status_code == 200
    assert api.delete("/api/me/avatar").status_code == 200
    root.refresh_from_db()
    assert root.avatar == ""


def test_uses_the_admin_audit_page_inside_a_tenant(root, lakewood):
    admin = make_member(lakewood, "boss", Role.TENANT_ADMIN)
    as_root = client_for(sign_in("root"), tenant="lakewood")
    assert as_root.get("/api/members").status_code == 200
    # Visiting is on the tenant's trail, and the tenant's own admin can read that trail.
    assert AuditEntry.objects.filter(
        action="superadmin.tenant.accessed", actor=root, tenant=lakewood
    ).exists()
    for client in (as_root, client_for(sign_in("boss"), tenant="lakewood")):
        page = client.get("/api/audit")
        assert page.status_code == 200, page.content
        labels = {row["actorLabel"] for row in page.json()["results"] if row["actor"]}
        assert "Platform admin" in labels
        assert client.get("/api/audit/export").status_code == 200
    assert admin.role == Role.TENANT_ADMIN


def test_platform_password_wins_over_a_same_email_tenant_account(root, lakewood):
    twin = make_member(lakewood, "root")  # a learner account under the superadmin's email
    twin.set_password("the learner account password")
    twin.save()
    as_root = login("root@example.com", PASSWORD, "lakewood")
    assert as_root.status_code == 200
    me = client_for(as_root.data["access"], tenant="lakewood").get("/api/me")
    assert me.data["member"]["role"] == "superadmin"
    as_twin = login("root@example.com", "the learner account password", "lakewood")
    me = client_for(as_twin.data["access"], tenant="lakewood").get("/api/me")
    assert me.data["member"]["role"] == "learner"
    assert login("root@example.com", "wrong", "lakewood").status_code == 401


def test_no_one_else_gets_a_master_key(root, lakewood, acme):
    boss = make_member(lakewood, "boss", Role.TENANT_ADMIN)
    boss.set_password(PASSWORD)
    boss.save()
    assert login("boss@example.com", PASSWORD, "acme").status_code == 401
    token = login("boss@example.com", PASSWORD, "lakewood").data["access"]
    assert client_for(token, tenant="acme").get("/api/me").status_code == 403
    # A tenant member who shares a non-superadmin's email gets nothing extra either.
    other = make_member(acme, "boss")
    other.set_password("acme password here")
    other.save()
    assert login("boss@example.com", "acme password here", "lakewood").status_code == 401
