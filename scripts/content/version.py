#!/usr/bin/env python3
"""Bump a course's content version and write its changelog entry, in one step.

Every course folder (a library lesson, a final exam, the forklift courses) has a version
and a CHANGELOG.md. When you change what a learner sees, bump the version and say what
changed; CI fails otherwise (backend/tests/test_content_versions.py). How to pick major,
minor or patch: docs/course-versioning.md.

    # See which folders changed since their last version
    python scripts/content/version.py status

    # Bump one folder and add the changelog lines (repeat -m for more lines)
    python scripts/content/version.py bump backend/data/library/general-industry/hazcom \\
        minor --section Changed -m "Section B, eye splash: go to the eyewash first."

    # After editing a CHANGELOG.md and the version by hand, record the new fingerprints
    python scripts/content/version.py lock

Run from the repository root. It only needs Python 3.12+ (no Django, no database).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from apps.learning import versioning  # noqa: E402  (needs backend/ on the path first)

LOCK = ROOT / "backend" / "data" / "content-versions.json"
# Where course content lives. Each folder under these with a CHANGELOG.md is one unit.
CONTENT_ROOTS = [ROOT / "backend" / "data"]
PACKS = ROOT / "content" / "packs"


def units() -> dict[str, Path]:
    """Every versioned unit by its path from the repo root: content folders with a
    CHANGELOG.md, and content packs with a <pack>.CHANGELOG.md beside them."""
    found: dict[str, Path] = {}
    for root in CONTENT_ROOTS:
        for changelog in sorted(root.rglob(versioning.CHANGELOG_FILE)):
            folder = changelog.parent
            found[folder.relative_to(ROOT).as_posix()] = folder
    for pack in sorted(PACKS.glob("*.json")):
        if pack.with_name(f"{pack.stem}.{versioning.CHANGELOG_FILE}").is_file():
            found[pack.relative_to(ROOT).as_posix()] = pack
    return found


def version_of(unit: Path) -> str:
    if unit.is_file():  # a content pack
        return json.loads(unit.read_text(encoding="utf-8"))["version"]
    return versioning.folder_version(unit)


def fingerprint_of(unit: Path) -> str:
    if unit.is_file():
        return versioning.pack_fingerprint(unit)
    return versioning.fingerprint(unit)


def read_lock() -> dict:
    if not LOCK.is_file():
        return {}
    return json.loads(LOCK.read_text(encoding="utf-8"))["units"]


def write_lock(entries: dict) -> None:
    body = {
        "about": (
            "The content fingerprint each course folder had at its current version. "
            "Written by scripts/content/version.py; checked by "
            "backend/tests/test_content_versions.py. Don't edit by hand."
        ),
        "units": {key: entries[key] for key in sorted(entries)},
    }
    LOCK.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")


def status(_args) -> int:
    lock = read_lock()
    dirty = 0
    for key, unit in units().items():
        version = version_of(unit)
        locked = lock.get(key)
        if locked is None:
            note = "NEW: run `lock` after writing its first changelog entry"
            dirty += 1
        elif locked["fingerprint"] != fingerprint_of(unit) and locked["version"] == version:
            note = "CHANGED: needs a version bump and a changelog entry"
            dirty += 1
        elif locked["version"] != version:
            note = f"bumped from {locked['version']}: run `lock`"
            dirty += 1
        else:
            note = "ok"
        print(f"{version:>8}  {key}  {note}")
    return 1 if dirty else 0


def next_version(current: str, kind: str) -> str:
    major, minor, patch = versioning.parse_version(current)
    if kind == "major":
        return f"{major + 1}.0.0"
    if kind == "minor":
        return f"{major}.{minor + 1}.0"
    return f"{major}.{minor}.{patch + 1}"


def set_version(unit: Path, new: str) -> None:
    """Write the new version where the unit keeps it, changing only that line so the
    file's formatting (Prettier's) is left alone."""
    if unit.is_file():
        target = unit
    elif (unit / versioning.VERSION_FILE).is_file():
        (unit / versioning.VERSION_FILE).write_text(new + "\n", encoding="utf-8")
        return
    else:
        target = unit / "course.json"
    text = target.read_text(encoding="utf-8")
    updated, count = re.subn(r'("version"\s*:\s*")[^"]*(")', rf"\g<1>{new}\g<2>", text, count=1)
    if count != 1:
        raise SystemExit(f'No "version" in {target}.')
    target.write_text(updated, encoding="utf-8")


def changelog_path(unit: Path) -> Path:
    if unit.is_file():
        return unit.with_name(f"{unit.stem}.{versioning.CHANGELOG_FILE}")
    return unit / versioning.CHANGELOG_FILE


def add_entry(path: Path, version: str, day: str, section: str, lines: list[str]) -> None:
    """Put the new version's entry above the newest one, below the title and intro."""
    text = path.read_text(encoding="utf-8")
    entry = f"## [{version}] - {day}\n\n### {section}\n\n" + "".join(
        f"- {line}\n" for line in lines
    )
    match = re.search(r"^## ", text, flags=re.MULTILINE)
    if match:
        text = text[: match.start()] + entry + "\n" + text[match.start() :]
    else:
        text = text.rstrip("\n") + "\n\n" + entry
    path.write_text(text, encoding="utf-8")


