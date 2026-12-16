"""Support tickets: learners open and follow their own; numbers start with the tenant
number; tenant admins answer their tenant's; the platform desk answers everyone's."""

import re

import pytest
from django.core import mail

from apps.accounts.models import Role
from apps.audit.models import AuditEntry
from apps.support.models import Ticket, TicketMessage
from apps.tenants import rls
from apps.tenants.models import Tenant
from conftest import client_for, make_member, sign_in

pytestmark = pytest.mark.django_db(transaction=False)


@pytest.fixture
def people(lakewood, acme, settings):
    settings.SUPPORT_NOTIFY_EMAILS = ["desk@example.com"]
    settings.SUPPORT_NOTIFY_TENANT_ADMINS = False
    return {
        "ana": make_member(lakewood, "ana"),
        "ben": make_member(lakewood, "ben"),
        "boss": make_member(lakewood, "boss", Role.TENANT_ADMIN),
        "teach": make_member(lakewood, "teach", Role.INSTRUCTOR),
        "other": make_member(acme, "other", Role.TENANT_ADMIN),
        "root": make_member(None, "root", Role.SUPERADMIN),
    }


def as_(uid, tenant=None):
    return client_for(sign_in(uid), tenant)


def open_ticket(uid="ana", **extra):
    body = {"subject": "Can't start the simulator", "body": "It stays on loading.", **extra}
    res = as_(uid).post("/api/support/tickets", body, format="json")
    assert res.status_code == 201, res.content
    return res.data


def test_numbers_start_with_the_tenant_number_and_count_per_tenant(people, lakewood, acme):
    first = open_ticket("ana")
    second = open_ticket("ben")
    acme_member = make_member(acme, "zed")
    third = open_ticket("zed")
    assert first["number"] == f"{lakewood.identity_number}-000001"
    assert second["number"] == f"{lakewood.identity_number}-000002"
    assert third["number"] == f"{acme.identity_number}-000001"
    assert re.fullmatch(r"[1-9]\d{5}-\d{6}", first["number"])
    assert acme_member.tenant_id == "acme"


def test_ticket_is_stored_with_first_message_status_and_audit(people, caplog):
    data = open_ticket(category="lesson", priority="high")
    ticket = Ticket.objects.get(number=data["number"])
    assert ticket.status == "open" and ticket.category == "lesson" and ticket.priority == "high"
    assert [m.body for m in ticket.messages.all()] == ["It stays on loading."]
    assert AuditEntry.objects.filter(action="support.ticket.opened").count() == 1


