"""Content packs: compiled to forge-sim scenarios and quizzes, upserted into the library.

Skipped where the forge_sim wheel isn't built (rust/README.md).
"""

import copy
import json
from pathlib import Path

import pytest
from django.core.management import call_command

from apps.accounts.models import Role
from apps.arcade.models import ArcadeGame
from apps.assessments.models import Quiz
from apps.games import sim
from apps.learning.models import Course, Lesson, PublishStatus
from apps.library.packs import PackError, compile_pack, import_pack
from apps.library.sharing import copy_course
from apps.standards.models import Scenario
from apps.tenants.models import Tenant
from conftest import client_for, make_member, sign_in

pytest.importorskip("forge_sim")
pytestmark = pytest.mark.django_db

PLAYER = "https://games.example.test/forge-player/1/index.html"
PACKS = Path(__file__).parents[2] / "content" / "packs"

APPROVED = {
    "status": "approved",
    "reviewer": "A. Reviewer",
    "credential": "CSP",
    "reviewedOn": "2026-11-28",
}


def sample_pack(**overrides) -> dict:
    pack = {
        "format": 1,
        "pack": "test-pack",
        "version": "1.0.0",
        "title": "Test pack",
        "category": "construction",
        "courses": [
            {
                "slug": "falls",
                "title": "Fall protection",
                "description": "Falls.",
                "modules": [
                    {
                        "slug": "harness",
                        "title": "Harness",
                        "lessons": [
                            {
                                "slug": "harness-check",
                                "kind": "procedure",
                                "title": "Inspect and don a harness",
                                "cite": ["29 CFR 1926.502(d)"],
                                "briefing": "You are about to work at height.",
                                "steps": [
                                    {"id": "inspect", "label": "Inspect the harness"},
                                    {
                                        "id": "tag-out",
                                        "label": "Remove it from service",
                                        "onlyWhen": "cut-webbing",
                                    },
                                    {"id": "don", "label": "Put it on"},
                                    {"id": "connect", "label": "Connect to the anchor"},
                                ],
                                "hazards": [
                                    {
                                        "id": "skip",
                                        "label": "Skip the inspection",
                                        "feedback": "Inspect before each use.",
                                    },
                                    {
                                        "id": "rebar",
                                        "label": "Tie off to rebar",
                                        "critical": True,
                                        "feedback": "Not an anchorage.",
                                    },
                                ],
                                "faults": [
                                    {"id": "cut-webbing", "briefing": "The webbing is cut."},
                                    {"id": "sound", "briefing": "The harness looks fine."},
                                ],
                            },
                            {
                                "slug": "falls-quiz",
                                "kind": "quiz",
                                "title": "Falls quiz",
                                "cite": ["29 CFR 1926.501"],
                                "questions": [
                                    {
                                        "prompt": "Trigger height in construction?",
                                        "answer": "6 feet",
                                        "wrong": ["4 feet", "10 feet"],
                                        "why": "1926.501(b)(1).",
                                    }
                                ],
                            },
                            {
                                "slug": "falls-arcade",
                                "kind": "arcade-quiz",
                                "title": "Falls lightning round",
                                "questions": [
                                    {
                                        "prompt": "Is rebar an anchor?",
                                        "answer": "No",
                                        "wrong": ["Yes"],
                                        "why": "Anchors hold 5,000 lb.",
                                    },
                                    {
                                        "prompt": "Inspect when?",
                                        "answer": "Before each use",
                                        "wrong": ["Yearly"],
                                        "why": "1926.502(d)(21).",
                                    },
                                ],
                            },
                        ],
                    }
                ],
            }
        ],
    }
    pack.update(overrides)
    return pack


@pytest.fixture
def library(db):
    return Tenant.objects.get(pk="library")  # created by a migration


def lessons_by_key(tenant):
    return {lesson.content_key: lesson for lesson in Lesson.objects.filter(tenant=tenant)}


