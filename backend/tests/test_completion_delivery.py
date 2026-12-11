"""Course completion delivery: certificate + wallet card + badge, skills matrix, supervisor,
HR, webhook and LinkedIn (apps/learning/delivery.py, docs/completion-delivery.md)."""

import hashlib
import hmac
import io
import json
from datetime import timedelta
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from django.core import mail
from django.core.cache import cache
from django.core.management import call_command
from django.utils import timezone

from apps.accounts.models import Role
from apps.learning import certificates, delivery
from apps.learning.models import (
    CompletionDelivery,
    CompletionSettings,
    Enrollment,
    IssuedCertificate,
)
from apps.learning.progress import complete_lesson
from apps.mailer import outbox
from apps.mailer.models import OutboundEmail
from apps.reports import forge_design
from apps.tenants import rls
from apps.workforce.models import TrainingAssignment
from conftest import client_for, make_member, sign_in
from tests.content import build_course


@pytest.fixture(autouse=True)
def mail_settings(settings):
    settings.DEFAULT_FROM_EMAIL = "Soteria Forge <no-reply@soteriaforge.online>"
    settings.EMAIL_REPLY_TO = "support@soteriaforge.online"
    settings.EMAIL_PER_HOUR = 0
    settings.EMAIL_PER_DAY = 0
    settings.EMAIL_URGENT_RESERVE = 0
    settings.FORGE_MATRIX_ENGINE = "python"
    cache.delete(outbox.PAUSE_KEY)


@pytest.fixture
def org(lakewood):
    admin = make_member(lakewood, "admin", Role.TENANT_ADMIN)
    boss = make_member(lakewood, "boss")
    worker = make_member(lakewood, "worker", display_name="Jordan Rivera")
    built = build_course(lakewood, admin)
    built.course.valid_for_months = 36
    built.course.save()
    return {"tenant": lakewood, "admin": admin, "boss": boss, "worker": worker, "built": built}


def as_(uid):
    return client_for(sign_in(uid))


def hire_with_position(org):
    """Put the worker in a position that requires the course, reporting to boss."""
    admin = as_("admin")
    res = admin.post("/api/workforce/positions", {"name": "Line Operator"}, format="json")
    assert res.status_code == 201, res.data
    pos = res.data["id"]
    res = admin.put(
        f"/api/workforce/positions/{pos}/requirements/{org['built'].course.pk}", {}, format="json"
    )
    assert res.status_code == 200, res.data
    res = admin.put(
        f"/api/workforce/employees/{org['worker'].pk}",
        {
            "positions": [{"positionId": pos, "startsOn": str(timezone.localdate())}],
            "supervisorId": str(org["boss"].pk),
        },
        format="json",
    )
    assert res.status_code == 200, res.data


def finish(org, capture):
    enrollment = Enrollment.objects.filter(
        member=org["worker"], course=org["built"].course
    ).first() or Enrollment.objects.create(
        tenant=org["tenant"], course=org["built"].course, member=org["worker"]
    )
    built = org["built"]
    with capture(execute=True):
        for lesson in (built.video, built.checked, built.exam):
            complete_lesson(enrollment, lesson)
    enrollment.refresh_from_db()
    return enrollment


def sent(kind):
    with rls.bypass():
        return list(OutboundEmail.objects.filter(kind=kind).order_by("created_at"))


def test_finishing_a_course_runs_every_step(org, django_capture_on_commit_callbacks):
    hire_with_position(org)
    CompletionSettings.objects.create(
        tenant=org["tenant"], hr_emails="hr@lakewood.test, People@Lakewood.test"
    )
    enrollment = finish(org, django_capture_on_commit_callbacks)

    with rls.bypass():
        row = CompletionDelivery.objects.get(certificate__enrollment=enrollment)
        training = TrainingAssignment.objects.get(member=org["worker"])
    assert row.learner_emailed_at and row.supervisor_notified_at and row.hr_notified_at
    assert row.matrix_updated_at and row.matrix_assignments == [str(training.pk)]
    assert row.webhook_status == CompletionDelivery.Webhook.OFF

    learner = sent("certificate")
    assert [e.to_email for e in learner] == ["worker@example.com"]
    assert learner[0].attachment == {"certificate": str(enrollment.pk), "card": True}

    boss = sent("completion_supervisor")
    assert [e.to_email for e in boss] == ["boss@example.com"]
    assert boss[0].subject == "Jordan Rivera completed AI Cyber Defender"
    [boss_mail] = [m for m in mail.outbox if m.to == ["boss@example.com"]]
    assert "All 1 required courses are done." in boss_mail.body
    assert "valid until" in boss_mail.body

    hr = sent("completion_hr")
    assert sorted(e.to_email for e in hr) == ["hr@lakewood.test", "people@lakewood.test"]


