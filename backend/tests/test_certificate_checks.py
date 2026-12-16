"""Certificate check codes, the public verification API, and expiry reminders."""

import io
from datetime import UTC, date, datetime, timedelta

import pytest
from django.core import mail
from django.core.management import call_command

from apps.accounts.models import Member, Role
from apps.learning import certificates as issued
from apps.learning import expiry
from apps.learning.models import Enrollment, IssuedCertificate
from apps.reports import certificates, client_export
from apps.tenants import rls
from conftest import client_for, make_member, sign_in
from tests.content import build_course

pytestmark = pytest.mark.django_db

DONE = datetime(2026, 1, 15, 15, 0, tzinfo=UTC)


@pytest.fixture
def setup(lakewood):
    admin = make_member(lakewood, "admin", Role.TENANT_ADMIN, display_name="Dana Admin")
    content = build_course(lakewood, admin)
    content.course.valid_for_months = 36
    content.course.save()
    ada = make_member(lakewood, "ada", display_name="Ada Lovelace")
    content.done = Enrollment.objects.create(
        tenant=lakewood, course=content.course, member=ada, completed_at=DONE, progress_pct=100
    )
    content.admin = admin
    content.ada = ada
    return content


def test_codes_are_unambiguous_and_forgiving():
    code = issued.new_code()
    assert len(code) == 12 and not set(code) & set("ILOU")
    assert issued.display_code("ABCDEFGHJKMN") == "ABCD-EFGH-JKMN"
    assert issued.normalize_code(" abcd-efgh-jkmn ") == "ABCDEFGHJKMN"
    assert issued.normalize_code("O1L") == "011"


def test_add_months_clamps_to_the_month_end():
    assert issued.add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert issued.add_months(date(2026, 1, 15), 36) == date(2029, 1, 15)


def test_issue_once_per_cycle_with_expiry(setup):
    cert = issued.issue(setup.done)
    assert issued.issue(setup.done).pk == cert.pk
    assert cert.recipient == "Ada Lovelace"
    assert cert.expires_on == date(2029, 1, 15)
    setup.done.cycle = 2
    setup.done.save()
    assert issued.issue(setup.done).pk != cert.pk


def test_no_expiry_without_a_validity_period(setup):
    setup.course.valid_for_months = None
    setup.course.save()
    setup.done.course.refresh_from_db()
    assert issued.issue(setup.done).expires_on is None


def test_finishing_a_course_issues_its_certificate(
    setup, lakewood, django_capture_on_commit_callbacks
):
    from apps.learning.progress import complete_lesson

    ben = make_member(lakewood, "ben", display_name="Ben Okafor")
    enrollment = Enrollment.objects.create(tenant=lakewood, course=setup.course, member=ben)
    rls.set_tenant(lakewood.pk)
    with django_capture_on_commit_callbacks(execute=True):
        for lesson in (setup.video, setup.checked, setup.exam):
            complete_lesson(enrollment, lesson, score=100)
    cert = IssuedCertificate.objects.get(enrollment=enrollment)
    assert cert.recipient == "Ben Okafor" and cert.expires_on is not None
    email = next(m for m in mail.outbox if m.to == ["ben@example.com"])
    assert issued.display_code(cert.code) in email.body
    assert "valid until" in email.body


def check(code):
    return client_for(None).get(f"/api/public/certificates/{code}")


def test_public_check_shows_status_without_signing_in(setup):
    cert = issued.issue(setup.done)
    response = check(issued.display_code(cert.code).lower())
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "current"
    assert body["recipient"] == "Ada Lovelace"
    assert body["issuer"] == "Lakewood University"
    assert body["expiresOn"] == "2029-01-15"
    assert response["Cache-Control"] == "no-store"
    assert set(body) == {
        "status",
        "code",
        "recipient",
        "course",
        "courseVersion",
        "issuer",
        "completedOn",
        "expiresOn",
        "renewedUntil",
    }
    assert check("AAAA-AAAA-AAAA").status_code == 404
    assert check("short").status_code == 404


def test_public_check_expired_revoked_and_renewed(setup):
    cert = issued.issue(setup.done)
    with rls.bypass():
        IssuedCertificate.objects.filter(pk=cert.pk).update(expires_on=date(2020, 1, 1))
    assert check(cert.code).json()["status"] == "expired"

    setup.done.cycle = 2
    setup.done.save()
    newer = issued.issue(setup.done)
    body = check(cert.code).json()
    assert body["status"] == "renewed" and body["renewedUntil"] == str(newer.expires_on)

    with rls.bypass():
        IssuedCertificate.objects.filter(pk=newer.pk).update(revoked_at=DONE)
    assert check(newer.code).json()["status"] == "revoked"


def test_certificate_pdf_shows_code_expiry_and_qr(setup, monkeypatch):
    pypdf = pytest.importorskip("pypdf")
    for rust in (True, False):
        if rust and (
            client_export.forge_report is None
            or getattr(client_export.forge_report, "CERTIFICATE_SPEC", 1) < 2
        ):
            continue
        if not rust:
            monkeypatch.setattr(certificates, "forge_report", None)
        pdf = certificates.render(setup.course.tenant, [setup.done])
        text = pypdf.PdfReader(io.BytesIO(pdf)).pages[0].extract_text()
        cert = IssuedCertificate.objects.get(enrollment=setup.done)
        assert issued.display_code(cert.code) in text
        assert "VALID UNTIL" in text and "15 January 2029" in text
        assert "SCAN TO VERIFY" in text


