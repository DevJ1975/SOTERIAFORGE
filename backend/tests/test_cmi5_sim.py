"""Simulator lessons: the server replays the action log and its score is the one kept.

Skipped where the forge_sim wheel isn't built (rust/README.md).
"""

# ruff: noqa: F811 (the imported `lesson` fixture is requested by name)

import json
from pathlib import Path

import pytest

from apps.audit.models import AuditEntry
from apps.games import sim
from apps.gamification.models import XpEvent
from apps.learning.models import LessonProgress
from apps.standards.cmi5 import COMPLETED, FAILED, INITIALIZED, PASSED
from apps.standards.models import AuSession, AuStatement, Scenario
from tests.test_cmi5 import as_, au, fetch, launch, lesson, send, statement  # noqa: F401

pytest.importorskip("forge_sim")
pytestmark = pytest.mark.django_db

# The file the Unity drill is built against: one scenario, two readers.
SCENARIO = json.loads(
    (
        Path(__file__).parents[2] / "games/forge-unity/Assets/Drill/lockout-drill.scenario.json"
    ).read_text()
)
STEPS = [step["id"] for step in SCENARIO["steps"]]
LOG = "https://soteriaforge.com/xapi/extensions/action-log"
REPLAY = "https://soteriaforge.com/xapi/extensions/replay"


def scenario_url(lesson):
    return f"/api/standards/lessons/{lesson.pk}/scenario"


@pytest.fixture
def sim_lesson(lesson):
    assert as_("teacher").put(scenario_url(lesson), SCENARIO, format="json").status_code == 200
    return lesson


def started(lesson):
    launched = launch(lesson).data
    client = au(fetch(launched).data["auth-token"])
    assert send(client, statement(launched, INITIALIZED)).status_code == 200
    return launched, client


def judged(launched, verb, steps, *, scaled):
    actions = [{"t": i * 1000, "step": step} for i, step in enumerate(steps)]
    return statement(
        launched, verb, result={"score": {"scaled": scaled}, "extensions": {LOG: actions}}
    )


def completed(lesson):
    return LessonProgress.objects.filter(lesson=lesson, completed_at__isnull=False).first()


def test_staff_attach_a_validated_scenario_to_an_au_lesson(lesson):
    url = scenario_url(lesson)
    assert as_("teacher").get(url).status_code == 404
    assert as_("learner").put(url, SCENARIO, format="json").status_code == 403
    looped = {**SCENARIO, "steps": [{"id": "a", "points": 1, "after": ["a"]}]}
    assert as_("teacher").put(url, looped, format="json").status_code == 400
    assert as_("teacher").put(url, [SCENARIO], format="json").status_code == 400
    assert as_("teacher").put(url, SCENARIO, format="json").status_code == 200
    assert as_("teacher").get(url).data == SCENARIO
    assert AuditEntry.objects.filter(action="standards.scenario.saved").count() == 1
    video = lesson.module.lessons.filter(content_type="video").first()
    assert as_("teacher").put(scenario_url(video), SCENARIO, format="json").status_code == 409
    assert as_("teacher").delete(url).status_code == 204
    assert not Scenario.objects.exists()


def test_the_launch_data_carries_the_scenario_and_a_seed(sim_lesson):
    launched, client = started(sim_lesson)
    data = client.get("/api/standards/xapi/activities/state", {"stateId": "LMS.LaunchData"}).data
    assert data["moveOn"] == "Passed"
    parameters = json.loads(data["launchParameters"])
    session = AuSession.objects.get(pk=launched["id"])
    assert parameters == {
        "scenario": SCENARIO,
        "seed": str(session.seed),
        "rulesVersion": sim.rules_version(),
        "actionLogExtension": LOG,
        # No presentation (a bespoke build like the drill), no daily challenge, and the
        # fault the seed picks (this scenario has none).
        "presentation": None,
        "faultId": None,
        "challenge": None,
    }
    # A scenario edited mid-run doesn't change what this run is scored against.
    Scenario.objects.update(data={**SCENARIO, "passScore": 100})
    assert AuSession.objects.get(pk=launched["id"]).scenario == SCENARIO


