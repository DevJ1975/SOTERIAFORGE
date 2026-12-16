"""seed_forklift_course: the Forklift Simulator courses, built from the simulator's files."""

import json

import pytest
from django.core.management import CommandError, call_command

from apps.arcade.models import ArcadeGame
from apps.assessments.models import Quiz
from apps.learning.models import Course, Lesson
from apps.standards.models import Scenario

pytest.importorskip("forge_sim")
pytestmark = pytest.mark.django_db

AU = "https://games.example.test/forklift/1.5.5/index.html"


def scenario(run: str) -> dict:
    return {
        "id": f"forklift.{run}",
        "format": 2,
        "passScore": 0,
        "steps": [{"id": "start", "points": 0, "required": True}],
        "deductions": [{"id": "no_horn", "points": 10}],
    }


def module(n: int, name: str) -> dict:
    return {
        "n": n,
        "name": name,
        "env": "Warehouse" if n <= 10 else "Yard",
        "min": 5.0,
        "osha": "1910.178(n)(4)",
        "objective": "Sound the horn at every crosswalk.",
        "teach": ["Slow down at crosswalks.", "Sound the horn."],
        "sim": "Stage 3 pallets.",
        "strike": "No horn at a crosswalk.",
        "debrief": ["When did you sound the horn?"],
        "real": "Find the horn on your truck.",
        "img": [],
    }


@pytest.fixture
def source(tmp_path):
    yard = {**module(11, "Yard Run"), "osha": "29 CFR 1910.178(n)(1), (n)(4)"}
    (tmp_path / "course.json").write_text(json.dumps({"modules": [module(3, "Busy Aisles"), yard]}))
    (tmp_path / "forge-course.json").write_text(
        json.dumps(
            {
                "format": 1,
                "rayLessons": [{"n": 1, "run": "ray01", "name": "KNOW YOUR TRUCK"}],
                "quiz": {
                    "passMark": 4,
                    "questions": [
                        {
                            "q": f"Question {i}?",
                            "o": ["A", "B", "C", "D"],
                            "a": i % 4,
                            "skill": "01",
                            "osha": "(q)(7)",
                            "why": "Because.",
                        }
                        for i in range(5)
                    ],
                },
                "skills": ["01 Pre-shift inspection"],
            }
        )
    )
    folder = tmp_path / "forge-scenarios"
    folder.mkdir()
    for run in ("m03", "m11", "skills", "skills-wh"):
        (folder / f"{run}.scenario.json").write_text(json.dumps(scenario(run)))
    return tmp_path


def seed(source, **kw):
    call_command("seed_forklift_course", tenant="lakewood", source=str(source), au_url=AU, **kw)


def test_builds_both_courses_with_scored_lessons(lakewood, source):
    seed(source)
    warehouse = Course.objects.get(title="Forklift Operator: Warehouse")
    assert warehouse.status == "draft"
    assert "does not certify an operator" in warehouse.description
    titles = list(
        Lesson.objects.filter(module__course=warehouse)
        .order_by("module__order", "order")
        .values_list("title", flat=True)
    )
    assert titles == [
        "Coach Ray 01 · Know your truck",
        "Module 03 · Busy Aisles",
        "Forklift knowledge quiz",
        "Simulator Skills Check",
    ]
    shift = Lesson.objects.get(title="Module 03 · Busy Aisles")
    assert shift.content_type == "unity"
    assert shift.external_url == f"{AU}?run=m03"
    assert shift.framework_tags == ["29 CFR 1910.178(n)(4)"]
    assert shift.key_points[0] == {
        "title": "Objective",
        "body": "Sound the horn at every crosswalk.",
    }
    assert {
        "title": "On your own truck",
        "body": "Find the horn on your truck.",
    } in shift.key_points
    assert Scenario.objects.get(lesson=shift).data["id"] == "forklift.m03"
    ray = Lesson.objects.get(title="Coach Ray 01 · Know your truck")
    assert not Scenario.objects.filter(lesson=ray).exists(), "Ray's lessons are not scored"
    check = Lesson.objects.get(module__course=warehouse, title="Simulator Skills Check")
    assert check.external_url.endswith("?run=skills-wh")
    assert Scenario.objects.get(lesson=check).data["id"] == "forklift.skills-wh"

    yard = Course.objects.get(title="Forklift Operator: Yard and Rail")
    yard_check = Lesson.objects.get(module__course=yard, title="Simulator Skills Check")
    assert yard_check.external_url.endswith("?run=skills")
    yard_run = Lesson.objects.get(module__course=yard, title="Module 11 · Yard Run")
    assert yard_run.framework_tags == ["29 CFR 1910.178(n)(1), (n)(4)"], "cited once, not twice"

    quiz = Quiz.objects.get(title="Forklift knowledge quiz")
    assert len(quiz.questions) == 5 and quiz.pass_threshold == 80
    first = quiz.questions[0]
    assert [o["id"] for o in first["options"] if o.get("isCorrect")] == ["a"]
    assert first["feedback"]["correct"].endswith("[29 CFR 1910.178(q)(7)]")


