"""Turn a judged simulator run into arcade standings.

Called from `standards.cmi5._judge` once the server has replayed the action log, in the
same transaction. Every write is a single-row upsert or an `F()` increment, so a run
costs a handful of indexed writes however large the boards grow.
"""

import logging
import statistics

from django.db import DatabaseError, transaction
from django.db.models import F
from django.utils import timezone

from apps.audit.models import record as audit
from apps.tenants.library import LIBRARY_TENANT_ID

from . import registry
from .models import (
    CLEAN_BONUS,
    DAILY_RANKED_ATTEMPTS,
    RANKED_ATTEMPTS,
    ArcadeBest,
    ArcadeGame,
    ArcadeProfile,
    ArcadeStanding,
    LeagueStanding,
    TenantArcade,
)
from .names import board_name

log = logging.getLogger(__name__)

# A real run takes at least as long on the server's clock as the log says it did.
CLOCK_SLACK_MS = 5_000
# Below this median gap between actions nobody is reading the screen.
MIN_MEDIAN_GAP_MS = 250


def implausible(session, outcome: dict, actions: list[dict], now) -> str | None:
    """Why a run can't be ranked even though the rules accepted it, or None."""
    if session.initialized_at is None:
        return "not initialized"
    elapsed_ms = (now - session.initialized_at).total_seconds() * 1000
    if outcome.get("durationMs", 0) > elapsed_ms + CLOCK_SLACK_MS:
        return "log is longer than the session"
    times = [a.get("t", 0) for a in actions]
    gaps = [b - a for a, b in zip(times, times[1:], strict=False)]
    if len(gaps) >= 3 and statistics.median(gaps) < MIN_MEDIAN_GAP_MS:
        return "actions too close together"
    if outcome.get("tooFast"):
        return "faster than the scenario allows"
    return None


def _visibility(member, tenant_id) -> tuple[str, bool, bool]:
    """(name shown, on public boards, counts for the league). Shown only when the tenant
    allows individuals on boards and the member chose to be on them, as "J. Lee"."""
    settings_row = TenantArcade.objects.filter(tenant_id=tenant_id).first()
    joined = ArcadeProfile.objects.filter(member=member).exists()
    individuals = bool(settings_row and settings_row.individuals)
    name = board_name(member.display_name) if joined and individuals else ""
    return name, bool(name), bool(settings_row and settings_row.league)


def _better(score: int, mistakes: int, best: ArcadeBest) -> bool:
    return (score, -mistakes) > (best.score, -best.mistakes)


def record_run(session, outcome: dict, actions: list[dict]) -> dict | None:
    """Score a judged run into the arcade. Returns what the learner sees, or None when
    the lesson is not an arcade game. Never raises: the lesson result already stands."""
    try:
        with transaction.atomic():
            return _record(session, outcome, actions)
    except DatabaseError:
        log.exception("arcade: could not record session %s", session.pk)
        return None


def _record(session, outcome, actions):
    lesson = session.lesson
    if not lesson.content_key:
        return None
    game = ArcadeGame.objects.filter(pk=lesson.content_key).first()
    if game is None:
        return None
    now = timezone.now()
    reason = None
    if not game.ranked:
        reason = "practice game"
    elif session.tenant_id == LIBRARY_TENANT_ID:
        reason = "library tenant"
    elif registry.scenario_digest(session.scenario) != game.scenario_digest:
        reason = "scenario differs from the library's"
    else:
        reason = implausible(session, outcome, actions, now)
        if reason:
            audit(
                action="arcade.run.implausible",
                actor=session.enrollment.member,
                tenant=session.tenant,
                target=session,
                game=game.key,
                reason=reason,
            )
    if reason:
        return {"ranked": False, "reason": reason}

    member = session.enrollment.member
    daily = bool(session.challenge)
    season = registry.daily_season(session.created_at.date()) if daily else registry.season_for(now)
    limit = DAILY_RANKED_ATTEMPTS if daily else RANKED_ATTEMPTS
    score = int(outcome["score"])
    mistakes = len(outcome.get("deductions", [])) + len(outcome.get("violations", []))
    passed = bool(outcome["passed"])
    clean = passed and mistakes == 0
    handle, visible, league = _visibility(member, session.tenant_id)

    best = (
        ArcadeBest.objects.select_for_update()
        .filter(game=game, season=season, member=member)
        .first()
    )
    if best is not None and best.ranked_attempts >= limit:
        ArcadeBest.objects.filter(pk=best.pk).update(practice_runs=F("practice_runs") + 1)
        return {"ranked": False, "reason": "practice run", "season": season}

    before = best.points() if best else 0
    was_clean = bool(best and best.clean and best.passed)
    if best is None:
        best = ArcadeBest(
            game=game,
            season=season,
            member=member,
            tenant_id=session.tenant_id,
            score=score,
            mistakes=mistakes,
            clean=clean,
            passed=passed,
            achieved_at=now,
            session_id=session.pk,
            app_version=session.app_version,
        )
        improved = True
    else:
        improved = _better(score, mistakes, best) or (passed and not best.passed)
        if improved:
            best.score, best.mistakes, best.clean, best.passed = score, mistakes, clean, passed
            best.achieved_at, best.session_id = now, session.pk
            best.app_version = session.app_version
    best.ranked_attempts += 1
    best.handle, best.visible = handle, visible
    best.save()

    # Daily runs have their own board but don't change season standings.
    if not daily and improved:
        _add_to_standing(
            member,
            session.tenant_id,
            season,
            handle,
            visible,
            league,
            delta=best.points() - before,
            clean_delta=int(best.clean and best.passed) - int(was_clean),
            new_game=before == 0 and best.points() > 0,
            now=now,
        )
    return {
        "badges": _badges_earned(session.tenant, member, now),
        "ranked": True,
        "season": season,
        "attempt": best.ranked_attempts,
        "attemptsLeft": max(0, limit - best.ranked_attempts),
        "improved": improved,
        "score": best.score,
        "clean": best.clean,
        "points": best.points(),
        "cleanBonus": CLEAN_BONUS if best.clean else 0,
    }


