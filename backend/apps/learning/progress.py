"""Server-authoritative lesson completion (port of `recordModuleCompletion`).

The enrollment row is locked for the whole decision, so two concurrent calls
(a quiz submission racing a completion, or an offline replay) agree on exactly
one first completion. That first completion is also where XP and the Pulse streak
are awarded (gamification.awards); badges join this path next.
"""

from dataclasses import dataclass, replace

from django.db import transaction
from django.utils import timezone

from apps.audit.models import record
from apps.gamification import badges
from apps.gamification.awards import Award, award_lesson
from apps.standards import events

from .models import Course, Enrollment, Lesson, LessonProgress


@dataclass(frozen=True)
class Completion:
    progress_pct: int
    completed: bool
    first_completion: bool
    award: Award | None = None  # set only on a first completion

    def as_json(self) -> dict:
        return {
            "progressPct": self.progress_pct,
            "completed": self.completed,
            "firstCompletion": self.first_completion,
            "award": self.award.as_json() if self.award else None,
        }


def lock_enrollment(enrollment: Enrollment) -> Enrollment:
    """Re-read the enrollment under a row lock. Call inside `transaction.atomic()`.

    Relations already loaded on `enrollment` are carried over. The learner in particular
    can't always be read again here: a superadmin's member row belongs to no tenant, so
    row-level security hides it once the request is scoped to the tenant they are in.
    """
    locked = Enrollment.objects.select_for_update().get(pk=enrollment.pk)
    for name in ("member", "tenant", "course"):
        if name in enrollment._state.fields_cache:
            setattr(locked, name, enrollment._state.fields_cache[name])
    return locked


def course_progress(enrollment: Enrollment) -> tuple[int, int]:
    """(places in the course, places done). A lesson and its accessible alternatives are
    one place: completing any of them counts it (docs/content-packs.md)."""
    lessons = list(
        Lesson.objects.filter(module__course_id=enrollment.course_id).values_list(
            "id", "alternative_for_id"
        )
    )
    completed = set(
        LessonProgress.objects.filter(
            enrollment=enrollment, completed_at__isnull=False
        ).values_list("lesson_id", flat=True)
    )
    in_course = {lesson_id for lesson_id, _ in lessons}
    place = {
        lesson_id: (alt_for if alt_for in in_course else lesson_id)
        for lesson_id, alt_for in lessons
    }
    total = len(set(place.values())) or 1
    done = len({place[lesson_id] for lesson_id in completed if lesson_id in place})
    return total, done


def complete_lesson(
    enrollment: Enrollment, lesson: Lesson, *, score: int | None = None, extra_xp: int = 0
):
    """`extra_xp` is quiz points converted to XP by the caller; it is paid only on the
    first completion, together with the lesson's own reward."""
    with transaction.atomic():
        enrollment = lock_enrollment(enrollment)
        now = timezone.now()
        if enrollment.progress_pct == 0 and enrollment.completed_at is None:
            # The first progress in this pass, e.g. an offline completion replayed
            # before any lesson was opened online. Queued once per pass.
            events.course_started_event(enrollment)
        progress, _ = LessonProgress.objects.get_or_create(
            enrollment=enrollment, lesson=lesson, defaults={"tenant_id": enrollment.tenant_id}
        )
        first = progress.completed_at is None
        if first:
            progress.completed_at = now
        if score is not None and (first or progress.score is None or score > progress.score):
            # A later pass (a quiz retake, a replayed completion) never lowers the score
            # already on record: the learner keeps their best.
            progress.score = score
        progress.save()

        total, done = course_progress(enrollment)
        all_done = done >= total
        # Math.round, except that 100 means every place is done: 199 of 200 rounds to
        # 100 but must not finish the course (or issue its certificate).
        pct = int(done * 100 / total + 0.5)
        enrollment.progress_pct = 100 if all_done else min(99, pct)
        course_finished = all_done and enrollment.completed_at is None
        if course_finished:
            enrollment.completed_at = now
            # Remember which version of the content this pass was trained on. The course
            # can move on later; this stays, and the certificate and xAPI record copy it.
            enrollment.completed_version = enrollment.course.content_version
        enrollment.last_activity_at = now
        enrollment.save()

        award = None
        if first:
            events.completed_event(enrollment, lesson, score)
            award = award_lesson(enrollment=enrollment, lesson=lesson, extra_xp=extra_xp, now=now)
            earned = badges.evaluate(tenant=enrollment.tenant, member=enrollment.member, now=now)
            award = replace(
                award,
                badges=tuple((str(b.pk), b.key, b.name, b.icon, b.kind) for b in earned),
            )
            record(
                action="learning.lesson.completed",
                actor=enrollment.member,
                tenant=enrollment.tenant,
                target=lesson,
                enrollment=str(enrollment.pk),
                score=score,
            )
        if course_finished:
            from . import certificates

            certificates.issue(enrollment)
            credit_other_courses(enrollment, now=now)
            start_follow_ups(enrollment, now=now)
            events.course_completed_event(enrollment)
            finished = enrollment
            transaction.on_commit(lambda: email_certificate(finished))
            record(
                action="learning.course.completed",
                actor=enrollment.member,
                tenant=enrollment.tenant,
                target=enrollment.course,
                enrollment=str(enrollment.pk),
            )
    return Completion(enrollment.progress_pct, enrollment.completed_at is not None, first, award)


