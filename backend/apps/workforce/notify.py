"""Training reminders, sent by the daily `run_training_matrix` job.

- Employee: N days before the due date (default 7 and 1), when overdue (then weekly),
  and when a certification is about to expire or has expired.
- Supervisor: copied once training is overdue or expired (or always, per tenant
  settings). Each employee's `notify_route` can send every notice to the supervisor
  instead (no company email); `auto` does that for employees without an email.
- Tenant admins: a weekly digest of everything overdue (Mondays).

Each email has a `TrainingNotice.key`, so a re-run on the same day sends nothing new.
"""

import logging
from collections import defaultdict
from datetime import date, timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.db import IntegrityError, transaction

from apps.accounts.emails import _base_url
from apps.accounts.models import Member, Role

from . import rules, services
from .models import (
    EmployeeProfile,
    MatrixSettings,
    NoticeRoute,
    TrainingAssignment,
    TrainingNotice,
)
from .services import State

logger = logging.getLogger(__name__)


def settings_for(tenant) -> MatrixSettings:
    found = MatrixSettings.objects.filter(tenant=tenant).first()
    return found or MatrixSettings(tenant=tenant)


def _deliver(tenant_id, recipient: Member, kind: str, key: str, subject: str, body: str) -> bool:
    """Send once per `key`. A failed send rolls the notice back so the next run retries."""
    try:
        with transaction.atomic():
            TrainingNotice.objects.create(
                tenant_id=tenant_id, recipient=recipient, kind=kind, key=key
            )
            send_mail(
                subject, body, settings.DEFAULT_FROM_EMAIL, [recipient.email], fail_silently=False
            )
        return True
    except IntegrityError:  # already sent
        return False
    except Exception:  # SMTP trouble: log it and try again on the next run
        logger.exception("training reminder %s to %s failed", kind, recipient.pk)
        return False


def _notice_base(training: TrainingAssignment, kind: str, suffix: str) -> str:
    """The part of a notice key every recipient's copy shares: employee, course, event."""
    return f"{training.member_id}:{training.course_id}:{kind}:{suffix}"


def _refresher_sent(training: TrainingAssignment):
    """Has this employee's refresher notice for this course and cycle gone out (to them or
    their supervisor)? Matching the whole `<member>:<course>:refresher:<suffix>` tail
    keeps one employee's notice from counting for another with the same date and cycle."""

    def sent(suffix: str) -> bool:
        tail = _notice_base(training, "refresher", suffix)
        return TrainingNotice.objects.filter(
            tenant_id=training.tenant_id, key__endswith=f":{tail}"
        ).exists()

    return sent


def _event(
    training: TrainingAssignment, today: date, remind_days: list[int]
) -> tuple[str, str] | None:
    """(kind, dedupe suffix) of the reminder due today for this training, if any."""
    return rules.reminder(training, today, remind_days, _refresher_sent(training))


def _most_urgent_first(trainings, today: date) -> list[TrainingAssignment]:
    """Several positions can require the same course with different dates; the most
    urgent requirement decides the one notice the employee gets for it."""
    rows = list(trainings)
    order = rules.states(rows, today)
    return [
        t
        for _, t in sorted(
            zip(order, rows, strict=True),
            key=lambda p: (
                rules.SEVERITY.index(p[0]),
                p[1].effective_due_on or date.max,
                str(p[1].pk),
            ),
        )
    ]


# Who the daily job looks after: everyone but deactivated members. Invited members (a new
# hire who hasn't signed in yet) still get their training unlocked and their reminders.
NOTIFIABLE = (Member.Status.ACTIVE, Member.Status.INVITED)


def _wording(kind: str, training: TrainingAssignment, employee: Member, *, to_supervisor: bool):
    course = training.course.title
    who = f"{employee.label}'s" if to_supervisor else "Your"
    due = training.effective_due_on
    if kind == "refresher":
        return (
            f"Refresher open: {course}",
            f'{who} certification for "{course}" is coming up for renewal. The course is open '
            f"again and the refresher is due by {due:%B %-d, %Y}.",
        )
    if kind == "overdue":
        return (
            f"Overdue: {course}",
            f'{who} required training "{course}" was due on {due:%B %-d, %Y} '
            "and isn't finished yet.",
        )
    if kind == "expired":
        return (
            f"Certification expired: {course}",
            f'{who} certification for "{course}" expired on '
            f"{services.expires_on(training):%B %-d, %Y}. A refresher is required.",
        )
    if kind == "expiring":
        return (
            f"Refresher coming up: {course}",
            f'{who} certification for "{course}" expires on '
            f"{services.expires_on(training):%B %-d, %Y}. Plan the refresher now.",
        )
    return (
        f"Training due {due:%b %-d}: {course}",
        f'{who} required training "{course}" is due on {due:%B %-d, %Y}.',
    )


