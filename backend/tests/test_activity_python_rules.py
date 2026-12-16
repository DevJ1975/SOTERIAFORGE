"""The Python copy of the activity rules (apps/games/activity.py), used when the API
image's forge_deck wheel predates `grade_activity`, runs the same shared cases as the
Rust and TypeScript graders."""

import json
from pathlib import Path

import pytest

from apps.games import activity

FIXTURES = json.loads(
    (
        Path(__file__).resolve().parents[2] / "rust/forge-deck/tests/fixtures/activity-grading.json"
    ).read_text()
)


@pytest.mark.parametrize("case", FIXTURES["cases"], ids=lambda c: c["name"])
def test_shared_cases(case):
    config = FIXTURES["configs"][case["config"]]
    if case.get("error"):
        with pytest.raises(activity._Invalid):
            activity._grade_py(config, case["responses"])
        return
    grade = activity._grade_py(config, case["responses"])
    expect = case["expect"]
    for key in ("score", "correctCount", "totalItems", "passed", "unsafe"):
        assert grade[key] == expect[key], key
    assert [i["id"] for i in grade["items"] if not i["correct"]] == expect["wrong"]


def test_rounds_like_javascript():
    assert activity.percent(23, 40) == 57
    assert activity.percent(3, 8) == 38
    assert activity.percent(2, 3) == 67


def test_learners_get_no_answer_key():
    inspect = activity._learner_py(FIXTURES["configs"]["inspect"])
    assert all("defect" not in s for s in inspect["spots"])
    sort = activity._learner_py(FIXTURES["configs"]["sort"])
    assert all(b["correctCardIds"] == [] for b in sort["buckets"])
    # The stored config keeps its key.
    assert any("defect" in s for s in FIXTURES["configs"]["inspect"]["spots"])


def test_the_forklift_demo_inspection_grades():
    course = json.loads(
        (Path(__file__).resolve().parents[1] / "data/forklift_demo/course.json").read_text()
    )
    config = course["games"]["inspection"]["config"]
    verdicts = {s["id"]: "ok" for s in config["spots"]}
    grade = activity._grade_py(config, {"verdicts": verdicts, "decision": "proceed"})
    assert grade["unsafe"] is True and grade["score"] == 0
    right = {s["id"]: "defect" if s.get("defect") else "ok" for s in config["spots"]}
    grade = activity._grade_py(config, {"verdicts": right, "decision": "remove"})
    assert grade["score"] == 100 and grade["passed"] is True
