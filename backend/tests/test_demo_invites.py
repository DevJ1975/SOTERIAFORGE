"""Superadmin invites to any tenant, demo testers, and the demo tenant's Reset button."""

from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import call_command
from django.db import DatabaseError, connection, transaction
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Member, Role
from apps.accounts.tokens import issue_access
from apps.audit.models import AuditEntry
from apps.builder import deck as rules
from apps.gamification.models import XpEvent
from apps.learning.models import Course, Enrollment, LessonProgress, PublishStatus
from apps.practical.models import PracticalEvaluation
from apps.tenants.models import Tenant
from conftest import client_for, make_member

pytestmark = pytest.mark.django_db

PASSWORD = "correct horse battery staple"


@pytest.fixture
def root(db):
    return Member.objects.create(email="root@example.com", role=Role.SUPERADMIN)


@pytest.fixture
def boss(root):
    return client_for(issue_access(root))


@pytest.fixture
def demo_tenant(db):
    return Tenant.objects.create(id="demo", name="Granite Peak", status="active", plan="demo")


def accept(link: str, password: str = PASSWORD):
    token = link.split("token=", 1)[1]
    return APIClient().post(
        "/api/auth/password-reset/confirm", {"token": token, "password": password}, format="json"
    )


def login(email: str, tenant: str, password: str = PASSWORD):
    return APIClient().post(
        "/api/auth/login",
        {"email": email, "password": password, "tenant": tenant},
        format="json",
    )


# --- invites -------------------------------------------------------------------------
def test_superadmin_invites_anyone_to_any_tenant_with_a_link(boss, lakewood, settings):
    settings.MAILERS = {"default": {"BACKEND": "django.core.mail.backends.console.EmailBackend"}}
    res = boss.post(
        "/api/tenants/lakewood/invites",
        {"email": "Pat@Example.com", "displayName": "Pat", "role": "instructor"},
        format="json",
    )
    assert res.status_code == 201, res.content
    body = res.json()
    assert body["member"]["role"] == "instructor" and body["member"]["status"] == "invited"
    assert "/accept-invite?token=" in body["inviteLink"]
    assert body["signInUrl"] == "https://lakewood.admin.soteriaforge.com/login"
    # Email only goes to the log: no mail host yet, so the link is the way in.
    assert body["email"] == "not_configured"
    assert res["Cache-Control"] == "no-store"

    assert accept(body["inviteLink"]).status_code == 204
    pat = Member.objects.get(email="pat@example.com")
    assert pat.status == "active" and pat.tenant_id == "lakewood"
    assert login("pat@example.com", "lakewood").status_code == 200

    listing = boss.get("/api/tenants/lakewood/invites").json()
    assert listing["isDemo"] is False and "demo_tester" not in listing["roles"]
    assert listing["invites"] == []  # accepted, so no longer waiting
    assert AuditEntry.objects.filter(action="member.invited", target_id=str(pat.pk)).exists()


