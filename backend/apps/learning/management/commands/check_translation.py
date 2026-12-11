"""Check a lesson folder's translation (i18n/<lang>/) against the English files.

    python manage.py check_translation <lesson folder> --lang es-MX [--strict]

Every JSON file in i18n/<lang>/ (course.json, exam-bank.json, games/*.strings.json is
skipped: those are free-form id -> text tables) is compared with the English file of the
same name. Errors (a changed id, a missing option, a moved answer) fail the command;
text left in English is listed, and fails it with --strict.
"""

import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.learning.languages import DEFAULT_LANGUAGE, normalize
from apps.learning.translation_check import compare


class Command(BaseCommand):
    help = "Check a lesson's translated files against the English ones."

    def add_arguments(self, parser):
        parser.add_argument("folder", help="Lesson folder (holds course.json and i18n/)")
        parser.add_argument("--lang", required=True, help="es-MX, pt-BR or ar")
        parser.add_argument("--strict", action="store_true", help="Fail on untranslated text")

    def handle(self, *args, folder, lang, strict, **options):
        language = normalize(lang)
        if not language or language == DEFAULT_LANGUAGE:
            raise CommandError("--lang must be a translation language (es-MX, pt-BR, ar).")
        root = Path(folder)
        local = root / "i18n" / language
        files = sorted(local.glob("*.json"))
        if not files:
            raise CommandError(f"No translated files in {local}.")
        failed = False
        for path in files:
            english_path = root / path.name
            if not english_path.is_file():
                self.stdout.write(self.style.ERROR(f"{path.name}: no English file to match"))
                failed = True
                continue
            report = compare(
                json.loads(english_path.read_text(encoding="utf-8")),
                json.loads(path.read_text(encoding="utf-8")),
            )
            for line in report.errors:
                self.stdout.write(self.style.ERROR(f"{path.name} {line}"))
            for line in report.untranslated:
                self.stdout.write(self.style.WARNING(f"{path.name} {line}: still English"))
            failed |= not report.ok or (strict and bool(report.untranslated))
            self.stdout.write(
                f"{path.name}: {len(report.errors)} errors, {len(report.untranslated)} untranslated"
            )
        if failed:
            raise CommandError("The translation does not match the English files.")
        self.stdout.write(self.style.SUCCESS(f"{language} matches the English files."))
