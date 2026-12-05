"""Activities are graded by the server from what the learner did, never from a score
the browser sends (apps/games/activity.py, forge_deck.grade_activity)."""

import json
from pathlib import Path

import pytest

from apps.accounts.models import Role
from apps.games import activity
from apps.games.models import Game
from apps.learning.models import Lesson, LessonProgress
from conftest import client_for, make_member, sign_in
from tests.content import build_course

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.skipif(
        activity.forge_deck is None or not hasattr(activity.forge_deck, "grade_activity"),
        reason="forge_deck wheel with activity grading not installed",
    ),
]

FIXTURES = json.loads(
    (
        Path(__file__).resolve().parents[2] / "rust/forge-deck/tests/fixtures/activity-grading.json"
    ).read_text()
)
SORT = FIXTURES["configs"]["sort"]
INSPECT = FIXTURES["configs"]["inspect"]
ALL_RIGHT = {"placements": {"c1": "tag", "c2": "ok", "c3": "tag"}}
TWO_OF_THREE = {"placements": {"c1": "tag", "c2": "tag", "c3": "tag"}}


def as_(uid):
    return client_for(sign_in(uid))


@pytest.fixture
def world(lakewood):
    teacher = make_member(lakewood, "teacher", Role.INSTRUCTOR)
    make_member(lakewood, "learner")
    content = build_course(lakewood, teacher)
    game = Game.objects.create(tenant=lakewood, title="Sort", config=SORT)
    lesson = Lesson.objects.create(
        tenant=lakewood,
        module=content.module,
        title="Sort the hazards",
        order=9,
        content_type="game",
        asset_ref=str(game.pk),
    )
    assert as_("learner").post(f"/api/courses/{content.course.pk}/enroll").status_code in (
        200,
        201,
    )
    return {"lesson": lesson, "game": game, "content": content}


def submit(lesson, responses, uid="learner"):
    return as_(uid).post(
        f"/api/lessons/{lesson.pk}/activity", {"responses": responses}, format="json"
    )


def progress(lesson):
    return LessonProgress.objects.filter(lesson=lesson, completed_at__isnull=False).first()


def test_the_server_scores_the_run_and_completes_the_lesson(world):
    res = submit(world["lesson"], TWO_OF_THREE)
    assert res.status_code == 200
    body = res.json()
    assert body["result"]["score"] == 67
    assert body["result"]["passed"] is True
    assert body["completion"]["firstCompletion"] is True
    wrong = [i for i in body["result"]["items"] if not i["correct"]]
    assert [i["id"] for i in wrong] == ["c2"]
    assert wrong[0]["expected"] == ["ok"]  # shown once the lesson is complete
    assert progress(world["lesson"]).score == 67


def test_later_runs_are_practice(world):
    submit(world["lesson"], TWO_OF_THREE)
    res = submit(world["lesson"], ALL_RIGHT)
    assert res.status_code == 200
    assert res.json()["result"]["score"] == 100
    assert res.json()["completion"] is None
    assert progress(world["lesson"]).score == 67


def test_a_score_from_the_browser_is_refused(world):
    lesson = world["lesson"]
    res = as_("learner").post(f"/api/lessons/{lesson.pk}/complete", {"score": 100}, format="json")
    assert res.status_code == 409
    assert submit(lesson, {"score": 100}).status_code == 400
    assert progress(lesson) is None


@pytest.mark.parametrize(
    "responses",
    [
        {"placements": {"c1": "tag", "c2": "ok"}},  # a card left out
        {"placements": {"c1": "tag", "c2": "bin", "c3": "tag"}},  # no such box
        {"verdicts": {"c1": "ok"}, "decision": "remove"},  # another kind's answers
    ],
)
def test_runs_a_learner_could_not_finish_are_refused(world, responses):
    res = submit(world["lesson"], responses)
    assert res.status_code == 400
    assert res.json()["responses"] == ["Those answers aren't a finished run of this activity."]
    assert progress(world["lesson"]) is None


def test_a_pass_mark_holds_back_completion_and_the_answer_key(world):
    world["game"].config = {**SORT, "passMark": 80}
    world["game"].save()
    res = submit(world["lesson"], TWO_OF_THREE)
    body = res.json()
    assert body["result"]["passed"] is False and body["result"]["passMark"] == 80
    assert body["completion"] is None
    assert all(i["expected"] == [] for i in body["result"]["items"])
    assert progress(world["lesson"]) is None

    res = submit(world["lesson"], ALL_RIGHT)
    assert res.json()["completion"]["firstCompletion"] is True
    assert progress(world["lesson"]).score == 100


def test_an_unsafe_inspection_scores_zero(world):
    world["game"].config = INSPECT
    world["game"].save()
    res = submit(
        world["lesson"],
        {"verdicts": {"chain": "defect", "tyre": "ok", "horn": "ok"}, "decision": "proceed"},
    )
    assert res.json()["result"]["score"] == 0 and res.json()["result"]["unsafe"] is True


def test_learners_get_the_activity_without_its_answer_key(world):
    game = world["game"]
    learner = as_("learner").get(f"/api/games/{game.pk}").json()["config"]
    assert all(b["correctCardIds"] == [] for b in learner["buckets"])
    listed = as_("learner").get("/api/games").json()
    assert all(b["correctCardIds"] == [] for b in listed[0]["config"]["buckets"])
    teacher = as_("teacher").get(f"/api/games/{game.pk}").json()["config"]
    assert teacher["buckets"][0]["correctCardIds"] == ["c1", "c3"]

    game.config = INSPECT
    game.save()
    spots = as_("learner").get(f"/api/games/{game.pk}").json()["config"]["spots"]
    assert all("defect" not in s and s["finding"] for s in spots)


def test_activity_needs_an_enrollment_and_an_activity_lesson(world, lakewood):
    make_member(lakewood, "stranger")
    assert submit(world["lesson"], ALL_RIGHT, uid="stranger").status_code == 403
    video = world["content"].video
    res = as_("learner").post(
        f"/api/lessons/{video.pk}/activity", {"responses": ALL_RIGHT}, format="json"
    )
    assert res.status_code == 409


def test_a_pass_mark_must_be_a_whole_percentage(world):
    url = f"/api/games/{world['game'].pk}"
    teacher = as_("teacher")
    for bad in (101, -1, 79.5, "80", True):
        res = teacher.patch(url, {"config": {**SORT, "passMark": bad}}, format="json")
        assert res.status_code == 400, bad
    res = teacher.patch(url, {"config": {**SORT, "passMark": 80}}, format="json")
    assert res.status_code == 200
