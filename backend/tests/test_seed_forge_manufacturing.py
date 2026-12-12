"""seed_forge_manufacturing: the Lesson 7 Lockout/Tagout prototype of Forge Manufacturing."""

import json
import shutil
from io import StringIO
from pathlib import Path

import pytest
from django.conf import settings as django_settings
from django.core.management import CommandError, call_command

from apps.assessments.grading import parse_questions
from apps.builder import deck as rules
from apps.builder.models import Deck, SlideNarration
from apps.games import sim
from apps.games.models import Game
from apps.games.validation import card_game_errors
from apps.learning.models import Course, Lesson
from apps.standards.models import Scenario

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.skipif(rules.forge_deck is None, reason="forge_deck wheel not installed"),
]

PLAYER = "https://games.example.test/forge-player/1.0.0/index.html"
LIBRARY = Path(django_settings.BASE_DIR) / "data" / "library"
COURSE = LIBRARY / "courses" / "forge-manufacturing"
DATA = LIBRARY / "general-industry" / "loto"
TITLE = "Forge Manufacturing · Lesson 7: Lockout/Tagout (prototype)"


@pytest.fixture
def course_data():
    return json.loads((DATA / "course.json").read_text(encoding="utf-8"))


@pytest.fixture
def source(tmp_path, settings, course_data):
    """A copy of the lesson with a stand-in file for every picture and clip."""
    settings.DEBUG = True
    settings.STANDARDS_LOCAL_ROOT = str(tmp_path / "bucket")
    root = tmp_path / "l07"
    (root / "media").mkdir(parents=True)
    shutil.copy(DATA / "course.json", root / "course.json")
    for spec in course_data["pictures"].values():
        (root / "media" / spec["file"]).write_bytes(
            b"\xff\xd8\xff\xe0 picture " + spec["file"].encode()
        )
    for slides in course_data["decks"].values():
        for slide in slides:
            (root / "media" / f"{slide['id']}.mp3").write_bytes(b"ID3 clip " + slide["id"].encode())
    return root


def seed(tenant, source, *extra) -> str:
    out = StringIO()
    call_command(
        "seed_forge_manufacturing",
        "--tenant",
        tenant.pk,
        "--source",
        str(source),
        *extra,
        stdout=out,
    )
    return out.getvalue()


def lessons(tenant) -> list[Lesson]:
    return list(
        Lesson.objects.filter(tenant=tenant, module__course__title=TITLE).order_by(
            "module__order", "order"
        )
    )


def test_the_data_is_valid(course_data):
    for spec in course_data["games"].values():
        assert card_game_errors(spec["config"]) == []
    parse_questions(course_data["quiz"]["questions"])
    bank = json.loads((DATA / "exam-bank.json").read_text(encoding="utf-8"))
    parse_questions([{k: v for k, v in q.items() if k != "objective"} for q in bank["items"]])
    assert {q["objective"] for q in bank["items"]} == {f"GI.LOTO.{n}" for n in (1, 2, 3, 4)}


@pytest.mark.skipif(sim.forge_sim is None, reason="forge_sim wheel not installed")
def test_the_lesson_runs_in_the_designed_order(lakewood, source):
    out = seed(lakewood, source, "--player-url", PLAYER)
    assert "Missing" not in out and "Left out" not in out
    got = [(lesson.content_type, lesson.title) for lesson in lessons(lakewood)]
    assert got == [
        ("slides", "Luis's jam: hazardous energy"),
        ("game", "Live or stored energy?"),
        ("slides", "Six steps to zero energy"),
        ("slides", "Who does what"),
        ("unity", "Lockout Breakout: lock out the case packer"),
        ("quiz", "Lockout Breakout: lock out the case packer (text version)"),
        ("game", "Two jobs, your call"),
        ("quiz", "Lesson 7: lockout/tagout check"),
    ]
    run = next(lesson for lesson in lessons(lakewood) if lesson.content_type == "unity")
    assert run.external_url == f"{PLAYER}?content=forge-manufacturing/lockout-breakout"
    scenario = Scenario.objects.get(lesson=run)
    assert scenario.presentation["kind"] == "procedure"
    assert {"stop-and-reach", "under-elevator"} <= {d["id"] for d in scenario.data["deductions"]}
    assert Deck.objects.filter(lesson__module__course__title=TITLE).count() == 3
    assert Course.objects.get(tenant=lakewood, title=TITLE).status == "draft"