def test_a_procedure_compiles_to_a_playable_format_2_scenario():
    compiled = compile_pack(sample_pack())
    procedure = next(ls for ls in compiled.lessons() if ls.kind == "procedure")
    scenario = procedure.scenario
    assert scenario["id"] == "test-pack/harness-check"
    assert scenario["format"] == 2
    # The fault's extra step is required only in that fault, and isn't a prerequisite.
    steps = {s["id"]: s for s in scenario["steps"]}
    assert steps["tag-out"]["required"] is False
    assert steps["don"]["after"] == ["inspect"]
    assert scenario["faults"][0] == {"id": "cut-webbing", "requires": ["tag-out"], "weight": 1}
    assert {d["id"]: d["critical"] for d in scenario["deductions"]} == {
        "skip": False,
        "rebar": True,
    }
    # A clean run in each fault scores the same 100, so every seed is a fair board.
    for seed in range(20):
        fault = sim.replay(scenario, seed, [])["faultId"]
        order = ["inspect", *(["tag-out"] if fault == "cut-webbing" else []), "don", "connect"]
        log = [{"t": 2000 * i, "step": s} for i, s in enumerate(order, 1)]
        assert sim.replay(scenario, seed, log)["score"] == 100
    assert procedure.presentation["steps"]["tag-out"]["fault"] == "cut-webbing"
    assert procedure.presentation["deductions"]["rebar"]["label"] == {"en": "Tie off to rebar"}


def test_an_arcade_quiz_compiles_and_is_never_ranked():
    pack = sample_pack(review=APPROVED)
    lessons = {ls.slug: ls for ls in compile_pack(pack).lessons()}
    arcade = lessons["falls-arcade"]
    assert [s["id"] for s in arcade.scenario["steps"]] == ["q01", "q02"]
    assert arcade.scenario["deductions"][0] == {"id": "q01-a", "points": 50, "critical": False}
    assert arcade.presentation["kind"] == "quiz"
    assert not arcade.ranked
    assert lessons["harness-check"].ranked  # approved procedure


def test_a_server_graded_quiz_keeps_its_key_off_the_first_option():
    quiz = next(ls for ls in compile_pack(sample_pack()).lessons() if ls.slug == "falls-quiz").quiz
    options = quiz["questions"][0]["options"]
    assert [o["text"] for o in options if o.get("isCorrect")] == ["6 feet"]
    assert not options[0].get("isCorrect")


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda p: p.update(category="space"), "category"),
        (lambda p: p["courses"][0]["modules"][0]["lessons"][0].pop("cite"), "cite"),
        (lambda p: p["courses"][0]["modules"][0]["lessons"][0].update(hazards=[]), "unsafe"),
        (
            lambda p: p["courses"][0]["modules"][0]["lessons"][0]["steps"][1].update(
                onlyWhen="nope"
            ),
            "unknown fault",
        ),
        (
            lambda p: p["courses"][0]["modules"][0]["lessons"][0]["steps"][0].update(
                after=["connect"]
            ),
            "forge-sim",
        ),
        (
            lambda p: p["courses"][0]["modules"][0]["lessons"][1].update(slug="harness-check"),
            "used twice",
        ),
    ],
)
def test_authoring_mistakes_are_reported_with_where_they_are(change, message):
    pack = sample_pack()
    change(pack)
    with pytest.raises(PackError) as err:
        compile_pack(pack)
    assert message in str(err.value.detail)


def test_import_is_idempotent_and_a_dry_run_writes_nothing(library):
    report = import_pack(sample_pack(), tenant=library, au_url=PLAYER, dry_run=True).as_json()
    # course, module, three lessons and the simulator's generated text version
    assert report["counts"] == {"created": 6}
    assert not Course.objects.filter(tenant=library).exists()

    first = import_pack(sample_pack(), tenant=library, au_url=PLAYER).as_json()
    assert first["counts"] == {"created": 6}
    again = import_pack(sample_pack(), tenant=library, au_url=PLAYER).as_json()
    assert again["counts"] == {"unchanged": 6}

    lessons = lessons_by_key(library)
    sim_lesson = lessons["test-pack/harness-check"]
    assert sim_lesson.content_type == "unity"
    assert sim_lesson.external_url == f"{PLAYER}?content=test-pack/harness-check"
    assert sim_lesson.sim_scenario.presentation["kind"] == "procedure"
    assert lessons["test-pack/falls-quiz"].quiz.questions[0]["prompt"].startswith("Trigger")
    assert Course.objects.get(tenant=library).status == PublishStatus.DRAFT
    assert ArcadeGame.objects.get(pk="test-pack/harness-check").ranked is False  # draft review

    edited = sample_pack(version="1.1.0")
    edited["courses"][0]["modules"][0]["lessons"][0]["title"] = "Harness check"
    del edited["courses"][0]["modules"][0]["lessons"][2]
    report = import_pack(edited, tenant=library, au_url=PLAYER).as_json()
    assert {c["key"] for c in report["changes"] if c["action"] == "updated"} == {
        "test-pack/falls",
        "test-pack/harness-check",
        "test-pack/harness-check-text",  # its title follows the simulator's
    }
    assert report["orphaned"] == ["test-pack/falls-arcade"]
    # The falls quiz updated in place, plus the text version: no duplicates.
    assert Quiz.objects.filter(tenant=library).count() == 2


