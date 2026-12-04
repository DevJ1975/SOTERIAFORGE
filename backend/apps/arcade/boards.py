"""Reading the boards. Top-N lists are index range scans, cached briefly; "where am I"
is one indexed count. Nothing here returns a member id, an email or a real name."""

import functools

from django.core.cache import cache
from django.db.models import F, Q

from apps.tenants import rls

from .models import (
    LEAGUE_MIN_PARTICIPANTS,
    ArcadeBest,
    ArcadeStanding,
    LeagueStanding,
    TenantArcade,
)

TOP = 10


def _across_tenants(read):
    """Boards are cross-tenant by design: the one place arcade rows are read with RLS
    bypassed. Read-only, and every function here returns only public columns."""

    @functools.wraps(read)
    def wrapper(*args, **kwargs):
        with rls.bypass():
            return read(*args, **kwargs)

    return wrapper


CACHE_SECONDS = 20
# Below the top ten a learner sees a band, not an exact place.
BANDS = (10, 25, 50)


def _labels(tenant_ids) -> dict[str, str]:
    rows = TenantArcade.objects.filter(tenant_id__in=set(tenant_ids)).select_related("tenant")
    return {row.tenant_id: row.label() for row in rows}


def _ranked(rows: list[dict], key) -> list[dict]:
    previous, rank = None, 0
    for index, row in enumerate(rows, start=1):
        value = key(row)
        if value != previous:
            rank = index
        row["rank"] = rank
        previous = value
    return rows


def _place(better: int, total: int) -> dict:
    rank = better + 1
    if rank <= TOP:
        return {"rank": rank, "band": None, "of": total}
    percent = 100 * rank / max(total, 1)
    band = next((b for b in BANDS if percent <= b), None)
    return {"rank": None, "band": f"top {band}%" if band else None, "of": total}


@_across_tenants
def game_board(game_key: str, season: str, me=None) -> dict:
    cache_key = f"arcade:game:{game_key}:{season}"
    top = cache.get(cache_key)
    if top is None:
        rows = list(
            ArcadeBest.objects.filter(game_id=game_key, season=season, visible=True)
            .order_by("-score", "mistakes", "achieved_at")
            .values("handle", "tenant_id", "score", "mistakes", "clean", "passed")[:TOP]
        )
        labels = _labels(r["tenant_id"] for r in rows)
        top = _ranked(
            [
                {
                    "handle": r["handle"],
                    "crew": labels.get(r["tenant_id"], "Anonymous crew"),
                    "score": r["score"],
                    "mistakes": r["mistakes"],
                    "clean": r["clean"],
                    "passed": r["passed"],
                }
                for r in rows
            ],
            key=lambda r: (r["score"], r["mistakes"]),
        )
        cache.set(cache_key, top, CACHE_SECONDS)
    return {
        "game": game_key,
        "season": season,
        "top": top,
        "me": _my_game_row(game_key, season, me),
    }


def _my_game_row(game_key, season, me):
    if me is None:
        return None
    best = ArcadeBest.objects.filter(game_id=game_key, season=season, member=me).first()
    if best is None:
        return None
    visible = ArcadeBest.objects.filter(game_id=game_key, season=season, visible=True)
    better = visible.filter(
        Q(score__gt=best.score)
        | Q(score=best.score, mistakes__lt=best.mistakes)
        | Q(score=best.score, mistakes=best.mistakes, achieved_at__lt=best.achieved_at)
    ).count()
    return {
        "score": best.score,
        "mistakes": best.mistakes,
        "clean": best.clean,
        "passed": best.passed,
        "rankedAttempts": best.ranked_attempts,
        "practiceRuns": best.practice_runs,
        "onBoard": best.visible,
        **(_place(better, visible.count()) if best.visible else {}),
    }


@_across_tenants
def standings(season: str, me=None) -> dict:
    cache_key = f"arcade:standings:{season}"
    top = cache.get(cache_key)
    if top is None:
        rows = list(
            ArcadeStanding.objects.filter(season=season, visible=True, points__gt=0)
            .order_by("-points", "updated_at")
            .values("handle", "tenant_id", "points", "clean_runs", "games")[:TOP]
        )
        labels = _labels(r["tenant_id"] for r in rows)
        top = _ranked(
            [
                {
                    "handle": r["handle"],
                    "crew": labels.get(r["tenant_id"], "Anonymous crew"),
                    "points": r["points"],
                    "cleanRuns": r["clean_runs"],
                    "games": r["games"],
                }
                for r in rows
            ],
            key=lambda r: r["points"],
        )
        cache.set(cache_key, top, CACHE_SECONDS)
    mine = None
    if me is not None:
        standing = ArcadeStanding.objects.filter(season=season, member=me).first()
        if standing is not None:
            visible = ArcadeStanding.objects.filter(season=season, visible=True, points__gt=0)
            better = visible.filter(
                Q(points__gt=standing.points)
                | Q(points=standing.points, updated_at__lt=standing.updated_at)
            ).count()
            mine = {
                "points": standing.points,
                "cleanRuns": standing.clean_runs,
                "games": standing.games,
                "onBoard": standing.visible,
                **(_place(better, visible.count()) if standing.visible else {}),
            }
    return {"season": season, "top": top, "me": mine}


@_across_tenants
def league(season: str, tenant_id: str | None = None) -> dict:
    cache_key = f"arcade:league:{season}"
    table = cache.get(cache_key)
    if table is None:
        rows = list(
            LeagueStanding.objects.filter(
                season=season,
                participants__gte=LEAGUE_MIN_PARTICIPANTS,
                tenant__arcade__league=True,
            )
            .annotate(average=F("points") / F("participants"))
            .order_by("-average", "-participants", "tenant_id")
            .values("tenant_id", "participants", "points", "clean_runs", "average")[:50]
        )
        labels = _labels(r["tenant_id"] for r in rows)
        table = _ranked(
            [
                {
                    "tenantId": r["tenant_id"],
                    "crew": labels.get(r["tenant_id"], "Anonymous crew"),
                    "participants": r["participants"],
                    "average": int(r["average"]),
                    "cleanRuns": r["clean_runs"],
                }
                for r in rows
            ],
            key=lambda r: r["average"],
        )
        cache.set(cache_key, table, CACHE_SECONDS)
    mine = next((dict(r) for r in table if r["tenantId"] == tenant_id), None)
    if mine is None and tenant_id:
        row = LeagueStanding.objects.filter(season=season, tenant_id=tenant_id).first()
        if row is not None:
            mine = {
                "participants": row.participants,
                "rank": None,
                "needed": max(0, LEAGUE_MIN_PARTICIPANTS - row.participants),
            }
    # Other tenants' ids are an internal detail; only labels go out.
    public = [{k: v for k, v in r.items() if k != "tenantId"} for r in table]
    if mine:
        mine.pop("tenantId", None)
    return {
        "season": season,
        "minParticipants": LEAGUE_MIN_PARTICIPANTS,
        "table": public,
        "mine": mine,
    }
