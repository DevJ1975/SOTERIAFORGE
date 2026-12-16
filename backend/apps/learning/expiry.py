"""Reminders before a certificate expires (default 90, 60 and 30 days) and once after.

Run daily by `manage.py send_certificate_reminders`. For each tenant:

- The learner gets one email per reminder point, when they have an email address.
  Training the matrix already tracks with a refresher period (apps/workforce) is left
  to the matrix, so nobody gets the same reminder twice.
- Each tenant admin gets one digest listing every certificate that reached a reminder
  point that day (PIN-only learners included), if there are any.

Each certificate remembers the last reminder point sent (`reminded_days`). A missed day
catches up with only the most urgent point, never a burst of old ones. Only the newest
certificate of an enrollment is reminded: a renewed one has nothing left to warn about.
"""

from datetime import date

from django.conf import settings
from django.db import transaction
from django.db.models import Max

from apps.accounts.models import Member, Role
from apps.mailer import content, outbox
from apps.mailer.i18n import lang_for, long_date

from .models import IssuedCertificate


def point_for(days_left: int, remind_days: list[int]) -> int | None:
    """The reminder point a certificate with `days_left` has reached: the smallest
    threshold at or above it, 0 once expired, None while still far off."""
    if days_left < 0:
        return 0
    reached = [d for d in remind_days if days_left <= d]
    return min(reached) if reached else None


def _base_url(member) -> str:
    from apps.accounts.emails import _base_url as base

    return base(member)


def _matrix_tracked(tenant) -> set[tuple]:
    """(member, course) pairs whose expiry the training matrix already reminds about."""
    try:
        from apps.workforce.models import TrainingAssignment
    except ImportError:  # pragma: no cover
        return set()
    if not tenant.has_module("training_matrix"):
        return set()
    return set(
        TrainingAssignment.objects.filter(
            tenant=tenant,
            status=TrainingAssignment.Status.ACTIVE,
            refresher_months__isnull=False,
        ).values_list("member_id", "course_id")
    )


def due(tenant, today: date, remind_days: list[int] | None = None):
    """[(certificate, point)] that reach a new reminder point today, newest cycle only."""
    remind_days = remind_days if remind_days is not None else settings.CERTIFICATE_REMIND_DAYS
    if not remind_days:
        return []
    horizon = today.toordinal() + max(remind_days)
    newest = _newest_cycles(tenant)
    found = []
    candidates = (
        IssuedCertificate.objects.filter(
            tenant=tenant,
            expires_on__isnull=False,
            revoked_at__isnull=True,
            enrollment__member__status=Member.Status.ACTIVE,
        )
        .exclude(reminded_days=0)
        .select_related("enrollment__member", "enrollment__course")
        .order_by("expires_on", "recipient")
    )
    for cert in candidates:
        if cert.expires_on.toordinal() > horizon or newest.get(cert.enrollment_id) != cert.cycle:
            continue
        point = point_for((cert.expires_on - today).days, remind_days)
        if point is None or (cert.reminded_days is not None and point >= cert.reminded_days):
            continue
        found.append((cert, point))
    return found


def _when(point: int, expires_on: date, lang: str = "en") -> str:
    day = long_date(expires_on, lang)
    if lang == "es":
        return f"venció el {day}" if point == 0 else f"vence el {day} (aviso de {point} días)"
    return f"expired {day}" if point == 0 else f"expires {day} ({point}-day notice)"


def send_reminders(tenant, today: date, remind_days: list[int] | None = None) -> int:
    """Send today's reminders for one tenant. Returns the number of emails queued."""
    items = due(tenant, today, remind_days)
    if not items:
        return 0
    tracked = _matrix_tracked(tenant)
    sent = 0
    digest = []
    for cert, point in items:
        enrollment = cert.enrollment
        learner = enrollment.member
        with transaction.atomic():
            # Claim the point first so a re-run (or a second worker) never sends it twice.
            claimed = (
                IssuedCertificate.objects.filter(pk=cert.pk)
                .exclude(reminded_days__lte=point)
                .update(reminded_days=point)
            )
            if not claimed:
                continue
            # Worded per admin later, in each admin's language.
            digest.append((cert.recipient, cert.course_title, point, cert.expires_on))
            if learner.email and (learner.pk, enrollment.course_id) not in tracked:
                days_left = max(0, (cert.expires_on - today).days)
                lang = lang_for(learner, tenant)
                message = content.certificate_expiring(
                    learner.label,
                    cert.course_title,
                    long_date(cert.expires_on, lang),
                    days_left if point else 0,
                    _base_url(learner) + "/",
                    lang=lang,
                )
                kind = "certificate_expired" if point == 0 else "certificate_expiring"
                if outbox.send(kind, learner.email, message, tenant=tenant, member=learner):
                    sent += 1
    if digest:
        sent += _admin_digest(tenant, digest)
    return sent


def _admin_digest(tenant, rows: list[tuple]) -> int:
    sent = 0
    admins = Member.objects.filter(
        tenant=tenant, role=Role.TENANT_ADMIN, status=Member.Status.ACTIVE
    ).exclude(email="")
    for admin in admins:
        lang = lang_for(admin, tenant)
        items = [f"{who}: {course}, {_when(point, day, lang)}" for who, course, point, day in rows]
        message = content.certificate_expiry_digest(
            admin.label,
            items,
            f"{_base_url(admin)}/client-report#expiring",
            lang=lang,
        )
        if outbox.send(
            "certificate_expiry_digest", admin.email, message, tenant=tenant, member=admin
        ):
            sent += 1
    return sent


def _newest_cycles(tenant) -> dict:
    return {
        row["enrollment_id"]: row["top"]
        for row in IssuedCertificate.objects.filter(tenant=tenant)
        .values("enrollment_id")
        .annotate(top=Max("cycle"))
    }


def expiring(tenant, today: date, within_days: int) -> list[IssuedCertificate]:
    """Certificates expiring within `within_days` or already expired (newest cycle, not
    revoked, active learners), soonest first: the admin list."""
    newest = _newest_cycles(tenant)
    rows = (
        IssuedCertificate.objects.filter(
            tenant=tenant,
            expires_on__isnull=False,
            expires_on__lte=date.fromordinal(today.toordinal() + within_days),
            revoked_at__isnull=True,
            enrollment__member__status=Member.Status.ACTIVE,
        )
        .select_related("enrollment__member")
        .order_by("expires_on", "recipient")
    )
    return [c for c in rows if newest.get(c.enrollment_id) == c.cycle]
