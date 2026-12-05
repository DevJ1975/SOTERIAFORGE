"""Training matrix logic: turning positions into enrollments, and training status.

Rules (kept in one place so the API and the daily job agree):

- Each requirement of each position an employee holds becomes a `TrainingAssignment`.
  It unlocks `start_offset_days` after the position start and is due
  `due_within_days` after unlocking.
- On or after the unlock date, and once the course is published, the assignment is
  enrolled. An existing enrollment (assigned by hand, or by another position) is
  reused and never reset; its due date only moves earlier.
- When a requirement is removed or a position ends, training the employee never
  started is withdrawn. Anything with progress stays, marked "not required".
"""

import calendar
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.utils import timezone

from apps.accounts.models import Member
from apps.learning.models import Enrollment, LessonProgress, PublishStatus
from apps.learning.progress import start_new_cycle

from .models import PositionAssignment, PositionRequirement, TrainingAssignment

DUE_SOON_DAYS = 7
EXPIRING_DAYS = 30
# A certification's course reopens this many days before it expires (the refresher).
REOPEN_DAYS = EXPIRING_DAYS


def add_months(day: date, months: int) -> date:
    month = day.month - 1 + months
    year = day.year + month // 12
    month = month % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def end_of_day(day: date) -> datetime:
    return timezone.make_aware(datetime.combine(day, time(23, 59, 59)))


def schedule_for(
    assignment: PositionAssignment, req: PositionRequirement
) -> tuple[date, date | None]:
    available = assignment.starts_on + timedelta(days=req.start_offset_days)
    due = available + timedelta(days=req.due_within_days) if req.due_within_days else None
    return available, due


def _open_assignments(member: Member, today: date):
    return PositionAssignment.objects.filter(member=member).exclude(ends_on__lte=today)


def _started(enrollment: Enrollment) -> bool:
    return (
        enrollment.completed_at is not None
        or enrollment.progress_pct > 0
        or LessonProgress.objects.filter(enrollment=enrollment).exists()
    )


def _withdraw(training: TrainingAssignment) -> None:
    """The requirement no longer applies: drop it if never started, else keep it as history."""
    enrollment = training.enrollment
    if enrollment is None:
        training.delete()
        return
    others = (
        TrainingAssignment.objects.filter(enrollment=enrollment)
        .exclude(pk=training.pk)
        .exclude(status=TrainingAssignment.Status.NOT_REQUIRED)
    )
    if not _started(enrollment) and not others.exists():
        owned = training.created_enrollment
        training.delete()
        if owned and not TrainingAssignment.objects.filter(enrollment=enrollment).exists():
            try:
                with transaction.atomic():
                    enrollment.delete()
            except ProtectedError:  # e.g. a launch session points at it: keep it
                pass
        return
    if not _started(enrollment):
        training.delete()  # another requirement still covers this enrollment
        return
    training.status = TrainingAssignment.Status.NOT_REQUIRED
    training.save(update_fields=["status", "updated_at"])


def _enroll(training: TrainingAssignment, assigned_by: Member | None) -> None:
    course = training.course
    enrollment = Enrollment.objects.filter(course=course, member=training.member).first()
    created = False
    if enrollment is None:
        try:
            with transaction.atomic():
                enrollment = Enrollment.objects.create(
                    tenant_id=training.tenant_id,
                    course=course,
                    member=training.member,
                    assigned_by=assigned_by,
                    due_at=end_of_day(training.due_on) if training.due_on else None,
                )
                created = True
        except IntegrityError:  # enrolled concurrently
            enrollment = Enrollment.objects.get(course=course, member=training.member)
    if not created and training.due_on:
        due = end_of_day(training.due_on)
        if enrollment.completed_at is None and (
            enrollment.due_at is None or due < enrollment.due_at
        ):
            enrollment.due_at = due
            enrollment.save(update_fields=["due_at", "updated_at"])
    training.enrollment = enrollment
    training.created_enrollment = created
    training.status = TrainingAssignment.Status.ACTIVE
    training.save(update_fields=["enrollment", "created_enrollment", "status", "updated_at"])


@dataclass
class SyncResult:
    enrolled: int = 0
    scheduled: int = 0
    withdrawn: int = 0
    reopened: int = 0


def reopen_for_refresher(
    training: TrainingAssignment,
    *,
    due_on: date,
    actor: Member | None = None,
    reason: str = "refresher",
) -> bool:
    """Start the retake of a finished course; every requirement sharing the enrollment
    gets the retake's due date. False when the course isn't finished."""
    enrollment = training.enrollment
    if enrollment is None:
        return False
    if start_new_cycle(enrollment, due_at=end_of_day(due_on), reason=reason, actor=actor) is None:
        return False
    TrainingAssignment.objects.filter(enrollment=enrollment).update(refresher_due_on=due_on)
    training.refresher_due_on = due_on
    training.enrollment.refresh_from_db()
    return True


