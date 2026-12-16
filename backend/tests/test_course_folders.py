"""Course folders: the learner's Courses page groups Forklift, Forge Manufacturing and
HazCom courses into folders, each with a preview video and its courses in order."""

import json
import shutil
from io import StringIO
from pathlib import Path
from uuid import UUID

import pytest
from django.conf import settings as django_settings
from django.core.management import call_command
from django.db import connection

from apps.accounts.models import Role
from apps.assets.models import Asset
from apps.learning.models import (
    Course,
    CourseFolder,
    CourseFolderEntry,
    Enrollment,
    Lesson,
    Module,
    PublishStatus,
)
from apps.standards.management.commands.seed_course_folders import (
    file_courses,
    natural_key,
    plan,
)
from conftest import client_for, make_member, sign_in

pytestmark = pytest.mark.django_db

SPEC = Path(django_settings.BASE_DIR) / "data" / "library" / "folders"
MFG = "Forge Manufacturing · Lesson {n}: Topic {n}"


def course(tenant, title, status=PublishStatus.PUBLISHED, minutes=()):
    c = Course.objects.create(tenant=tenant, title=title, status=status)
    if minutes:
        module = Module.objects.create(tenant=tenant, course=c, title="M", order=1)
        for i, m in enumerate(minutes, start=1):
            Lesson.objects.create(
                tenant=tenant,
                module=module,
                title=f"L{i}",
                order=i,
                content_type="video",
                estimated_minutes=m,
            )
    return c


@pytest.fixture
def catalog(lakewood):
    """Lakewood's courses as the loaders name them, a few out of title order."""
    titles = [MFG.format(n=n) for n in (10, 2, 1, 14)] + [
        "Forge Manufacturing · Final Exam",
        "Forklift Operator: Warehouse",
        "Forklift Operator: Demo",
        "Hazard Communication: California",
        "Hazard Communication: Your Right to Know",
        "Workplace Violence Prevention: California",
        "AI Cyber Defender",  # in no folder: stays a plain card
    ]
    made = {t: course(lakewood, t) for t in titles}
    # The two California-only courses carry the region tag the loaders give them.
    for title in ("Hazard Communication: California", "Workplace Violence Prevention: California"):
        made[title].tags = ["california", "region:CA"]
        made[title].save(update_fields=["tags"])
    made["draft"] = course(lakewood, "Forklift Operator: Yard and Rail", PublishStatus.DRAFT)
    made["old"] = course(lakewood, MFG.format(n=3), PublishStatus.ARCHIVED)
    return made


@pytest.fixture
def media(tmp_path, settings):
    """The real folders.json with small stand-in trailer and poster files."""
    settings.DEBUG = True
    settings.STANDARDS_LOCAL_ROOT = str(tmp_path / "bucket")
    root = tmp_path / "folders"
    (root / "media").mkdir(parents=True)
    shutil.copy(SPEC / "folders.json", root / "folders.json")
    for spec in json.loads((root / "folders.json").read_text())["folders"]:
        (root / spec["trailer"]).write_bytes(b"\x00\x00\x00\x18ftypmp42 " + spec["slug"].encode())
        (root / spec["poster"]).write_bytes(b"\xff\xd8\xff\xe0 " + spec["slug"].encode())
    return root


def titles(slug):
    folder = CourseFolder.objects.get(slug=slug)
    return [e.course.title for e in folder.entries.select_related("course")]


def test_natural_order_puts_lesson_2_before_lesson_10():
    names = [MFG.format(n=n) for n in (10, 2, 1)]
    assert sorted(names, key=natural_key) == [MFG.format(n=n) for n in (1, 2, 10)]