def credit_other_courses(enrollment: Enrollment, *, now) -> list[Enrollment]:
    """Finishing a course that covers others (Course.also_completes) completes them too.

    The learner is enrolled in each covered course if they weren't, and that enrollment
    is marked finished as of now with its own certificate, so the training matrix and
    reports see it done. No lesson XP is paid (they didn't do those lessons) and nothing
    already finished is touched. Each credit is audit logged with the course that earned it.
    """
    from . import certificates

    titles = [t for t in (enrollment.course.also_completes or []) if isinstance(t, str)]
    if not titles:
        return []
    credited = []
    covered = Course.objects.filter(tenant_id=enrollment.tenant_id, title__in=titles).exclude(
        pk=enrollment.course_id
    )
    for course in covered:
        other, _ = Enrollment.objects.get_or_create(
            course=course,
            member=enrollment.member,
            defaults={"tenant_id": enrollment.tenant_id},
        )
        other = lock_enrollment(other)
        if other.completed_at is not None:
            continue
        other.progress_pct = 100
        other.completed_at = now
        other.last_activity_at = now
        other.save(update_fields=["progress_pct", "completed_at", "last_activity_at", "updated_at"])
        other.member = enrollment.member
        other.course = course
        certificates.issue(other)
        record(
            action="learning.course.credited",
            actor=enrollment.member,
            tenant=enrollment.tenant,
            target=course,
            enrollment=str(other.pk),
            credited_by_course=str(enrollment.course_id),
        )
        credited.append(other)
    return credited


def start_follow_ups(enrollment: Enrollment, *, now) -> list[Enrollment]:
    """Enroll the learner in the course's follow-ups (Course.follow_ups) that apply to
    their site, e.g. HazCom California when the tenant's site profile says CA.

    Only enrolls (due in 30 days if not already in it); never completes anything.
    """
    from datetime import timedelta

    wanted = []
    state = str((enrollment.tenant.site_profile or {}).get("site_state", "")).upper()
    for item in enrollment.course.follow_ups or []:
        if not isinstance(item, dict) or not isinstance(item.get("course"), str):
            continue
        when = str(item.get("whenState", "")).upper()
        if when and when != state:
            continue
        wanted.append(item["course"])
    if not wanted:
        return []
    started = []
    for course in Course.objects.filter(tenant_id=enrollment.tenant_id, title__in=wanted).exclude(
        pk=enrollment.course_id
    ):
        follow, created = Enrollment.objects.get_or_create(
            course=course,
            member=enrollment.member,
            defaults={"tenant_id": enrollment.tenant_id, "due_at": now + timedelta(days=30)},
        )
        if created:
            record(
                action="learning.course.follow_up",
                actor=enrollment.member,
                tenant=enrollment.tenant,
                target=course,
                enrollment=str(follow.pk),
                after_course=str(enrollment.course_id),
            )
            started.append(follow)
    return started


def touch(enrollment: Enrollment) -> None:
    """Note activity in the course. Activity before any progress starts the pass (an
    xAPI `attempted`, queued once per pass when an LRS is connected)."""
    if enrollment.progress_pct == 0 and enrollment.completed_at is None:
        events.course_started_event(enrollment)
    Enrollment.objects.filter(pk=enrollment.pk).update(
        last_activity_at=timezone.now(), updated_at=timezone.now()
    )


