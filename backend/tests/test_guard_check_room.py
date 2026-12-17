"""Guard Check (Machine Guarding Lesson 8) is one game played in three versions of a 3D
room. These checks keep the pieces in step without opening Unity:

- every version of the room has exactly the spots the game scores, so whichever version
  the seed picks, every hazard can be found and tagged;
- the English and Spanish views describe the same spots, in the same order, and name
  only rooms that exist;
- the game file passes the forge-sim validator (hazards <= tags <= spots, one spare tag).
"""

import json
from pathlib import Path

import pytest

REPO = Path(__file__).parents[2]
TOPIC = REPO / "backend/data/library/general-industry/machine_guarding"
LAYOUTS = REPO / "games/forge-unity/Assets/ForgeGames/Hazcom3D"


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def game() -> dict:
    return _load(TOPIC / "games/guardcheck.game.json")


@pytest.fixture(scope="module")
def views() -> dict:
    return {
        "en": _load(TOPIC / "games/guardcheck.view.json"),
        "es-MX": _load(TOPIC / "i18n/es-MX/games/guardcheck.view.json"),
    }


def test_every_room_version_has_the_games_spots(game, views):
    spot_ids = {s["id"] for s in game["game"]["spots"]}
    variants = views["en"]["config"]["sceneVariants"]
    assert views["en"]["config"]["scene"] in variants
    for key in variants:
        layout = _load(LAYOUTS / f"{key}.layout.json")
        assert {s["id"] for s in layout["spots"]} == spot_ids, key


def test_english_and_spanish_views_match_the_game(game, views):
    order = [s["id"] for s in game["game"]["spots"]]
    defects = {s["id"] for s in game["game"]["spots"] if s.get("reason")}
    for lang, view in views.items():
        config = view["config"]
        assert [s["id"] for s in config["spots"]] == order, lang
        assert {s["id"] for s in config["spots"] if s["defect"]} == defects, lang
        assert [r["id"] for r in config["reasons"]] == game["game"]["reasons"], lang
        assert all(s["finding"].strip() for s in config["spots"]), lang
    assert views["es-MX"]["config"]["sceneVariants"] == views["en"]["config"]["sceneVariants"]


def test_the_game_file_is_valid_and_leaves_one_spare_tag(game):
    forge_sim = pytest.importorskip("forge_sim")
    assert forge_sim.validate_scenario(json.dumps(game)) is None
    hazards = sum(1 for s in game["game"]["spots"] if s.get("reason"))
    assert game["game"]["tags"] == hazards + 1
    # The three that can take a hand today fail the walk if missed.
    critical = {s["id"] for s in game["game"]["spots"] if s.get("critical")}
    assert critical == {"interlock-bypass", "belt-guard-off", "gloves-at-drill"}