def test_new_ticket_emails_the_support_desk(people, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        data = open_ticket()
    assert len(mail.outbox) == 1
    msg = mail.outbox[0]
    assert msg.to == ["desk@example.com"]
    assert data["number"] in msg.subject
    assert f"/support/{data['number']}" in msg.body


def test_tenant_admins_are_emailed_only_when_switched_on(
    people, settings, django_capture_on_commit_callbacks
):
    settings.SUPPORT_NOTIFY_TENANT_ADMINS = True
    with django_capture_on_commit_callbacks(execute=True):
        open_ticket()
    # One email per person (the mail queue sends one recipient at a time).
    assert sorted(m.to[0] for m in mail.outbox) == ["boss@example.com", "desk@example.com"]


def test_learners_see_only_their_own_tickets(people):
    mine = open_ticket("ana")
    open_ticket("ben")
    rows = as_("ana").get("/api/support/tickets").data["tickets"]
    assert [r["number"] for r in rows] == [mine["number"]]
    assert as_("ben").get(f"/api/support/tickets/{mine['number']}").status_code == 404
    assert "requester" not in rows[0]


def test_other_tenants_admin_cannot_see_or_answer(people):
    t = open_ticket()
    other = as_("other")
    assert other.get(f"/api/support/tickets/{t['number']}").status_code == 404
    res = other.post(f"/api/support/tickets/{t['number']}/replies", {"body": "hi"}, format="json")
    assert res.status_code == 404
    assert other.get("/api/support/inbox").data["tickets"] == []


def test_instructors_are_not_support_staff(people):
    t = open_ticket()
    assert as_("teach").get("/api/support/inbox").status_code == 403
    assert as_("teach").get(f"/api/support/tickets/{t['number']}").status_code == 404


def test_staff_reply_waits_on_learner_and_shows_as_unread(
    people, django_capture_on_commit_callbacks
):
    t = open_ticket()
    with django_capture_on_commit_callbacks(execute=True):
        res = as_("boss").post(
            f"/api/support/tickets/{t['number']}/replies",
            {"body": "Try Chrome, please."},
            format="json",
        )
    assert res.status_code == 200
    assert res.data["ticket"]["status"] == "waiting"
    assert res.data["message"]["staff"] is True
    assert "training team" in res.data["message"]["authorName"]
    assert mail.outbox[-1].to == ["ana@example.com"]

    rows = as_("ana").get("/api/support/tickets").data["tickets"]
    assert rows[0]["unread"] is True
    detail = as_("ana").get(f"/api/support/tickets/{t['number']}").data
    assert [m["body"] for m in detail["messages"]] == [
        "It stays on loading.",
        "Try Chrome, please.",
    ]
    assert as_("ana").get("/api/support/tickets").data["tickets"][0]["unread"] is False


def test_learner_reply_reopens_and_learner_can_close(people):
    t = open_ticket()
    url = f"/api/support/tickets/{t['number']}/replies"
    as_("boss").post(url, {"body": "Fixed?", "status": "resolved"}, format="json")
    assert Ticket.objects.get(number=t["number"]).resolved_at is not None
    res = as_("ana").post(url, {"body": "Still broken."}, format="json")
    assert res.data["ticket"]["status"] == "open"
    assert res.data["ticket"]["resolvedAt"] is None
    res = as_("ana").post(url, {"status": "closed"}, format="json")
    assert res.data["ticket"]["status"] == "closed"
    assert res.data["message"]["statusChange"] == "closed"


def test_learner_cannot_set_staff_statuses(people):
    t = open_ticket()
    url = f"/api/support/tickets/{t['number']}/replies"
    for status in ("resolved", "in_progress", "waiting"):
        assert as_("ana").post(url, {"status": status}, format="json").status_code == 403


def test_empty_reply_is_refused(people):
    t = open_ticket()
    res = as_("ana").post(
        f"/api/support/tickets/{t['number']}/replies", {"body": " "}, format="json"
    )
    assert res.status_code == 400


def test_status_changes_are_audited(people):
    t = open_ticket()
    as_("boss").post(
        f"/api/support/tickets/{t['number']}/replies", {"status": "in_progress"}, format="json"
    )
    entry = AuditEntry.objects.get(action="support.ticket.status")
    assert entry.details["old"] == "open" and entry.details["new"] == "in_progress"


def test_inbox_puts_stops_work_tickets_first(people):
    urgent = open_ticket(priority="high")
    newer = open_ticket("ben")
    rows = as_("boss").get("/api/support/inbox").data["tickets"]
    assert [r["number"] for r in rows] == [urgent["number"], newer["number"]]


def test_inbox_filters_and_counts(people):
    a = open_ticket(priority="high")
    b = open_ticket("ben")
    as_("boss").post(
        f"/api/support/tickets/{b['number']}/replies", {"status": "resolved"}, format="json"
    )
    inbox = as_("boss").get("/api/support/inbox").data
    assert [r["number"] for r in inbox["tickets"]] == [a["number"]]
    assert inbox["counts"]["open"] == 1 and inbox["counts"]["resolved"] == 1
    assert inbox["tickets"][0]["requester"]["email"] == "ana@example.com"
    done = as_("boss").get("/api/support/inbox?status=resolved").data["tickets"]
    assert [r["number"] for r in done] == [b["number"]]
    found = as_("boss").get("/api/support/inbox?status=all&q=ben").data["tickets"]
    assert [r["number"] for r in found] == [b["number"]]


def test_platform_desk_sees_every_tenant_and_answers(people, acme):
    a = open_ticket()
    make_member(acme, "zed")
    z = open_ticket("zed")
    rows = as_("root").get("/api/support/inbox").data["tickets"]
    assert {r["number"] for r in rows} == {a["number"], z["number"]}
    # The console sends a tenant header; the desk still sees every tenant.
    scoped = as_("root", "lakewood").get("/api/support/inbox").data["tickets"]
    assert {r["number"] for r in scoped} == {a["number"], z["number"]}
    one = as_("root").get("/api/support/inbox?tenant=acme").data["tickets"]
    assert [r["number"] for r in one] == [z["number"]]
    assert as_("root", "lakewood").get(f"/api/support/tickets/{z['number']}").status_code == 200
    res = as_("root").post(
        f"/api/support/tickets/{z['number']}/replies", {"body": "On it."}, format="json"
    )
    assert res.status_code == 200
    assert "Soteria Forge support" in res.data["message"]["authorName"]
    assert TicketMessage.objects.filter(ticket__number=z["number"], staff=True).count() == 1


def test_superadmin_without_a_tenant_cannot_open_a_ticket(people):
    res = as_("root").post("/api/support/tickets", {"subject": "x", "body": "y"}, format="json")
    assert res.status_code == 403


def test_rows_are_tenant_isolated_by_rls(people, lakewood, acme):
    open_ticket()
    rls.set_bypass(False)
    rls.set_tenant(acme.pk)
    assert Ticket.objects.count() == 0 and TicketMessage.objects.count() == 0
    rls.set_tenant(lakewood.pk)
    assert Ticket.objects.count() == 1
    rls.set_bypass(True)


def test_library_like_tenant_without_number_uses_its_id(people):
    t = Tenant.objects.create(id="nonum", name="No number", status="active")
    Tenant.objects.filter(pk="nonum").update(identity_number=None)
    make_member(Tenant.objects.get(pk="nonum"), "nn")
    assert open_ticket("nn")["number"] == "nonum-000001"
    assert t.pk == "nonum"


def test_options_say_who_can_answer(people):
    assert as_("ana").get("/api/support/options").data["canAnswer"] is False
    assert as_("boss").get("/api/support/options").data["canAnswer"] is True
    labels = {
        s["value"]: s["label"] for s in as_("ana").get("/api/support/options").data["statuses"]
    }
    assert labels["waiting"] == "Waiting on you"
