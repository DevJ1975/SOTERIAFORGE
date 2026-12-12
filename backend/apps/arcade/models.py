"""The Forge Arcade: seasonal boards for simulator runs, across tenants.

Boards read across tenants by design. Every table with a tenant column is still under
row-level security like the rest of the schema; the cross-tenant reads live only in
`boards.py`, inside `rls.bypass()`, and select only what a board may show: scores, the
player's first initial and last name (only for members who chose to be shown, in a
tenant that allows it), and a label the tenant chose. Member ids are kept for upserts
and never returned. `ArcadeGame` has no tenant: it describes library content.

The ranking rules (docs/arcade.md):

- Only server-replayed runs count, of a signed-off scenario whose digest matches the
  library's (a tenant can't rank an easier copy), and only plausible ones.
- Per game and season, a member's **best of their first three ranked attempts**;
  later runs are practice. The daily challenge allows one ranked attempt.
- Order: score, then fewer mistakes, then who got there first. Never speed.
- Season points: the sum of a member's per-game bests plus a bonus per clean run, so
  breadth across modules wins, not grinding one.
- The league ranks tenants by average season points per participant, and only tenants
  with at least `LEAGUE_MIN_PARTICIPANTS`, so a small crew can't be singled out.
"""

from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower

RANKED_ATTEMPTS = 3
DAILY_RANKED_ATTEMPTS = 1
CLEAN_BONUS = 20
LEAGUE_MIN_PARTICIPANTS = 5


class ArcadeGame(models.Model):
    """A simulator lesson from the library, as one board. Written by the pack importer."""

    key = models.CharField(primary_key=True, max_length=200)  # = Lesson.content_key
    title = models.CharField(max_length=300)
    category = models.CharField(max_length=40)
    kind = models.CharField(max_length=20)  # "procedure" | "quiz"
    # Ranked only when signed off and a procedure (arcade quizzes send their key).
    ranked = models.BooleanField(default=False)
    pack = models.CharField(max_length=60)
    version = models.CharField(max_length=40)
    scenario_digest = models.CharField(max_length=64)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["category", "title"]

    def __str__(self) -> str:
        return self.key


class TenantArcade(models.Model):
    """What a tenant lets the arcade show. Everything is off until a tenant admin opts in."""

    tenant = models.OneToOneField(
        "tenants.Tenant", primary_key=True, on_delete=models.CASCADE, related_name="arcade"
    )
    league = models.BooleanField(default=False)  # take part in the cross-tenant league
    individuals = models.BooleanField(default=False)  # members may opt into public boards
    show_name = models.BooleanField(default=False)  # else boards show the alias
    alias = models.CharField(max_length=60, blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return self.tenant_id

    def label(self) -> str:
        if self.show_name:
            return self.tenant.name
        return self.alias or "Anonymous crew"


class ArcadeProfile(models.Model):
    """A member's own choice to appear on the cross-company boards as "J. Lee"
    (apps/arcade/names.py), tenant-owned, RLS. `handle` is from before names: a game name
    the member chose. New profiles leave it blank."""

    member = models.OneToOneField(
        "accounts.Member", primary_key=True, on_delete=models.CASCADE, related_name="arcade"
    )
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    handle = models.CharField(max_length=16, blank=True, default="")
    # Self-attested: the member model has no birth date, and minors stay off boards.
    adult_confirmed_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                Lower("handle"), condition=~Q(handle=""), name="arcade_handle_unique"
            ),
        ]

    def __str__(self) -> str:
        return self.handle or str(self.member_id)


class ArcadeBest(models.Model):
    """A member's best ranked run of one game in one season ("2026-11", or "d2026-11-28"
    for that day's challenge)."""

    game = models.ForeignKey(ArcadeGame, on_delete=models.CASCADE, related_name="+")
    season = models.CharField(max_length=12)
    member = models.ForeignKey("accounts.Member", on_delete=models.CASCADE, related_name="+")
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="+")
    handle = models.CharField(max_length=40, blank=True, default="")  # the shown name
    visible = models.BooleanField(default=False)  # on the public board
    ranked_attempts = models.PositiveSmallIntegerField(default=0)
    practice_runs = models.PositiveIntegerField(default=0)
    score = models.PositiveSmallIntegerField(default=0)
    mistakes = models.PositiveSmallIntegerField(default=0)
    clean = models.BooleanField(default=False)
    passed = models.BooleanField(default=False)
    achieved_at = models.DateTimeField()
    session_id = models.UUIDField()
    # The game version the best run was played on ("1.4.0"), "" when the build sent none.
    app_version = models.CharField(max_length=40, blank=True, default="")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["game", "season", "member"], name="arcade_best_once"),
        ]
        indexes = [
            # The board: one index range scan, best first.
            models.Index(
                "game",
                "season",
                models.F("score").desc(),
                "mistakes",
                "achieved_at",
                condition=Q(visible=True),
                name="arcade_best_board",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.game_id} {self.season}"

    def points(self) -> int:
        return self.score + (CLEAN_BONUS if self.clean else 0) if self.passed else 0


class ArcadeStanding(models.Model):
    """A member's season total across games, kept up to date as bests improve."""

    season = models.CharField(max_length=12)
    member = models.ForeignKey("accounts.Member", on_delete=models.CASCADE, related_name="+")
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="+")
    handle = models.CharField(max_length=40, blank=True, default="")  # the shown name
    visible = models.BooleanField(default=False)
    league = models.BooleanField(default=False)
    points = models.PositiveIntegerField(default=0)
    clean_runs = models.PositiveIntegerField(default=0)
    games = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["season", "member"], name="arcade_standing_once"),
        ]
        indexes = [
            models.Index(
                "season",
                models.F("points").desc(),
                "updated_at",
                condition=Q(visible=True),
                name="arcade_standing_board",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.season} {self.member_id}"


class LeagueStanding(models.Model):
    """A tenant's season totals, for the league: kept incrementally, never aggregated live."""

    season = models.CharField(max_length=12)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE, related_name="+")
    participants = models.PositiveIntegerField(default=0)
    points = models.PositiveBigIntegerField(default=0)
    clean_runs = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["season", "tenant"], name="league_standing_once"),
        ]
        indexes = [models.Index(fields=["season", "participants"], name="league_season")]

    def __str__(self) -> str:
        return f"{self.season} {self.tenant_id}"
