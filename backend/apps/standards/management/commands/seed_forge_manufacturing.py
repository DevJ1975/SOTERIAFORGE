"""Load Forge Manufacturing for a tenant: one lesson, or the whole course with --all.

    # every lesson (l01 to l14) plus the final exam, one course each
    python manage.py seed_forge_manufacturing --tenant <id> --all \\
        [--player-url https://games.<root>/forge-player/<version>/index.html] [--publish]

    # a translated copy of every lesson that has one (i18n/<lang>/ in its folder),
    # linked to the English courses, which must be loaded first
    python manage.py seed_forge_manufacturing --tenant <id> --all --lang es-MX

    # one lesson folder (default: the Lesson 7 Lockout/Tagout prototype)
    python manage.py seed_forge_manufacturing --tenant <id> \\
        [--source backend/data/forge_manufacturing/l03_exit_fire] [--player-url ...] [--publish]

It is `seed_forklift_demo` with Forge Manufacturing folders: narrated slide decks, drag and
drop activities (picture cards), photo hazard hunts, scenario cards and a quiz from
`course.json`, plus `procedure` lessons written in the content-pack format and compiled by
the pack compiler. A procedure lesson plays in the Forge player (`--player-url`, the build
content packs use); without it only its text version is loaded. Missing media is skipped
and reported. Running it again refreshes the courses in place.
"""

from pathlib import Path

from django.conf import settings
from django.core.management.base import CommandError

from apps.learning.languages import DEFAULT_LANGUAGE, normalize

from .seed_forklift_demo import Command as ForkliftDemoCommand

ROOT = Path(settings.BASE_DIR) / "data" / "forge_manufacturing"
DATA = ROOT / "l07_loto"
FINAL_EXAM = "final_exam"


def course_folders(root: Path = ROOT) -> list[Path]:
    """The lesson folders in lesson order, then the final exam."""
    lessons = sorted(p.parent for p in root.glob("l[0-9][0-9]_*/course.json"))
    exam = root / FINAL_EXAM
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
        lang = normalize(options.get("lang") or "")
        if lang and lang != DEFAULT_LANGUAGE:
            # Only the lessons translated so far; the rest stay English-only for now.
            skipped = [f.name for f in folders if not (f / "i18n" / lang / "course.json").is_file()]
            folders = [f for f in folders if f.name not in skipped]
            if skipped:
                self.stdout.write(self.style.WARNING(f"No {lang} copy yet: {', '.join(skipped)}"))
        if not folders:
            raise CommandError(f"No lesson folders under {ROOT}.")
        for folder in folders:
            self.stdout.write(f"== {folder.name}")
            super().handle(*args, **{**options, "source": str(folder)})
        self.stdout.write(self.style.SUCCESS(f"Loaded {len(folders)} Forge Manufacturing courses."))
