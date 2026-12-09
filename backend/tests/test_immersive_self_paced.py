"""Forge Immersive lessons taken on your own: the learner copy, graded activities, XP
once, the answer key after the first try, and completion."""

# ruff: noqa: F811
import pytest

from apps.builder.models import BeatAttempt
from apps.gamification.models import XpEvent, XpSource
from tests.test_immersive_authoring import (  # noqa: F401 (fixtures)
    LESSON,
    as_,
    pytestmark,
    saved,
    url,
    world,
)

ALL_HAZARDS = [{"x": 200, "y": 875}, {"x": 250, "y": 495}, {"x": 450, "y": 730}]


@pytest.fixture
def published(world):
    teacher, _ = saved(world["lesson"])
    assert (
        teacher.post(url(world["lesson"], "publish"), {"revision": 1}, format="json").status_code
        == 201
    )
    learner = as_("learner")
    course = world["module"].course
    assert learner.post(f"/api/courses/{course.pk}/enroll").status_code in (200, 201)
    return learner


def beats(client, lesson, **answer):
    return client.post(url(lesson, "beats"), answer, format="json")


def test_learners_get_the_copy_without_answer_keys(world, published):
    res = published.get(url(world["lesson"], "published"))
    assert res.status_code == 200
    deck = res.data["deck"]
    assert deck["format"] == 2
    hunt = next(b for s in deck["scenes"] for b in s["beats"] if b["id"] == "preop-b4")
    assert hunt["interaction"]["targets"] == []
    element_ids = {e["id"] for s in deck["scenes"] for e in s.get("elements") or []}
    # The web player has no kit library: the kits the scenes use come along.
    assert [k["slug"] for k in res.data["kits"]] == ["forklift-bay"]
    assert res.data["kits"][0]["anchors"]
    assert "leak" not in element_ids


def test_first_answer_decides_xp_and_unlocks_the_key(world, published):
    lesson = world["lesson"]
    first = beats(published, lesson, beatId="preop-b4", taps=ALL_HAZARDS[:1])
    assert first.status_code == 200, first.data
    assert first.data["firstPassed"] is False and first.data["xpAwarded"] == 0
    assert len(first.data["result"]["missed"]) == 2  # the key, now the XP is settled
    assert {e["id"] for e in first.data["reveal"]} == {"leak", "pallet", "pedestrian"}
    assert first.data["sceneId"] == "preop"

    again = beats(published, lesson, beatId="preop-b4", taps=ALL_HAZARDS)
    assert again.data["passed"] is True and again.data["attempts"] == 2
    assert again.data["xpAwarded"] == 0
    assert not XpEvent.objects.filter(source=XpSource.LESSON_BEAT).exists()

    inspect = beats(
        published, lesson, beatId="preop-b3", opened=["hs-forks", "hs-mast", "hs-tires"]
    )
    assert inspect.data["firstPassed"] is True and inspect.data["xpAwarded"] == 10
    assert inspect.data["award"]["awarded"] == 10
    listed = published.get(url(lesson, "beats")).data
    assert [a["beatId"] for a in listed] == ["preop-b4", "preop-b3"]
    assert BeatAttempt.objects.count() == 2


def test_answers_must_fit_an_activity(world, published):
    lesson = world["lesson"]
    assert beats(published, lesson, beatId="intro-b1", optionId="a").status_code == 400
    assert beats(published, lesson, beatId="preop-b4").status_code == 400
    assert beats(as_("teacher"), lesson, beatId="preop-b4", taps=[]).status_code in (403, 404)


def test_finishing_completes_the_lesson(world, published):
    res = published.post(f"/api/lessons/{world['lesson'].pk}/complete", {}, format="json")
    assert res.status_code == 200, res.data
    assert res.data["progressPct"] > 0  # the course has other lessons still to do


def test_slide_decks_have_no_beats(world):
    teacher = as_("teacher")
    slides = {"format": 1, "slides": [{"id": "s1", "title": "T", "blocks": []}]}
    teacher.put(url(world["lesson"], "deck"), {"deck": slides, "revision": 0}, format="json")
    teacher.post(url(world["lesson"], "publish"), {"revision": 1}, format="json")
    learner = as_("learner")
    learner.post(f"/api/courses/{world['module'].course.pk}/enroll")
    assert beats(learner, world["lesson"], beatId="x", optionId="a").status_code == 409
    assert LESSON["format"] == 2
