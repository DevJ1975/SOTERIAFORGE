"""Course content versions: the changelog parser, the version files in the repository,
and what a learner's record keeps (docs/course-versioning.md).

The repository checks are the guard rail: change a course's content without bumping its
version and adding a changelog entry, and `test_every_unit_matches_its_lock` fails with
the command that fixes it.
"""

import importlib.util
import json
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from apps.accounts.models import Role
from apps.learning import versioning
from apps.learning.models import CompletionRecord, Enrollment, IssuedCertificate
from apps.learning.progress import complete_lesson, start_new_cycle
from apps.reports import certificates as certificate_pdf
from apps.tenants import rls
from conftest import client_for, make_member, sign_in
from tests.content import build_course

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "content" / "version.py"


def load_script():
    """scripts/content/version.py, imported once, so the test finds units exactly the way
    the bump tool does."""
    spec = importlib.util.spec_from_file_location("content_version", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


tool = load_script()
FIX = "Run `python scripts/content/version.py bump <folder> <major|minor|patch> -m '...'`."

SAMPLE = """# Changelog: Test lesson

Intro text the parser skips.

## [1.1.0] - 2026-12-15

<!-- PR 999: never shown -->

### Added

- Lesson 2: a new hunt.

### Changed

- Lesson 1: the eyewash comes first,
  then the SDS.

## [1.0.1] - 2026-12-12

### Fixed

- A typo.

## [1.0.0] - 2026-12-11

### Added

- First version.
"""


# The changelog format --------------------------------------------------------------------


def test_a_changelog_reads_newest_first_with_kinds():
    releases = versioning.parse_changelog(SAMPLE)
    assert [r.version for r in releases] == ["1.1.0", "1.0.1", "1.0.0"]
    assert [r.kind for r in releases] == ["minor", "patch", "major"]
    newest = releases[0].as_json()
    assert newest["date"] == "2026-12-15"
    assert newest["changes"] == [
        {"section": "Added", "items": ["Lesson 2: a new hunt."]},
        {"section": "Changed", "items": ["Lesson 1: the eyewash comes first, then the SDS."]},
    ]
    assert "PR 999" not in json.dumps([r.as_json() for r in releases])


@pytest.mark.parametrize(
    "text, message",
    [
        ("## 1.0 - 2026-12-11\n### Added\n- x\n", "version heading"),
        ("## [1.0.0] - 2026-12-11\n### Improved\n- x\n", "isn't a changelog section"),
        ("## [1.0.0] - 2026-12-11\n- x\n", "under a heading"),
        ("## [1.0.0] - 2026-12-11\n### Added\nplain text\n", "'- ' bullet"),
    ],
)
def test_a_badly_written_changelog_says_what_is_wrong(text, message):
    with pytest.raises(versioning.VersionError, match=message):
        versioning.parse_changelog(text)


def test_releases_must_match_the_version_and_go_up():
    releases = versioning.parse_changelog(SAMPLE)
    versioning.check_releases(releases, "1.1.0", source="x")
    with pytest.raises(versioning.VersionError, match="VERSION says 1.2.0"):
        versioning.check_releases(releases, "1.2.0", source="x")
    backwards = versioning.parse_changelog(
        "## [1.0.0] - 2026-12-12\n### Added\n- a\n## [1.0.1] - 2026-12-11\n### Added\n- b\n"
    )
    with pytest.raises(versioning.VersionError, match="listed above"):
        versioning.check_releases(backwards, "1.0.0", source="x")


def test_retraining_is_due_only_after_a_released_major_change():
    assert versioning.retraining_due("1.4.2", "2.0.0")
    assert not versioning.retraining_due("2.0.0", "2.3.1")  # minor and patch: no
    assert not versioning.retraining_due("0.3.0", "0.9.0")  # drafts never ask
    assert versioning.retraining_due("0.9.0", "1.0.0")  # the first signed-off release
    assert not versioning.retraining_due("", "2.0.0")  # finished before versions: unknown


def test_the_fingerprint_follows_content_not_the_changelog(tmp_path):
    folder = tmp_path / "lesson"
    (folder / "media").mkdir(parents=True)
    (folder / "course.json").write_text('{"version": "0.1.0"}')
    (folder / "media" / "a.jpg").write_bytes(b"picture")
    (folder / "CHANGELOG.md").write_text("## [0.1.0] - 2026-12-11\n### Added\n- First.\n")
    before = versioning.fingerprint(folder)
    (folder / "CHANGELOG.md").write_text("## [0.1.0] - 2026-12-11\n### Added\n- Reworded.\n")
    (folder / "README.md").write_text("notes")
    (folder / "build.py").write_text("print()")
    assert versioning.fingerprint(folder) == before
    (folder / "media" / "a.jpg").write_bytes(b"new picture")
    assert versioning.fingerprint(folder) != before
    # A nested folder with its own changelog (a final exam) is versioned on its own.
    exam = folder / "final_exam"
    exam.mkdir()
    (exam / "course.json").write_text("{}")
    (exam / "CHANGELOG.md").write_text("")
    after = versioning.fingerprint(folder)
    (exam / "course.json").write_text('{"changed": true}')
    assert versioning.fingerprint(folder) == after


def test_a_version_in_two_places_is_refused(tmp_path):
    (tmp_path / "course.json").write_text('{"version": "0.1.0"}')
    (tmp_path / "VERSION").write_text("0.1.0\n")
    with pytest.raises(versioning.VersionError, match="both VERSION and course.json"):
        versioning.folder_version(tmp_path)


# The content in this repository ----------------------------------------------------------


def course_folders() -> list[Path]:
    return sorted(p.parent for p in (REPO / "backend" / "data").rglob("course.json"))


def test_every_course_folder_has_a_changelog():
    missing = [
        p.relative_to(REPO).as_posix() for p in course_folders() if not versioning.is_unit(p)
    ]
    assert not missing, (
        "These course folders have no CHANGELOG.md. Add one with a first entry and run "
        "`python scripts/content/version.py lock`: " + ", ".join(missing)
    )


@pytest.mark.parametrize("key", sorted(tool.units()))
def test_every_unit_reads_cleanly(key):
    unit = tool.units()[key]
    content = versioning.read(unit) if unit.is_dir() else versioning.pack_version(unit)
    assert content is not None and content.changelog


@pytest.mark.parametrize("key", sorted(tool.units()))
def test_every_unit_matches_its_lock(key):
    """Content changed without a version bump, or a bump without `lock`, fails here."""
    unit = tool.units()[key]
    locked = tool.read_lock().get(key)
    assert locked is not None, f"{key} is new. Run `python scripts/content/version.py lock`."
    version = tool.version_of(unit)
    if locked["version"] == version:
        assert locked["fingerprint"] == tool.fingerprint_of(unit), (
            f"{key} changed but is still version {version}. Bump it and say what changed "
            f"in its changelog. {FIX}"
        )
    else:
        pytest.fail(
            f"{key} moved from {locked['version']} to {version}. "
            "Run `python scripts/content/version.py lock` to record it."
        )


def test_the_lock_has_no_leftover_units():
    gone = set(tool.read_lock()) - set(tool.units())
    assert not gone, f"Removed or renamed: {sorted(gone)}. Run `version.py lock`."


@pytest.mark.parametrize("folder", course_folders(), ids=lambda p: p.name)
def test_drafts_stay_0x_and_signed_off_content_is_1_or_more(folder):
    """The version tells an admin whether the content has been signed off: 0.x while the
    review is a draft, 1.0.0 or later once a qualified reviewer approves it."""
    data = json.loads((folder / "course.json").read_text(encoding="utf-8"))
    status = (data.get("review") or {}).get("status")
    if status is None or not versioning.is_unit(folder):
        return
    major = versioning.parse_version(versioning.folder_version(folder))[0]
    if status == "approved":
        assert major >= 1, f"{folder.name} is signed off: release it as 1.0.0."
    else:
        assert major == 0, f"{folder.name} is still a {status}: keep it at 0.x."


# What a learner's record keeps ----------------------------------------------------------

CHANGELOG = versioning.parse_changelog(
    "## [2.0.0] - 2026-12-15\n### Changed\n- Lesson 6: eyewash first.\n"
    "## [1.0.0] - 2026-12-11\n### Added\n- First version.\n"
)


@pytest.fixture
def versioned(lakewood):
    admin = make_member(lakewood, "admin", Role.TENANT_ADMIN, display_name="Dana Admin")
    content = build_course(lakewood, admin)
    content.course.content_version = "1.0.0"
    content.course.changelog = [r.as_json() for r in CHANGELOG[1:]]
    content.course.save()
    content.admin = admin
    return content


def finish(content, member):
    enrollment = Enrollment.objects.create(
        tenant=content.course.tenant, course=content.course, member=member
    )
    for lesson in (content.video, content.checked, content.exam):
        complete_lesson(enrollment, lesson, score=100)
    enrollment.refresh_from_db()
    return enrollment


@pytest.mark.django_db
def test_a_finished_pass_keeps_the_version_it_was_trained_on(versioned, lakewood):
    ada = make_member(lakewood, "ada", display_name="Ada Lovelace")
    rls.set_tenant(lakewood.pk)
    enrollment = finish(versioned, ada)
    assert enrollment.completed_version == "1.0.0"
    cert = IssuedCertificate.objects.get(enrollment=enrollment)
    assert cert.course_version == "1.0.0"
    # The printed certificate says so in its small print.
    entry = certificate_pdf.entry(enrollment, cert)
    assert entry["verify"].startswith("Course version 1.0.0.")

    # The course moves on; the record doesn't.
    versioned.course.content_version = "2.0.0"
    versioned.course.save()
    enrollment.refresh_from_db()
    assert enrollment.completed_version == "1.0.0"

    # A refresher archives the old pass with its version and clears it for the next.
    start_new_cycle(enrollment)
    archived = CompletionRecord.objects.get(enrollment=enrollment)
    assert archived.course_version == "1.0.0"
    enrollment.refresh_from_db()
    assert enrollment.completed_version == ""


@pytest.mark.django_db
def test_xapi_statements_carry_the_course_version(versioned, lakewood, settings):
    from apps.standards.models import Statement

    settings.XAPI_RECORDING_ENABLED = True
    ben = make_member(lakewood, "ben")
    rls.set_tenant(lakewood.pk)
    finish(versioned, ben)
    key = "https://soteriaforge.com/xapi/extensions/course-version"
    statements = Statement.objects.filter(tenant=lakewood)
    assert statements.exists()
    assert {s.payload["context"]["extensions"].get(key) for s in statements} == {"1.0.0"}


@pytest.mark.django_db
def test_the_public_check_shows_the_version(versioned, lakewood):
    ada = make_member(lakewood, "ada", display_name="Ada Lovelace")
    rls.set_tenant(lakewood.pk)
    cert = IssuedCertificate.objects.get(enrollment=finish(versioned, ada))
    rls.set_bypass(True)
    body = client_for(None).get(f"/api/public/certificates/{cert.code}").json()
    assert body["courseVersion"] == "1.0.0"


@pytest.mark.django_db
def test_admins_see_versions_and_reopen_passes_after_a_major_change(versioned, lakewood):
    ada = make_member(lakewood, "ada", display_name="Ada Lovelace")
    ben = make_member(lakewood, "ben", display_name="Ben Okafor")
    rls.set_tenant(lakewood.pk)
    old = finish(versioned, ada)
    # A pass finished before versions were recorded can't be judged, so it isn't listed.
    Enrollment.objects.create(
        tenant=lakewood,
        course=versioned.course,
        member=ben,
        completed_at=datetime(2026, 1, 1, tzinfo=UTC),
        progress_pct=100,
    )
    versioned.course.content_version = "2.0.0"
    versioned.course.changelog = [r.as_json() for r in CHANGELOG]
    versioned.course.save()
    rls.set_bypass(True)

    admin = client_for(sign_in("admin"), "lakewood")
    url = f"/api/courses/{versioned.course.pk}"
    body = admin.get(f"{url}/versions").json()
    assert body["version"] == "2.0.0"
    assert body["changelog"][0]["kind"] == "major"
    assert body["completions"] == [
        {"version": "1.0.0", "learners": 1},
        {"version": "", "learners": 1},
    ]
    assert [r["name"] for r in body["retrainingDue"]] == ["Ada Lovelace"]

    # Learners see the version and the changelog on the course page, but not who's due.
    learner = client_for(sign_in("ada"), "lakewood")
    page = learner.get(url).json()
    assert page["version"] == "2.0.0" and page["changelog"][0]["version"] == "2.0.0"
    assert learner.get(f"{url}/versions").status_code == 403

    stranger = str(Enrollment.objects.get(member=ben).pk)
    result = admin.post(
        f"{url}/retrain",
        {"enrollmentIds": [str(old.pk), stranger], "dueOn": date(2026, 12, 31).isoformat()},
        format="json",
    ).json()
    assert result == {"reopened": 1, "skipped": 1}
    old.refresh_from_db()
    assert old.completed_at is None and old.cycle == 2 and old.due_at.date() == date(2026, 12, 31)
    archived = CompletionRecord.objects.get(enrollment=old)
    assert archived.reason == "content-update" and archived.course_version == "1.0.0"


@pytest.mark.django_db
def test_stamp_records_a_version_move_once(versioned, lakewood, tmp_path):
    from apps.audit.models import AuditEntry

    (tmp_path / "course.json").write_text('{"version": "2.0.0"}')
    (tmp_path / "CHANGELOG.md").write_text(
        "## [2.0.0] - 2026-12-15\n### Changed\n- Lesson 6: eyewash first.\n"
        "## [1.0.0] - 2026-12-11\n### Added\n- First version.\n"
    )
    course = versioned.course
    versioning.stamp(course, tmp_path)
    course.save()
    assert course.content_version == "2.0.0" and course.changelog[0]["kind"] == "major"
    # Seeding the same version again is a no-op: no second audit entry.
    versioning.stamp(course, tmp_path)
    entries = AuditEntry.objects.filter(action="learning.course.version", target_id=course.pk)
    assert entries.count() == 1
    assert entries.get().details == {"old": "1.0.0", "new": "2.0.0", "kind": "major"}
