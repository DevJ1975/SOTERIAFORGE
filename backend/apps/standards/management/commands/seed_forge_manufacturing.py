"""Load Forge Manufacturing for a tenant: one lesson, or the whole course with --all.

    # every lesson (l01 to l14) plus the final exam, one course each
    python manage.py seed_forge_manufacturing --tenant <id> --all \\
        [--player-url https://games.<root>/forge-player/<version>/index.html] \\
        [--games-url https://games.<root>/forge-games/<version>/index.html] [--publish]

    # one lesson folder (default: the Lesson 7 Lockout/Tagout prototype)
    python manage.py seed_forge_manufacturing --tenant <id> \\
        [--source backend/data/library/general-industry/exit_fire] [--player-url ...] [--publish]

The lessons live in the shared library, backend/data/library/general-industry/<topic>/, so
other courses can reuse them; the course's lesson order and final exam come from
backend/data/library/courses/forge-manufacturing/manifest.json.

With --games-url (the Forge Games WebGL build's index.html, on its own origin), each
lesson's games that have a Unity screen (UNITY_SCREENS) load as Unity lessons instead of
web activities: the scenario is the library's `<game>.game.json` (scored by the server's
forge-sim replay) and the screen is its `<game>.view.json`. A game stays a web activity
when the server's forge-sim is too old for format 3 games (rust-wheels.lock).

It is `seed_forklift_demo` with Forge Manufacturing folders: narrated slide decks, drag and
drop activities (picture cards), photo hazard hunts, scenario cards and a quiz from
`course.json`, plus `procedure` lessons written in the content-pack format and compiled by
the pack compiler. A procedure lesson plays in the Forge player (`--player-url`, the build
content packs use); without it only its text version is loaded. Missing media is skipped
and reported. Running it again refreshes the courses in place.
"""

import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import CommandError
from django.db import transaction
from django.db.models import ProtectedError
from rest_framework.exceptions import APIException

from apps.assessments.grading import parse_questions
from apps.assessments.models import Quiz
from apps.games import sim
from apps.learning.models import Lesson
from apps.standards.models import Scenario

from .seed_forklift_demo import Command as ForkliftDemoCommand
from .seed_forklift_demo import compile_procedures

LIBRARY = Path(settings.BASE_DIR) / "data" / "library"
COURSE = LIBRARY / "courses" / "forge-manufacturing"
DATA = LIBRARY / "general-industry" / "loto"


def course_folders(course: Path = COURSE) -> list[Path]:
    """The lesson folders in the course's lesson order, then the final exam."""
    manifest = json.loads((course / "manifest.json").read_text(encoding="utf-8"))
    topics = LIBRARY / manifest["library"]
    lessons = [topics / topic for topic in manifest["lessons"]]
    missing = [p.name for p in lessons if not (p / "course.json").is_file()]
    if missing:
        raise CommandError(f"Library lessons missing: {', '.join(missing)}")
    exam = course / manifest["finalExam"]
    return lessons + ([exam] if (exam / "course.json").is_file() else [])


GAME_KEY = "forge-games/"  # content key prefix of the Unity game lessons

# Game templates with a Unity screen (games/forge-unity/Assets/ForgeGames/Scripts). The
# rest stay web activities until their screens ship.
UNITY_SCREENS = {"hazard_hunt", "procedure_bench"}


def course_games(course: Path = COURSE) -> dict[str, dict]:
    """The course's ready games by id ("<topic>.<key>"), from games.json."""
    path = course / "games.json"
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {g["id"]: g for g in data["games"] if g.get("status") == "ready"}