@pytest.mark.skipif(sim.forge_sim is None, reason="forge_sim wheel not installed")
def test_the_sort_board_cards_carry_their_pictures(lakewood, source):
    seed(lakewood, source)
    game = Game.objects.get(tenant=lakewood, title="Lesson 7: live or stored energy?")
    cards = game.config["cards"]
    assert len(cards) == 8
    assert all(card["imageUrl"].startswith("asset:") for card in cards)
    assert set(game.asset_refs) == {card["imageUrl"] for card in cards}


@pytest.mark.skipif(sim.forge_sim is None, reason="forge_sim wheel not installed")
def test_without_a_player_only_the_text_version_loads(lakewood, source):
    (source / "media" / "e_spring.jpg").unlink()
    out = seed(lakewood, source)
    assert "no --player-url" in out
    titles = [lesson.title for lesson in lessons(lakewood)]
    assert "Lockout Breakout: lock out the case packer (text version)" in titles
    assert "Lockout Breakout: lock out the case packer" not in titles
    card = next(
        c
        for c in Game.objects.get(title="Lesson 7: live or stored energy?").config["cards"]
        if c["id"] == "spring"
    )
    assert "imageUrl" not in card and card["label"] == "Compressed return spring"


@pytest.mark.skipif(sim.forge_sim is None, reason="forge_sim wheel not installed")
def test_seeding_twice_changes_nothing(lakewood, source):
    seed(lakewood, source, "--player-url", PLAYER)
    first = [(lesson.pk, lesson.order) for lesson in lessons(lakewood)]
    seed(lakewood, source, "--player-url", PLAYER)
    assert [(lesson.pk, lesson.order) for lesson in lessons(lakewood)] == first


MANIFEST = json.loads((COURSE / "manifest.json").read_text(encoding="utf-8"))
LESSON_DIRS = [LIBRARY / MANIFEST["library"] / topic for topic in MANIFEST["lessons"]]


def test_the_course_manifest_names_every_library_lesson_once():
    assert len(LESSON_DIRS) == 14 == len(set(LESSON_DIRS))
    on_disk = {p.parent for p in (LIBRARY / MANIFEST["library"]).glob("*/course.json")}
    assert set(LESSON_DIRS) == on_disk


@pytest.mark.parametrize("folder", LESSON_DIRS, ids=lambda p: p.name)
def test_every_lesson_folder_is_valid(folder):
    data = json.loads((folder / "course.json").read_text(encoding="utf-8"))
    for spec in data["games"].values():
        assert card_game_errors(spec["config"]) == []
    parse_questions(data["quiz"]["questions"])
    bank_file = folder / "exam-bank.json"
    if bank_file.exists():
        bank = json.loads(bank_file.read_text(encoding="utf-8"))
        parse_questions([{k: v for k, v in q.items() if k != "objective"} for q in bank["items"]])
        assert all(q["objective"] for q in bank["items"])
    for slides in data["decks"].values():
        for slide in slides:
            assert (folder / "media" / f"{slide['id']}.mp3").exists(), slide["id"]
    for spec in data["pictures"].values():
        assert (folder / "media" / spec["file"]).exists(), spec["file"]


@pytest.mark.skipif(sim.forge_sim is None, reason="forge_sim wheel not installed")
@pytest.mark.parametrize("folder", LESSON_DIRS, ids=lambda p: p.name)
def test_every_lesson_folder_loads(lakewood, folder, tmp_path, settings):
    settings.DEBUG = True
    settings.STANDARDS_LOCAL_ROOT = str(tmp_path / "bucket")
    out = seed(lakewood, folder, "--player-url", PLAYER)
    assert "Missing" not in out and "Left out" not in out
    title = json.loads((folder / "course.json").read_text(encoding="utf-8"))["title"]
    assert Lesson.objects.filter(tenant=lakewood, module__course__title=title).exists()


EXAM = COURSE / MANIFEST["finalExam"]