def test_spec_carries_qr_url(setup, settings):
    settings.CERTIFICATE_VERIFY_URL = "https://soteriaforge.online/verify"
    spec = certificates.spec(setup.course.tenant, [setup.done])
    item = spec["certificates"][0]
    assert item["qr"].startswith("https://soteriaforge.online/verify/")
    assert item["expiresOn"] == "15 January 2029"


# --- reminders ---------------------------------------------------------------------
def run(day):
    out = io.StringIO()
    call_command("send_certificate_reminders", date=str(day), stdout=out)
    return out.getvalue()


def subjects():
    return sorted((m.to[0], m.subject) for m in mail.outbox)


def test_reminders_at_90_60_30_and_after_expiry(setup):
    issued.issue(setup.done)  # expires 2029-01-15
    run(date(2028, 9, 1))  # 136 days out
    assert mail.outbox == []

    run(date(2028, 10, 17))  # 90 days
    assert subjects() == [
        ("ada@example.com", "Your certificate expires in 90 days: " + setup.course.title),
        ("admin@example.com", "Certifications expiring soon (1)"),
    ]
    run(date(2028, 10, 18))  # same point: nothing again
    assert len(mail.outbox) == 2

    mail.outbox.clear()
    run(date(2028, 12, 16))  # missed 60, now at 30: only the 30-day notice
    assert ("ada@example.com", "Your certificate expires in 30 days: " + setup.course.title) in (
        subjects()
    )
    assert len(mail.outbox) == 2

    mail.outbox.clear()
    run(date(2029, 1, 16))
    assert ("ada@example.com", "Your certificate has expired: " + setup.course.title) in (
        subjects()
    )
    digest = next(m for m in mail.outbox if m.to == ["admin@example.com"])
    assert "Ada Lovelace" in digest.body and "expired January 15, 2029" in digest.body
    mail.outbox.clear()
    run(date(2029, 2, 1))
    assert mail.outbox == []


def test_no_reminders_once_renewed_or_for_inactive_learners(setup, lakewood):
    issued.issue(setup.done)
    setup.done.cycle = 2
    setup.done.completed_at = datetime(2028, 10, 1, tzinfo=UTC)
    setup.done.save()
    issued.issue(setup.done)  # renewed: expires 2031
    run(date(2028, 10, 17))
    assert mail.outbox == []

    ben = make_member(lakewood, "ben", display_name="Ben")
    gone = Enrollment.objects.create(
        tenant=lakewood, course=setup.course, member=ben, completed_at=DONE, progress_pct=100
    )
    issued.issue(gone)
    Member.objects.filter(pk=ben.pk).update(status=Member.Status.DEACTIVATED)
    run(date(2028, 10, 17))
    assert mail.outbox == []


def test_pin_only_learner_appears_in_the_admin_digest(setup, lakewood):
    pin = Member.objects.create(
        tenant=lakewood, username="pat", display_name="Pat Pin", role=Role.LEARNER
    )
    e = Enrollment.objects.create(
        tenant=lakewood, course=setup.course, member=pin, completed_at=DONE, progress_pct=100
    )
    issued.issue(e)
    run(date(2028, 10, 17))
    digest = next(m for m in mail.outbox if m.to == ["admin@example.com"])
    assert "Pat Pin" in digest.body


def test_point_for():
    days = [90, 60, 30]
    assert expiry.point_for(91, days) is None
    assert expiry.point_for(90, days) == 90
    assert expiry.point_for(45, days) == 60
    assert expiry.point_for(0, days) == 30
    assert expiry.point_for(-1, days) == 0


# --- admin list and course setting ------------------------------------------------
def test_expiring_list_for_staff(setup):
    cert = issued.issue(setup.done)
    soon = date.today() + timedelta(days=45)
    IssuedCertificate.objects.filter(pk=cert.pk).update(expires_on=soon)
    admin = client_for(sign_in("admin"))
    rows = admin.get("/api/reports/certificates/expiring").json()
    assert [r["recipient"] for r in rows] == ["Ada Lovelace"]
    assert rows[0]["expiresOn"] == str(soon) and rows[0]["daysLeft"] in (44, 45, 46)
    assert admin.get("/api/reports/certificates/expiring?days=30").json() == []
    assert client_for(sign_in("ada")).get("/api/reports/certificates/expiring").status_code == 403


def test_course_valid_for_months_is_editable(setup):
    admin = client_for(sign_in("admin"))
    url = f"/api/courses/{setup.course.pk}"
    response = admin.patch(url, {"validForMonths": 24}, format="json")
    assert response.status_code == 200, response.content
    assert response.json()["validForMonths"] == 24
    assert (
        admin.patch(url, {"validForMonths": None}, format="json").json()["validForMonths"] is None
    )
    assert admin.patch(url, {"validForMonths": 0}, format="json").status_code == 400


def test_erasure_withdraws_certificates_and_export_lists_them(setup, lakewood):
    from apps.accounts.models import Member as M

    cert = issued.issue(setup.done)
    root = M.objects.create(email="root@example.com", role=Role.SUPERADMIN, tenant=None)
    as_root = client_for(sign_in("root"))
    exported = as_root.get(f"/api/members/{setup.ada.pk}/export")
    assert exported.status_code == 200
    assert any(c["code"] == cert.code for c in exported.json()["certificates"])
    response = as_root.post(f"/api/members/{setup.ada.pk}/erase", {"confirm": True}, format="json")
    assert response.status_code == 204, response.content
    body = check(cert.code).json()
    assert body["status"] == "revoked" and body["recipient"] == "Deleted user"
    assert root.pk
