"""Which lessons are arcade games, which season it is, and today's daily challenge."""

import hashlib
import hmac
from datetime import UTC, date, datetime

from django.conf import settings

from .models import ArcadeGame


def scenario_digest(scenario: dict) -> str:
    from apps.library.packs import digest

    return digest(scenario)


def register(*, key, title, category, kind, ranked, scenario, pack, version) -> ArcadeGame:
    game, _ = ArcadeGame.objects.update_or_create(
        key=key,
        defaults={
            "title": title,
            "category": category,
            "kind": kind,
            "ranked": ranked,
            "pack": pack,
            "version": version,
            "scenario_digest": scenario_digest(scenario),
        },
    )
    return game


def today(now: datetime | None = None) -> date:
    return (now or datetime.now(UTC)).astimezone(UTC).date()


def season_for(now: datetime | None = None) -> str:
    """Seasons are calendar months, UTC: "2026-11"."""
    return today(now).strftime("%Y-%m")


def daily_season(day: date) -> str:
    return f"d{day.isoformat()}"


def daily_game(day: date) -> ArcadeGame | None:
    """The same ranked game for everyone on a given UTC day."""
    keys = list(
        ArcadeGame.objects.filter(ranked=True).order_by("key").values_list("key", flat=True)
    )
    if not keys:
        return None
    return ArcadeGame.objects.get(pk=keys[day.toordinal() % len(keys)])


def daily_seed(key: str, day: date) -> int:
    """Everyone's daily run of `key` starts in the same condition, and nobody can work
    out tomorrow's from today's: a keyed hash, 63 bits like a launch seed."""
    mac = hmac.new(
        settings.SECRET_KEY.encode(),
        f"arcade-daily|{day.isoformat()}|{key}".encode(),
        hashlib.sha256,
    ).digest()
    return int.from_bytes(mac[:8], "big") >> 1