def unity_game_lessons(source: Path, course: dict, games: dict[str, dict]) -> list[str]:
    """Turn the lesson's web games (and its procedure) that have a Unity screen into
    `unity` lessons in place. Returns the game ids switched."""
    topic = source.name
    switched = []
    for module in course.get("modules", []):
        for index, spec in enumerate(module.get("lessons", [])):
            if spec.get("type") == "game":
                key, minutes, xp = spec["game"], spec["minutes"], spec["xp"]
                tags = spec.get("tags", [])
            elif spec.get("type") == "procedure" and "procedure" in spec:
                proc = spec["procedure"]
                key, minutes, xp = "breakout", proc.get("minutes", 6), proc.get("xp", 100)
                tags = proc.get("tags", [])
            else:
                continue
            game = games.get(f"{topic}.{key}")
            if game is None or game["template"] not in UNITY_SCREENS:
                continue
            module["lessons"][index] = {
                "type": "unity",
                "title": spec["title"],
                "run": game["id"],
                "key": f"forge-games/{game['id']}",
                "scenario": f"games/{key}.game.json",
                "view": f"games/{key}.view.json",
                "minutes": minutes,
                "xp": xp,
                "tags": tags,
            }
            switched.append(game["id"])
    return switched


def rules_take_games() -> bool:
    """Whether the installed forge-sim plays format 3 games."""
    try:
        return sim.rules_version() >= 3
    except (APIException, ImportError, AttributeError):
        return False


