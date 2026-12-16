"""Put a tenant's courses into the standard folders on the learner's Courses page.

    python manage.py seed_course_folders --tenant <id>
    python manage.py seed_course_folders --all-tenants

The folders (Forklift Operator, Forge Manufacturing, Hazard Communication, Warehouse
Safety), their order, "before you start" notes and preview videos come from
backend/data/library/folders/.
Courses are found by title, the same way the course loaders find them, so it works on
any tenant whatever its courses' ids are. A tenant without a folder's courses just
doesn't get that folder.

Safe to run again, and the course loaders run it for you at the end (`file_courses`),
so a course loaded later lands in its folder. Each run rebuilds the standard folders'
course lists from the titles; a course someone put in a different folder by hand stays
where it is. Nothing about the courses themselves changes: enrollments, progress,
certificates and assignments don't know folders exist.
"""

import json
import re
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.learning.models import Course, CourseFolder, CourseFolderEntry, PublishStatus
from apps.standards.storage import StorageUnavailable
from apps.tenants import rls
from apps.tenants.models import Tenant

from .seed_forklift_demo import store_asset

FOLDERS = Path(settings.BASE_DIR) / "data" / "library" / "folders"
ASSET_PREFIX = "folders/"  # filename prefix of the trailer assets, to find them again


def natural_key(title: str) -> list:
    """Sort key that reads numbers as numbers: "Lesson 2" before "Lesson 10"."""
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", title)]


def load_spec(root: Path = FOLDERS) -> list[dict]:
    try:
        return json.loads((root / "folders.json").read_text(encoding="utf-8"))["folders"]
    except FileNotFoundError as err:
        raise CommandError(f"Missing {root / 'folders.json'}.") from err


def plan(spec: list[dict], courses: list[Course]) -> dict[str, list[tuple[Course, str]]]:
    """Which courses go in which folder, in order: {slug: [(course, note), ...]}.

    Two passes so an exact title always wins over a prefix: "Hazard Communication:
    California" goes to HazCom by name even if another folder had a broader prefix.
    Archived courses are left out; drafts are filed (learners don't see them until
    they are published, and authors can check the folder before that).
    """
    live = [c for c in courses if c.status != PublishStatus.ARCHIVED]
    by_title = {c.title: c for c in live}
    taken: set = set()
    picks: dict[str, list[tuple[Course, str]]] = {f["slug"]: [] for f in spec}

    # Pass 1: exact titles. Remember where each sits so prefix matches can slot in.
    exact: dict[str, dict[int, tuple[Course, str]]] = {f["slug"]: {} for f in spec}
    for folder in spec:
        for index, rule in enumerate(folder["courses"]):
            course = by_title.get(rule.get("title", ""))
            if course and course.pk not in taken:
                exact[folder["slug"]][index] = (course, rule.get("note", ""))
                taken.add(course.pk)

    # Pass 2: walk each folder's rules in order, adding prefix matches where they sit.
    for folder in spec:
        out = picks[folder["slug"]]
        for index, rule in enumerate(folder["courses"]):
            if index in exact[folder["slug"]]:
                out.append(exact[folder["slug"]][index])
            prefix = rule.get("titlePrefix")
            if not prefix:
                continue
            matches = sorted(
                (c for c in live if c.title.startswith(prefix) and c.pk not in taken),
                key=lambda c: natural_key(c.title),
            )
            for course in matches:
                out.append((course, rule.get("note", "")))
                taken.add(course.pk)
    return picks