def test_delivery_is_idempotent(org, django_capture_on_commit_callbacks):
    hire_with_position(org)
    enrollment = finish(org, django_capture_on_commit_callbacks)
    delivery.deliver(enrollment)
    delivery.deliver(enrollment)
    assert len(sent("certificate")) == 1
    assert len(sent("completion_supervisor")) == 1


def test_supervisor_notice_can_be_turned_off(org, django_capture_on_commit_callbacks):
    hire_with_position(org)
    CompletionSettings.objects.create(tenant=org["tenant"], notify_supervisor=False)
    finish(org, django_capture_on_commit_callbacks)
    assert sent("completion_supervisor") == []


def test_hr_daily_digest(org, django_capture_on_commit_callbacks):
    CompletionSettings.objects.create(
        tenant=org["tenant"], hr_emails="hr@lakewood.test", hr_mode="daily"
    )
    finish(org, django_capture_on_commit_callbacks)
    assert sent("completion_hr") == []
    call_command("send_completion_digest")
    digest = sent("completion_hr_digest")
    assert [e.to_email for e in digest] == ["hr@lakewood.test"]
    [digest_mail] = [m for m in mail.outbox if m.to == ["hr@lakewood.test"]]
    assert "Jordan Rivera: AI Cyber Defender" in digest_mail.body
    call_command("send_completion_digest")  # nothing new: nothing sent
    assert len(sent("completion_hr_digest")) == 1


def test_hr_list_added_later_does_not_replay_old_completions(
    org, django_capture_on_commit_callbacks
):
    finish(org, django_capture_on_commit_callbacks)
    CompletionSettings.objects.create(
        tenant=org["tenant"], hr_emails="hr@lakewood.test", hr_mode="daily"
    )
    call_command("send_completion_digest")
    assert sent("completion_hr_digest") == []


def test_wallet_card_can_be_left_off_the_email(org, django_capture_on_commit_callbacks):
    CompletionSettings.objects.create(tenant=org["tenant"], attach_wallet_card=False)
    enrollment = finish(org, django_capture_on_commit_callbacks)
    email = sent("certificate")[0]
    assert email.attachment == {"certificate": str(enrollment.pk), "card": False}
    assert len(outbox._attachments(email)) == 1


def test_learner_email_attaches_certificate_and_card(org, django_capture_on_commit_callbacks):
    finish(org, django_capture_on_commit_callbacks)
    files = outbox._attachments(sent("certificate")[0])
    assert [name.split("-")[0] for name, _, _ in files] == ["certificate", "completion"]
    pypdf = pytest.importorskip("pypdf")
    card = pypdf.PdfReader(io.BytesIO(files[1][1]))
    assert len(card.pages) == 2  # front and back
    back = card.pages[1].extract_text()
    assert "not a U.S. Department of Labor" in back


# --- Webhook ---------------------------------------------------------------------


@pytest.fixture
def receiver(monkeypatch):
    calls = []
    answer = {"status": 200}

    def handler(request: httpx.Request):
        calls.append(request)
        return httpx.Response(answer["status"])

    monkeypatch.setattr(delivery, "WEBHOOK_TRANSPORT", httpx.MockTransport(handler))
    from apps.standards import lrs

    monkeypatch.setattr(lrs, "public_address", lambda host, port: "203.0.113.10")
    return calls, answer


