"""The Forge Arcade: only replayed, plausible runs of signed-off content rank, under a
handle the member chose, and never by speed."""

import json
import uuid
from datetime import timedelta

import pytest
from django.core.cache import cache
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.accounts.models import Role
from apps.arcade import registry
from apps.arcade.models import (
    ArcadeBest,
    ArcadeGame,
    ArcadeProfile,
    ArcadeStanding,
    LeagueStanding,
    TenantArcade,
)
from apps.audit.models import AuditEntry
from apps.learning.models import Course, Enrollment, Lesson, PublishStatus
from apps.library.packs import import_pack
from apps.library.sharing import copy_course
from apps.standards.cmi5 import INITIALIZED, PASSED
from apps.standards.models import AuSession
from apps.tenants.models import Tenant
from conftest import client_for, make_member, sign_in
from tests.test_content_packs import APPROVED, PLAYER, sample_pack

pytest.importorskip("forge_sim")
pytestmark = pytest.mark.django_db

APP = "https://learner.example.test"
KEY = "test-pack/harness-check"
LOG = "https://soteriaforge.com/xapi/extensions/action-log"
APP_VERSION = "https://soteriaforge.com/xapi/extensions/app-version"


@pytest.fixture(autouse=True)
def _fresh_cache():
    cache.clear()


@pytest.fixture
def world(lakewood, acme, settings):
    """The approved pack in the library, copied and published in two tenants."""
    settings.STANDARDS_APP_ORIGINS = [APP]
    settings.XAPI_RECORDING_ENABLED = True
    library = Tenant.objects.get(pk="library")
    import_pack(sample_pack(review=APPROVED), tenant=library, au_url=PLAYER)
    root = make_member(None, "root", Role.SUPERADMIN)
    for tenant in (lakewood, acme):
        course = copy_course(Course.objects.get(tenant=library), tenant, root)
        course.status = PublishStatus.PUBLISHED
        course.save()
        TenantArcade.objects.create(tenant=tenant, league=True, individuals=True)
    return {"lakewood": lakewood, "acme": acme}


def learner(tenant, uid, *, name=None):
    """A member enrolled in the pack course; with `name`, one who joined the boards."""
    member = make_member(tenant, uid, display_name=name or f"{uid.title()} Tester")
    course = Course.objects.get(tenant=tenant, content_key="test-pack/falls")
    Enrollment.objects.create(tenant=tenant, course=course, member=member)
    if name:
        response = client_for(sign_in(uid)).put(
            "/api/arcade/me", {"confirmAdult": True}, format="json"
        )
        assert response.status_code == 200, response.data
    return member


def lesson_in(tenant):
    return Lesson.objects.get(tenant=tenant, content_key=KEY)


def play(tenant, uid, *, mistakes=(), body=None, seconds=60, gap=3000, version=None):
    """Launch, read the launch data, and send a verdict with a log of the right steps
    (plus any `mistakes`), as the data-driven player would."""
    client = client_for(sign_in(uid))
    launched = client.post(
        f"/api/standards/lessons/{lesson_in(tenant).pk}/cmi5/launch",
        body or {},
        format="json",
        HTTP_ORIGIN=APP,
    )
    assert launched.status_code == 201, launched.data
    launched = launched.data
    token = client_for().post(launched["fetch"]).data["auth-token"]
    au = client_for()
    au.credentials(HTTP_AUTHORIZATION=f"Bearer {token}", HTTP_X_EXPERIENCE_API_VERSION="1.0.3")
    data = au.get("/api/standards/xapi/activities/state", {"stateId": "LMS.LaunchData"}).data
    params = json.loads(data["launchParameters"])
    first = statement(launched, INITIALIZED)
    if version:
        first["context"] = {"extensions": {APP_VERSION: {"app": "harness", "version": version}}}
    assert au.post("/api/standards/xapi/statements", first, format="json").status_code == 200
    # The run took `seconds` on the server's clock.
    AuSession.objects.filter(pk=launched["id"]).update(
        initialized_at=AuSession.objects.get(pk=launched["id"]).initialized_at
        - timedelta(seconds=seconds)
    )
    order = [
        "inspect",
        *list(mistakes),
        *(["tag-out"] if params["faultId"] == "cut-webbing" else []),
        "don",
        "connect",
    ]
    actions = [{"t": gap * i, "step": step} for i, step in enumerate(order, 1)]
    verdict = statement(launched, PASSED, result={"extensions": {LOG: actions}})
    assert au.post("/api/standards/xapi/statements", verdict, format="json").status_code == 200
    status = client.get(f"/api/standards/cmi5/sessions/{launched['id']}").data
    return status, params


