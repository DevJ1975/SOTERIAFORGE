"""seed_forge_manufacturing: the Lesson 7 Lockout/Tagout prototype of Forge Manufacturing."""

import json
import re
import shutil
from io import StringIO
from pathlib import Path

import pytest
from django.conf import settings as django_settings
from django.core.management import call_command

from apps.assessments.grading import parse_questions
from apps.builder import deck as rules
from apps.builder.models import Deck
from apps.games import sim
from apps.games.models import Game
from apps.games.validation import card_game_errors
from apps.learning.models import Course, Lesson
from apps.standards.management.commands.seed_forklift_demo import quiz_pictures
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
# Any stored picture's ref, for checking questions whose picture the seeder would swap in.
STAND_IN = "asset:11111111-1111-1111-1111-111111111111"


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
    # Picture questions name a course picture (`picture:<name>`); the seeder swaps in the
    # stored asset ref, so check them the way the server will see them.
    refs = {name: STAND_IN for name in course_data["pictures"]}
    parse_questions(quiz_pictures(course_data["quiz"]["questions"], refs))
    bank = json.loads((DATA / "exam-bank.json").read_text(encoding="utf-8"))
    items = [{k: v for k, v in q.items() if k != "objective"} for q in bank["items"]]
    parse_questions(quiz_pictures(items, refs))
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
# Standalone courses kept in the same library folder; they get the same checks.
STANDALONE_DIRS = [
    LIBRARY / "general-industry" / "hazcom_right_to_know",
    LIBRARY / "general-industry" / "hazcom_california",
    # Hospitality: the core and its short follow-on courses (tracks, Nevada add-on).
    LIBRARY / "hospitality" / "front_to_back",
    LIBRARY / "hospitality" / "housekeeping",
    LIBRARY / "hospitality" / "kitchen",
    LIBRARY / "hospitality" / "nevada",
    # Oil and gas: the Offshore Core (paths follow in later phases).
    LIBRARY / "oil-gas" / "offshore_core",
]


def pack_of(folder: Path) -> str:
    return json.loads((folder / "course.json").read_text(encoding="utf-8"))["pack"]


def test_the_course_manifest_names_every_library_lesson_once():
    # The library also holds standalone courses (the HazCom course, for one) that share
    # the folder but belong to another pack; only Forge Manufacturing lessons must be
    # named in this manifest.
    assert len(LESSON_DIRS) == 14 == len(set(LESSON_DIRS))
    on_disk = {p.parent for p in (LIBRARY / MANIFEST["library"]).glob("*/course.json")}
    ours = {folder for folder in on_disk if pack_of(folder) == "forge-manufacturing"}
    assert set(LESSON_DIRS) == ours


@pytest.mark.parametrize("folder", LESSON_DIRS + STANDALONE_DIRS, ids=lambda p: p.name)
def test_every_lesson_folder_is_valid(folder):
    data = json.loads((folder / "course.json").read_text(encoding="utf-8"))
    # Pictures and Coach Ray clips are named `picture:<key>` from the course's own list;
    # the loader swaps those for stored asset refs, so check the shape the grader and
    # the game validator will actually see.
    refs = {
        key: f"asset:00000000-0000-0000-0000-{i:012d}" for i, key in enumerate(data["pictures"])
    }
    for spec in data["games"].values():
        config = json.loads(
            re.sub(
                r'"picture:([^"]+)"',
                lambda m: json.dumps(refs.get(m.group(1), m.group(0).strip('"'))),
                json.dumps(spec["config"]),
            )
        )
        assert card_game_errors(config) == []
    parse_questions(quiz_pictures(data["quiz"]["questions"], refs))
    bank_file = folder / "exam-bank.json"
    if bank_file.exists():
        bank = json.loads(bank_file.read_text(encoding="utf-8"))
        items = [{k: v for k, v in q.items() if k != "objective"} for q in bank["items"]]
        parse_questions(quiz_pictures(items, refs))
        assert all(q["objective"] for q in bank["items"])
    for slides in data["decks"].values():
        for slide in slides:
            assert (folder / "media" / f"{slide['id']}.mp3").exists(), slide["id"]
    for spec in data["pictures"].values():
        assert (folder / "media" / spec["file"]).exists(), spec["file"]