def test_publishing_needs_a_signed_off_review(library):
    with pytest.raises(PackError, match="qualified reviewer"):
        import_pack(sample_pack(), tenant=library, au_url=PLAYER, publish=True)
    import_pack(sample_pack(review=APPROVED), tenant=library, au_url=PLAYER, publish=True)
    assert Course.objects.get(tenant=library).status == PublishStatus.PUBLISHED
    assert ArcadeGame.objects.get(pk="test-pack/harness-check").ranked is True


def test_a_library_copy_keeps_the_scenario_and_its_provenance(library, lakewood):
    import_pack(sample_pack(review=APPROVED), tenant=library, au_url=PLAYER)
    root = make_member(None, "root", Role.SUPERADMIN)
    copied = copy_course(Course.objects.get(tenant=library), lakewood, root)
    assert copied.content_key == "test-pack/falls"
    lesson = Lesson.objects.get(tenant=lakewood, content_key="test-pack/harness-check")
    scenario = Scenario.objects.get(lesson=lesson)
    assert scenario.tenant_id == "lakewood"
    assert scenario.data == lessons_by_key(library)["test-pack/harness-check"].sim_scenario.data
    assert scenario.presentation["steps"]["inspect"]["label"] == {"en": "Inspect the harness"}


def test_staff_see_which_copies_the_library_has_moved_past(library, lakewood):
    import_pack(sample_pack(), tenant=library, au_url=PLAYER)
    root = make_member(None, "root", Role.SUPERADMIN)
    copy_course(Course.objects.get(tenant=library), lakewood, root)
    make_member(lakewood, "teacher", Role.INSTRUCTOR)
    url = "/api/library/updates"
    assert client_for(sign_in("teacher")).get(url).data == []

    edited = sample_pack(version="1.1.0")
    edited["courses"][0]["modules"][0]["lessons"][0]["briefing"] = "Changed."
    import_pack(edited, tenant=library, au_url=PLAYER)
    [update] = client_for(sign_in("teacher")).get(url).data
    assert update["yourVersion"] == "1.0.0"
    assert update["libraryVersion"] == "1.1.0"
    assert update["changedLessons"] == ["test-pack/harness-check"]


def test_superadmins_import_packs_over_the_api(library, lakewood):
    make_member(None, "root", Role.SUPERADMIN)
    make_member(lakewood, "boss", Role.TENANT_ADMIN)
    body = {"pack": sample_pack(), "auUrl": PLAYER, "dryRun": True}
    assert (
        client_for(sign_in("boss")).post("/api/library/packs", body, format="json").status_code
        == 403
    )
    root = client_for(sign_in("root"))
    response = root.post("/api/library/packs", body, format="json")
    assert response.status_code == 200, response.data
    assert response.data["dryRun"] is True
    assert not Course.objects.filter(tenant=library).exists()
    bad = {**body, "pack": {**sample_pack(), "category": "nope"}}
    assert root.post("/api/library/packs", bad, format="json").status_code == 400


