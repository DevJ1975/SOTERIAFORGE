"""Course content versions and their changelogs.

Every folder of course content (a library lesson, the forklift courses, a final exam)
has a version and a changelog:

- The version is the `"version"` in its `course.json` (library lessons, final exams, the
  forklift demo), or, where the folder's JSON is an export we don't edit by hand (the
  forklift simulator's files) or has no course.json, a one-line `VERSION` file. Never
  both, so there is one place to change it.
- `CHANGELOG.md`: what changed in each version, written for trainers, newest first. A
  folder with a CHANGELOG.md is a versioned unit.

The seed commands copy both onto the `Course` row (`content_version`, `changelog`), the
learner's completion keeps the version they finished (`Enrollment.completed_version`, and
from there the certificate and the archived `CompletionRecord`), and every xAPI statement
about the course carries it. That answers the question an auditor asks after a safety
change: "which version of the course did this person take?"

What the numbers mean (docs/course-versioning.md has the full guidance):

- **0.x**: the content is still a draft waiting for the trainer's sign-off
  (`review.status: draft`). Nothing in 0.x asks anyone to retrain.
- **Major** (1.0.0 -> 2.0.0): a change to what a learner must know or do to stay safe,
  or to how they are assessed. Learners who finished an older major version are listed
  for retraining in the admin app.
- **Minor** (1.2.0 -> 1.3.0): new or reworded material that doesn't change the safe
  behaviour: a new activity, a clearer slide, a better picture.
- **Patch** (1.2.0 -> 1.2.1): typos, a re-recorded clip with the same words, file moves.

`fingerprint` hashes a folder's content files. The test in tests/test_content_versions.py
compares each folder's fingerprint with `backend/data/content-versions.json`, so a content
edit without a version bump and a changelog entry fails CI. `scripts/content/version.py`
does the bump for you.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

VERSION_FILE = "VERSION"
CHANGELOG_FILE = "CHANGELOG.md"

# Files that describe the content rather than being it. Editing a README or a build
# script doesn't change what a learner sees, so it doesn't need a new version; the
# files those scripts write (games, exams) are content and are hashed.
NOT_CONTENT = {VERSION_FILE, CHANGELOG_FILE, "README.md", ".DS_Store", ".prettierrc"}
NOT_CONTENT_SUFFIXES = {".py", ".pyc"}

# The sections a changelog version may have, in the order we show them. These are the
# Keep a Changelog headings, so the file reads the same as the repository's own
# CHANGELOG.md and the sims' changelogs.
SECTIONS = ("Added", "Changed", "Fixed", "Removed")

_SEMVER = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
# "## [1.2.0] - 2026-12-15". The brackets are optional so a hand-written "## 1.2.0 -
# 2026-12-15" still reads.
_VERSION_HEADING = re.compile(
    r"^##\s+\[?(?P<version>\d+\.\d+\.\d+)\]?\s*[-–]\s*(?P<date>\d{4}-\d{2}-\d{2})\s*$"
)
_SECTION_HEADING = re.compile(r"^###\s+(?P<section>\w+)\s*$")
_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)


class VersionError(ValueError):
    """A VERSION or CHANGELOG.md that can't be read. The message says which file and why,
    in words a content author can act on."""


def parse_version(text: str) -> tuple[int, int, int]:
    """(major, minor, patch) from "1.2.3". Raises VersionError for anything else."""
    match = _SEMVER.match(text.strip())
    if not match:
        raise VersionError(f"'{text.strip()}' is not a version like 1.2.0.")
    return tuple(int(part) for part in match.groups())  # type: ignore[return-value]


def major_of(text: str) -> int | None:
    """The major number of a stored version, or None for a blank or odd value (courses
    built in the admin app have no version)."""
    try:
        return parse_version(text)[0]
    except VersionError:
        return None


def bump_kind(old: str, new: str) -> str:
    """ "major", "minor" or "patch": which number went up from `old` to `new`."""
    a, b = parse_version(old), parse_version(new)
    if b[0] != a[0]:
        return "major"
    if b[1] != a[1]:
        return "minor"
    return "patch"


def retraining_due(completed_version: str, current_version: str) -> bool:
    """Whether a learner who finished `completed_version` should retrain on the course's
    `current_version`: only when a released (1.0 or later) major version has moved past
    theirs. Draft content (0.x) never asks for retraining, and a blank version (a pass
    finished before versions were recorded) can't be judged, so it isn't flagged."""
    done, now = major_of(completed_version), major_of(current_version)
    if done is None or now is None or now < 1:
        return False
    return done < now


@dataclass
class Release:
    """One version in a changelog."""

    version: str
    date: str
    # {"Added": ["Lesson 3: ...", ...], "Changed": [...]}, only the sections present.
    changes: dict[str, list[str]] = field(default_factory=dict)
    # "major", "minor" or "patch" compared with the release before it. `parse_changelog`
    # fills it in, since only it knows the previous version; the first release counts
    # as major.
    kind: str = "major"

    def as_json(self) -> dict:
        return {
            "version": self.version,
            "date": self.date,
            "kind": self.kind,
            "changes": [
                {"section": section, "items": items}
                for section in SECTIONS
                if (items := self.changes.get(section))
            ],
        }


def parse_changelog(text: str, *, source: str = CHANGELOG_FILE) -> list[Release]:
    """The releases in a CHANGELOG.md, newest first, as written.

    The format is Keep a Changelog: `## [version] - date`, then `### Added` / `Changed` /
    `Fixed` / `Removed`, then `- ` bullets. A bullet may wrap onto indented lines. HTML
    comments are skipped, so an entry can carry an internal note (the PR it came from)
    that admins never see. Anything else (the title, a how-to paragraph) is ignored.
    """
    releases: list[Release] = []
    current: Release | None = None
    section: str | None = None
    for number, raw in enumerate(_COMMENT.sub("", text).splitlines(), start=1):
        line = raw.rstrip()
        if not line.strip():
            continue
        if heading := _VERSION_HEADING.match(line):
            parse_version(heading["version"])
            current = Release(version=heading["version"], date=heading["date"])
            releases.append(current)
            section = None
            continue
        if line.startswith("## "):
            raise VersionError(
                f"{source} line {number}: a version heading must look like "
                "'## [1.2.0] - 2026-12-15'."
            )
        if current is None:
            continue  # the title and any intro text above the first version
        if heading := _SECTION_HEADING.match(line):
            if heading["section"] not in SECTIONS:
                raise VersionError(
                    f"{source} line {number}: '{heading['section']}' isn't a changelog "
                    f"section. Use one of: {', '.join(SECTIONS)}."
                )
            section = heading["section"]
            current.changes.setdefault(section, [])
            continue
        stripped = line.strip()
        if section is None:
            raise VersionError(
                f"{source} line {number}: put changes under a heading such as '### Changed'."
            )
        if stripped.startswith(("- ", "* ")):
            current.changes[section].append(stripped[2:].strip())
        elif raw.startswith((" ", "\t")) and current.changes[section]:
            # A wrapped bullet: join it onto the one above.
            current.changes[section][-1] += " " + stripped
        else:
            raise VersionError(
                f"{source} line {number}: each change is a '- ' bullet under its section."
            )
    # Each release's kind is relative to the release below it (the one before it in time).
    for newer, older in zip(releases, releases[1:], strict=False):
        newer.kind = bump_kind(older.version, newer.version)
    return releases


@dataclass
class ContentVersion:
    """What a content folder says about its version."""

    version: str
    releases: list[Release]

    @property
    def changelog(self) -> list[dict]:
        """The changelog as stored on `Course.changelog` and served to the apps."""
        return [release.as_json() for release in self.releases]


def is_unit(folder: Path) -> bool:
    """Whether a folder is versioned on its own: it has a CHANGELOG.md."""
    return (folder / CHANGELOG_FILE).is_file()


def folder_version(folder: Path) -> str:
    """The folder's version: its VERSION file, or the "version" in its course.json.
    VersionError when it has neither or both (two places to bump drift apart)."""
    version_path = folder / VERSION_FILE
    course_path = folder / "course.json"
    in_json = ""
    if course_path.is_file():
        in_json = str(json.loads(course_path.read_text(encoding="utf-8")).get("version", ""))
    if version_path.is_file() and in_json:
        raise VersionError(
            f"{folder.name}: the version is in both VERSION and course.json. Keep the one in "
            "course.json and delete VERSION."
        )
    version = in_json
    if version_path.is_file():
        version = version_path.read_text(encoding="utf-8").strip()
    if not version:
        raise VersionError(
            f'{folder.name}: no version. Add "version": "0.1.0" to course.json, or a '
            "VERSION file when course.json is an export."
        )
    parse_version(version)
    return version


def read(folder: Path) -> ContentVersion | None:
    """The folder's version and CHANGELOG.md, checked against each other. None when the
    folder has no CHANGELOG.md (content that isn't versioned yet); VersionError when they
    disagree, so a seed never stores a version its changelog doesn't explain."""
    changelog_path = folder / CHANGELOG_FILE
    if not changelog_path.is_file():
        return None
    version = folder_version(folder)
    releases = parse_changelog(
        changelog_path.read_text(encoding="utf-8"), source=f"{folder.name}/{CHANGELOG_FILE}"
    )
    check_releases(releases, version, source=f"{folder.name}/{CHANGELOG_FILE}")
    return ContentVersion(version=version, releases=releases)


def check_releases(releases: list[Release], version: str, *, source: str) -> None:
    """The newest release is the VERSION, versions only go up, dates never go back, and
    every release says what changed."""
    if not releases:
        raise VersionError(f"{source}: no versions yet. Add '## [{version}] - <date>'.")
    if releases[0].version != version:
        raise VersionError(
            f"{source}: the newest entry is {releases[0].version} but VERSION says "
            f"{version}. Add an entry for {version} at the top."
        )
    for newer, older in zip(releases, releases[1:], strict=False):
        if parse_version(newer.version) <= parse_version(older.version):
            raise VersionError(
                f"{source}: {newer.version} is listed above {older.version}. "
                "Newest goes first, and each version must be higher than the one below."
            )
        if newer.date < older.date:
            raise VersionError(f"{source}: {newer.version} is dated before {older.version}.")
    for release in releases:
        if not any(release.changes.values()):
            raise VersionError(f"{source}: {release.version} doesn't say what changed.")


def content_files(folder: Path) -> list[Path]:
    """The files that make up a folder's content, sorted, skipping the version files,
    docs and scripts, and any sub-folder that is its own unit (the Forge Manufacturing
    final exam sits inside the course folder but is versioned on its own)."""
    files: list[Path] = []
    for path in sorted(folder.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(folder)
        if path.name in NOT_CONTENT or path.suffix in NOT_CONTENT_SUFFIXES:
            continue
        if "__pycache__" in relative.parts or any(p.startswith("._") for p in relative.parts):
            continue
        # Skip anything under a nested folder that is its own versioned unit.
        nested = folder
        owned = False
        for part in relative.parts[:-1]:
            nested = nested / part
            if is_unit(nested):
                owned = True
                break
        if not owned:
            files.append(path)
    return files


def fingerprint(folder: Path) -> str:
    """A sha256 over the folder's content files (names and bytes). It changes when any
    slide, question, picture, clip or game changes, and not when only the changelog or
    a README does."""
    digest = hashlib.sha256()
    for path in content_files(folder):
        digest.update(path.relative_to(folder).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def pack_fingerprint(pack_file: Path) -> str:
    """A pack file's fingerprint. Its version sits inside the file, so that one value is
    blanked first: otherwise bumping the version would itself look like a content
    change."""
    text = re.sub(
        r'"version"\s*:\s*"[^"]*"', '"version": ""', pack_file.read_text(encoding="utf-8")
    )
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def pack_version(pack_file: Path) -> ContentVersion | None:
    """A content pack's version (the `version` in its JSON) and its changelog
    (`<pack>.CHANGELOG.md` beside it), or None when the pack has no changelog yet."""
    changelog_path = pack_file.with_name(f"{pack_file.stem}.{CHANGELOG_FILE}")
    if not changelog_path.is_file():
        return None
    version = json.loads(pack_file.read_text(encoding="utf-8"))["version"]
    releases = parse_changelog(
        changelog_path.read_text(encoding="utf-8"), source=changelog_path.name
    )
    check_releases(releases, version, source=changelog_path.name)
    return ContentVersion(version=version, releases=releases)


def apply(course, content: ContentVersion | None) -> str | None:
    """Put a folder's version and changelog on a Course row (not saved). Returns the
    version the course had before when it changed, so the caller can audit the move;
    None when nothing changed (re-seeding the same version is a no-op)."""
    if content is None:
        return None
    old = course.content_version
    course.content_version = content.version
    course.changelog = content.changelog
    return old if old != content.version else None


def stamp(course, folder: Path) -> ContentVersion | None:
    """What every seed command calls before it saves a course: put the content folder's
    version and changelog on the course, and write an audit entry when the version
    moved, so the tenant's audit log shows when new content went live.

    Call it inside the seed's transaction, on a course that already has a primary key.
    Raises VersionError when the folder's version files are wrong; the seed turns that
    into a CommandError so bad version files never reach the database.
    """
    from apps.audit.models import record

    content = read(folder)
    old = apply(course, content)
    if content is not None and old is not None:
        record(
            action="learning.course.version",
            tenant=course.tenant,
            target=course,
            old=old,
            new=content.version,
            kind=bump_kind(old, content.version) if major_of(old) is not None else "first",
        )
    return content