@pytest.mark.skipif(sim.forge_sim is None, reason="forge_sim wheel not installed")
@pytest.mark.parametrize("folder", LESSON_DIRS + STANDALONE_DIRS, ids=lambda p: p.name)
def test_every_lesson_folder_loads(lakewood, folder, tmp_path, settings):
    settings.DEBUG = True
    settings.STANDARDS_LOCAL_ROOT = str(tmp_path / "bucket")
    out = seed(lakewood, folder, "--player-url", PLAYER)
    assert "Missing" not in out and "Left out" not in out
    data = json.loads((folder / "course.json").read_text(encoding="utf-8"))
    assert Lesson.objects.filter(tenant=lakewood, module__course__title=data["title"]).exists()
    if "validForMonths" in data:  # yearly courses (California workplace violence)
        course = Course.objects.get(tenant=lakewood, title=data["title"])
        assert course.valid_for_months == data["validForMonths"]


@pytest.mark.skipif(sim.forge_sim is None, reason="forge_sim wheel not installed")
def test_story_beats_carry_ray_narration(lakewood, tmp_path, settings):
    # Marco's Shift: each beat's `audioUrl` (a course "picture" that is an mp3) is stored
    # like a picture and listed in the game's asset refs, so the learner app can sign it.
    settings.DEBUG = True
    settings.STANDARDS_LOCAL_ROOT = str(tmp_path / "bucket")
    seed(lakewood, LIBRARY / "general-industry" / "hazcom_right_to_know")
    game = Game.objects.get(tenant=lakewood, title="Marco's shift")
    beats = game.config["scenarios"]
    assert all(b["audioUrl"].startswith("asset:") for b in beats)
    assert {b["audioUrl"] for b in beats} <= set(game.asset_refs)
    assert [b["id"] for b in beats if b.get("practice")] == ["b4", "b5", "b6"]


@pytest.mark.skipif(sim.forge_sim is None, reason="forge_sim wheel not installed")
def test_coach_ray_reads_games_choices_and_final_questions(lakewood, tmp_path, settings):
    # Hospitality: every Listen has Ray's recording. The game's instructions, each story
    # choice's coaching and each final question load as stored files the app can sign.
    settings.DEBUG = True
    settings.STANDARDS_LOCAL_ROOT = str(tmp_path / "bucket")
    folder = LIBRARY / "hospitality" / "nevada"
    seed(lakewood, folder)
    data = json.loads((folder / "course.json").read_text(encoding="utf-8"))
    title = next(iter(data["games"].values()))["title"]
    game = Game.objects.get(tenant=lakewood, title=title)
    choices = [c for s in game.config["scenarios"] for c in s["choices"]]
    assert game.config["audioUrl"].startswith("asset:")
    assert all(c["audioUrl"].startswith("asset:") for c in choices)
    assert {game.config["audioUrl"], *(c["audioUrl"] for c in choices)} <= set(game.asset_refs)
    quiz = Lesson.objects.get(
        tenant=lakewood, module__course__title=data["title"], quiz__isnull=False
    ).quiz
    assert all(str(q.get("audio", "")).startswith("asset:") for q in quiz.questions)


@pytest.mark.skipif(sim.forge_sim is None, reason="forge_sim wheel not installed")
def test_hazcom_certificate_lasts_a_year(lakewood, tmp_path, settings):
    # The plan's yearly refresher: the certificate runs 12 months, then the training
    # matrix reopens the course.
    settings.DEBUG = True
    settings.STANDARDS_LOCAL_ROOT = str(tmp_path / "bucket")
    folder = LIBRARY / "general-industry" / "hazcom_right_to_know"
    seed(lakewood, folder)
    title = json.loads((folder / "course.json").read_text(encoding="utf-8"))["title"]
    assert Course.objects.get(tenant=lakewood, title=title).valid_for_months == 12


EXAM = COURSE / MANIFEST["finalExam"]


