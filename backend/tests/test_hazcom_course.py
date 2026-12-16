"""Shape checks on the HazCom course file that the plan depends on (no database needed)."""

import json
from pathlib import Path

COURSE = (
    Path(__file__).resolve().parents[1]
    / "data/library/general-industry/hazcom_right_to_know/course.json"
)


def lessons():
    course = json.loads(COURSE.read_text())
    return [(m["title"], spec) for m in course["modules"] for spec in m["lessons"]]


def test_the_course_ends_with_the_supervisor_floor_check():
    # The plan: the floor check sign-off is what completes the course, so it comes last.
    module, last = lessons()[-1]
    assert module.startswith("Lesson 9 ")
    assert last["type"] == "signoff"
    points = last["keyPoints"]
    assert len(points) >= 4
    assert all(p["title"].strip() for p in points)
    assert sum(spec["type"] == "signoff" for _, spec in lessons()) == 1


def test_every_3d_game_has_its_game_and_view_files():
    games_dir = COURSE.parent / "games"
    for _, spec in lessons():
        key = spec.get("key", "")
        if spec["type"] == "unity" and key.startswith("forge-games/"):
            name = key.removeprefix("forge-games/hazcom_right_to_know.")
            assert (games_dir / f"{name}.game.json").exists(), key
            assert (games_dir / f"{name}.view.json").exists(), key