def test_a_replayed_pass_completes_the_lesson_with_the_servers_score(sim_lesson):
    launched, client = started(sim_lesson)
    # One step too early costs 20 points: the replay says 80, and that is recorded.
    steps = ["shutdown", *STEPS]
    assert send(client, judged(launched, PASSED, steps, scaled=0.8)).status_code == 200
    assert completed(sim_lesson).score == 80
    session = as_("learner").get(f"/api/standards/cmi5/sessions/{launched['id']}").data
    assert (session["success"], session["score"]) == (True, 80)
    assert session["completion"]["firstCompletion"] is True
    # 80 reaches the 70 milestone: its XP is paid once and shown with the completion.
    assert session["completion"]["milestoneXp"] == 10
    assert XpEvent.objects.filter(source="game_milestone").count() == 1
    outcome = AuSession.objects.get(pk=launched["id"]).outcome
    assert outcome["violations"][0]["step"] == "shutdown"
    replay = AuStatement.objects.get(verb=PASSED).payload["result"]["extensions"][REPLAY]
    assert replay["mismatch"] is False
    assert not AuditEntry.objects.filter(action="standards.cmi5.score_mismatch").exists()
    assert send(client, judged(launched, PASSED, STEPS, scaled=1)).status_code == 409


def test_a_tampered_score_is_discarded_and_audited(sim_lesson):
    launched, client = started(sim_lesson)
    # The client claims a perfect pass; its own log shows the last steps never done.
    forged = judged(launched, PASSED, STEPS[:4], scaled=1)
    earned = sum(step["points"] for step in SCENARIO["steps"][:4])
    assert send(client, forged).status_code == 200
    assert completed(sim_lesson) is None
    session = as_("learner").get(f"/api/standards/cmi5/sessions/{launched['id']}").data
    assert (session["success"], session["score"], session["completion"]) == (False, earned, None)
    assert not XpEvent.objects.filter(source="game_milestone").exists()
    # The stored statement says what happened, not what was claimed.
    stored = AuStatement.objects.get(statement_id=forged["id"])
    assert stored.verb == FAILED and stored.payload["verb"]["id"] == FAILED
    assert stored.payload["result"]["success"] is False
    assert stored.payload["result"]["score"] == {"scaled": earned / 100}
    assert stored.payload["result"]["extensions"][REPLAY]["claimed"] == {
        "passed": True,
        "score": 100,
    }
    entry = AuditEntry.objects.get(action="standards.cmi5.score_mismatch")
    assert entry.details["replayed"] == {"passed": False, "score": earned}
    # Sending the same statement again is still a retry, not a second verdict.
    assert send(client, forged).status_code == 200
    assert AuditEntry.objects.filter(action="standards.cmi5.score_mismatch").count() == 1


def test_a_pass_the_client_called_a_fail_still_counts(sim_lesson):
    launched, client = started(sim_lesson)
    assert send(client, judged(launched, FAILED, STEPS, scaled=0.1)).status_code == 200
    assert completed(sim_lesson).score == 100
    assert AuStatement.objects.filter(verb=PASSED).count() == 1


def test_no_log_no_verdict_and_completed_alone_completes_nothing(sim_lesson):
    launched, client = started(sim_lesson)
    assert send(client, statement(launched, COMPLETED, scaled=1)).status_code == 200
    assert completed(sim_lesson) is None
    assert send(client, statement(launched, PASSED, scaled=1)).status_code == 400
    smuggled = judged(launched, PASSED, STEPS, scaled=1)
    smuggled["result"]["extensions"][LOG][0]["score"] = 100
    assert send(client, smuggled).status_code == 400
    unknown = judged(launched, PASSED, ["teleport"], scaled=1)
    assert send(client, unknown).status_code == 400
    assert completed(sim_lesson) is None
    assert AuSession.objects.get(pk=launched["id"]).success is None
    # A rejected verdict doesn't use up the session's one judgement.
    assert send(client, judged(launched, PASSED, STEPS, scaled=1)).status_code == 200
    assert completed(sim_lesson).score == 100


def test_without_the_rules_a_simulator_lesson_does_not_launch(sim_lesson, monkeypatch):
    monkeypatch.setattr(sim, "forge_sim", None)
    assert launch(sim_lesson).status_code == 503


# A Forge game (format 3) from the shared library: the Lesson 3 exit hazard hunt.
HUNT = Path(__file__).parents[1] / "data/library/general-industry/exit_fire/games"


