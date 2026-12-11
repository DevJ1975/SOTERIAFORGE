"""Certificates of Completion as PDF: a learner's own, and an admin's batch."""

import io
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts.models import Role
from apps.audit.models import AuditEntry
from apps.learning.models import Enrollment
from apps.reports import certificates, client_export
from conftest import client_for, make_member, sign_in
from tests.content import build_course

pytestmark = pytest.mark.django_db


def as_(uid):
    return client_for(sign_in(uid))


@pytest.fixture
def setup(lakewood):
    admin = make_member(lakewood, "admin", Role.TENANT_ADMIN)
    make_member(lakewood, "teacher", Role.INSTRUCTOR)
    content = build_course(lakewood, admin)
    now = timezone.now()
    ada = make_member(lakewood, "ada", display_name="Ada Lovelace")
    ben = make_member(lakewood, "ben", display_name="Ben Okafor")
    content.done = Enrollment.objects.create(
        tenant=lakewood, course=content.course, member=ada, completed_at=now, progress_pct=100
    )
    content.open = Enrollment.objects.create(
        tenant=lakewood, course=content.course, member=ben, progress_pct=40
    )
    return content


def url(enrollment):
    return f"/api/reports/certificates/{enrollment.pk}"


def test_a_learner_downloads_their_own_certificate(setup):
    response = as_("ada").get(url(setup.done))
    assert response.status_code == 200
    assert response["Content-Type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")
    assert 'filename="certificate-' in response["Content-Disposition"]
    assert "ada-lovelace.pdf" in response["Content-Disposition"]
    entry = AuditEntry.objects.get(action="certificate.download")
    assert entry.target_id == str(setup.done.pk)


def test_nobody_else_and_no_unfinished_course(setup, acme):
    assert as_("ben").get(url(setup.done)).status_code == 404
    assert as_("ben").get(url(setup.open)).status_code == 404
    assert as_("teacher").get(url(setup.done)).status_code == 200
    assert as_("admin").get(url(setup.done)).status_code == 200
    make_member(acme, "outsider", Role.TENANT_ADMIN)
    assert as_("outsider").get(url(setup.done)).status_code == 404


def test_batch_for_staff_only(setup):
    assert as_("ada").get("/api/reports/certificates").status_code == 403
    response = as_("admin").get(f"/api/reports/certificates?courseId={setup.course.pk}")
    assert response.status_code == 200 and response.content.startswith(b"%PDF")
    entry = AuditEntry.objects.get(action="certificate.export")
    assert entry.details["count"] == 1
    old = timezone.localdate() - timedelta(days=400)
    empty = as_("admin").get(f"/api/reports/certificates?from={old}&to={old}")
    assert empty.status_code == 400
    assert as_("admin").get("/api/reports/certificates?courseId=nope").status_code == 400


def test_batch_cap(setup, monkeypatch):
    monkeypatch.setattr(certificates, "MAX_BATCH", 0)
    assert as_("admin").get("/api/reports/certificates").status_code == 400


@pytest.mark.parametrize("rust", [True, False])
def test_both_renderers_make_one_page_per_certificate(setup, monkeypatch, rust):
    if rust and client_export.forge_report is None:
        pytest.skip("forge_report wheel not installed")
    if not rust:
        monkeypatch.setattr(certificates, "forge_report", None)
    enrollments = [setup.done, setup.done, setup.done]
    pdf = certificates.render(setup.course.tenant, enrollments)
    pypdf = pytest.importorskip("pypdf")
    reader = pypdf.PdfReader(io.BytesIO(pdf))
    assert len(reader.pages) == 3
    text = reader.pages[0].extract_text()
    assert "Ada Lovelace" in text and "certificate of completion" in text.lower()