def test_every_shipped_pack_compiles(library):
    """The packs in content/packs are the platform's starter library."""
    paths = sorted(PACKS.glob("*.json"))
    assert paths, "no packs in content/packs"
    keys = set()
    for path in paths:
        pack = json.loads(path.read_text())
        compiled = compile_pack(copy.deepcopy(pack))
        assert compiled.slug == path.stem
        for lesson in compiled.lessons():
            assert lesson.key not in keys, f"{lesson.key} is in two packs"
            keys.add(lesson.key)
    call_command("import_content_pack", *map(str, paths), "--au-url", PLAYER, "--dry-run")


def test_every_simulator_gets_a_server_graded_text_version():
    lessons = {ls.slug: ls for ls in compile_pack(sample_pack()).lessons()}
    text = lessons["harness-check-text"]
    assert text.kind == "quiz" and text.alternative_of == "test-pack/harness-check"
    assert lessons["harness-check"].order + 1 == text.order  # right after the simulator
    ordering, unsafe, fault = text.quiz["questions"]
    assert ordering["type"] == "ordering"
    assert [o["text"] for o in ordering["options"]] == [
        "Inspect the harness",
        "Put it on",
        "Connect to the anchor",
    ]  # the fault-only step isn't part of the usual order
    assert unsafe["type"] == "multi_select"
    assert {o["text"] for o in unsafe["options"] if o.get("isCorrect")} == {
        "Skip the inspection",
        "Tie off to rebar",
    }
    assert fault["prompt"].startswith("The webbing is cut.")
    assert [o["text"] for o in fault["options"] if o.get("isCorrect")] == ["Remove it from service"]
    pack = sample_pack()
    pack["courses"][0]["modules"][0]["lessons"][0]["alternative"] = False
    assert "harness-check-text" not in {ls.slug for ls in compile_pack(pack).lessons()}


def test_doing_the_text_version_counts_for_the_simulator(library, lakewood):
    from apps.learning.models import Enrollment
    from apps.learning.progress import complete_lesson

    import_pack(sample_pack(), tenant=library, au_url=PLAYER)
    root = make_member(None, "root", Role.SUPERADMIN)
    course = copy_course(Course.objects.get(tenant=library), lakewood, root)
    lessons = lessons_by_key(lakewood)
    sim_lesson, text = lessons["test-pack/harness-check"], lessons["test-pack/harness-check-text"]
    assert text.alternative_for == sim_lesson  # re-pointed to the tenant's own copy
    learner = make_member(lakewood, "ana")
    enrollment = Enrollment.objects.create(tenant=lakewood, course=course, member=learner)
    # Four lessons, three places: the simulator and its text version are one.
    complete_lesson(enrollment, text)
    enrollment.refresh_from_db()
    assert enrollment.progress_pct == 33
    complete_lesson(enrollment, lessons["test-pack/falls-quiz"])
    complete_lesson(enrollment, lessons["test-pack/falls-arcade"])
    enrollment.refresh_from_db()
    assert enrollment.progress_pct == 100 and enrollment.completed_at is not None


def test_staff_waive_a_simulator_lesson_with_an_audited_reason(library, lakewood):
    from apps.audit.models import AuditEntry
    from apps.learning.models import Enrollment, LessonProgress

    import_pack(sample_pack(), tenant=library, au_url=PLAYER)
    root = make_member(None, "root", Role.SUPERADMIN)
    course = copy_course(Course.objects.get(tenant=library), lakewood, root)
    sim_lesson = lessons_by_key(lakewood)["test-pack/harness-check"]
    learner = make_member(lakewood, "ana")
    make_member(lakewood, "teacher", Role.INSTRUCTOR)
    Enrollment.objects.create(tenant=lakewood, course=course, member=learner)
    url = f"/api/standards/lessons/{sim_lesson.pk}/waive"
    body = {"memberId": str(learner.pk), "reason": "Uses a screen reader; did it with me."}
    assert client_for(sign_in("ana")).post(url, body, format="json").status_code == 403
    teacher = client_for(sign_in("teacher"))
    assert teacher.post(url, {**body, "reason": "no"}, format="json").status_code == 400
    response = teacher.post(url, body, format="json")
    assert response.status_code == 200, response.data
    assert LessonProgress.objects.get(lesson=sim_lesson).completed_at is not None
    entry = AuditEntry.objects.get(action="standards.lesson.waived")
    assert "screen reader" in json.dumps(entry.__dict__, default=str)