def test_the_final_exam_follows_the_blueprint():
    data = json.loads((EXAM / "course.json").read_text(encoding="utf-8"))
    questions = data["quiz"]["questions"]
    parse_questions(quiz_pictures(questions, {name: STAND_IN for name in data["pictures"]}))
    assert data["quiz"]["passThreshold"] == 80 and data["quiz"]["drawCount"] == 25
    assert len(questions) == 70 == len({q["id"] for q in questions})
    banks = {
        q["id"]: (folder.name, q["objective"])
        for folder in LESSON_DIRS
        for q in json.loads((folder / "exam-bank.json").read_text(encoding="utf-8"))["items"]
    }
    # Every exam question comes from a lesson bank and keeps its objective, which the
    # draw uses to spread each try across objectives.
    assert [banks[q["id"]][1] for q in questions] == data["objectives"]
    assert [q["objective"] for q in questions] == data["objectives"]
    per_lesson = {}
    for q in questions:
        per_lesson[banks[q["id"]][0]] = per_lesson.get(banks[q["id"]][0], 0) + 1
    assert len(per_lesson) == 14 and set(per_lesson.values()) == {5}
    # At most one always-asked life-safety question per lesson, so the draw stays a draw.
    critical = [banks[q["id"]][0] for q in questions if q.get("critical")]
    assert len(critical) == len(set(critical)) <= data["quiz"]["drawCount"] // 2
    # Every picture points at a file that exists in a lesson's media folder.
    for spec in data["pictures"].values():
        assert (EXAM / "media" / spec["file"]).resolve().is_file()
    # The right answers are spread over a to d.
    rights = [next(o["id"] for o in q["options"] if o.get("isCorrect")) for q in questions]
    assert max(rights.count(letter) for letter in "abcd") <= 18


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
    # A bank of 70 (5 per lesson), 25 asked per try, one life-safety item per lesson
    # (12 lessons have them) always asked.
    assert exam.content_type == "quiz" and len(exam.quiz.questions) == 70
    assert exam.quiz.pass_threshold == 80 and exam.quiz.draw_count == 25
    assert sum(1 for q in exam.quiz.questions if q.get("critical")) == 12
    # The final's bank pictures come from the lessons' own media folders.
    assert sum(1 for q in exam.quiz.questions if q.get("image")) > 30
    assert all(
        str(q["image"]["src"]).startswith("asset:") for q in exam.quiz.questions if q.get("image")
    )


@pytest.mark.parametrize("folder", LESSON_DIRS, ids=lambda p: p.name)
def test_every_game_view_is_current(folder):
    """games/<key>.view.json is what build_games.py makes from today's course.json."""
    data = json.loads((folder / "course.json").read_text(encoding="utf-8"))
    for key, entry in data["games"].items():
        view = json.loads((folder / "games" / f"{key}.view.json").read_text(encoding="utf-8"))
        assert view["config"] == entry["config"], f"{folder.name}.{key}: rerun build_games.py"
        assert view["title"] == entry["title"]
        assert (folder / "games" / f"{key}.game.json").exists()


GAMES = "https://games.example.test/forge-games/1.0.0/index.html"


@pytest.fixture
def library_copy(tmp_path, settings):
    """A lesson folder copied under its library name (the games are found by topic),
    with a stand-in for every picture and clip."""

    def copy(topic: str) -> Path:
        settings.DEBUG = True
        settings.STANDARDS_LOCAL_ROOT = str(tmp_path / "bucket")
        data = json.loads((LIBRARY / "general-industry" / topic / "course.json").read_text())
        root = tmp_path / topic
        (root / "media").mkdir(parents=True)
        shutil.copy(LIBRARY / "general-industry" / topic / "course.json", root / "course.json")
        shutil.copytree(LIBRARY / "general-industry" / topic / "games", root / "games")
        for spec in data["pictures"].values():
            (root / "media" / spec["file"]).write_bytes(
                b"\xff\xd8\xff\xe0 " + spec["file"].encode()
            )
        for slides in data["decks"].values():
            for slide in slides:
                (root / "media" / f"{slide['id']}.mp3").write_bytes(b"ID3 " + slide["id"].encode())
        return root

    return copy


def needs_forge_games():
    from apps.standards.management.commands.seed_forge_manufacturing import rules_take_games

    if not rules_take_games():
        pytest.skip("forge_sim is older than the Forge games (rules version 3)")


def test_games_with_a_unity_screen_load_as_unity_lessons(lakewood, library_copy):
    needs_forge_games()
    root = library_copy("exit_fire")
    out = seed(lakewood, root, "--games-url", GAMES, "--publish")
    assert "Unity games: exit_fire.hunt" in out
    hunt = Lesson.objects.get(tenant=lakewood, content_key="forge-games/exit_fire.hunt")
    assert hunt.content_type == "unity"
    assert hunt.external_url == f"{GAMES}?run=exit_fire.hunt"
    scenario = Scenario.objects.get(lesson=hunt)
    assert scenario.data == json.loads((root / "games" / "hunt.game.json").read_text())
    # The screen's picture points at the asset the loader just stored.
    assert scenario.view["id"] == "exit_fire.hunt"
    assert list(scenario.view["pictures"]) == ["exit_corridor"]
    assert scenario.view["pictures"]["exit_corridor"].startswith("asset:")
    # Templates without a Unity screen yet stay web activities.
    titles = {lesson.content_type for lesson in Lesson.objects.filter(tenant=lakewood)}
    assert "game" in titles