def _reopen_due_refreshers(member: Member, today: date, actor: Member | None) -> int:
    reopened = 0
    trainings = TrainingAssignment.objects.filter(
        member=member,
        status=TrainingAssignment.Status.ACTIVE,
        refresher_months__isnull=False,
        enrollment__completed_at__isnull=False,
    ).select_related("enrollment")
    done: set = set()
    for training in trainings:
        if training.enrollment_id in done:
            continue
        expiry = expires_on(training)
        if expiry is not None and expiry - today <= timedelta(days=REOPEN_DAYS):
            # An already-expired certification gets a short window rather than a past due date.
            due = max(expiry, today + timedelta(days=DUE_SOON_DAYS))
            if reopen_for_refresher(training, due_on=due, actor=actor):
                reopened += 1
            done.add(training.enrollment_id)
    return reopened


def sync_member(
    member: Member, *, today: date | None = None, actor: Member | None = None
) -> SyncResult:
    """Bring one employee's training in line with the positions they hold."""
    today = today or timezone.localdate()
    result = SyncResult()
    with transaction.atomic():
        wanted: dict[tuple, tuple] = {}
        for pa in _open_assignments(member, today).select_related("position"):
            if not pa.position.active:
                continue
            for req in pa.position.requirements.select_related("course"):
                wanted[(pa.pk, req.course_id)] = (pa, req)

        existing = {
            (t.position_assignment_id, t.course_id): t
            for t in TrainingAssignment.objects.filter(member=member).select_related(
                "enrollment", "course"
            )
        }
        for key, training in existing.items():
            if key not in wanted and training.status != TrainingAssignment.Status.NOT_REQUIRED:
                _withdraw(training)
                result.withdrawn += 1

        for key, (pa, req) in wanted.items():
            available, due = schedule_for(pa, req)
            training = existing.get(key)
            if training is None:
                training = TrainingAssignment.objects.create(
                    tenant_id=member.tenant_id,
                    member=member,
                    course=req.course,
                    position_assignment=pa,
                    requirement=req,
                    onboarding=req.onboarding,
                    available_on=available,
                    due_on=due,
                    refresher_months=req.refresher_months,
                )
            else:
                changed = (
                    training.requirement_id != req.pk
                    or training.onboarding != req.onboarding
                    or training.available_on != available
                    or training.due_on != due
                    or training.refresher_months != req.refresher_months
                    or training.status == TrainingAssignment.Status.NOT_REQUIRED
                )
                if changed:
                    training.requirement = req
                    training.onboarding = req.onboarding
                    training.available_on = available
                    training.due_on = due
                    training.refresher_months = req.refresher_months
                    if training.status == TrainingAssignment.Status.NOT_REQUIRED:
                        training.status = (
                            TrainingAssignment.Status.ACTIVE
                            if training.enrollment_id
                            else TrainingAssignment.Status.SCHEDULED
                        )
                    training.save()
            if training.status == TrainingAssignment.Status.SCHEDULED:
                if available <= today and req.course.status == PublishStatus.PUBLISHED:
                    _enroll(training, actor)
                    result.enrolled += 1
                else:
                    result.scheduled += 1
        result.reopened = _reopen_due_refreshers(member, today, actor)
    return result


def members_holding(position) -> list[Member]:
    ids = (
        PositionAssignment.objects.filter(position=position)
        .values_list("member_id", flat=True)
        .distinct()
    )
    return list(Member.objects.filter(pk__in=ids))


def sync_position(position, *, actor: Member | None = None) -> None:
    for member in members_holding(position):
        sync_member(member, actor=actor)


# ---------------------------------------------------------------- status


class State:
    NOT_REQUIRED = "not_required"
    SCHEDULED = "scheduled"
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    DUE_SOON = "due_soon"
    OVERDUE = "overdue"
    COMPLETED = "completed"
    EXPIRING = "expiring"
    EXPIRED = "expired"


def expires_on(training: TrainingAssignment) -> date | None:
    e = training.enrollment
    if e is None or e.completed_at is None or not training.refresher_months:
        return None
    return add_months(timezone.localtime(e.completed_at).date(), training.refresher_months)


def state_of(training: TrainingAssignment, today: date) -> str:
    if training.status == TrainingAssignment.Status.NOT_REQUIRED:
        return State.NOT_REQUIRED
    e = training.enrollment
    if training.status == TrainingAssignment.Status.SCHEDULED or e is None:
        return State.SCHEDULED
    if e.completed_at is not None:
        expiry = expires_on(training)
        if expiry is None:
            return State.COMPLETED
        if expiry <= today:
            return State.EXPIRED
        if expiry - today <= timedelta(days=EXPIRING_DAYS):
            return State.EXPIRING
        return State.COMPLETED
    due = training.effective_due_on
    if due is not None:
        if due < today:
            return State.OVERDUE
        if due - today <= timedelta(days=DUE_SOON_DAYS):
            return State.DUE_SOON
    return State.IN_PROGRESS if e.progress_pct > 0 else State.NOT_STARTED


# Worst first: a cell covering several requirements shows the most urgent one.
SEVERITY = [
    State.OVERDUE,
    State.EXPIRED,
    State.DUE_SOON,
    State.EXPIRING,
    State.NOT_STARTED,
    State.IN_PROGRESS,
    State.SCHEDULED,
    State.COMPLETED,
    State.NOT_REQUIRED,
]


def worst(states: list[str]) -> str:
    return min(states, key=SEVERITY.index)