def test_the_final_exam_follows_the_blueprint():
    data = json.loads((EXAM / "course.json").read_text(encoding="utf-8"))
    questions = data["quiz"]["questions"]
    parse_questions(questions)
    assert data["quiz"]["passThreshold"] == 80
    assert len(questions) == 50 == len({q["id"] for q in questions})
    banks = {
        q["id"]: (folder.name, q["objective"])
        for folder in LESSON_DIRS
        for q in json.loads((folder / "exam-bank.json").read_text(encoding="utf-8"))["items"]
    }
    # Every exam question comes from a lesson bank, with the objective recorded beside it.
    assert [banks[q["id"]][1] for q in questions] == data["objectives"]
    per_lesson = {}
    for q in questions:
        per_lesson[banks[q["id"]][0]] = per_lesson.get(banks[q["id"]][0], 0) + 1
    mandatory = [f.name for f in LESSON_DIRS[:6]]
    assert sum(per_lesson[name] for name in mandatory) == 30
    assert len(per_lesson) == 14 and min(per_lesson.values()) >= 2
    # The right answers are spread over a to d.
    rights = [next(o["id"] for o in q["options"] if o.get("isCorrect")) for q in questions]
    assert max(rights.count(letter) for letter in "abcd") <= 13


def test_the_final_exam_is_current():
    """final_exam/course.json is what build_final_exam.py makes from today's banks."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "build_final_exam", COURSE / "build_final_exam.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.build() == json.loads((EXAM / "course.json").read_text(encoding="utf-8"))


@pytest.mark.skipif(sim.forge_sim is None, reason="forge_sim wheel not installed")
def test_all_loads_every_lesson_and_the_final_exam(lakewood, tmp_path, settings):
    settings.DEBUG = True
    settings.STANDARDS_LOCAL_ROOT = str(tmp_path / "bucket")
    out = StringIO()
    call_command(
        "seed_forge_manufacturing",
        "--tenant",
        lakewood.pk,
        "--all",
        "--player-url",
        PLAYER,
        stdout=out,
    )
    assert "Missing" not in out.getvalue() and "Left out" not in out.getvalue()
    titles = set(
        Course.objects.filter(tenant=lakewood, title__startswith="Forge Manufacturing").values_list(
            "title", flat=True
        )
    )
    assert len(titles) == 15 and "Forge Manufacturing · Final Exam" in titles
    exam = Lesson.objects.get(
        tenant=lakewood, module__course__title="Forge Manufacturing · Final Exam"
    )
    assert exam.content_type == "quiz" and len(exam.quiz.questions) == 50
    assert exam.quiz.pass_threshold == 80


def test_a_translated_copy_loads_as_its_own_linked_course(lakewood, source, course_data):
    """--lang es-MX loads i18n/es-MX/ beside the English course and links the two."""
    local = source / "i18n" / "es-MX"
    (local / "media").mkdir(parents=True)
    spanish = json.loads(json.dumps(course_data))
    spanish["title"] = "Forge Manufactura · Lección 7: Bloqueo y etiquetado (prototipo)"
    spanish["quiz"]["title"] = "Lección 7: examen"
    for spec in spanish["games"].values():
        spec["title"] = f"{spec['title']} (es-MX)"
    (local / "course.json").write_text(json.dumps(spanish), encoding="utf-8")
    slide_ids = [s["id"] for slides in course_data["decks"].values() for s in slides]
    for slide_id in slide_ids[:-1]:  # the last clip is not recorded yet
        (local / "media" / f"{slide_id}.mp3").write_bytes(b"ID3 es clip " + slide_id.encode())

    with pytest.raises(CommandError, match="Load the English course"):
        seed(lakewood, source, "--player-url", PLAYER, "--lang", "es-MX")

    seed(lakewood, source, "--player-url", PLAYER)
    out = seed(lakewood, source, "--player-url", PLAYER, "--lang", "es")
    english = Course.objects.get(tenant=lakewood, title=TITLE)
    copy = Course.objects.get(tenant=lakewood, title=spanish["title"])
    assert (english.language, english.translation_of) == ("en", None)
    assert (copy.language, copy.translation_of) == ("es-MX", english)
    assert f"{slide_ids[-1]}.mp3" in out  # reported missing, never English audio
    narrations = SlideNarration.objects.filter(lesson__module__course=copy)
    assert narrations.count() == len(slide_ids) - 1
    assert all(
        n.asset.filename.startswith(f"{course_data['assetPrefix']}es-MX-") for n in narrations
    )
    # Its own lesson keys are tagged with the language (procedure lessons keep their pack
    # key, which is matched within the course and names the content the player loads).
    spec_keys = {
        spec["key"]
        for module in course_data["modules"]
        for spec in module["lessons"]
        if spec.get("key") and spec["type"] != "procedure"
    }
    keys = set(Lesson.objects.filter(module__course=copy).values_list("content_key", flat=True))
    assert {f"{k}@es-MX" for k in spec_keys} <= keys