def start_new_cycle(enrollment: Enrollment, *, due_at=None, reason: str = "refresher", actor=None):
    """Reopen a finished course for a refresher. Returns the archived record, or None
    when the enrollment isn't finished (already reopened: nothing to do).

    The finished pass is copied to `CompletionRecord`; lesson completions, scores and
    SCORM/cmi5 runtime state are cleared so the course can be taken again, and quiz
    attempts start counting afresh (they're numbered per cycle).
    """
    from .models import CompletionRecord

    with transaction.atomic():
        enrollment = lock_enrollment(enrollment)
        if enrollment.completed_at is None:
            return None
        progress = LessonProgress.objects.filter(enrollment=enrollment)
        snapshot = [
            {
                "lessonId": str(p.lesson_id),
                "score": p.score,
                "completedAt": p.completed_at.isoformat() if p.completed_at else None,
            }
            for p in progress
        ]
        archived = CompletionRecord.objects.create(
            tenant_id=enrollment.tenant_id,
            enrollment=enrollment,
            cycle=enrollment.cycle,
            completed_at=enrollment.completed_at,
            lessons=snapshot,
            reason=reason,
            course_version=enrollment.completed_version,
        )
        progress.update(completed_at=None, score=None, runtime={})
        enrollment.cycle += 1
        enrollment.progress_pct = 0
        enrollment.completed_at = None
        enrollment.completed_version = ""
        enrollment.due_at = due_at
        enrollment.save(
            update_fields=[
                "cycle",
                "progress_pct",
                "completed_at",
                "completed_version",
                "due_at",
                "updated_at",
            ]
        )
        record(
            action="learning.enrollment.new_cycle",
            actor=actor,
            tenant=enrollment.tenant,
            target=enrollment,
            cycle=enrollment.cycle,
            reason=reason,
        )
    return archived


def email_certificate(enrollment: Enrollment) -> None:
    """Email the learner their Certificate of Completion (PDF attached when sent)."""
    from django.conf import settings

    from apps.accounts.emails import _base_url
    from apps.mailer import content, outbox
    from apps.mailer.i18n import lang_for, long_date

    member = enrollment.member
    if not (settings.EMAIL_CERTIFICATES and member.email):
        return
    from . import certificates

    lang = lang_for(member, enrollment.tenant)
    completed_on = long_date(timezone.localtime(enrollment.completed_at).date(), lang)
    from apps.tenants import rls

    with rls.bypass():  # runs after commit, sometimes outside a tenant's request
        cert = certificates.issue(enrollment)
    message = content.certificate(
        member.label,
        enrollment.course.title,
        completed_on,
        _base_url(member) + "/",
        expires_on=long_date(cert.expires_on, lang) if cert and cert.expires_on else "",
        code=certificates.display_code(cert.code) if cert else "",
        verify_link=certificates.verify_url(),
        lang=lang,
    )
    outbox.send(
        "certificate",
        member.email,
        message,
        tenant=enrollment.tenant,
        member=member,
        attachment={"certificate": str(enrollment.pk)},
    )


# A heartbeat may claim at most this many seconds, and never more than the time since
# the previous beat (plus a little slack for network delay).
MAX_BEAT_SECONDS = 60
BEAT_SLACK_SECONDS = 5


def add_seat_time(enrollment: Enrollment, lesson: Lesson, seconds: int, *, now=None) -> int:
    """Credit `seconds` of time on a lesson; returns the lesson's new total.

    Capped so a client can't claim more time than has passed: a beat counts for at most
    MAX_BEAT_SECONDS, and at most the seconds since the previous beat (plus slack). Two
    tabs on one lesson therefore share one clock instead of adding up.
    """
    now = now or timezone.now()
    with transaction.atomic():
        progress, _ = LessonProgress.objects.select_for_update().get_or_create(
            enrollment=enrollment, lesson=lesson, defaults={"tenant_id": enrollment.tenant_id}
        )
        credit = max(0, min(int(seconds), MAX_BEAT_SECONDS))
        if progress.last_beat_at is not None:
            since = (now - progress.last_beat_at).total_seconds() + BEAT_SLACK_SECONDS
            credit = min(credit, max(0, int(since)))
        progress.seconds_spent += credit
        progress.last_beat_at = now
        progress.save(update_fields=["seconds_spent", "last_beat_at", "updated_at"])
    touch(enrollment)
    return progress.seconds_spent