def bump(args) -> int:
    unit = (ROOT / args.unit).resolve() if not Path(args.unit).is_absolute() else Path(args.unit)
    key = unit.relative_to(ROOT).as_posix()
    if key not in units():
        raise SystemExit(f"{key} isn't a versioned unit (it needs a CHANGELOG.md).")
    if args.section not in versioning.SECTIONS:
        raise SystemExit(f"--section must be one of {', '.join(versioning.SECTIONS)}.")
    old = version_of(unit)
    new = next_version(old, args.kind)
    set_version(unit, new)
    add_entry(changelog_path(unit), new, args.date, args.section, args.message)
    lock = read_lock()
    lock[key] = {"version": new, "fingerprint": fingerprint_of(unit)}
    write_lock(lock)
    print(f"{key}: {old} -> {new}. Check the wording in {changelog_path(unit).name}.")
    return 0


def relock(_args) -> int:
    """Record the current fingerprint of every unit whose version moved (or is new).
    Refuses a unit whose content changed but whose version didn't."""
    lock = read_lock()
    refused = []
    for key, unit in units().items():
        if unit.is_dir():
            versioning.read(unit)  # the version and changelog must agree
        else:
            versioning.pack_version(unit)
        version, print_ = version_of(unit), fingerprint_of(unit)
        locked = lock.get(key)
        if locked and locked["version"] == version and locked["fingerprint"] != print_:
            refused.append(key)
            continue
        lock[key] = {"version": version, "fingerprint": print_}
    for key in [k for k in lock if k not in units()]:
        del lock[key]  # a folder that was removed or renamed
    write_lock(lock)
    if refused:
        print("Content changed without a version bump (use `bump`):\n  " + "\n  ".join(refused))
        return 1
    print(f"Locked {len(lock)} units.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status", help="list units and whether they changed").set_defaults(run=status)
    sub.add_parser("lock", help="record fingerprints after a hand edit").set_defaults(run=relock)
    b = sub.add_parser("bump", help="bump a unit's version and add a changelog entry")
    b.add_argument("unit", help="the content folder (or pack file), from the repo root")
    b.add_argument("kind", choices=["major", "minor", "patch"])
    b.add_argument("--section", default="Changed", help="Added, Changed, Fixed or Removed")
    b.add_argument("-m", "--message", action="append", required=True, help="one changelog line")
    b.add_argument("--date", default=dt.date.today().isoformat())
    b.set_defaults(run=bump)
    args = parser.parse_args()
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