def test_email_goes_out_when_a_mail_host_is_set_up(boss, lakewood, settings, mailoutbox):
    settings.MAILERS = {"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}}
    res = boss.post(
        "/api/tenants/lakewood/invites",
        {"email": "lee@example.com", "role": "learner"},
        format="json",
    )
    assert res.json()["email"] == "sent"
    assert len(mailoutbox) == 1 and res.json()["inviteLink"] in mailoutbox[0].body
    assert res.json()["signInUrl"] == "https://lakewood.soteriaforge.com/login"

    quiet = boss.post(
        "/api/tenants/lakewood/invites",
        {"email": "sam@example.com", "role": "learner", "sendEmail": False},
        format="json",
    )
    assert quiet.json()["email"] == "skipped" and len(mailoutbox) == 1


def test_new_link_and_taking_an_invite_back(boss, lakewood):
    first = boss.post(
        "/api/tenants/lakewood/invites", {"email": "kim@example.com", "role": "learner"}
    ).json()
    again = boss.post(
        "/api/tenants/lakewood/invites", {"email": "kim@example.com", "role": "learner"}
    )
    assert again.status_code == 400 and "New link" in str(again.json())

    member_id = first["member"]["id"]
    fresh = boss.post(f"/api/tenants/lakewood/invites/{member_id}/link").json()
    assert fresh["inviteLink"] != first["inviteLink"]
    assert accept(first["inviteLink"]).status_code == 400  # the old link stopped working

    assert boss.delete(f"/api/tenants/lakewood/invites/{member_id}").status_code == 204
    assert accept(fresh["inviteLink"]).status_code == 400
    assert not Member.objects.filter(email="kim@example.com", status="invited").exists()


def test_only_superadmins_use_the_console_invites(lakewood):
    admin = make_member(lakewood, "admin", Role.TENANT_ADMIN)
    client = client_for(issue_access(admin), "lakewood")
    res = client.post(
        "/api/tenants/lakewood/invites", {"email": "x@example.com", "role": "learner"}
    )
    assert res.status_code == 403
    assert client.post("/api/tenants/lakewood/demo-reset", {"confirm": "lakewood"}).status_code == (
        403
    )


# --- demo testers --------------------------------------------------------------------
def test_demo_tester_only_for_a_demo_tenant(boss, lakewood, demo_tenant):
    res = boss.post(
        "/api/tenants/lakewood/invites", {"email": "p@example.com", "role": "demo_tester"}
    )
    assert res.status_code == 400 and "demo tenant" in str(res.json())

    res = boss.post(
        "/api/tenants/demo/invites",
        {"email": "prospect@example.com", "role": "demo_tester", "accessDays": 7},
        format="json",
    )
    assert res.status_code == 201, res.content
    member = res.json()["member"]
    assert member["role"] == "tenant_admin" and member["demoTester"] is True
    expires = Member.objects.get(pk=member["id"]).access_expires_at
    assert timedelta(days=6) < expires - timezone.now() <= timedelta(days=7)
    assert "demo_tester" in boss.get("/api/tenants/demo/invites").json()["roles"]


def test_demo_tester_looks_around_but_cannot_change_people(boss, demo_tenant, settings):
    link = boss.post(
        "/api/tenants/demo/invites", {"email": "prospect@example.com", "role": "demo_tester"}
    ).json()["inviteLink"]
    assert accept(link).status_code == 204
    settings.MFA_ENFORCED = True  # admins need an authenticator app; demo testers don't
    res = login("prospect@example.com", "demo")
    assert res.status_code == 200, res.content
    tester = Member.objects.get(email="prospect@example.com")
    client = client_for(issue_access(tester), "demo")
    me = client.get("/api/me").json()
    assert me["mfa"]["required"] is False and me["member"]["demoTester"] is True
    assert client.get("/api/members").status_code == 200  # can look

    dana = make_member(demo_tenant, "dana", Role.TENANT_ADMIN)
    blocked = [
        client.post("/api/members/invite", {"email": "n@example.com", "role": "learner"}),
        client.patch(f"/api/members/{dana.pk}/role", {"role": "learner"}, format="json"),
        client.patch(f"/api/members/{dana.pk}/status", {"status": "deactivated"}, format="json"),
        client.post("/api/members/pin", {"displayName": "Field Worker"}, format="json"),
        client.get(f"/api/members/{dana.pk}/export"),
    ]
    assert [r.status_code for r in blocked] == [403] * 5
    assert "can't add, change or remove people" in str(blocked[0].json())


def test_demo_tester_access_ends(boss, demo_tenant):
    body = boss.post(
        "/api/tenants/demo/invites", {"email": "late@example.com", "role": "demo_tester"}
    ).json()
    accept(body["inviteLink"])
    tester = Member.objects.get(email="late@example.com")
    token = issue_access(tester)
    Member.objects.filter(pk=tester.pk).update(access_expires_at=timezone.now())
    assert login("late@example.com", "demo").status_code == 401
    assert client_for(token, "demo").get("/api/me").status_code in (401, 403)

    # Ending access early from the console.
    other = boss.post(
        "/api/tenants/demo/invites", {"email": "early@example.com", "role": "demo_tester"}
    ).json()
    accept(other["inviteLink"])
    assert boss.delete(f"/api/tenants/demo/invites/{other['member']['id']}").status_code == 204
    assert login("early@example.com", "demo").status_code == 401


def test_a_customer_tenant_cannot_be_turned_into_a_demo(boss, lakewood):
    res = boss.patch("/api/tenants/lakewood", {"plan": "demo"}, format="json")
    assert res.status_code == 400
    assert boss.post("/api/tenants", {"id": "fake", "name": "F", "plan": "demo"}).status_code == 400
    assert Tenant.objects.get(pk="lakewood").plan != "demo"


# --- the database carve-out ----------------------------------------------------------
def test_write_once_history_stays_write_once_outside_demos(lakewood, demo_tenant):
    learner = make_member(lakewood, "learner")
    XpEvent.objects.create(
        tenant=lakewood, member=learner, amount=5, source="lesson", source_id="x"
    )
    with (
        pytest.raises(DatabaseError, match="not a demo tenant"),
        transaction.atomic(),
        connection.cursor() as cur,
    ):
        cur.execute("SELECT forge_demo_purge(%s)", ["lakewood"])
    # Setting the purge flag by hand doesn't open a customer's history either.
    with pytest.raises(DatabaseError), transaction.atomic(), connection.cursor() as cur:
        cur.execute("SELECT set_config('forge.demo_purge', 'lakewood', true)")
        cur.execute("DELETE FROM gamification_xpevent WHERE tenant_id = 'lakewood'")
    # Updates stay blocked even for a demo tenant.
    tester = make_member(demo_tenant, "t")
    XpEvent.objects.create(
        tenant=demo_tenant, member=tester, amount=5, source="lesson", source_id="y"
    )
    with pytest.raises(DatabaseError), transaction.atomic(), connection.cursor() as cur:
        cur.execute("SELECT set_config('forge.demo_purge', 'demo', true)")
        cur.execute("UPDATE gamification_xpevent SET amount = 1 WHERE tenant_id = 'demo'")
    with connection.cursor() as cur:
        cur.execute("SELECT forge_demo_purge(%s)", ["demo"])
        assert cur.fetchone()[0] == [1, 0]
    assert XpEvent.objects.filter(tenant=lakewood).count() == 1


# --- reset ---------------------------------------------------------------------------
needs_deck = pytest.mark.skipif(rules.forge_deck is None, reason="forge_deck wheel not installed")


@pytest.fixture
def seeded(tmp_path, settings):
    settings.DEBUG = True
    settings.STANDARDS_LOCAL_ROOT = str(tmp_path / "bucket")
    out = StringIO()
    call_command(
        "seed_showcase",
        "--tenant",
        "demo",
        "--au-url",
        "https://games.example.test/forklift/index.html",
        "--skip-classroom",
        stdout=out,
    )
    return out.getvalue()


def _snapshot(tenant_id="demo"):
    return {
        "xp": XpEvent.objects.filter(tenant_id=tenant_id).count(),
        "progress": LessonProgress.objects.filter(tenant_id=tenant_id).count(),
        "practicals": PracticalEvaluation.objects.filter(tenant_id=tenant_id).count(),
        "enrollments": Enrollment.objects.filter(tenant_id=tenant_id).count(),
    }


@needs_deck
def test_reset_puts_the_demo_story_back(seeded, boss, lakewood):
    tenant = Tenant.objects.get(pk="demo")
    before = _snapshot()
    dana_password = seeded.split("dana.whitfield@granitepeak.example")[1].split("password:")[1]
    dana_password = dana_password.split()[0]

    # A busy demo: Alex finishes the forklift course, someone changes Alex's password,
    # renames the company, adds a person, builds a course; a prospect tries it too.
    alex = Member.objects.get(email="alex.rivera@granitepeak.example")
    forklift = Enrollment.objects.get(member=alex, course__title="Forklift Operator: Demo")
    alex_lessons = LessonProgress.objects.filter(enrollment=forklift).count()
    from apps.learning.models import Lesson

    for lesson in Lesson.objects.filter(module__course=forklift.course):
        LessonProgress.objects.get_or_create(
            enrollment=forklift,
            lesson=lesson,
            defaults={"tenant": tenant, "completed_at": timezone.now()},
        )
        XpEvent.objects.get_or_create(
            tenant=tenant,
            member=alex,
            source="lesson",
            source_id=f"demo-{lesson.pk}",
            defaults={"amount": 10},
        )
    alex_hash = alex.password
    alex.set_password("someone-changed-it")
    alex.save()
    Tenant.objects.filter(pk="demo").update(name="Prospect Inc", modules=["courses"])
    dana = Member.objects.get(email="dana.whitfield@granitepeak.example")
    extra = make_member(tenant, "newhire")
    Course.objects.create(tenant=tenant, title="Prospect's course", created_by=dana)
    tester_body = boss.post(
        "/api/tenants/demo/invites", {"email": "prospect@example.com", "role": "demo_tester"}
    ).json()
    customer = make_member(lakewood, "customer")
    XpEvent.objects.create(
        tenant=lakewood, member=customer, amount=7, source="lesson", source_id="c"
    )

    wrong = boss.post("/api/tenants/demo/demo-reset", {"confirm": "nope"}, format="json")
    assert wrong.status_code == 400
    res = boss.post("/api/tenants/demo/demo-reset", {"confirm": "demo"}, format="json")
    assert res.status_code == 200, res.content
    summary = res.json()
    assert summary["passwordsRestored"] == 1 and summary["hiddenCourses"] == 1
    assert summary["peopleRemoved"] + summary["peopleDeactivated"] == 1

    tenant.refresh_from_db()
    assert tenant.name == "Granite Peak Distribution" and len(tenant.modules) > 1
    assert _snapshot() == before
    forklift = Enrollment.objects.get(member=alex, course__title="Forklift Operator: Demo")
    assert LessonProgress.objects.filter(enrollment=forklift).count() == alex_lessons
    alex.refresh_from_db()
    assert alex.password == alex_hash  # the sign-in sheet works again
    assert login("dana.whitfield@granitepeak.example", "demo", dana_password).status_code == 200
    assert not Member.objects.filter(pk=extra.pk, status="active").exists()
    assert Course.objects.get(title="Prospect's course").status == PublishStatus.ARCHIVED
    tester = Member.objects.get(pk=tester_body["member"]["id"])
    assert tester.demo_tester and tester.status == "invited"  # kept by default
    assert XpEvent.objects.filter(tenant=lakewood).count() == 1  # customers untouched
    assert AuditEntry.objects.filter(action="tenant.demo.reset", tenant=tenant).exists()
    assert boss.get("/api/tenants/demo/invites").json()["lastResetAt"]

    # A second reset (without testers) is just as clean.
    res = boss.post(
        "/api/tenants/demo/demo-reset", {"confirm": "demo", "keepTesters": False}, format="json"
    )
    assert res.status_code == 200 and _snapshot() == before
    assert not Member.objects.filter(pk=tester.pk, status__in=["active", "invited"]).exists()


@needs_deck
def test_reset_refuses_a_customer_tenant(boss, lakewood):
    res = boss.post("/api/tenants/lakewood/demo-reset", {"confirm": "lakewood"}, format="json")
    assert res.status_code == 400 and "demo tenant" in str(res.json())