def test_is_idempotent_and_publishes_on_request(lakewood, source):
    seed(source)
    seed(source, publish=True)
    assert Course.objects.filter(title__startswith="Forklift Operator").count() == 2
    assert set(Course.objects.values_list("status", flat=True)) == {"published"}
    assert Lesson.objects.filter(title="Module 03 · Busy Aisles").count() == 1
    assert Scenario.objects.count() == 4
    assert Quiz.objects.filter(title="Forklift knowledge quiz").count() == 1


def test_refuses_an_unplayable_scenario_or_a_bad_url(lakewood, source):
    bad = {**scenario("m03"), "steps": []}
    (source / "forge-scenarios" / "m03.scenario.json").write_text(json.dumps(bad))
    with pytest.raises(CommandError, match="m03"):
        seed(source)
    assert not Course.objects.filter(title__startswith="Forklift Operator").exists()
    with pytest.raises(CommandError, match="query string"):
        call_command(
            "seed_forklift_course", tenant="lakewood", source=str(source), au_url=f"{AU}?x=1"
        )


def test_every_scored_lesson_is_a_practice_arcade_cabinet(lakewood, source):
    seed(source)
    seed(source)
    games = {g.key: g for g in ArcadeGame.objects.all()}
    assert set(games) == {"forklift/m03", "forklift/m11", "forklift/skills", "forklift/skills-wh"}
    assert {(g.category, g.kind, g.ranked) for g in games.values()} == {
        ("equipment", "procedure", False)
    }
    assert games["forklift/m03"].title == "Module 03 · Busy Aisles"
    assert games["forklift/skills-wh"].title == "Skills Check: Warehouse"
    shift = Lesson.objects.get(title="Module 03 · Busy Aisles")
    assert shift.content_key == "forklift/m03"
    ray = Lesson.objects.get(title="Coach Ray 01 · Know your truck")
    assert ray.content_key == "", "Ray's lessons are not scored, so not cabinets"


def test_a_reviewed_export_ranks_its_cabinets(lakewood, source):
    extra = json.loads((source / "forge-course.json").read_text())
    extra["review"] = {
        "status": "approved",
        "reviewer": "A. Reviewer",
        "credential": "CSP",
        "reviewedOn": "2026-12-11",
    }
    (source / "forge-course.json").write_text(json.dumps(extra))
    seed(source)
    assert set(ArcadeGame.objects.values_list("ranked", flat=True)) == {True}


def test_the_bundled_export_loads_as_seventeen_cabinets(lakewood):
    """backend/data/forklift_course is the simulator's own export: it must stay loadable."""
    call_command("seed_forklift_course", tenant="lakewood", au_url=AU, publish=True)
    assert ArcadeGame.objects.filter(category="equipment").count() == 17
    assert Lesson.objects.filter(module__course__title__startswith="Forklift Operator").count() > 17
