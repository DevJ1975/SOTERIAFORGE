"""The one place XP is awarded. Server-authoritative, idempotent, never negative.

Call inside the transaction that earned it (the lesson-completion path holds the
enrollment row lock). Each (member, source, source_id) pays out once; a replay or a
race hits the unique key and awards nothing.
"""

from dataclasses import dataclass
from datetime import UTC, timedelta

from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone

from apps.audit.models import record

from .levels import level_from_xp
from .models import ActivityDay, XpEvent, XpSource
from .streaks import current_streak

# Quiz scoring, ported from submitQuiz: XP per correct point on a pass.
XP_PER_QUIZ_POINT = 10
# Streak lookback; far longer than any realistic run still needs one query.
STREAK_LOOKBACK_DAYS = 400


@dataclass(frozen=True)
class Award:
    """What the award overlay shows after a first completion."""

    awarded: int
    total_xp: int
    level: int
    leveled_up: bool
    streak_days: int
    streak_extended: bool
    # Badges this completion earned, as (id, key, name, icon, kind) tuples.
    badges: tuple = ()

    def as_json(self) -> dict:
        return {
            "awarded": self.awarded,
            "totalXp": self.total_xp,
            "level": self.level,
            "leveledUp": self.leveled_up,
            "streakDays": self.streak_days,
            "streakExtended": self.streak_extended,
            "badges": [
                {"id": i, "key": k, "name": n, "icon": ic, "kind": kd}
                for i, k, n, ic, kd in self.badges
            ],
        }


def total_xp(member) -> int:
    return XpEvent.objects.filter(member=member).aggregate(total=Sum("amount"))["total"] or 0


def streak_for(member, today) -> int:
    since = today - timedelta(days=STREAK_LOOKBACK_DAYS)
    days = ActivityDay.objects.filter(member=member, day__gte=since).values_list("day", flat=True)
    return current_streak(days, today)


def award_xp(
    *, tenant, member, amount: int, source: str, source_id: str, now=None, active_day: bool = True
) -> Award:
    """Record `amount` XP for something the member just earned, and count today as an
    active Pulse day (unless `active_day` is off: the streak is for lesson completions).
    Returns the post-award state; `awarded` is 0 for a replay."""
    now = now or timezone.now()
    today = now.astimezone(UTC).date()
    amount = max(0, int(amount))  # XP only ever moves forward
    before = total_xp(member)
    streak_before = streak_for(member, today)

    awarded = 0
    if amount > 0:
        try:
            with transaction.atomic():  # savepoint: a duplicate must not poison the caller's tx
                event = XpEvent.objects.create(
                    tenant=tenant,
                    member=member,
                    amount=amount,
                    source=source,
                    source_id=str(source_id),
                    created_at=now,
                )
        except IntegrityError:
            event = None  # already paid for this one
        if event is not None:
            awarded = amount
            record(
                action="gamification.xp.awarded",
                actor=member,
                tenant=tenant,
                target=event,
                amount=amount,
                source=source,
                source_id=str(source_id),
            )

    if active_day:
        ActivityDay.objects.get_or_create(member=member, day=today, defaults={"tenant": tenant})
    after = before + awarded
    streak_after = streak_for(member, today)
    return Award(
        awarded=awarded,
        total_xp=after,
        level=level_from_xp(after),
        leveled_up=level_from_xp(after) > level_from_xp(before),
        streak_days=streak_after,
        streak_extended=streak_after > streak_before,
    )


def award_lesson(*, enrollment, lesson, extra_xp: int = 0, now=None) -> Award:
    """XP for a lesson's first completion: its authored reward plus any quiz points."""
    return award_xp(
        tenant=enrollment.tenant,
        member=enrollment.member,
        amount=lesson.xp_reward + max(0, extra_xp),
        source=XpSource.LESSON,
        source_id=str(lesson.pk),
        now=now,
    )


# Score milestones in a game or simulator lesson (Unity, cmi5) and the XP each pays,
# once per learner and lesson. Replays that reach a higher milestone pay that one too,
# so playing again for a better score is worth it.
GAME_MILESTONES = ((70, 10), (90, 15), (100, 25))


def award_game_milestones(*, enrollment, lesson, score: int | None, now=None) -> int:
    """Pay every milestone `score` reaches that this learner hasn't been paid for.

    Returns the XP awarded now (0 when nothing new was reached)."""
    if score is None:
        return 0
    awarded = 0
    for threshold, xp in GAME_MILESTONES:
        if score >= threshold:
            awarded += award_xp(
                tenant=enrollment.tenant,
                member=enrollment.member,
                amount=xp,
                source=XpSource.GAME_MILESTONE,
                source_id=f"{lesson.pk}:{threshold}",
                now=now,
                active_day=False,
            ).awarded
    return awarded