def statement(launched, verb, **extra):
    return {
        "id": str(uuid.uuid4()),
        "actor": {"account": {"homePage": "https://x", "name": "x"}},
        "verb": {"id": verb},
        "object": {"id": launched["activityId"]},
        **extra,
    }


def board(uid, path):
    return client_for(sign_in(uid)).get(f"/api/arcade/{path}").data


def test_launch_data_carries_the_presentation_and_the_seeded_fault(world):
    learner(world["lakewood"], "ana")
    status, params = play(world["lakewood"], "ana")
    assert params["presentation"]["steps"]["inspect"]["label"] == {"en": "Inspect the harness"}
    assert params["faultId"] in {"cut-webbing", "sound"}
    assert status["success"] is True
    assert status["arcade"]["ranked"] is True
    assert status["arcade"]["points"] == 120  # 100 and the clean-run bonus


def test_boards_rank_score_then_fewer_mistakes_across_tenants(world):
    learner(world["lakewood"], "ana", name="Ana Rigby")
    learner(world["acme"], "bo", name="Bo Spotts")
    learner(world["acme"], "cy")  # not joined: counts for the league, never shown
    play(world["lakewood"], "ana", mistakes=["skip"])  # 80
    play(world["acme"], "bo")  # 100, clean
    play(world["acme"], "cy")
    top = board("ana", f"games/{KEY}/board")["top"]
    assert [(r["handle"], r["score"], r["rank"]) for r in top] == [
        ("B. Spotts", 100, 1),
        ("A. Rigby", 80, 2),
    ]
    assert top[0]["crew"] == "Anonymous crew"  # acme hasn't chosen to show its name
    assert "member" not in json.dumps(top) and "@" not in json.dumps(top)
    me = board("ana", f"games/{KEY}/board")["me"]
    assert (me["rank"], me["of"], me["mistakes"]) == (2, 2, 1)
    standings = board("bo", "standings")
    assert [r["handle"] for r in standings["top"]] == ["B. Spotts", "A. Rigby"]
    assert standings["me"]["points"] == 120


def test_the_best_run_remembers_the_game_version_it_was_played_on(world):
    learner(world["lakewood"], "ana", name="Ana Lee")
    play(world["lakewood"], "ana", mistakes=["skip"], version="1.3.0")
    best = ArcadeBest.objects.get(member__email="ana@example.com")
    assert best.app_version == "1.3.0"
    play(world["lakewood"], "ana", version="1.4.0")  # a better run on a newer build
    best.refresh_from_db()
    assert best.app_version == "1.4.0"


def test_only_the_first_three_ranked_attempts_count_each_season(world):
    learner(world["lakewood"], "ana", name="Ana Rigby")
    for _ in range(3):
        status, _ = play(world["lakewood"], "ana", mistakes=["skip"])
    assert status["arcade"]["attemptsLeft"] == 0
    status, _ = play(world["lakewood"], "ana")  # a perfect fourth run is practice
    assert status["arcade"] == {
        "ranked": False,
        "reason": "practice run",
        "season": registry.season_for(),
    }
    best = ArcadeBest.objects.get()
    assert (best.score, best.ranked_attempts, best.practice_runs) == (80, 3, 1)


def test_a_critical_mistake_fails_and_earns_no_points(world):
    learner(world["lakewood"], "ana", name="Ana Rigby")
    status, _ = play(world["lakewood"], "ana", mistakes=["rebar"])
    assert status["success"] is False
    assert status["arcade"]["points"] == 0
    assert ArcadeStanding.objects.filter(points__gt=0).count() == 0


def test_an_implausible_run_is_not_ranked_and_is_audited(world):
    learner(world["lakewood"], "ana", name="Ana Rigby")
    status, _ = play(world["lakewood"], "ana", seconds=0, gap=4000)  # 12+ s log, 0 s session
    assert status["success"] is True  # the lesson result stands
    assert status["arcade"] == {"ranked": False, "reason": "log is longer than the session"}
    assert AuditEntry.objects.filter(action="arcade.run.implausible").exists()
    assert not ArcadeBest.objects.exists()