def _body(recipient: Member, line: str, link: str) -> str:
    return f"Hi {recipient.label},\n\n{line}\n\nOpen Soteria Forge: {link}\n"


def route_of(employee: Member, route: str) -> str:
    """Where this employee's notices go: `auto` becomes employee or supervisor."""
    return rules.route_of(route, bool(employee.email))


def recipients(
    matrix: MatrixSettings, kind: str, employee: Member, route: str
) -> tuple[bool, bool]:
    """(email the employee, email the supervisor) for one notice."""
    return rules.recipients(
        kind, route, bool(employee.email), matrix.notify_employee, matrix.notify_supervisor
    )


def send_reminders(tenant, today: date) -> int:
    """Send today's reminders for one tenant. Returns the number of emails sent."""
    settings_ = settings_for(tenant)
    remind_days = settings_.remind_days()
    profiles = {p.member_id: p for p in EmployeeProfile.objects.filter(tenant=tenant)}
    supervisors = {m: p.supervisor_id for m, p in profiles.items() if p.supervisor_id}
    supervisor_members = {
        m.pk: m
        for m in Member.objects.filter(
            pk__in=set(supervisors.values()), status=Member.Status.ACTIVE
        )
    }
    sent = 0
    trainings = (
        TrainingAssignment.objects.filter(tenant=tenant, status=TrainingAssignment.Status.ACTIVE)
        .select_related("enrollment", "course", "member")
        .filter(member__status__in=NOTIFIABLE)
    )
    # One email per (employee, course): several positions may require the same course.
    seen: set[tuple] = set()
    for training in _most_urgent_first(trainings, today):
        if (training.member_id, training.course_id) in seen:
            continue
        event = _event(training, today, remind_days)
        if event is None:
            continue
        seen.add((training.member_id, training.course_id))
        kind, suffix = event
        employee = training.member
        base = _notice_base(training, kind, suffix)
        link = _base_url(employee) + "/"

        profile = profiles.get(employee.pk)
        route = profile.notify_route if profile else NoticeRoute.AUTO
        boss = supervisor_members.get(supervisors.get(employee.pk))
        to_employee, to_supervisor = rules.deliveries(
            kind,
            route,
            bool(employee.email),
            settings_.notify_employee,
            settings_.notify_supervisor,
            bool(boss and boss.email),
        )
        if to_employee:
            subject, line = _wording(kind, training, employee, to_supervisor=False)
            if _deliver(
                tenant.pk, employee, kind, f"emp:{base}", subject, _body(employee, line, link)
            ):
                sent += 1

        if to_supervisor:
            subject, line = _wording(kind, training, employee, to_supervisor=True)
            body = _body(boss, line, _base_url(boss) + "/my-team")
            if _deliver(tenant.pk, boss, kind, f"sup:{boss.pk}:{base}", subject, body):
                sent += 1

    if settings_.admin_digest and today.weekday() == 0:
        sent += _admin_digest(tenant, today)
    return sent


def _admin_digest(tenant, today: date) -> int:
    overdue: dict[str, list[str]] = defaultdict(list)
    trainings = (
        TrainingAssignment.objects.filter(tenant=tenant, status=TrainingAssignment.Status.ACTIVE)
        .select_related("enrollment", "course", "member")
        .filter(member__status__in=NOTIFIABLE)
    )
    for t in trainings:
        if (
            services.state_of(t, today) == State.OVERDUE
            and t.course.title not in overdue[t.member.label]
        ):
            overdue[t.member.label].append(t.course.title)
    if not overdue:
        return 0
    lines = "\n".join(f"- {name}: {', '.join(sorted(c))}" for name, c in sorted(overdue.items()))
    week = today - timedelta(days=today.weekday())
    sent = 0
    admins = Member.objects.filter(
        tenant=tenant, role=Role.TENANT_ADMIN, status=Member.Status.ACTIVE
    ).exclude(email="")
    for admin in admins:
        body = (
            f"Hi {admin.label},\n\n{len(overdue)} employee(s) have overdue required "
            f"training:\n\n{lines}\n\nTraining matrix: {_base_url(admin)}/training-matrix\n"
        )
        key = f"digest:{tenant.pk}:{admin.pk}:{week}"
        if _deliver(
            tenant.pk, admin, "digest", key, f"Overdue training this week ({len(overdue)})", body
        ):
            sent += 1
    return sent
