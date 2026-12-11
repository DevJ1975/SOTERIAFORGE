"""Error log: server errors and app crashes are kept per tenant; tenant admins read
their own; the platform console reads everyone's; tracebacks stay platform-only."""

from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.accounts.models import Role
from apps.errorlog.capture import scrub
from apps.errorlog.models import ErrorEvent
from apps.tenants import rls
from conftest import client_for, make_member, sign_in

pytestmark = pytest.mark.django_db(transaction=False)


@pytest.fixture
def people(lakewood, acme):
    return {
        "ana": make_member(lakewood, "ana"),
        "boss": make_member(lakewood, "boss", Role.TENANT_ADMIN),
        "teach": make_member(lakewood, "teach", Role.INSTRUCTOR),
        "other": make_member(acme, "other", Role.TENANT_ADMIN),
        "zed": make_member(acme, "zed"),
        "root": make_member(None, "root", Role.SUPERADMIN),
    }


def as_(uid, tenant=None):
    return client_for(sign_in(uid), tenant)


def all_events():
    with rls.bypass():
        return list(ErrorEvent.objects.all())


def crash(monkeypatch, uid="ana"):
    def boom(self, request):
        raise RuntimeError("Lesson player blew up for ana@example.com token=abc123")

    monkeypatch.setattr("apps.support.views.OptionsView.get", boom)
    client = as_(uid)
    client.raise_request_exception = False
    res = client.get("/api/support/options?secret=xyz")
    assert res.status_code == 500


def report(uid, **extra):
    body = {"app": "learner", "errorType": "TypeError", "message": "x is undefined", **extra}
    client = as_(uid) if uid else client_for(None)
    return client.post("/api/errors/report", body, format="json")


def test_server_error_is_logged_under_the_tenant(people, lakewood, monkeypatch):
    crash(monkeypatch)
    [event] = all_events()
    assert event.tenant_id == lakewood.pk
    assert event.source == "server" and event.status_code == 500
    assert event.path == "/api/support/options"  # no query string
    assert event.error_type == "RuntimeError"
    assert "ana@example.com" not in event.message and "abc123" not in event.message
    assert "Traceback" in event.detail
    assert event.member_id == people["ana"].pk


def test_app_crash_is_logged_under_the_tenant(people, lakewood):
    assert report("ana", path="/lessons/12?code=999").status_code == 204
    [event] = all_events()
    assert event.tenant_id == lakewood.pk and event.source == "app" and event.app == "learner"
    assert event.path == "/lessons/12"


def test_signed_out_crash_is_logged_without_a_tenant(people):
    assert report(None, app="learner").status_code == 204
    [event] = all_events()
    assert event.tenant_id is None and event.member_id is None


def test_unknown_app_names_are_not_stored_verbatim(people):
    report("ana", app="<script>")
    assert all_events()[0].app == "other"


def test_tenant_admin_reads_only_their_tenant_without_tracebacks(people, monkeypatch):
    crash(monkeypatch, "ana")
    crash(monkeypatch, "zed")
    res = as_("boss").get("/api/errors")
    assert res.status_code == 200
    assert res.data["count"] == 1 and res.data["canSeeDetail"] is False
    row = res.data["results"][0]
    assert row["tenantId"] == "lakewood" and "detail" not in row
    detail = as_("boss").get(f"/api/errors/{row['id']}")
    assert detail.status_code == 200 and "detail" not in detail.data
    acme_id = next(e.id for e in all_events() if e.tenant_id == "acme")
    assert as_("boss").get(f"/api/errors/{acme_id}").status_code == 404


def test_learners_and_instructors_cannot_read_the_log(people):
    assert as_("ana").get("/api/errors").status_code == 403
    assert as_("teach").get("/api/errors").status_code == 403


def test_superadmin_reads_every_tenant_and_filters(people, lakewood, monkeypatch):
    crash(monkeypatch, "ana")
    report("zed")
    report(None)
    # The console always sends a tenant header; the log stays platform-wide.
    root = as_("root", "lakewood")
    everything = root.get("/api/errors")
    assert everything.data["count"] == 3 and everything.data["canSeeDetail"] is True
    assert {t["id"] for t in everything.data["tenants"]} == {"lakewood", "acme"}
    only = root.get("/api/errors?tenant=lakewood").data
    assert only["count"] == 1
    assert only["results"][0]["tenantNumber"] == lakewood.identity_number
    assert root.get("/api/errors?tenant=none").data["count"] == 1
    assert root.get("/api/errors?source=app").data["count"] == 2
    assert root.get("/api/errors?q=RuntimeError").data["count"] == 1
    server_id = only["results"][0]["id"]
    assert "Traceback" in root.get(f"/api/errors/{server_id}").data["detail"]


def test_old_entries_are_purged(people, settings):
    settings.ERROR_LOG_RETENTION_DAYS = 30
    report("ana")
    report("ana", message="newer")
    with rls.bypass():
        old = ErrorEvent.objects.order_by("occurred_at").first()
        ErrorEvent.objects.filter(pk=old.pk).update(occurred_at=timezone.now() - timedelta(days=31))
    call_command("purge_expired")
    assert [e.message for e in all_events()] == ["newer"]


def test_scrub_removes_emails_and_secrets():
    text = scrub("user bob@x.io password=hunter2 key: ABCDEFGHIJKLMNOPQRSTUVWXYZ123456789", 500)
    assert "bob@x.io" not in text and "hunter2" not in text and "ABCDEFGHIJ" not in text