def file_courses(tenant: Tenant, stdout=None, root: Path = FOLDERS) -> dict[str, int]:
    """Create or refresh the standard folders for `tenant`. Returns {slug: course count}."""
    spec = load_spec(root)
    counts: dict[str, int] = {}
    # Work out which folders will have courses before touching storage: an empty
    # folder is hidden from learners, so there is no point uploading its trailer.
    with rls.bypass():
        wanted = {
            slug
            for slug, picked in plan(spec, list(Course.objects.filter(tenant=tenant))).items()
            if picked
        }
    # Files go to the bucket first (slow, and not something to hold a transaction for).
    # store_asset reuses the asset when the same file is already stored, so re-runs are
    # quick and don't pile up copies.
    media: dict[str, tuple[str, str] | None] = {}
    with rls.bypass():
        for f in spec:
            if f["slug"] not in wanted:
                continue
            try:
                media[f["slug"]] = (
                    _media_ref(tenant, root, f.get("trailer")),
                    _media_ref(tenant, root, f.get("poster")),
                )
            except StorageUnavailable:
                # No bucket (a dev box or a test run): file the courses anyway and keep
                # whatever preview the folder already had. The folder card falls back to
                # its plain look without a preview.
                media[f["slug"]] = None
                if stdout:
                    stdout.write(
                        f"Course folders: storage unavailable, {f['slug']} preview not uploaded"
                    )
    with transaction.atomic(), rls.bypass():
        courses = list(Course.objects.filter(tenant=tenant))
        picks = plan(spec, courses)
        # Courses already in a folder that isn't one of ours were placed by hand: keep them.
        ours = {f["slug"] for f in spec}
        placed_elsewhere = set(
            CourseFolderEntry.objects.filter(tenant=tenant)
            .exclude(folder__slug__in=ours)
            .values_list("course_id", flat=True)
        )
        for order, folder_spec in enumerate(spec, start=1):
            chosen = [(c, n) for c, n in picks[folder_spec["slug"]] if c.pk not in placed_elsewhere]
            folder = CourseFolder.objects.filter(tenant=tenant, slug=folder_spec["slug"]).first()
            if not chosen:
                # Nothing to show; an existing folder is emptied, which hides it for learners.
                if folder:
                    folder.entries.all().delete()
                counts[folder_spec["slug"]] = 0
                continue
            folder = folder or CourseFolder(tenant=tenant, slug=folder_spec["slug"])
            folder.title = folder_spec["title"]
            folder.summary = folder_spec.get("summary", "")
            folder.intro = folder_spec.get("intro", "")
            folder.order = order
            if media.get(folder_spec["slug"]) is not None:
                folder.trailer_ref, folder.poster_ref = media[folder_spec["slug"]]
            folder.save()
            folder.entries.all().delete()
            CourseFolderEntry.objects.bulk_create(
                CourseFolderEntry(tenant=tenant, folder=folder, course=c, order=i, note=note)
                for i, (c, note) in enumerate(chosen, start=1)
            )
            counts[folder_spec["slug"]] = len(chosen)
    if stdout is not None:
        summary = ", ".join(f"{slug} {n}" for slug, n in counts.items())
        stdout.write(f"Course folders for {tenant.pk}: {summary}")
    return counts


def _media_ref(tenant: Tenant, root: Path, name: str | None) -> str:
    """The trailer or poster as a tenant asset ref; "" when the file isn't there."""
    if not name:
        return ""
    path = root / name
    if not path.is_file():
        return ""
    return store_asset(tenant, path, prefix=ASSET_PREFIX).ref


class Command(BaseCommand):
    help = (
        "Put a tenant's courses into the standard learner folders "
        "(Forklift, Forge Manufacturing, Hazard Communication, Warehouse Safety)."
    )

    def add_arguments(self, parser):
        group = parser.add_mutually_exclusive_group(required=True)
        group.add_argument("--tenant", help="Tenant id (slug)")
        group.add_argument("--all-tenants", action="store_true", help="Every tenant")

    def handle(self, *args, tenant=None, all_tenants=False, **options):
        with rls.bypass():
            if all_tenants:
                tenants = list(Tenant.objects.all())
            else:
                found = Tenant.objects.filter(pk=tenant).first()
                if found is None:
                    raise CommandError(f"No tenant '{tenant}'.")
                tenants = [found]
        for t in tenants:
            file_courses(t, self.stdout)
