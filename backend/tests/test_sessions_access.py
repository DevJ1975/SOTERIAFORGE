"""Session limits, sign-out-everywhere and access reviews (SOC 2 CC6.1-CC6.3)."""

from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts import mfa, tokens
from apps.accounts.models import Member, RefreshToken, Role
from apps.accounts.tokens import issue_access
from apps.audit.models import AuditEntry, record
from conftest import client_for, make_member

PASSWORD = "correct horse battery staple"


def with_password(member: Member) -> Member:
    member.set_password(PASSWORD)
    member.save()
    return member


@pytest.fixture
def superadmin(db):
    return Member.objects.create(tenant=None, email="root@example.com", role=Role.SUPERADMIN)


def test_admins_get_shorter_sessions_than_learners(acme, settings):
    learner = make_member(acme, "ada")
    admin = make_member(acme, "boss", role=Role.TENANT_ADMIN)
    tokens.issue_refresh(learner)
    tokens.issue_refresh(admin)
    now = timezone.now()
    learner_left = RefreshToken.objects.get(member=learner).expires_at - now
    admin_left = RefreshToken.objects.get(member=admin).expires_at - now
    assert admin_left <= timedelta(seconds=settings.AUTH_PRIVILEGED_REFRESH_TTL)
    assert learner_left > timedelta(days=13)


def test_refresh_cookie_follows_the_role(acme, settings):
    with_password(make_member(acme, "boss", role=Role.TENANT_ADMIN))
    res = APIClient().post(
        "/api/auth/login",
        {"email": "boss@example.com", "password": PASSWORD, "tenant": "acme"},
        format="json",
    )
    assert int(res.cookies["forge_refresh"]["max-age"]) == settings.AUTH_PRIVILEGED_REFRESH_TTL


def test_sessions_end_at_the_absolute_limit(acme, settings):
    learner = make_member(acme, "ada")
    long_ago = timezone.now() - timedelta(seconds=settings.AUTH_SESSION_MAX_AGE + 60)
    raw = tokens.issue_refresh(learner, started_at=long_ago)
    assert tokens.rotate_refresh(raw) is None


def test_refresh_keeps_the_original_sign_in_time(acme):
    learner = make_member(acme, "ada")
    started = timezone.now() - timedelta(days=2)
    raw = tokens.issue_refresh(learner, started_at=started)
    _, fresh = tokens.rotate_refresh(raw)
    newest = RefreshToken.objects.filter(member=learner).order_by("-created_at").first()
    assert newest.session_started_at == started


def test_sign_out_everywhere(acme):
    learner = with_password(make_member(acme, "ada"))
    other = APIClient()
    other.post(
        "/api/auth/login",
        {"email": "ada@example.com", "password": PASSWORD, "tenant": "acme"},
        format="json",
    )
    res = client_for(issue_access(learner), tenant="acme").post("/api/auth/sessions/revoke")
    assert res.status_code == 200 and res.data["access"]
    refreshed = other.post("/api/auth/refresh", {}, format="json", HTTP_X_FORGE_CLIENT="web")
    assert refreshed.status_code == 401
    assert AuditEntry.objects.filter(action="auth.sessions.revoked").exists()


def test_sign_out_everywhere_from_the_app_returns_the_refresh_token(acme):
    learner = make_member(acme, "ada")
    api = client_for(issue_access(learner), tenant="acme")
    assert "refresh" not in api.post("/api/auth/sessions/revoke").data
    res = api.post("/api/auth/sessions/revoke", {"client": "mobile"}, format="json")
    assert res.status_code == 200 and res.data["refresh"]


def test_tenant_admin_reviews_their_staff(acme, lakewood):
    admin = make_member(acme, "boss", role=Role.TENANT_ADMIN)
    instructor = make_member(acme, "ivy", role=Role.INSTRUCTOR)
    make_member(acme, "ada")  # learners aren't reviewed
    make_member(lakewood, "zed", role=Role.TENANT_ADMIN)
    secret = mfa.begin_setup(admin)
    mfa.confirm_setup(admin, mfa.code_at(secret, mfa.current_step()))
    record(action="auth.login", actor=instructor, tenant=acme, target=instructor)

    api = client_for(issue_access(admin), tenant="acme")
    res = api.get("/api/access-review")
    assert res.status_code == 200
    rows = {r["email"]: r for r in res.data["members"]}
    assert set(rows) == {"boss@example.com", "ivy@example.com"}
    assert rows["boss@example.com"]["mfa"] is True and rows["ivy@example.com"]["mfa"] is False
    assert rows["ivy@example.com"]["lastSignIn"] is not None
    assert res.data["lastReview"] is None

    signed = api.post("/api/access-review/sign-off", {"notes": "Removed nobody"}, format="json")
    assert signed.status_code == 200
    assert signed.data["lastReview"]["notes"] == "Removed nobody"
    entry = AuditEntry.objects.get(action="access_review.completed")
    assert entry.tenant_id == "acme" and entry.details["members"] == 2
    assert entry.details["without_mfa"] == 1

    csv_body = api.get("/api/access-review/export").content.decode()
    assert csv_body.startswith("tenant,email") and "ivy@example.com" in csv_body


def test_superadmin_reviews_the_platform(superadmin, acme):
    make_member(acme, "boss", role=Role.TENANT_ADMIN)
    res = client_for(issue_access(superadmin)).get("/api/access-review")
    emails = {r["email"] for r in res.data["members"]}
    assert {"root@example.com", "boss@example.com"} <= emails


def test_learners_and_instructors_cannot_review(acme):
    for role in (Role.LEARNER, Role.INSTRUCTOR):
        member = make_member(acme, f"x-{role}", role=role)
        assert (
            client_for(issue_access(member), tenant="acme").get("/api/access-review").status_code
            == 403
        )


def test_management_command_prints_csv(acme, capsys):
    make_member(acme, "boss", role=Role.TENANT_ADMIN)
    call_command("access_review", "--tenant", "acme")
    out = capsys.readouterr().out
    assert out.splitlines()[0].startswith("tenant,email") and "boss@example.com" in out
