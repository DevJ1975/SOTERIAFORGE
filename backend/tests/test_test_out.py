"""The optional "test out" check at the start of a Forge Manufacturing lesson.

An experienced worker can answer the lesson's 12-question bank first. Passing (90%,
one try per training cycle) credits the rest of the lesson; records keep it apart
from a lesson done in full. Lockout, forklifts and confined spaces have no test-out.
"""

import json
from io import StringIO
from pathlib import Path

import pytest
from django.conf import settings as django_settings
from django.core.management import call_command

from apps.builder import deck as rules
from apps.learning.models import Course, Enrollment, Lesson, LessonProgress
from conftest import client_for, make_member, sign_in

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.skipif(rules.forge_deck is None, reason="forge_deck wheel not installed"),
]

LIBRARY = Path(django_settings.BASE_DIR) / "data" / "library" / "general-industry"
ELECTRICAL = LIBRARY / "electrical"
PLAYER = "https://games.example.test/forge-player/1.0.0/index.html"


def load(tenant, folder, tmp_path, settings):
    settings.DEBUG = True
    settings.STANDARDS_LOCAL_ROOT = str(tmp_path / "bucket")
    call_command(
        "seed_forge_manufacturing",
        "--tenant",
        tenant.pk,
        "--source",
        str(folder),
        "--player-url",
        PLAYER,
        "--publish",
        stdout=StringIO(),
    )
    title = json.loads((folder / "course.json").read_text(encoding="utf-8"))["title"]
    return Course.objects.get(tenant=tenant, title=title)


def bank(folder):
    return json.loads((folder / "exam-bank.json").read_text(encoding="utf-8"))["items"]


def responses(items, wrong=0):
    """Answers to the bank: all right, except the first `wrong` ones."""
    out = []
    for i, item in enumerate(items):
        right = [o["id"] for o in item["options"] if o.get("isCorrect")]
        other = [o["id"] for o in item["options"] if not o.get("isCorrect")]
        out.append(
            {"questionId": item["id"], "selectedOptionIds": other[:1] if i < wrong else right}
        )
    return out


@pytest.fixture
def course(lakewood, tmp_path, settings):
    return load(lakewood, ELECTRICAL, tmp_path, settings)


@pytest.fixture
def learner(lakewood, course):
    make_member(lakewood, "learner")
    client = client_for(sign_in("learner"))
    assert client.post(f"/api/courses/{course.pk}/enroll").status_code in (200, 201)
    return client


def the_check(course):
    return Lesson.objects.get(module__course=course, role="test_out")


def test_the_check_comes_first_with_a_higher_bar_and_one_try(course):
    lesson = the_check(course)
    first = Lesson.objects.filter(module__course=course).order_by("module__order", "order").first()
    assert first == lesson
    assert lesson.content_type == "quiz"
    assert lesson.quiz.pass_threshold == 90 and lesson.quiz.max_attempts == 1
    assert len(lesson.quiz.questions) == 12


def test_it_is_optional_and_not_a_place_in_the_course(course, learner):
    outline = learner.get(f"/api/courses/{course.pk}").json()
    rows = [lesson for m in outline["modules"] for lesson in m["lessons"]]
    assert rows[0]["role"] == "test_out"
    enrollment = Enrollment.objects.get(course=course)
    from apps.learning.progress import course_progress

    total, _ = course_progress(enrollment)
    places = Lesson.objects.filter(module__course=course, alternative_for__isnull=True).exclude(
        role="test_out"
    )
    assert total == places.count()


def test_passing_credits_the_lesson_as_tested_out(course, learner):
    lesson = the_check(course)
    res = learner.post(
        f"/api/lessons/{lesson.pk}/attempts",
        {"responses": responses(bank(ELECTRICAL), wrong=1)},  # 11 of 12 = 92%
        format="json",
    )
    assert res.status_code == 200, res.content
    assert res.json()["passed"] is True
    enrollment = Enrollment.objects.get(course=course)
    assert enrollment.completed_at is not None and enrollment.progress_pct == 100
    credited = LessonProgress.objects.filter(enrollment=enrollment, credited_by="test_out")
    assert (
        credited.count()
        == Lesson.objects.filter(module__course=course, alternative_for__isnull=True)
        .exclude(role="test_out")
        .count()
    )
    rows = [
        lesson
        for m in learner.get(f"/api/courses/{course.pk}").json()["modules"]
        for lesson in m["lessons"]
    ]
    assert all(r["testedOut"] for r in rows if r["role"] == "" and r["alternativeFor"] is None)


def test_missing_it_credits_nothing_and_there_is_no_second_try(course, learner):
    lesson = the_check(course)
    url = f"/api/lessons/{lesson.pk}/attempts"
    res = learner.post(url, {"responses": responses(bank(ELECTRICAL), wrong=2)}, format="json")
    assert res.json()["passed"] is False  # 10 of 12 = 83%: under the 90% bar
    enrollment = Enrollment.objects.get(course=course)
    assert not LessonProgress.objects.filter(enrollment=enrollment, credited_by="test_out").exists()
    assert enrollment.completed_at is None
    again = learner.post(url, {"responses": responses(bank(ELECTRICAL))}, format="json")
    assert again.status_code == 409


def test_a_lesson_already_done_keeps_its_own_record(course, learner):
    enrollment = Enrollment.objects.get(course=course)
    done = (
        Lesson.objects.filter(module__course=course, alternative_for__isnull=True)
        .exclude(role="test_out")
        .first()
    )
    from apps.learning.progress import complete_lesson

    complete_lesson(enrollment, done, score=70)
    learner.post(
        f"/api/lessons/{the_check(course).pk}/attempts",
        {"responses": responses(bank(ELECTRICAL))},
        format="json",
    )
    row = LessonProgress.objects.get(enrollment=enrollment, lesson=done)
    assert row.credited_by == "" and row.score == 70


@pytest.mark.parametrize("topic", ["loto", "pit", "confined_spaces"])
def test_life_safety_lessons_have_no_test_out(lakewood, tmp_path, settings, topic):
    course = load(lakewood, LIBRARY / topic, tmp_path, settings)
    assert not Lesson.objects.filter(module__course=course, role="test_out").exists()
