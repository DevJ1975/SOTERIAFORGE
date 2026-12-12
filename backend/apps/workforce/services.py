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

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from django.db import IntegrityError, transaction
from django.db.models import F, ProtectedError
from django.utils import timezone

from apps.accounts.models import Member
from apps.learning.languages import course_for_language, family_ids
from apps.learning.models import Enrollment, LessonProgress, PublishStatus
from apps.learning.progress import start_new_cycle

from . import rules
from .models import PositionAssignment, PositionRequirement, TrainingAssignment
from .rules import DUE_SOON_DAYS, EXPIRING_DAYS, REOPEN_DAYS, SEVERITY, State  # noqa: F401

# The rules themselves live in `rules` (Rust `forge_matrix`, or its Python copy).
add_months = rules.add_months
expires_on = rules.expires_on
state_of = rules.state_of
worst = rules.worst


def end_of_day(day: date) -> datetime:
    return timezone.make_aware(datetime.combine(day, time(23, 59, 59)))


def schedule_for(
    assignment: PositionAssignment, req: PositionRequirement
) -> tuple[date, date | None]:
    return rules.schedule(assignment.starts_on, req.start_offset_days, req.due_within_days)


def _open_assignments(member: Member, today: date):
    return PositionAssignment.objects.filter(member=member).exclude(ends_on__lte=today)


def _started(enrollment: Enrollment) -> bool:
    return (
        enrollment.completed_at is not None
        or enrollment.progress_pct > 0
        or LessonProgress.objects.filter(enrollment=enrollment).exists()
    )


def _hand_over(enrollment: Enrollment, *, owned: bool) -> None:
    """A requirement sharing `enrollment` went away: the ones left take it over (so a
    course the matrix created stays the matrix's to manage) and set its due date."""
    remaining = TrainingAssignment.objects.filter(
        enrollment=enrollment, status=TrainingAssignment.Status.ACTIVE
    )
    if owned:
        remaining.update(created_enrollment=True)
    _sync_due(enrollment)


def withdraw_all(assignment: PositionAssignment) -> None:
    """Withdraw every requirement of a position assignment before it is deleted (deleting
    it would otherwise drop the rows and leave matrix-made enrollments behind)."""
    for training in TrainingAssignment.objects.filter(position_assignment=assignment):
        _withdraw(training)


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
        _hand_over(enrollment, owned=training.created_enrollment)
        return
    training.status = TrainingAssignment.Status.NOT_REQUIRED
    training.save(update_fields=["status", "updated_at"])
    _hand_over(enrollment, owned=training.created_enrollment)


def _enroll(training: TrainingAssignment, assigned_by: Member | None) -> None:
    # The requirement names one course; the learner gets their own language's copy when a
    # published one exists, and an enrollment in any copy already meets it.
    course = course_for_language(training.course, training.member.language)
    enrollment = (
        Enrollment.objects.filter(course=course, member=training.member).first()
        or Enrollment.objects.filter(
            course_id__in=family_ids(training.course), member=training.member
        )
        .order_by(F("completed_at").desc(nulls_last=True), "-created_at")
        .first()
    )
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
    training.enrollment = enrollment
    training.created_enrollment = created
    training.status = TrainingAssignment.Status.ACTIVE
    training.save(update_fields=["enrollment", "created_enrollment", "status", "updated_at"])
    if not created:
        _sync_due(enrollment)


def _sync_due(enrollment: Enrollment) -> None:
    """Keep the enrollment's due date in step with the requirements that cover it.

    An enrollment the matrix created follows the earliest due date among its open
    requirements, so moving a start date (or changing position) moves it both ways. One
    someone assigned by hand keeps its own date unless a requirement needs it sooner.
    """
    if enrollment.completed_at is not None:
        return
    covering = list(
        TrainingAssignment.objects.filter(
            enrollment=enrollment, status=TrainingAssignment.Status.ACTIVE
        )
    )
    if not covering:
        return
    dues = [t.effective_due_on for t in covering if t.effective_due_on is not None]
    wanted = end_of_day(min(dues)) if dues else None
    matrix_owned = any(t.created_enrollment for t in covering)
    sooner = wanted is not None and (enrollment.due_at is None or wanted < enrollment.due_at)
    if (matrix_owned or sooner) and enrollment.due_at != wanted:
        enrollment.due_at = wanted
        enrollment.save(update_fields=["due_at", "updated_at"])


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


def reopens_on(training: TrainingAssignment, expiry: date) -> date:
    """The day a certification's course reopens for its refresher: 30 days before it
    expires, or half the certification's life when that is shorter (a 1-month refresher
    finished on Feb 1 expires 28 days later and must not reopen the day it is finished).
    Never before the day after it was finished."""
    completed = timezone.localtime(training.enrollment.completed_at).date()
    life = (expiry - completed).days
    window = min(REOPEN_DAYS, life // 2)
    return max(expiry - timedelta(days=window), completed + timedelta(days=1))


def _clear_finished_refreshers(member: Member) -> None:
    """A finished retake closes its refresher: drop the retake due date so the matrix
    shows the new expiry instead of an old due date."""
    TrainingAssignment.objects.filter(
        member=member, refresher_due_on__isnull=False, enrollment__completed_at__isnull=False
    ).update(refresher_due_on=None)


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
        if expiry is not None and today >= reopens_on(training, expiry):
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
                    if training.enrollment_id:
                        _sync_due(training.enrollment)
            if training.status == TrainingAssignment.Status.SCHEDULED:
                if available <= today and req.course.status == PublishStatus.PUBLISHED:
                    _enroll(training, actor)
                    result.enrolled += 1
                else:
                    result.scheduled += 1

        # Withdraw what no longer applies only now, so a course the new position also
        # requires is handed over rather than deleted and created again.
        for key, training in existing.items():
            if key not in wanted and training.status != TrainingAssignment.Status.NOT_REQUIRED:
                training.refresh_from_db()
                _withdraw(training)
                result.withdrawn += 1
        _clear_finished_refreshers(member)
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