def test_webhook_is_signed_and_retried(org, receiver, django_capture_on_commit_callbacks):
    from apps.accounts.mfa import encrypt

    calls, answer = receiver
    CompletionSettings.objects.create(
        tenant=org["tenant"],
        webhook_url="https://lms.example.com/hooks/forge",
        webhook_secret=encrypt("s3cret"),
    )
    enrollment = finish(org, django_capture_on_commit_callbacks)
    answer["status"] = 503
    call_command("send_completion_webhooks")
    with rls.bypass():
        row = CompletionDelivery.objects.get(certificate__enrollment=enrollment)
    assert row.webhook_status == "pending" and row.webhook_attempts == 1
    assert row.webhook_error == "HTTP 503"

    answer["status"] = 204
    delivery.send_webhooks(now=timezone.now() + timedelta(hours=1))
    row.refresh_from_db()
    assert row.webhook_status == "sent"

    request = calls[-1]
    assert request.url.path == "/hooks/forge"
    assert request.headers["host"] == "lms.example.com"
    body = request.content
    expected = "sha256=" + hmac.new(b"s3cret", body, hashlib.sha256).hexdigest()
    assert request.headers["x-forge-signature"] == expected
    payload = json.loads(body)
    assert payload["event"] == "course.completed"
    assert payload["learner"]["name"] == "Jordan Rivera"
    assert payload["certificate"]["code"].count("-") == 2
    assert payload["certificate"]["expiresOn"]


def test_webhook_gives_up_after_max_attempts(org, receiver, django_capture_on_commit_callbacks):
    calls, answer = receiver
    answer["status"] = 500
    CompletionSettings.objects.create(
        tenant=org["tenant"], webhook_url="https://lms.example.com/hook"
    )
    enrollment = finish(org, django_capture_on_commit_callbacks)
    later = timezone.now()
    for _ in range(delivery.WEBHOOK_MAX_ATTEMPTS):
        later += timedelta(days=2)
        delivery.send_webhooks(now=later)
    with rls.bypass():
        row = CompletionDelivery.objects.get(certificate__enrollment=enrollment)
    assert row.webhook_status == "failed"
    assert len(calls) == delivery.WEBHOOK_MAX_ATTEMPTS


def test_webhook_refuses_private_addresses(org):
    error = delivery.post_webhook("https://10.0.0.5/hook", "", "test", "t", {})
    assert error.startswith("refused")
    error = delivery.post_webhook("http://lms.example.com/hook", "", "test", "t", {})
    assert error.startswith("refused")


# --- Learner page, card, badge, LinkedIn --------------------------------------------


def test_my_certificates_lists_card_badge_and_linkedin(org, django_capture_on_commit_callbacks):
    CompletionSettings.objects.create(tenant=org["tenant"], linkedin_organization_id="12345")
    enrollment = finish(org, django_capture_on_commit_callbacks)
    res = as_("worker").get("/api/reports/my-certificates")
    assert res.status_code == 200
    [row] = res.data
    assert row["course"] == "AI Cyber Defender" and row["status"] == "current"
    assert row["cardUrl"] == f"/api/reports/cards/{enrollment.pk}"
    link = urlsplit(row["linkedinUrl"])
    assert f"{link.scheme}://{link.netloc}{link.path}" == "https://www.linkedin.com/profile/add"
    query = parse_qs(link.query)
    assert query["startTask"] == ["CERTIFICATION_NAME"]
    assert query["name"] == ["AI Cyber Defender"]
    assert query["organizationId"] == ["12345"]
    assert query["certId"] == [row["code"]]
    assert "expirationYear" in query

    card = as_("worker").get(row["cardUrl"])
    assert card.status_code == 200 and card["Content-Type"] == "application/pdf"
    # Someone else's card is a 404; staff may download it.
    assert as_("boss").get(row["cardUrl"]).status_code == 404
    assert as_("admin").get(row["cardUrl"]).status_code == 200

    badge = client_for().get(row["badgeUrl"])
    assert badge.status_code == 200
    assert badge["Content-Type"].startswith("image/svg+xml")
    assert b"AI Cyber" in badge.content and b"<script" not in badge.content