def test_a_tenant_edited_scenario_does_not_rank(world):
    learner(world["lakewood"], "ana", name="Ana Rigby")
    scenario = lesson_in(world["lakewood"]).sim_scenario
    scenario.data = {**scenario.data, "passScore": 10}
    scenario.save()
    status, _ = play(world["lakewood"], "ana")
    assert status["arcade"]["reason"] == "scenario differs from the library's"


def test_the_daily_challenge_gives_everyone_the_same_run_and_one_ranked_attempt(world):
    learner(world["lakewood"], "ana", name="Ana Rigby")
    learner(world["acme"], "bo", name="Bo Spotts")
    daily = board("ana", "daily")
    assert daily["game"]["key"] == KEY  # the only ranked game
    _, first = play(world["lakewood"], "ana", body={"challenge": "daily"})
    _, second = play(world["acme"], "bo", body={"challenge": "daily"})
    seeds = set(AuSession.objects.values_list("seed", flat=True))
    assert len(seeds) == 1 and first["faultId"] == second["faultId"]
    assert first["challenge"] == registry.today().isoformat()
    status, _ = play(world["lakewood"], "ana", body={"challenge": "daily"})
    assert status["arcade"]["reason"] == "practice run"
    assert board("ana", "daily")["rankedAttemptUsed"] is True
    # Daily runs have their own board and leave the season standings alone.
    assert not ArcadeStanding.objects.exists()
    other = Lesson.objects.get(tenant=world["lakewood"], content_key="test-pack/falls-arcade")
    response = client_for(sign_in("ana")).post(
        f"/api/standards/lessons/{other.pk}/cmi5/launch",
        {"challenge": "daily"},
        format="json",
        HTTP_ORIGIN=APP,
    )
    assert response.status_code == 409


def test_arcade_quizzes_are_practice_only(world):
    learner(world["lakewood"], "ana", name="Ana Rigby")
    assert ArcadeGame.objects.get(pk="test-pack/falls-arcade").ranked is False
    games = {g["key"]: g for g in board("ana", "games")["games"]}
    assert games["test-pack/falls-arcade"]["ranked"] is False
    assert games[KEY]["enrolled"] is True and games[KEY]["lessonId"]


def test_names_are_shown_only_by_the_members_choice_and_leaving_clears_the_boards(world):
    learner(world["lakewood"], "ana", name="Ana Rigby")
    ana = client_for(sign_in("ana"))
    me = ana.get("/api/arcade/me").data
    assert (me["name"], me["joined"], me["handle"]) == ("A. Rigby", True, "A. Rigby")
    assert ana.put("/api/arcade/me", {"confirmAdult": False}, format="json").status_code == 400
    learner(world["acme"], "bo")
    assert client_for(sign_in("bo")).get("/api/arcade/me").data["joined"] is False
    nameless = make_member(world["acme"], "nameless")
    assert nameless.display_name == ""
    refused = client_for(sign_in("nameless")).put(
        "/api/arcade/me", {"confirmAdult": True}, format="json"
    )
    assert refused.status_code == 400 and "name" in refused.data

    play(world["lakewood"], "ana")
    top = board("ana", f"games/{KEY}/board")["top"]
    assert top[0]["handle"] == "A. Rigby"
    assert "Ana" not in json.dumps(top), "first initial only"
    assert ana.delete("/api/arcade/me").status_code == 204
    cache.clear()  # boards are cached for 20 seconds
    assert board("ana", f"games/{KEY}/board")["top"] == []
    assert ArcadeBest.objects.get().visible is False  # result kept, off the boards
    assert ana.delete("/api/arcade/me?erase=1").status_code == 204
    assert not ArcadeBest.objects.exists() and not ArcadeStanding.objects.exists()


def test_a_tenant_that_turns_off_individual_boards_hides_its_members(world):
    learner(world["lakewood"], "ana", name="Ana Rigby")
    make_member(world["lakewood"], "boss", Role.TENANT_ADMIN)
    play(world["lakewood"], "ana")
    assert (
        client_for(sign_in("ana")).put("/api/arcade/settings", {}, format="json").status_code == 403
    )
    response = client_for(sign_in("boss")).put(
        "/api/arcade/settings",
        {"league": True, "individuals": False, "showName": True},
        format="json",
    )
    assert response.status_code == 200
    assert not ArcadeBest.objects.filter(visible=True).exists()
    assert ArcadeProfile.objects.filter(member__email="ana@example.com").exists()  # kept