class Command(ForkliftDemoCommand):
    help = (
        "Load (or refresh) Forge Manufacturing: one lesson (default: Lesson 7 prototype), "
        "or every lesson and the final exam with --all."
    )

    def add_arguments(self, parser):
        super().add_arguments(parser)
        parser.set_defaults(source=str(DATA))
        parser.add_argument(
            "--all",
            action="store_true",
            dest="load_all",
            help="Load every lesson folder and the final exam (ignores --source).",
        )
        parser.add_argument(
            "--games-url",
            default="",
            help="The Forge Games WebGL build's index.html, on its own origin (no query "
            "string). Games with a Unity screen then load as Unity lessons.",
        )

    def adapt_course(self, source: Path, course: dict, *, au_url: str) -> dict:
        self._retired = set()
        self._source = source
        if not au_url or not getattr(self, "_games_url", ""):
            return self.without_3d_games(course)
        if not rules_take_games():
            self.stdout.write(
                self.style.WARNING(
                    "This server's forge-sim can't score Forge games yet (needs rules "
                    "version 3, see rust-wheels.lock). The games stay web activities."
                )
            )
            return self.without_3d_games(course)
        # The procedure's own lessons (its run and its text version) give way to the
        # Procedure Bench game, so note their keys before the procedure is replaced.
        before = compile_procedures(course)
        switched = unity_game_lessons(source, course, course_games())
        after = {
            spec["title"]
            for module in course["modules"]
            for spec in module["lessons"]
            if spec["type"] == "procedure"
        }
        self._retired = {
            compiled.key
            for title, lessons in before.items()
            if title not in after
            for compiled in lessons
        }
        if switched:
            self.stdout.write(f"Unity games: {', '.join(switched)}")
        elif any(
            spec["type"] in ("game", "procedure")
            for module in course["modules"]
            for spec in module["lessons"]
        ):
            self.stdout.write(
                self.style.WARNING(
                    f"No Unity games for {source.name}: games.json has none for that folder "
                    "name with a Unity screen. Its games stay web activities."
                )
            )
        return course

    def without_3d_games(self, course: dict) -> dict:
        """Drop the Unity-only 3D game lessons a course lists itself (HazCom's Chemical
        Storeroom, Glove Locker...). They have no web version to fall back to, so without
        the games build they simply aren't offered yet. This is a note, not a warning: the
        rest of the course is complete, and a later load with --games-url adds them (a
        load without it takes them away again, see after_lessons)."""
        dropped = []
        for module in course["modules"]:
            keep = []
            for spec in module["lessons"]:
                if spec["type"] == "unity" and spec.get("key", "").startswith(GAME_KEY):
                    dropped.append(spec["title"])
                else:
                    keep.append(spec)
            module["lessons"] = keep
        if dropped:
            self.stdout.write(f"3D games wait for --games-url: {', '.join(dropped)}")
        return course

    def after_lessons(self, tenant, course, course_data) -> None:
        """Retire lessons this load replaced, so a switch either way leaves no doubles.

        Going to Unity: the procedure's own lessons. Going back: the Unity game lessons.
        A game lesson that the same title turned back into a web activity just loses its
        game key and screen. A lesson a learner has started is kept and reported.
        """
        current = {
            spec["key"]
            for module in course_data["modules"]
            for spec in module["lessons"]
            if spec["type"] == "unity" and spec.get("key", "").startswith(GAME_KEY)
        }
        lessons = Lesson.objects.filter(tenant=tenant, module__course=course)
        retire = []
        for lesson in lessons:
            if lesson.content_key in self._retired:
                retire.append(lesson)
            elif lesson.content_key.startswith(GAME_KEY) and lesson.content_key not in current:
                if lesson.content_type == "unity":
                    retire.append(lesson)
                else:
                    Scenario.objects.filter(lesson=lesson).delete()
                    lesson.content_key = ""
                    lesson.save(update_fields=["content_key"])
        self.place_test_out(tenant, course, course_data)
        kept = []
        for lesson in retire:
            try:
                with transaction.atomic():
                    lesson.delete()
            except ProtectedError:
                kept.append(lesson.title)
        if kept:
            self.stdout.write(
                self.style.WARNING(
                    "Kept (learners have started them; hide or remove them in the admin "
                    "app): " + ", ".join(kept)
                )
            )

    def place_test_out(self, tenant, course, course_data) -> None:
        """Add (or refresh, or take away) the optional "test out" check at the start.

        Only lessons whose course.json has "testOut" get one: an experienced worker
        who already knows the topic can show it on the lesson's question bank and skip
        the instruction. The life-safety lessons (lockout, forklifts, confined spaces)
        leave it out on purpose: those need the full instruction before the employer's
        hands-on training and authorization.
        """
        spec = course_data.get("testOut")
        bank = getattr(self, "_source", None) and self._source / "exam-bank.json"
        existing = Lesson.objects.filter(tenant=tenant, module__course=course, role="test_out")
        if not spec or not bank or not bank.is_file():
            for lesson in existing:
                try:
                    with transaction.atomic():
                        lesson.delete()
                except ProtectedError:
                    # Someone has already taken it; keep their record.
                    pass
            return
        items = json.loads(bank.read_text(encoding="utf-8"))["items"]
        # "objective" is authoring metadata (which objective an item measures), not part
        # of the question format.
        questions = parse_questions(
            [{k: v for k, v in q.items() if k != "objective"} for q in items]
        )
        # The course's first module as course.json names it (a course edited by hand
        # can have other modules ahead of it).
        first = course_data["modules"][0]["title"] if course_data.get("modules") else None
        module = (
            course.modules.filter(title=first).first() or course.modules.order_by("order").first()
        )
        if module is None:
            return
        quiz, _ = Quiz.objects.get_or_create(tenant=tenant, title=f"Test out: {course.title}")
        quiz.questions = questions
        # Higher than the lesson's own 80%: passing replaces the instruction.
        quiz.pass_threshold = spec.get("passThreshold", 90)
        # One try per training cycle; missing it just means taking the lesson.
        quiz.max_attempts = 1
        quiz.save()
        lesson = existing.first() or Lesson(tenant=tenant, module=module, role="test_out")
        lesson.module = module
        lesson.title = spec.get("title", "Already know this? Test out")
        lesson.content_type = "quiz"
        lesson.quiz = quiz
        lesson.order = 0
        lesson.estimated_minutes = spec.get("minutes", 10)
        lesson.xp_reward = 0
        lesson.content_key = f"{course_data['pack']}/test-out"
        lesson.save()

    def handle(self, *args, load_all=False, games_url="", **options):
        self._games_url = games_url
        if games_url:
            if options.get("au_url"):
                raise CommandError("Give --games-url or --au-url, not both.")
            # The games are this course's only Unity lessons: they launch from the games
            # build, so it is the AU URL.
            options["au_url"] = games_url
        if not load_all:
            return super().handle(*args, **options)
        folders = course_folders()
        if not folders:
            raise CommandError(f"No lesson folders under {COURSE}.")
        for folder in folders:
            self.stdout.write(f"== {folder.name}")
            super().handle(*args, **{**options, "source": str(folder)})
        self.stdout.write(self.style.SUCCESS(f"Loaded {len(folders)} Forge Manufacturing courses."))