def test_a_forge_game_launch_carries_its_screen_with_picture_urls(lesson, settings, tmp_path):
    from apps.assets.models import Asset

    if sim.rules_version() < 3:
        pytest.skip("forge_sim is older than the Forge games (rules version 3)")
    settings.DEBUG = True
    settings.STANDARDS_LOCAL_ROOT = str(tmp_path)
    game = json.loads((HUNT / "hunt.game.json").read_text())
    view = json.loads((HUNT / "hunt.view.json").read_text())
    assert as_("teacher").put(scenario_url(lesson), game, format="json").status_code == 200
    (ref,) = view["pictures"]
    picture = Asset.objects.create(
        tenant=lesson.tenant,
        key="k/hunt.jpg",
        filename="hunt.jpg",
        content_type="image/jpeg",
        size=9,
    )
    Scenario.objects.update(view={**view, "pictures": {ref: picture.ref, "gone": "asset:nope"}})
    launched, client = started(lesson)
    data = client.get("/api/standards/xapi/activities/state", {"stateId": "LMS.LaunchData"}).data
    parameters = json.loads(data["launchParameters"])
    assert parameters["scenario"] == game
    assert parameters["media"] == ""
    shown = parameters["view"]
    assert (shown["title"], shown["config"]) == (view["title"], view["config"])
    # Each picture is a short-lived URL the game downloads; a missing asset is left out.
    assert list(shown["pictures"]) == [ref]
    assert f"/api/assets/{picture.pk}/content?sig=" in shown["pictures"][ref]


def test_a_drill_launch_has_no_game_screen(sim_lesson):
    launched, client = started(sim_lesson)
    data = client.get("/api/standards/xapi/activities/state", {"stateId": "LMS.LaunchData"}).data
    assert "view" not in json.loads(data["launchParameters"])


def forge_game(lesson):
    if sim.rules_version() < 3:
        pytest.skip("forge_sim is older than the Forge games (rules version 3)")
    game = json.loads((HUNT / "hunt.game.json").read_text())
    view = json.loads((HUNT / "hunt.view.json").read_text())
    assert as_("teacher").put(scenario_url(lesson), game, format="json").status_code == 200
    return game, view


def launch_parameters(lesson):
    launched, client = started(lesson)
    data = client.get("/api/standards/xapi/activities/state", {"stateId": "LMS.LaunchData"}).data
    return json.loads(data["launchParameters"])


def test_a_forge_game_never_shows_another_tenants_picture(lesson, settings, tmp_path, acme):
    from apps.assets.models import Asset

    _game, view = forge_game(lesson)
    settings.DEBUG = True
    settings.STANDARDS_LOCAL_ROOT = str(tmp_path)
    foreign = Asset.objects.create(
        tenant=acme, key="k/x.jpg", filename="x.jpg", content_type="image/jpeg", size=9
    )
    Scenario.objects.update(view={**view, "pictures": {"exit_corridor": foreign.ref}})
    assert launch_parameters(lesson)["view"]["pictures"] == {}


@pytest.mark.parametrize(
    "broken",
    [
        {"pictures": ["asset:x"]},  # a list, not a map
        {"pictures": {"a": 7, "b": None, "c": "https://x.test/p.jpg", "d": "asset:"}},
        {"pictures": None},
    ],
)
def test_a_malformed_view_still_launches(lesson, broken):
    _game, view = forge_game(lesson)
    Scenario.objects.update(view={**view, **broken})
    shown = launch_parameters(lesson)["view"]
    assert shown["pictures"] == {}
    assert shown["config"] == view["config"]


def test_a_forge_game_with_no_view_launches_with_none(lesson):
    forge_game(lesson)
    parameters = launch_parameters(lesson)
    assert parameters["view"] is None
    assert parameters["media"] == ""


def test_replacing_a_game_drops_the_old_games_screen(lesson):
    game, view = forge_game(lesson)
    Scenario.objects.update(view=view)
    # Saving the same game keeps its screen; a different game must not show it.
    assert as_("teacher").put(scenario_url(lesson), game, format="json").status_code == 200
    assert Scenario.objects.get(lesson=lesson).view == view
    other = json.loads((HUNT.parent.parent / "loto/games/breakout.game.json").read_text())
    assert as_("teacher").put(scenario_url(lesson), other, format="json").status_code == 200
    assert Scenario.objects.get(lesson=lesson).view is None


def test_a_forge_game_refuses_a_player_presentation(lesson):
    game, _view = forge_game(lesson)
    body = {"scenario": game, "presentation": {"player": 1, "kind": "procedure"}}
    response = as_("teacher").put(scenario_url(lesson), body, format="json")
    assert response.status_code == 400