def test_the_seed_files_each_course_in_teaching_order(lakewood, catalog, media):
    counts = file_courses(lakewood, root=media)

    assert counts == {
        "forklift": 3,
        "forge-manufacturing": 5,
        "hazcom": 2,
        "workplace-violence": 1,
    }
    assert titles("forge-manufacturing") == [
        MFG.format(n=1),
        MFG.format(n=2),
        MFG.format(n=10),
        MFG.format(n=14),
        "Forge Manufacturing · Final Exam",
    ]
    # Exact titles come in the listed order, whatever order the courses were made in.
    assert titles("forklift") == [
        "Forklift Operator: Demo",
        "Forklift Operator: Warehouse",
        "Forklift Operator: Yard and Rail",  # drafts are filed; learners don't see them
    ]
    assert titles("hazcom") == [
        "Hazard Communication: Your Right to Know",
        "Hazard Communication: California",
    ]
    notes = dict(
        CourseFolderEntry.objects.filter(folder__slug="hazcom").values_list("course__title", "note")
    )
    assert notes["Hazard Communication: California"] == "California sites"
    # The archived lesson and the unrelated course are in no folder.
    assert not CourseFolderEntry.objects.filter(course=catalog["old"]).exists()
    assert not CourseFolderEntry.objects.filter(course=catalog["AI Cyber Defender"]).exists()
    # Trailers are stored as the tenant's own video assets.
    folder = CourseFolder.objects.get(slug="forklift")
    trailer = Asset.objects.get(pk=folder.trailer_ref.removeprefix("asset:"))
    assert trailer.content_type == "video/mp4"
    assert trailer.tenant_id == lakewood.pk


def test_running_it_again_changes_nothing_and_keeps_hand_placed_courses(lakewood, catalog, media):
    file_courses(lakewood, root=media)
    # Someone moved the California add-on into a folder of their own.
    mine = CourseFolder.objects.create(tenant=lakewood, slug="ca-sites", title="CA sites")
    entry = CourseFolderEntry.objects.get(course=catalog["Hazard Communication: California"])
    entry.folder = mine
    entry.save()
    assets = Asset.objects.count()

    file_courses(lakewood, root=media)

    assert titles("hazcom") == ["Hazard Communication: Your Right to Know"]
    assert titles("ca-sites") == ["Hazard Communication: California"]
    assert CourseFolder.objects.filter(tenant=lakewood).count() == 5
    assert Asset.objects.count() == assets  # the same trailer files are reused


def test_exact_titles_win_over_another_folders_prefix(lakewood):
    spec = [
        {"slug": "broad", "courses": [{"titlePrefix": "Hazard", "note": ""}]},
        {"slug": "exact", "courses": [{"title": "Hazard Communication: California"}]},
    ]
    ca = course(lakewood, "Hazard Communication: California")
    other = course(lakewood, "Hazard Recognition")
    picks = plan(spec, [ca, other])
    assert [c for c, _ in picks["broad"]] == [other]
    assert [c for c, _ in picks["exact"]] == [ca]


def test_the_command_runs_for_a_tenant(lakewood, catalog, media, monkeypatch):
    from apps.standards.management.commands import seed_course_folders as cmd

    monkeypatch.setattr(cmd, "FOLDERS", media)
    out = StringIO()
    call_command("seed_course_folders", tenant="lakewood", stdout=out)
    assert "forge-manufacturing 5" in out.getvalue()


# --- API ---------------------------------------------------------------------


def test_learners_get_folders_with_only_the_courses_they_can_open(lakewood, catalog, media):
    make_member(lakewood, "learner")
    first = MFG.format(n=1)
    catalog[first].delete()
    catalog[first] = course(lakewood, first, minutes=(10, 15, None))
    file_courses(lakewood, root=media)

    body = client_for(sign_in("learner")).get("/api/course-folders").json()

    assert [f["slug"] for f in body] == [
        "forklift",
        "forge-manufacturing",
        "hazcom",
        "workplace-violence",
    ]
    forklift = body[0]
    assert forklift["title"] == "Forklift Operator"
    assert forklift["trailerKind"] == "video"
    assert forklift["posterRef"].startswith("asset:")
    assert "do not certify" in forklift["intro"]
    # The draft Yard and Rail course is hidden from learners.
    assert [c["courseId"] for c in forklift["courses"]] == [
        str(catalog["Forklift Operator: Demo"].pk),
        str(catalog["Forklift Operator: Warehouse"].pk),
    ]
    mfg = body[1]["courses"]
    assert mfg[0] == {"courseId": str(catalog[first].pk), "note": "Start here", "minutes": 25}
    assert mfg[1]["minutes"] is None


