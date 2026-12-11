"""Load a Forge Manufacturing lesson for a tenant. Today that is the Design-phase
prototype, Lesson 7 Lockout/Tagout (`backend/data/forge_manufacturing/l07_loto`).

    python manage.py seed_forge_manufacturing --tenant <id> \\
        [--player-url https://games.<root>/forge-player/<version>/index.html] [--publish]

It is `seed_forklift_demo` with another default folder: narrated slide decks, drag and
drop activities (picture cards), scenario cards and a quiz from `course.json`, plus
`procedure` lessons written in the content-pack format and compiled by the pack compiler.
A procedure lesson plays in the Forge player (`--player-url`, the build content packs
use); without it only its text version is loaded. Missing media is skipped and reported.
"""

from pathlib import Path

from django.conf import settings

from .seed_forklift_demo import Command as ForkliftDemoCommand

DATA = Path(settings.BASE_DIR) / "data" / "forge_manufacturing" / "l07_loto"


class Command(ForkliftDemoCommand):
    help = "Load (or refresh) a Forge Manufacturing lesson (default: Lesson 7 prototype)."

    def add_arguments(self, parser):
        super().add_arguments(parser)
        parser.set_defaults(source=str(DATA))