def test_the_procedure_becomes_the_procedure_bench_game(lakewood, library_copy):
    needs_forge_games()
    root = library_copy("loto")
    out = seed(lakewood, root, "--games-url", GAMES)
    assert "loto.breakout" in out
    bench = Lesson.objects.get(tenant=lakewood, content_key="forge-games/loto.breakout")
    assert (bench.content_type, bench.xp_reward, bench.estimated_minutes) == ("unity", 100, 6)
    assert Scenario.objects.get(lesson=bench).data["game"]["template"] == "procedure_bench"
    # Running it again refreshes in place.
    seed(lakewood, root, "--games-url", GAMES)
    assert (
        Lesson.objects.filter(tenant=lakewood, content_key="forge-games/loto.breakout").count() == 1
    )


def test_games_stay_web_activities_when_the_rules_are_too_old(lakewood, library_copy, monkeypatch):
    root = library_copy("exit_fire")
    monkeypatch.setattr(sim, "rules_version", lambda: 2)
    out = seed(lakewood, root, "--games-url", GAMES)
    assert "can't score Forge games yet" in out
    assert not Lesson.objects.filter(tenant=lakewood, content_type="unity").exists()


def course_lessons(tenant, topic_title_part="Lesson 7") -> list[Lesson]:
    return list(
        Lesson.objects.filter(tenant=tenant, module__course__title__contains=topic_title_part)
    )


def test_switching_to_unity_games_and_back_leaves_no_duplicates(lakewood, library_copy):
    needs_forge_games()
    root = library_copy("loto")
    seed(lakewood, root, "--player-url", PLAYER)
    before = {(lesson.title, lesson.content_type) for lesson in course_lessons(lakewood)}
    assert any(kind == "procedure" or kind == "unity" for _t, kind in before)
    seed(lakewood, root, "--games-url", GAMES)
    after = course_lessons(lakewood)
    # The procedure's own lessons are retired: the bench replaces them, not joins them.
    benches = [lesson for lesson in after if "Lockout Breakout" in lesson.title]
    assert [lesson.content_key for lesson in benches] == ["forge-games/loto.breakout"]
    # And back: the web activities and the procedure return, the Unity games go.
    seed(lakewood, root, "--player-url", PLAYER)
    back = course_lessons(lakewood)
    assert {(lesson.title, lesson.content_type) for lesson in back} == before
    assert not [lesson for lesson in back if lesson.content_key.startswith("forge-games/")]
    assert not Scenario.objects.filter(lesson__in=back, view__isnull=False).exists()


def test_a_retired_lesson_with_learner_progress_is_kept_and_reported(lakewood, library_copy):
    from apps.learning.models import Enrollment, LessonProgress
    from conftest import make_member

    needs_forge_games()
    root = library_copy("loto")
    seed(lakewood, root, "--games-url", GAMES, "--publish")
    bench = Lesson.objects.get(tenant=lakewood, content_key="forge-games/loto.breakout")
    learner = make_member(lakewood, "worker")
    enrollment = Enrollment.objects.create(
        tenant=lakewood, course=bench.module.course, member=learner
    )
    LessonProgress.objects.create(tenant=lakewood, enrollment=enrollment, lesson=bench)
    out = seed(lakewood, root)
    assert "Kept" in out and "Lockout Breakout" in out
    assert Lesson.objects.filter(pk=bench.pk).exists()


def test_a_folder_with_no_course_games_says_so(lakewood, library_copy, tmp_path):
    needs_forge_games()
    root = library_copy("loto")
    renamed = root.rename(tmp_path / "copy-of-loto")
    out = seed(lakewood, renamed, "--games-url", GAMES)
    assert "No Unity games for copy-of-loto" in out


def test_quiz_pictures_swap_course_pictures_for_stored_refs():
    # Final-check photos are named like slide pictures ("picture:<name>"); the loader
    # swaps in the stored asset ref, and drops a picture that wasn't stored so the
    # question still reads in words.

    raw = [
        {
            "id": "q1",
            "image": {"src": "picture:counter", "alt": "A parts counter."},
            "options": [
                {"id": "a", "text": "Yes", "image": {"src": "picture:gone", "alt": "x"}},
                {"id": "b", "text": "No"},
            ],
        }
    ]
    out = quiz_pictures(raw, {"counter": "asset:11111111-1111-1111-1111-111111111111"})
    assert out[0]["image"]["src"] == "asset:11111111-1111-1111-1111-111111111111"
    assert "image" not in out[0]["options"][0]
    assert raw[0]["image"]["src"] == "picture:counter"  # course.json data untouched
    assert "image" not in quiz_pictures(raw, {})[0]

    raw[0]["audio"] = "media:final_q1.mp3"
    clips = {"final_q1.mp3": "asset:22222222-2222-2222-2222-222222222222"}
    assert quiz_pictures(raw, {}, clips)[0]["audio"] == clips["final_q1.mp3"]
    assert "audio" not in quiz_pictures(raw, {})[0]