def test_authors_also_see_drafts_and_empty_folders_are_hidden(lakewood, catalog, media):
    make_member(lakewood, "teacher", Role.INSTRUCTOR)
    make_member(lakewood, "learner")
    file_courses(lakewood, root=media)
    hazcom = Course.objects.filter(title__startswith="Hazard Communication")
    hazcom.update(status=PublishStatus.DRAFT)

    learner = client_for(sign_in("learner")).get("/api/course-folders").json()
    teacher = client_for(sign_in("teacher")).get("/api/course-folders").json()

    assert "hazcom" not in [f["slug"] for f in learner]
    assert "hazcom" in [f["slug"] for f in teacher]
    forklift = next(f for f in teacher if f["slug"] == "forklift")
    assert len(forklift["courses"]) == 3


# --- California-only courses (site profile state) ------------------------------

CA_ONLY = {"Hazard Communication: California", "Workplace Violence Prevention: California"}


def folder_titles(body) -> set[str]:
    names = dict(Course.objects.values_list("pk", "title"))
    return {names[UUID(c["courseId"])] for f in body for c in f["courses"]}


def set_state(tenant, state):
    tenant.site_profile = {"site_state": state} if state else {}
    tenant.save(update_fields=["site_profile"])


@pytest.mark.parametrize("state", ["CA", ""])
def test_california_courses_show_in_california_or_when_no_state_is_set(
    lakewood, catalog, media, state
):
    set_state(lakewood, state)
    make_member(lakewood, "learner")
    file_courses(lakewood, root=media)
    learner = client_for(sign_in("learner"))

    assert folder_titles(learner.get("/api/course-folders").json()) >= CA_ONLY
    assert {c["title"] for c in learner.get("/api/courses").json()} >= CA_ONLY


def test_another_states_learners_dont_see_california_courses(lakewood, catalog, media):
    set_state(lakewood, "NV")
    make_member(lakewood, "learner")
    make_member(lakewood, "teacher", Role.INSTRUCTOR)
    file_courses(lakewood, root=media)
    learner = client_for(sign_in("learner"))

    body = learner.get("/api/course-folders").json()
    assert not CA_ONLY & folder_titles(body)
    # The folder that only held the California course drops out instead of showing empty.
    assert "workplace-violence" not in [f["slug"] for f in body]
    assert not CA_ONLY & {c["title"] for c in learner.get("/api/courses").json()}
    # Authors still see them, so an admin can assign them to the few who need them.
    teacher = client_for(sign_in("teacher")).get("/api/courses").json()
    assert {c["title"] for c in teacher} >= CA_ONLY


def test_an_assigned_learner_keeps_a_california_course_elsewhere(lakewood, catalog, media):
    set_state(lakewood, "NV")
    member = make_member(lakewood, "learner")
    file_courses(lakewood, root=media)
    wvp = catalog["Workplace Violence Prevention: California"]
    Enrollment.objects.create(tenant=lakewood, course=wvp, member=member)

    learner = client_for(sign_in("learner"))
    assert wvp.title in folder_titles(learner.get("/api/course-folders").json())
    assert wvp.title in {c["title"] for c in learner.get("/api/courses").json()}
    assert "Hazard Communication: California" not in {
        c["title"] for c in learner.get("/api/courses").json()
    }


def test_another_tenants_folders_never_show(lakewood, acme, catalog, media):
    file_courses(lakewood, root=media)
    make_member(acme, "outsider")
    assert client_for(sign_in("outsider")).get("/api/course-folders").json() == []


def test_folder_tables_have_row_level_security():
    with connection.cursor() as cur:
        for table in ("learning_coursefolder", "learning_coursefolderentry"):
            cur.execute(
                "SELECT relrowsecurity, relforcerowsecurity FROM pg_class WHERE relname = %s",
                [table],
            )
            assert cur.fetchone() == (True, True), table


def test_deleting_a_course_just_takes_it_out_of_its_folder(lakewood, catalog, media):
    file_courses(lakewood, root=media)
    catalog["Forklift Operator: Demo"].delete()
    assert titles("forklift") == [
        "Forklift Operator: Warehouse",
        "Forklift Operator: Yard and Rail",
    ]