def _badges_earned(tenant, member, now) -> list[dict]:
    """Award the arcade badges (and any other rule) this run reached, for the debrief.

    A failure here never loses the run: it is logged and the badges wait for the next
    completion or run, which evaluates again.
    """
    from apps.gamification import badges

    try:
        with transaction.atomic():
            earned = badges.evaluate(tenant=tenant, member=member, now=now)
    except DatabaseError:
        log.exception("arcade: could not evaluate badges for member %s", member.pk)
        return []
    return [
        {"id": str(b.pk), "key": b.key, "name": b.name, "icon": b.icon, "kind": b.kind}
        for b in earned
    ]


def _add_to_standing(
    member, tenant_id, season, handle, visible, league, *, delta, clean_delta, new_game, now
):
    standing, created = ArcadeStanding.objects.select_for_update().get_or_create(
        season=season,
        member=member,
        defaults={"tenant_id": tenant_id, "updated_at": now},
    )
    standing.points += delta
    standing.clean_runs += clean_delta
    standing.games += int(new_game)
    standing.handle, standing.visible = handle, visible
    joined_league = league and not standing.league
    standing.league = league
    standing.updated_at = now
    standing.save()
    if league:
        row, _ = LeagueStanding.objects.get_or_create(
            season=season, tenant_id=tenant_id, defaults={"updated_at": now}
        )
        LeagueStanding.objects.filter(pk=row.pk).update(
            points=F("points") + (standing.points if joined_league else delta),
            clean_runs=F("clean_runs") + (standing.clean_runs if joined_league else clean_delta),
            participants=F("participants") + int(joined_league),
            updated_at=now,
        )


def rebuild_league(tenant_id: str, season: str) -> None:
    """Recompute a tenant's league row from its standings (after it joins or leaves)."""
    from django.db.models import Count, Sum

    on = TenantArcade.objects.filter(tenant_id=tenant_id, league=True).exists()
    ArcadeStanding.objects.filter(tenant_id=tenant_id, season=season).update(league=on)
    totals = ArcadeStanding.objects.filter(
        tenant_id=tenant_id, season=season, league=True, points__gt=0
    ).aggregate(n=Count("pk"), points=Sum("points"), clean=Sum("clean_runs"))
    if not on or not totals["n"]:
        LeagueStanding.objects.filter(tenant_id=tenant_id, season=season).delete()
        return
    LeagueStanding.objects.update_or_create(
        season=season,
        tenant_id=tenant_id,
        defaults={
            "participants": totals["n"],
            "points": totals["points"] or 0,
            "clean_runs": totals["clean"] or 0,
            "updated_at": timezone.now(),
        },
    )


def refresh_visibility(member) -> None:
    """Apply a member's (or their tenant's) changed choices to every board row."""
    handle, visible, _ = _visibility(member, member.tenant_id)
    ArcadeBest.objects.filter(member=member).update(handle=handle, visible=visible)
    ArcadeStanding.objects.filter(member=member).update(handle=handle, visible=visible)
