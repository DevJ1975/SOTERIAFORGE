"""Tank Watch (Confined Spaces Lesson 13) is a Shift Call game played in the 3D tank bay.
These checks keep the pieces in step without opening Unity:

- every beat the game scores has its `-setup` room beat (a `-done` beat is optional: the
  all-clear beat t9 has nothing to fix), and every moment
  the view plays names a room beat that exists, so no moment plays an empty room;
- the English and Spanish views describe the same beats and choices, in the same order;
- the game file passes the forge-sim validator, the four life-or-death calls are
  critical, and no right answer sends anyone into the tank (the CSP review's rule: a
  bystander never goes in, not even to rescue).
"""

import json
from pathlib import Path

import pytest

REPO = Path(__file__).parents[2]
TOPIC = REPO / "backend/data/library/general-industry/confined_spaces"
LAYOUT = REPO / "games/forge-unity/Assets/ForgeGames/Hazcom3D/tank-bay.layout.json"


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def game() -> dict:
    return _load(TOPIC / "games/tankwatch.game.json")


@pytest.fixture(scope="module")
def views() -> dict:
    return {
        "en": _load(TOPIC / "games/tankwatch.view.json"),
        "es-MX": _load(TOPIC / "i18n/es-MX/games/tankwatch.view.json"),
    }


def test_every_beat_and_moment_exists_in_the_room(game, views):
    room = _load(LAYOUT)
    assert views["en"]["config"]["scene"] == "tank-bay"
    assert room["scene"] == "TankBay"
    assert "reset" in room["beats"]
    for beat in game["game"]["beats"]:
        assert f"{beat['id']}-setup" in room["beats"], beat["id"]
        if beat.get("stopWindow"):
            assert f"{beat['id']}-done" in room["beats"], beat["id"]
    for view_beat in views["en"]["config"]["beats"]:
        for moment in view_beat["moments"]:
            assert moment["beat"] in room["beats"], moment
            assert moment["at"] < view_beat["askAt"], moment


def test_english_and_spanish_views_match_the_game(game, views):
    rules = {b["id"]: b for b in game["game"]["beats"]}
    for lang, view in views.items():
        config = view["config"]
        assert [b["id"] for b in config["beats"]] == list(rules), lang
        for beat in config["beats"]:
            assert [c["id"] for c in beat["choices"]] == rules[beat["id"]]["choices"], lang
            for field in ("name", "scene", "question", "lesson"):
                assert beat[field].strip(), (lang, beat["id"], field)
        assert set(config["voice"]) == {"intro", "pass", "critical", "not-yet"}, lang
    # Ray's Spanish clips are the English names with -es.
    for key, clip in views["en"]["config"]["voice"].items():
        assert views["es-MX"]["config"]["voice"][key] == clip + "-es"


def test_the_game_file_is_valid_and_the_right_beats_are_critical(game):
    forge_sim = pytest.importorskip("forge_sim")
    assert forge_sim.validate_scenario(json.dumps(game)) is None
    critical = {b["id"] for b in game["game"]["beats"] if b.get("critical")}
    # Dropped wrench, worker down, "just a look", attendant wants to go in.
    assert critical == {"t1", "t2", "t3", "t4"}


def test_no_right_call_sends_anyone_in(game):
    # These choice ids mean someone goes in or leans in. None may ever be the answer.
    going_in = {"climb", "lean", "go", "rope", "hold", "ok", "cover", "both", "help", "peek"}
    for beat in game["game"]["beats"]:
        assert beat["correct"] not in going_in, beat["id"]


def test_the_lesson_lists_tank_watch_after_the_floor_calls():
    course = _load(TOPIC / "course.json")
    lessons = [lesson for m in course["modules"] for lesson in m["lessons"]]
    at = next(
        i for i, lesson in enumerate(lessons) if lesson.get("run") == "confined_spaces.tankwatch"
    )
    assert lessons[at - 1].get("game") == "apply"
    assert lessons[at]["scenario"] == "games/tankwatch.game.json"
