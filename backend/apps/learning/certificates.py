"""Issued certificates: the check code, the expiry date, and the public check.

A certificate is issued when a learner finishes a course (one per pass, so a refresher
gets a new one). Older completions get theirs the first time a certificate is drawn.
The code goes on the PDF as text and as a QR code pointing at the public verification
page (`verify_url`), where a supervisor or inspector sees whether it is current.
"""

import calendar
import secrets
from dataclasses import dataclass
from datetime import date

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.tenants import rls

from .models import Enrollment, IssuedCertificate

# Crockford's base32 without I, L, O, U: nothing to misread on a printed page.
ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
CODE_LENGTH = 12  # 60 bits: far too many to guess, even without the rate limit


class Status:
    CURRENT = "current"
    EXPIRED = "expired"
    REVOKED = "revoked"
    # A newer certificate for the same course replaced this one (a refresher).
    RENEWED = "renewed"


def new_code() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))


def display_code(code: str) -> str:
    return "-".join(code[i : i + 4] for i in range(0, len(code), 4))


def normalize_code(raw: str) -> str:
    """What a person typed or scanned, as stored: upper case, no dashes or spaces,
    and the look-alikes read the way Crockford base32 reads them."""
    cleaned = "".join(ch for ch in (raw or "").upper() if ch.isalnum())
    return cleaned.translate(str.maketrans({"O": "0", "I": "1", "L": "1"}))


def verify_url(code: str = "") -> str:
    base = settings.CERTIFICATE_VERIFY_URL.rstrip("/")
    return f"{base}/{display_code(code)}" if code else base


def add_months(day: date, months: int) -> date:
    month = day.month - 1 + months
    year = day.year + month // 12
    month = month % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def expiry_for(course, completed_at) -> date | None:
    if not course.valid_for_months:
        return None
    return add_months(timezone.localtime(completed_at).date(), course.valid_for_months)


def issue(enrollment: Enrollment) -> IssuedCertificate | None:
    """The certificate for the enrollment's finished pass, issuing it the first time.

    `enrollment` needs member and course loaded. None when it isn't finished."""
    if enrollment.completed_at is None:
        return None
    found = IssuedCertificate.objects.filter(enrollment=enrollment, cycle=enrollment.cycle).first()
    if found:
        return found
    for _ in range(5):  # a code clash is astronomically rare; retry with a new one
        try:
            with transaction.atomic():
                return IssuedCertificate.objects.create(
                    tenant_id=enrollment.tenant_id,
                    enrollment=enrollment,
                    cycle=enrollment.cycle,
                    code=new_code(),
                    recipient=enrollment.member.label[:300],
                    course_title=enrollment.course.title[:300],
                    # The version the pass was finished on. Blank for a pass finished
                    # before versions were recorded: we don't guess which one it was.
                    course_version=enrollment.completed_version,
                    completed_at=enrollment.completed_at,
                    expires_on=expiry_for(enrollment.course, enrollment.completed_at),
                )
        except IntegrityError:
            found = IssuedCertificate.objects.filter(
                enrollment=enrollment, cycle=enrollment.cycle
            ).first()
            if found:  # issued by a concurrent request
                return found
    raise RuntimeError("could not issue a unique certificate code")


def issue_many(enrollments) -> dict:
    """{enrollment id: certificate} for finished enrollments (member, course loaded)."""
    enrollments = [e for e in enrollments if e.completed_at is not None]
    existing = {
        (c.enrollment_id, c.cycle): c
        for c in IssuedCertificate.objects.filter(enrollment__in=[e.pk for e in enrollments])
    }
    return {e.pk: existing.get((e.pk, e.cycle)) or issue(e) for e in enrollments}


def status_of(cert: IssuedCertificate, today: date, newer: IssuedCertificate | None = None):
    if cert.revoked_at:
        return Status.REVOKED
    if newer is not None:
        return Status.RENEWED
    if cert.expires_on and cert.expires_on < today:
        return Status.EXPIRED
    return Status.CURRENT


@dataclass(frozen=True)
class Check:
    status: str
    certificate: IssuedCertificate
    issuer: str
    # When renewed: the newer certificate's expiry (None: it never expires).
    renewed_until: date | None = None


def check(raw_code: str, today: date | None = None) -> Check | None:
    """The public check. Looks across tenants: the code alone identifies a certificate."""
    code = normalize_code(raw_code)
    if len(code) != CODE_LENGTH:
        return None
    today = today or timezone.localdate()
    with rls.bypass():
        cert = IssuedCertificate.objects.select_related("tenant").filter(code=code).first()
        if cert is None:
            return None
        newer = (
            IssuedCertificate.objects.filter(
                enrollment_id=cert.enrollment_id, cycle__gt=cert.cycle, revoked_at__isnull=True
            )
            .order_by("-cycle")
            .first()
        )
    status = status_of(cert, today, newer)
    return Check(
        status=status,
        certificate=cert,
        issuer=cert.tenant.name,
        renewed_until=newer.expires_on if newer else None,
    )