def test_the_league_lists_only_tenants_with_enough_players(world):
    for n in range(5):
        learner(world["acme"], f"acme{n}")
        play(world["acme"], f"acme{n}", mistakes=["skip"] if n else ())
    learner(world["lakewood"], "ana")
    play(world["lakewood"], "ana")
    Tenant.objects.filter(pk="acme").update(name="Acme Builders")
    TenantArcade.objects.filter(tenant_id="acme").update(show_name=True)
    league = board("ana", "league")
    assert [(r["crew"], r["participants"], r["average"]) for r in league["table"]] == [
        ("Acme Builders", 5, (120 + 4 * 80) // 5)
    ]
    assert league["mine"] == {"participants": 1, "rank": None, "needed": 4}
    assert "tenantId" not in json.dumps(league)
    row = LeagueStanding.objects.get(tenant_id="acme")
    assert (row.participants, row.points, row.clean_runs) == (5, 440, 1)


def test_board_reads_cost_the_same_number_of_queries_however_many_play(world):
    def players(start, count):
        for n in range(start, start + count):
            learner(world["acme"], f"p{n:02d}", name=f"Player Number{n:02d}")
            play(world["acme"], f"p{n:02d}", mistakes=["skip"] * (n % 3))

    def cost(path):
        cache.clear()
        with CaptureQueriesContext(connection) as cold:
            response = client.get(path)
        with CaptureQueriesContext(connection) as warm:
            assert client.get(path).status_code == 200
        return response.data, len(cold), len(warm)

    players(0, 5)  # the league needs five to show a tenant
    client = client_for(sign_in("p00"))
    paths = [f"/api/arcade/games/{KEY}/board", "/api/arcade/standings", "/api/arcade/league"]
    small = [cost(path) for path in paths]
    players(5, 10)
    large = [cost(path) for path in paths]
    for (_, cold_small, warm_small), (_, cold_large, warm_large) in zip(small, large, strict=True):
        assert cold_large == cold_small  # no query per row or per player
        assert warm_large == warm_small < cold_large  # the top list comes from the cache
    board_data = large[0][0]
    assert len(board_data["top"]) == 10
    assert board_data["me"]["rank"] == 1


def test_an_erased_member_leaves_every_board(world):
    ana = learner(world["lakewood"], "ana", name="Ana Rigby")
    play(world["lakewood"], "ana")
    learner(world["acme"], "bo")
    assert board("bo", f"games/{KEY}/board")["top"][0]["handle"] == "A. Rigby"
    response = client_for(sign_in("root")).post(
        f"/api/members/{ana.pk}/erase", {"confirm": True}, format="json"
    )
    assert response.status_code == 204, response.data
    cache.clear()
    assert board("bo", f"games/{KEY}/board")["top"] == []
    assert not ArcadeProfile.objects.filter(member=ana).exists()


def test_a_first_ranked_run_earns_the_first_quarter_badge_once(world):
    from apps.gamification.badges import ensure_default_badges
    from apps.gamification.models import BadgeAward

    ensure_default_badges(world["lakewood"])
    learner(world["lakewood"], "ana", name="Ana Rigby")
    status, _ = play(world["lakewood"], "ana")
    earned = {b["key"] for b in status["arcade"]["badges"]}
    assert "first-quarter" in earned
    # A perfect run also scores 100 and is clean.
    assert "bullseye" in earned
    status, _ = play(world["lakewood"], "ana")
    assert status["arcade"]["badges"] == []
    assert BadgeAward.objects.filter(badge__key="first-quarter").count() == 1


def test_practice_runs_earn_no_arcade_badges(world):
    from apps.gamification.badges import ensure_default_badges
    from apps.gamification.models import BadgeAward

    ensure_default_badges(world["lakewood"])
    learner(world["lakewood"], "ana", name="Ana Rigby")
    scenario = lesson_in(world["lakewood"]).sim_scenario
    scenario.data = {**scenario.data, "passScore": 10}
    scenario.save()
    status, _ = play(world["lakewood"], "ana")
    assert status["arcade"]["ranked"] is False
    assert not BadgeAward.objects.filter(badge__rule__startswith="arcade_").exists()
