"""Audit trail upgrade (SOC 2 CC7.2): request context, new events, reading and export."""

import json
import logging
from datetime import timedelta

import pytest
from django.contrib.admin.models import CHANGE, LogEntry
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts import tokens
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
def admin(acme):
    return make_member(acme, "boss", role=Role.TENANT_ADMIN)


@pytest.fixture
def superadmin(db):
    return Member.objects.create(tenant=None, email="root@example.com", role=Role.SUPERADMIN)


def test_entries_carry_ip_user_agent_and_request_id(acme):
    with_password(make_member(acme, "ada"))
    client = APIClient()
    res = client.post(
        "/api/auth/login",
        {"email": "ada@example.com", "password": PASSWORD, "tenant": "acme"},
        format="json",
        HTTP_USER_AGENT="pytest-browser/1.0",
        HTTP_X_FORWARDED_FOR="203.0.113.9",
        REMOTE_ADDR="10.0.0.1",
    )
    assert res.status_code == 200
    entry = AuditEntry.objects.get(action="auth.login")
    assert entry.ip == "203.0.113.9"  # one trusted proxy hop
    assert entry.user_agent == "pytest-browser/1.0"
    assert entry.request_id and res["X-Request-ID"] == entry.request_id


def test_a_spoofed_forwarded_for_does_not_win(acme):
    with_password(make_member(acme, "ada"))
    APIClient().post(
        "/api/auth/login",
        {"email": "ada@example.com", "password": PASSWORD, "tenant": "acme"},
        format="json",
        HTTP_X_FORWARDED_FOR="6.6.6.6, 203.0.113.9",
    )
    assert AuditEntry.objects.get(action="auth.login").ip == "203.0.113.9"


def test_committed_entries_are_copied_to_the_audit_logger(
    acme, caplog, django_capture_on_commit_callbacks
):
    with (
        caplog.at_level(logging.INFO, logger="forge.audit"),
        django_capture_on_commit_callbacks(execute=True),
    ):
        record(action="test.thing", tenant=acme, size=3)
    line = json.loads(caplog.records[-1].getMessage())
    assert line["audit"]["action"] == "test.thing" and line["audit"]["details"] == {"size": 3}


def test_logout_and_refresh_reuse_are_recorded(acme):
    with_password(make_member(acme, "ada"))
    client = APIClient()
    client.post(
        "/api/auth/login",
        {"email": "ada@example.com", "password": PASSWORD, "tenant": "acme"},
        format="json",
    )
    spent = client.cookies["forge_refresh"].value
    client.post("/api/auth/refresh", {}, format="json", HTTP_X_FORGE_CLIENT="web")
    # Past the cross-tab grace window, so this is a replay rather than a racing tab.
    RefreshToken.objects.filter(used_at__isnull=False).update(
        used_at=timezone.now() - timedelta(seconds=tokens.REUSE_GRACE_SECONDS + 1)
    )
    APIClient().post("/api/auth/refresh", {"refresh": spent}, format="json")
    assert AuditEntry.objects.filter(action="auth.refresh.reused").exists()

    _, res = None, client.post("/api/auth/logout", {}, format="json")
    assert res.status_code == 204
    # The reused token already ended the family; a fresh sign-in logs out cleanly.
    client.post(
        "/api/auth/login",
        {"email": "ada@example.com", "password": PASSWORD, "tenant": "acme"},
        format="json",
    )
    client.post("/api/auth/logout", {}, format="json")
    assert AuditEntry.objects.filter(action="auth.logout").exists()


def test_superadmin_entering_a_tenant_is_recorded_once_per_window(superadmin, acme):
    api = client_for(issue_access(superadmin), tenant="acme")
    api.get("/api/members")
    api.get("/api/members")
    entries = AuditEntry.objects.filter(action="superadmin.tenant.accessed")
    assert entries.count() == 1
    assert entries[0].tenant_id == "acme" and entries[0].actor_id == superadmin.pk


def test_django_admin_edits_are_mirrored(acme):
    staff = get_user_model().objects.create(username="ops", is_staff=True)
    LogEntry.objects.create(
        user=staff,
        content_type=ContentType.objects.get_for_model(Member),
        object_id="x",
        object_repr="someone",
        action_flag=CHANGE,
    )
    entry = AuditEntry.objects.get(action="django_admin.changed")
    assert entry.details["staff_user"] == "ops" and entry.details["object"] == "accounts.member"


def test_tenant_admin_reads_only_their_tenant(admin, acme, lakewood):
    record(action="mine.thing", tenant=acme)
    record(action="other.thing", tenant=lakewood)
    record(action="platform.thing")
    res = client_for(issue_access(admin), tenant="acme").get("/api/audit")
    assert res.status_code == 200
    actions = [e["action"] for e in res.data["results"]]
    assert "mine.thing" in actions
    assert "other.thing" not in actions and "platform.thing" not in actions


def test_filters(admin, acme):
    record(action="learning.course.created", tenant=acme)
    record(action="learning.course.assigned", tenant=acme)
    record(action="member.role.set", tenant=acme)
    api = client_for(issue_access(admin), tenant="acme")
    prefix = api.get("/api/audit", {"action": "learning."})
    assert {e["action"] for e in prefix.data["results"]} == {
        "learning.course.created",
        "learning.course.assigned",
    }
    exact = api.get("/api/audit", {"action": "member.role.set"})
    assert [e["action"] for e in exact.data["results"]] == ["member.role.set"]
    assert api.get("/api/audit", {"since": "not-a-date"}).status_code == 400


def test_instructors_and_learners_cannot_read_it(acme):
    for role in (Role.INSTRUCTOR, Role.LEARNER):
        member = make_member(acme, f"m-{role}", role=role)
        res = client_for(issue_access(member), tenant="acme").get("/api/audit")
        assert res.status_code == 403


def test_superadmin_reads_platform_scope(superadmin, acme):
    record(action="platform.thing")
    record(action="tenant.thing", tenant=acme)
    api = client_for(issue_access(superadmin))
    platform = api.get("/api/audit", {"scope": "platform"})
    assert [e["action"] for e in platform.data["results"]] == ["platform.thing"]
    assert {e["action"] for e in api.get("/api/audit").data["results"]} >= {
        "platform.thing",
        "tenant.thing",
    }


def test_csv_export_is_audited_and_formula_safe(admin, acme):
    record(action="evil.thing", tenant=acme, note="=HYPERLINK()")
    record(action="=cmd", tenant=acme)
    res = client_for(issue_access(admin), tenant="acme").get("/api/audit/export")
    assert res.status_code == 200 and res["Content-Type"] == "text/csv"
    body = b"".join(res.streaming_content).decode()
    assert body.splitlines()[0].startswith("at,action,tenant")
    assert ",'=cmd," in body
    exported = AuditEntry.objects.get(action="audit.exported")
    assert exported.actor_id == admin.pk and exported.details["rows"] == 2
