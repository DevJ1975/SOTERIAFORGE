# ruff: noqa: F811  (fixtures shared from test_programs are imported, then requested)
"""GoHighLevel sync: academy sign-ups, registrations and storefront leads go to the CRM
through an outbox, with marketing consent, and erasure deletes the contact there."""

import json

import pytest
from django.core.management import CommandError, call_command
from django.db import connection
from rest_framework.test import APIClient

from apps.accounts.models import Member
from apps.crm.models import CrmEvent, CrmLink, Lead
from apps.crm.views import PublicLeadThrottle
from tests.test_programs import course, offering, program, public_register, root  # noqa: F401

pytestmark = pytest.mark.django_db


class FakeResponse:
    def __init__(self, status, body=None):
        self.status_code = status
        self.content = json.dumps(body or {}).encode()

    def json(self):
        return json.loads(self.content)


class FakeGhl:
    """Stands in for requests.Session; records calls and answers like GoHighLevel."""

    def __init__(self, fail_with=None):
        self.calls = []
        self.fail_with = fail_with

    def request(self, method, url, json=None, headers=None, **kwargs):
        path = url.removeprefix("https://ghl.test")
        if path.startswith(("/payments/", "/invoices/")):  # the pull has its own tests
            return FakeResponse(200, {"data": [], "totalCount": 0, "invoices": [], "total": 0})
        self.calls.append((method, path, json, headers))
        if self.fail_with:
            return FakeResponse(self.fail_with)
        if path == "/contacts/upsert":
            return FakeResponse(201, {"contact": {"id": "c-" + json["email"]}, "new": True})
        if path == "/opportunities/upsert":
            return FakeResponse(201, {"opportunity": {"id": json.get("id") or "opp-1"}})
        return FakeResponse(200 if method != "DELETE" else 200, {"succeded": True})

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def paths(self):
        return [(method, path) for method, path, _, _ in self.calls]

    def body(self, path):
        return next(body for _, p, body, _ in self.calls if p == path)


@pytest.fixture
def ghl(settings, monkeypatch):
    settings.GHL_ENABLED = True
    settings.GHL_API_BASE = "https://ghl.test"
    settings.GHL_TOKEN = "pit-test"
    settings.GHL_LOCATION_ID = "loc-1"
    settings.GHL_REGISTRATION_PIPELINE_ID = "pipe-reg"
    settings.GHL_REGISTRATION_STAGE_ID = "stage-reg"
    settings.GHL_SALES_PIPELINE_ID = "pipe-sales"
    settings.GHL_SALES_STAGE_ID = "stage-sales"
    fake = FakeGhl()
    monkeypatch.setattr("apps.crm.management.commands.forward_crm.requests.Session", lambda: fake)
    return fake


def lead(**body):
    data = {"name": "Dana Ortiz", "email": "dana@builders.example", "company": "Builders Inc"}
    return APIClient().post("/api/public/leads", {**data, **body}, format="json")


def test_nothing_is_queued_while_the_sync_is_off(offering):
    assert public_register(offering["id"]).status_code == 201
    assert lead().status_code == 201
    assert CrmEvent.objects.count() == 0
    assert Lead.objects.count() == 1  # the lead is still kept


def test_consent_is_unticked_unless_they_tick_it(offering):
    public_register(offering["id"], email="no@example.com")
    public_register(offering["id"], email="yes@example.com", marketingOptIn=True)
    assert Member.objects.get(email="no@example.com").marketing_opt_in_at is None
    assert Member.objects.get(email="yes@example.com").marketing_opt_in_at is not None


def test_a_registration_becomes_a_contact_with_tags_and_a_deal(ghl, offering):
    res = public_register(
        offering["id"],
        kind="company",
        email="coord@builders.example",
        displayName="Casey Coordinator",
        companyName="Builders Inc",
        phone="555-0100",
        seats=3,
        marketingOptIn=True,
    )
    assert res.status_code == 201, res.data
    [event] = CrmEvent.objects.all()
    assert event.ref == {"registration": str(res.data["registrationId"])}  # ids, no PII

    call_command("forward_crm")

    assert ghl.paths() == [
        ("POST", "/contacts/upsert"),
        ("POST", "/contacts/c-coord@builders.example/tags"),
        ("POST", "/opportunities/upsert"),
    ]
    _, _, _, headers = ghl.calls[0]
    assert headers["Authorization"] == "Bearer pit-test" and headers["Version"]
    contact = ghl.body("/contacts/upsert")
    assert contact == {
        "locationId": "loc-1",
        "email": "coord@builders.example",
        "source": "Soteria Forge academy",
        "name": "Casey Coordinator",
        "phone": "555-0100",
        "companyName": "Builders Inc",
    }
    tags = ghl.body("/contacts/c-coord@builders.example/tags")["tags"]
    assert set(tags) == {
        "soteria-forge",
        "sf-academy",
        "sf-program-osha-10-test",
        "sf-company",
        "sf-marketing-opt-in",
    }
    deal = ghl.body("/opportunities/upsert")
    assert deal["pipelineId"] == "pipe-reg" and deal["pipelineStageId"] == "stage-reg"
    assert deal["monetaryValue"] == 267.0  # $89 x 3 seats
    assert deal["name"] == "OSHA 10 Test — March cohort: Builders Inc"
    event.refresh_from_db()
    assert event.delivered_at and event.attempts == 1 and not event.last_error
    assert CrmLink.objects.filter(kind="registration.opportunity", remote_id="opp-1").exists()

    ghl.calls.clear()
    call_command("forward_crm")
    assert ghl.calls == []  # delivered once


