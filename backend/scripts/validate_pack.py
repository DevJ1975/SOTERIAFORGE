"""Compile content packs without a database and print what they contain.

    backend/.venv/bin/python backend/scripts/validate_pack.py content/packs/*.json

Exit status 1 on the first pack that doesn't compile, with the reason and where.
"""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "forge.settings_test")

import django  # noqa: E402

django.setup()

from rest_framework.exceptions import ValidationError  # noqa: E402

from apps.library.packs import compile_pack  # noqa: E402


def main(paths: list[str]) -> int:
    for raw in paths:
        path = Path(raw)
        try:
            compiled = compile_pack(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError, ValidationError) as err:
            detail = getattr(err, "detail", err)
            print(f"FAIL {path}: {detail}")
            return 1
        lessons = list(compiled.lessons())
        kinds = {k: sum(1 for ls in lessons if ls.kind == k) for k in {ls.kind for ls in lessons}}
        review = "approved" if compiled.approved else "draft"
        print(
            f"ok   {path.name}: {len(compiled.courses)} courses, {len(lessons)} lessons "
            f"{kinds}, review {review}"
        )
        if compiled.slug != path.stem:
            print(f"FAIL {path}: the file must be named {compiled.slug}.json")
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
