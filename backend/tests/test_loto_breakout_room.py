"""Lockout Breakout 3D: the room, the menus and the rulebook agree.

The 3D bay (games/forge-unity/Assets/ForgeGames/Loto3D/case-packer.layout.json) is
played with the same rulebook as the card deck (loto/games/breakout.game.json). The
learner can only pick a step or a shortcut if some device in the bay offers it
(loto/games/breakout.room.json), and the bay can only show it if the layout has a
beat for it. A step missing from every menu would make the run unpassable, so these
checks run on every change, without Unity.
"""

import json
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
LOTO = BACKEND / "data" / "library" / "general-industry" / "loto" / "games"
LAYOUT = (
    BACKEND.parent
    / "games"
    / "forge-unity"
    / "Assets"
    / "ForgeGames"
    / "Loto3D"
    / "case-packer.layout.json"
)


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture
def rulebook():
    game = _load(LOTO / "breakout.game.json")["game"]
    return {
        "steps": [s["id"] for s in game["steps"]],
        "traps": [t["id"] for t in game["traps"]],
        "conditions": [c["id"] for c in game.get("conditions", [])],
    }


@pytest.fixture
def room():
    return _load(LOTO / "breakout.room.json")


def _choices(room: dict) -> list[str]:
    return [c["id"] for d in room["devices"] for c in d["choices"]]


def test_every_step_and_shortcut_is_on_exactly_one_menu(rulebook, room):
    offered = _choices(room)
    wanted = rulebook["steps"] + rulebook["traps"]
    assert sorted(offered) == sorted(wanted), (
        "breakout.room.json menus and breakout.game.json differ"
    )
    assert len(offered) == len(set(offered)), "a choice appears on two devices"


def test_every_choice_has_a_picture_and_few_words(room):
    """Low-literacy rule: each choice is an icon plus a short label (Jay, 2026-12-16)."""
    for device in room["devices"]:
        for choice in device["choices"]:
            assert choice.get("icon"), f"{choice['id']} has no icon"
            assert len(choice["short"].split()) <= 7, (
                f"{choice['id']}: label too long for the picture menu"
            )


def test_the_view_carries_the_room():
    """build_games.py merges the room into the view the Unity screen reads."""
    config = _load(LOTO / "breakout.view.json")["config"]
    room = _load(LOTO / "breakout.room.json")
    for key, value in room.items():
        assert config.get(key) == value, f"view is stale for {key}: rerun build_games.py"


@pytest.mark.skipif(not LAYOUT.is_file(), reason="Unity project not in this checkout")
def test_the_bay_has_every_device_and_beat(rulebook, room):
    layout = _load(LAYOUT)
    spots = {s["id"] for s in layout["spots"]}
    for device in room["devices"]:
        assert device["spot"] in spots, f"no spot {device['spot']} in the bay"
    beats = layout["beats"]
    for step in rulebook["steps"] + rulebook["traps"]:
        assert step in beats, f"the bay has no beat for {step}"
    for condition in rulebook["conditions"]:
        if condition != "as-documented":
            assert f"condition:{condition}" in beats, f"the bay doesn't set up {condition}"
    assert layout["scene"] == "LotoCasePacker"
    assert room["scene"] == "loto-case-packer"  # ForgeGameRouter.SceneName -> LotoCasePacker
