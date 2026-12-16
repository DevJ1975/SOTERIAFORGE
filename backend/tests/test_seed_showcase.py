"""seed_showcase: the sales demo tenant, safe to run in production."""

from io import StringIO

import pytest
from django.core.management import CommandError, call_command

from apps.accounts.models import Member, Role
from apps.accounts.tokens import issue_access
from apps.assessments.models import QuizAttempt
from apps.builder import deck as rules
from apps.learning.models import Course, Enrollment
from apps.practical.models import PracticalEvaluation
from apps.tenants import showcase
from apps.tenants.models import Tenant
from apps.workforce.models import MatrixSettings, NotifyPolicy, TrainingAssignment
from conftest import client_for, make_member

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.skipif(rules.forge_deck is None, reason="forge_deck wheel not installed"),
]

AU = "https://games.example.test/forklift/1.5.5/index.html"


@pytest.fixture
def bucket(tmp_path, settings):
    settings.DEBUG = True
    settings.STANDARDS_LOCAL_ROOT = str(tmp_path / "bucket")


def seed(*extra) -> str:
    out = StringIO()
    call_command(
        "seed_showcase", "--tenant", "demo", "--au-url", AU, "--skip-classroom", *extra, stdout=out
    )
    return out.getvalue()


def test_builds_a_demo_tenant_with_history(bucket):
    out = seed()

    tenant = Tenant.objects.get(pk="demo")
    assert tenant.plan == "demo" and tenant.name == showcase.COMPANY
    people = Member.objects.filter(tenant=tenant)
    assert people.count() == len(showcase.STAFF) + len(showcase.LEARNERS)
    assert all(m.email.endswith("@granitepeak.example") or m.username for m in people)
    assert people.filter(role=Role.TENANT_ADMIN).count() == 1
    assert people.exclude(avatar="").count() >= 12

    settings = MatrixSettings.objects.get(tenant=tenant)
    assert not settings.notify_employee and not settings.admin_digest
    assert settings.notify_supervisor == NotifyPolicy.NEVER

    titles = set(Course.objects.filter(tenant=tenant).values_list("title", flat=True))
    assert {"Forklift Operator: Demo", "Lockout/Tagout Awareness"} <= titles
    assert TrainingAssignment.objects.filter(tenant=tenant).count() > 20

    alex = Member.objects.get(email="alex.rivera@granitepeak.example")
    forklift = Enrollment.objects.get(member=alex, course__title="Forklift Operator: Demo")
    assert 0 < forklift.progress_pct < 100
    jordan = Member.objects.get(email="jordan.lee@granitepeak.example")
    assert not Enrollment.objects.filter(member=jordan, progress_pct__gt=0).exists()
    # A failed attempt and then a pass, graded by the real grader.
    omar = QuizAttempt.objects.filter(enrollment__member__email="omar.haddad@granitepeak.example")
    assert [
        a.passed for a in omar.filter(quiz__title__icontains="forklift").order_by("number")
    ] == [
        False,
        True,
    ]
    assert PracticalEvaluation.objects.filter(tenant=tenant, result="needs_practice").count() == 1

    # Logins are printed once, each with its own password.
    assert "dana.whitfield@granitepeak.example" in out and "PIN:" in out
    admin = Member.objects.get(email="dana.whitfield@granitepeak.example")
    secret = out.split("dana.whitfield@granitepeak.example")[1].split("password:")[1].split()[0]
    assert admin.check_password(secret)

    # A rerun changes nothing and prints no passwords.
    attempts = QuizAttempt.objects.filter(tenant=tenant).count()
    again = seed()
    assert "Passwords unchanged" in again
    assert QuizAttempt.objects.filter(tenant=tenant).count() == attempts
    assert admin.check_password(secret)

    # The admin's compliance report and matrix work on the seeded data.
    client = client_for(issue_access(admin), "demo")
    assert client.get("/api/reports/client").status_code == 200
    assert client.get("/api/workforce/matrix").status_code == 200


def test_reset_passwords_issues_new_ones(bucket, tmp_path):
    seed()
    admin = Member.objects.get(email="dana.whitfield@granitepeak.example")
    sheet = tmp_path / "logins.csv"
    out = seed("--reset-passwords", "--logins-csv", str(sheet))
    rows = sheet.read_text(encoding="utf-8").splitlines()
    assert len(rows) == 1 + len(showcase.STAFF) + len(showcase.LEARNERS)
    assert any("demo.admin." in row and "Dana Whitfield" in row for row in rows)
    assert any("login?mode=pin" in row and "tj.wallace" in row for row in rows)
    secret = out.split("dana.whitfield@granitepeak.example")[1].split("password:")[1].split()[0]
    admin.refresh_from_db()
    assert admin.check_password(secret)


def test_refuses_a_real_tenant(bucket, lakewood):
    with pytest.raises(CommandError, match="isn't a demo tenant"):
        call_command("seed_showcase", "--tenant", "lakewood", "--skip-classroom", stdout=StringIO())
    assert not Member.objects.filter(tenant=lakewood).exists()


def test_platform_totals_leave_demo_tenants_out(bucket, lakewood):
    seed()
    make_member(lakewood, "real")
    root = Member.objects.create(email="root@example.com", role=Role.SUPERADMIN)
    body = client_for(issue_access(root)).get("/api/platform/analytics").json()
    rows = {row["tenantId"]: row for row in body["tenants"]}
    assert rows["demo"]["members"] > 10  # listed...
    real = [row for row in rows.values() if row["plan"] != "demo"]
    assert body["totals"]["tenants"] == len(real) == len(rows) - 1  # ...but not counted
    assert body["totals"]["members"] == sum(row["members"] for row in real)
