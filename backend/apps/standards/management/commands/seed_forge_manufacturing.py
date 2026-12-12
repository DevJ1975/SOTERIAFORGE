"""Load Forge Manufacturing for a tenant: one lesson, or the whole course with --all.

    # every lesson (l01 to l14) plus the final exam, one course each
    python manage.py seed_forge_manufacturing --tenant <id> --all \\
        [--player-url https://games.<root>/forge-player/<version>/index.html] [--publish]

    # one lesson folder (default: the Lesson 7 Lockout/Tagout prototype)
    python manage.py seed_forge_manufacturing --tenant <id> \\
        [--source backend/data/library/general-industry/exit_fire] [--player-url ...] [--publish]

The lessons live in the shared library, backend/data/library/general-industry/<topic>/, so
other courses can reuse them; the course's lesson order and final exam come from
backend/data/library/courses/forge-manufacturing/manifest.json.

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

from .seed_forklift_demo import Command as ForkliftDemoCommand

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

    def handle(self, *args, load_all=False, **options):
        if not load_all:
            return super().handle(*args, **options)
        folders = course_folders()
        if not folders:
            raise CommandError(f"No lesson folders under {COURSE}.")
        for folder in folders:
            self.stdout.write(f"== {folder.name}")
            super().handle(*args, **{**options, "source": str(folder)})
        self.stdout.write(self.style.SUCCESS(f"Loaded {len(folders)} Forge Manufacturing courses."))