def test_linkedin_can_be_turned_off(org, django_capture_on_commit_callbacks):
    CompletionSettings.objects.create(tenant=org["tenant"], linkedin_enabled=False)
    finish(org, django_capture_on_commit_callbacks)
    [row] = as_("worker").get("/api/reports/my-certificates").data
    assert row["linkedinUrl"] == ""


def test_badge_greys_out_when_revoked(org, django_capture_on_commit_callbacks):
    finish(org, django_capture_on_commit_callbacks)
    with rls.bypass():
        cert = IssuedCertificate.objects.get()
        cert.revoked_at = timezone.now()
        cert.save()
    badge = client_for().get(f"/api/public/certificates/{cert.code}/badge.svg")
    assert b"REVOKED" in badge.content
    assert client_for().get("/api/public/certificates/NOPE/badge.svg").status_code == 404


def test_badge_text_is_escaped():
    svg = forge_design.badge_svg('<script>alert("x")</script>: Fire & Safety', 2026)
    assert "<script>" not in svg and "&amp;" in svg


# --- Admin settings ----------------------------------------------------------------


def test_admin_saves_settings_and_secret_is_write_only(org):
    admin = as_("admin")
    res = admin.get("/api/reports/completion-settings")
    assert res.status_code == 200 and res.data["notifySupervisor"] is True
    body = {
        "notifySupervisor": False,
        "hrEmails": "HR@lakewood.test; hr@lakewood.test, ops@lakewood.test",
        "hrMode": "daily",
        "attachWalletCard": True,
        "linkedinEnabled": True,
        "linkedinOrganizationId": "777",
        "webhookUrl": "https://lms.example.com/hook",
        "webhookSecret": "abc123",
    }
    res = admin.put("/api/reports/completion-settings", body, format="json")
    assert res.status_code == 200, res.data
    assert res.data["hrEmails"] == "hr@lakewood.test, ops@lakewood.test"
    assert res.data["webhookSecretSet"] is True and "webhookSecret" not in res.data
    with rls.bypass():
        saved = CompletionSettings.objects.get(tenant=org["tenant"])
    assert saved.webhook_secret and saved.webhook_secret != "abc123"
    assert delivery.webhook_secret(saved) == "abc123"


@pytest.mark.parametrize(
    "field,value",
    [
        ("hrEmails", "not-an-email"),
        ("webhookUrl", "http://lms.example.com/hook"),
        ("webhookUrl", "https://192.168.1.10/hook"),
        ("linkedinOrganizationId", "acme-co"),
    ],
)
def test_admin_settings_are_checked(org, field, value):
    body = {
        "notifySupervisor": True,
        "hrEmails": "",
        "hrMode": "each",
        "attachWalletCard": True,
        "linkedinEnabled": True,
        "linkedinOrganizationId": "",
        "webhookUrl": "",
        field: value,
    }
    res = as_("admin").put("/api/reports/completion-settings", body, format="json")
    assert res.status_code == 400 and field in res.data


def test_only_tenant_admins_change_settings(org):
    assert as_("worker").get("/api/reports/completion-settings").status_code == 403


def test_xapi_completion_carries_the_certificate(org, django_capture_on_commit_callbacks):
    from apps.accounts.mfa import encrypt
    from apps.standards.models import LrsConnection, Statement

    LrsConnection.objects.create(
        tenant=org["tenant"],
        endpoint="https://lrs.example.com/xapi",
        key="k",
        secret=encrypt("s"),
    )
    finish(org, django_capture_on_commit_callbacks)
    with rls.bypass():
        completed = [
            s.payload
            for s in Statement.objects.all()
            if s.payload["verb"]["display"]["en-US"] == "completed"
            and "/courses/" in s.payload["object"]["id"]
        ]
        cert = IssuedCertificate.objects.get()
    [statement] = completed
    extensions = statement["result"]["extensions"]
    code = certificates.display_code(cert.code)
    assert code in extensions.values()
    assert certificates.verify_url(cert.code) in extensions.values()