def test_no_marketing_tag_without_consent_and_no_deal_without_a_pipeline(ghl, offering, settings):
    settings.GHL_REGISTRATION_PIPELINE_ID = ""
    public_register(offering["id"])
    call_command("forward_crm")
    assert ("POST", "/opportunities/upsert") not in ghl.paths()
    tags = ghl.body("/contacts/c-sam@example.com/tags")["tags"]
    assert "sf-marketing-opt-in" not in tags and "sf-individual" in tags


def test_a_storefront_lead_becomes_a_contact_note_and_sales_deal(ghl):
    res = lead(
        phone="555-0199",
        teamSize="51-200",
        message="We need forklift training for three sites.",
        interest="Forklift Operator",
    )
    assert res.status_code == 201 and res.data == {"received": True}
    stored = Lead.objects.get()
    assert stored.marketing_opt_in_at is None

    call_command("forward_crm")
    assert ghl.paths() == [
        ("POST", "/contacts/upsert"),
        ("POST", "/contacts/c-dana@builders.example/tags"),
        ("POST", "/contacts/c-dana@builders.example/notes"),
        ("POST", "/opportunities/upsert"),
    ]
    assert set(ghl.body("/contacts/c-dana@builders.example/tags")["tags"]) == {
        "soteria-forge",
        "sf-lead",
        "sf-b2b",
    }
    note = ghl.body("/contacts/c-dana@builders.example/notes")["body"]
    assert "Team size: 51-200" in note and "three sites" in note
    deal = ghl.body("/opportunities/upsert")
    assert deal["pipelineId"] == "pipe-sales" and deal["name"] == "Builders Inc (51-200)"


def test_lead_form_validates_and_drops_bots(ghl):
    assert lead(company="").status_code == 400
    assert lead(teamSize="lots").status_code == 400
    assert lead(website="http://spam.example").status_code == 201
    assert Lead.objects.count() == 0 and CrmEvent.objects.count() == 0


def test_lead_form_is_rate_limited_per_address(monkeypatch):
    monkeypatch.setattr(PublicLeadThrottle, "THROTTLE_RATES", {"public_lead": "2/hour"})
    assert [lead().status_code for _ in range(3)] == [201, 201, 429]


def test_a_failed_send_is_retried_later(ghl):
    lead()
    ghl.fail_with = 429
    call_command("forward_crm")
    event = CrmEvent.objects.get()
    assert event.delivered_at is None and event.attempts == 1
    assert event.last_error == "HTTP 429 on POST /contacts/upsert"
    ghl.calls.clear()
    call_command("forward_crm")
    assert ghl.calls == []  # not due yet


def test_erasure_deletes_the_crm_contact(ghl, root, offering):
    public_register(offering["id"])
    call_command("forward_crm")
    member = Member.objects.get(email="sam@example.com")
    assert (
        root.post(f"/api/members/{member.pk}/erase", {"confirm": True}, format="json").status_code
        == 204
    )
    assert not CrmLink.objects.filter(kind="member.contact").exists()
    assert Member.objects.get(pk=member.pk).marketing_opt_in_at is None

    ghl.calls.clear()
    call_command("forward_crm")
    assert ghl.paths() == [("DELETE", "/contacts/c-sam@example.com")]


def test_erasure_before_the_sync_sends_nothing(ghl, root, offering):
    public_register(offering["id"])
    member = Member.objects.get(email="sam@example.com")
    root.post(f"/api/members/{member.pk}/erase", {"confirm": True}, format="json")
    call_command("forward_crm")
    assert ghl.calls == []
    assert CrmEvent.objects.get().skipped


def test_export_shows_marketing_consent(root, offering):
    public_register(offering["id"], marketingOptIn=True)
    member = Member.objects.get(email="sam@example.com")
    export = root.get(f"/api/members/{member.pk}/export").json()
    assert export["member"]["marketingOptInAt"]


def test_enabled_without_credentials_fails_loudly(settings):
    settings.GHL_ENABLED = True
    settings.GHL_TOKEN = ""
    with pytest.raises(CommandError):
        call_command("forward_crm")


@pytest.mark.parametrize("table", ["crm_lead", "crm_crmevent", "crm_crmlink"])
def test_crm_tables_are_tenant_isolated(table):
    with connection.cursor() as cur:
        cur.execute(
            "SELECT relrowsecurity, relforcerowsecurity FROM pg_class WHERE relname = %s",
            [table],
        )
        assert cur.fetchone() == (True, True)


def test_a_support_request_is_a_tagged_note_without_a_deal(ghl):
    res = lead(
        kind="support",
        company="",
        interest="Signing in (learner)",
        message="My PIN stopped working on the shared iPad.",
    )
    assert res.status_code == 201
    assert Lead.objects.get().kind == "support"

    call_command("forward_crm")
    assert ghl.paths() == [
        ("POST", "/contacts/upsert"),
        ("POST", "/contacts/c-dana@builders.example/tags"),
        ("POST", "/contacts/c-dana@builders.example/notes"),
    ]
    assert set(ghl.body("/contacts/c-dana@builders.example/tags")["tags"]) == {
        "soteria-forge",
        "sf-support",
    }
    note = ghl.body("/contacts/c-dana@builders.example/notes")["body"]
    assert note.startswith("Support request")
    assert "Topic: Signing in (learner)" in note and "shared iPad" in note


def test_support_request_needs_a_message_and_demo_needs_a_company(ghl):
    assert lead(kind="support", message="").status_code == 400
    assert lead(kind="support", company="", message="Help").status_code == 201
    assert lead(company="").status_code == 400
    assert lead(kind="sales").status_code == 400
