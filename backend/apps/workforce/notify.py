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

from . import services
from .models import (
    EmployeeProfile,
    MatrixSettings,
    NoticeRoute,
    NotifyPolicy,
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


def _event(
    training: TrainingAssignment, today: date, remind_days: list[int]
) -> tuple[str, str] | None:
    """(kind, dedupe suffix) of the reminder due today for this training, if any."""
    state = services.state_of(training, today)
    if state == State.OVERDUE:
        due = training.effective_due_on
        weeks = (today - due).days // 7
        return "overdue", f"{due}:w{weeks}"
    if state == State.EXPIRED:
        return "expired", str(services.expires_on(training))
    if state == State.EXPIRING:
        return "expiring", str(services.expires_on(training))
    open_states = (State.NOT_STARTED, State.IN_PROGRESS, State.DUE_SOON)
    if state in open_states and training.refresher_due_on:
        # Once per retake: the course has reopened for its refresher.
        key = f"{training.refresher_due_on}:c{training.enrollment.cycle}"
        if not TrainingNotice.objects.filter(key__endswith=f":refresher:{key}").exists():
            return "refresher", key
    if state in open_states and training.effective_due_on:
        left = (training.effective_due_on - today).days
        # The tightest reminder window we're inside, so a missed run still catches up once.
        hit = [d for d in remind_days if left <= d]
        if hit:
            window = min(hit)
            return f"due_{window}", f"{training.effective_due_on}"
    return None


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
    if route == NoticeRoute.AUTO:
        return NoticeRoute.EMPLOYEE if employee.email else NoticeRoute.SUPERVISOR
    return route


def recipients(rules: MatrixSettings, kind: str, employee: Member, route: str) -> tuple[bool, bool]:
    """(email the employee, email the supervisor) for one notice."""
    route = route_of(employee, route)
    to_employee = (
        route in (NoticeRoute.EMPLOYEE, NoticeRoute.BOTH)
        and bool(employee.email)
        and rules.notify_employee
    )
    if route in (NoticeRoute.SUPERVISOR, NoticeRoute.BOTH):
        to_supervisor = True  # the supervisor stands in for the employee: every notice
    elif rules.notify_supervisor == NotifyPolicy.ALWAYS:
        to_supervisor = True
    else:
        to_supervisor = rules.notify_supervisor == NotifyPolicy.OVERDUE and kind in (
            "overdue",
            "expired",
        )
    return to_employee, to_supervisor


def send_reminders(tenant, today: date) -> int:
    """Send today's reminders for one tenant. Returns the number of emails sent."""
    rules = settings_for(tenant)
    remind_days = rules.remind_days()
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
        .filter(member__status=Member.Status.ACTIVE)
    )
    # One email per (employee, course): several positions may require the same course.
    seen: set[tuple] = set()
    for training in trainings:
        if (training.member_id, training.course_id) in seen:
            continue
        event = _event(training, today, remind_days)
        if event is None:
            continue
        seen.add((training.member_id, training.course_id))
        kind, suffix = event
        employee = training.member
        base = f"{training.member_id}:{training.course_id}:{kind}:{suffix}"
        link = _base_url(employee) + "/"

        profile = profiles.get(employee.pk)
        route = profile.notify_route if profile else NoticeRoute.AUTO
        to_employee, to_supervisor = recipients(rules, kind, employee, route)
        boss = supervisor_members.get(supervisors.get(employee.pk))
        lone = not (boss and boss.email)
        if lone and route_of(employee, route) == NoticeRoute.SUPERVISOR and employee.email:
            to_employee = True  # no supervisor to reach: tell the employee directly
        if to_employee:
            subject, line = _wording(kind, training, employee, to_supervisor=False)
            if _deliver(
                tenant.pk, employee, kind, f"emp:{base}", subject, _body(employee, line, link)
            ):
                sent += 1

        if boss and boss.email and to_supervisor:
            subject, line = _wording(kind, training, employee, to_supervisor=True)
            body = _body(boss, line, _base_url(boss) + "/my-team")
            if _deliver(tenant.pk, boss, kind, f"sup:{boss.pk}:{base}", subject, body):
                sent += 1

    if rules.admin_digest and today.weekday() == 0:
        sent += _admin_digest(tenant, today)
    return sent


def _admin_digest(tenant, today: date) -> int:
    overdue: dict[str, list[str]] = defaultdict(list)
    trainings = (
        TrainingAssignment.objects.filter(tenant=tenant, status=TrainingAssignment.Status.ACTIVE)
        .select_related("enrollment", "course", "member")
        .filter(member__status=Member.Status.ACTIVE)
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
