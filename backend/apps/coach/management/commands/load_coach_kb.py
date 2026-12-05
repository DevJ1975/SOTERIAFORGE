"""Load a folder of approved Markdown sources into a course's tutor knowledge base.

    python manage.py load_coach_kb --tenant <id> --course "<course title or id>" \\
        [--dir data/forklift_demo/kb] [--approved-by <email>] [--dry-run]

Each `.md` file becomes one tutor source for the course (general agent, course-wide).
An optional front-matter block sets how the source is cited:

    ---
    label: OSHA 29 CFR 1910.178(l) Operator training
    reference: https://www.osha.gov/...
    edition: retrieved 2026-12-05
    ---

Files are matched to sources by a stable id (tenant + course + file name), so running
it again replaces changed files and skips unchanged ones. It embeds with the configured
provider (COACH_PROVIDER), takes inference slots like the admin page, records the same
approval audit entry, and runs as the database owner. Only put learner-facing material
in the folder: everything in it is shown to learners as tutor sources.
"""

import uuid
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts.models import Member, Role
from apps.audit.models import record
from apps.coach.documents import content_hash, split_pages
from apps.coach.models import Chunk, Source
from apps.coach.provider import current, inference_slot
from apps.learning.models import Course
from apps.tenants import rls

DEFAULT_DIR = Path(settings.BASE_DIR) / "data" / "forklift_demo" / "kb"
NAMESPACE = uuid.UUID("5d6c8f0e-6a3b-4c1e-9a52-0f0b7f6c1a10")


def read_source(path: Path) -> tuple[dict, str]:
    """(front matter, body) of one Markdown file."""
    text = path.read_text(encoding="utf-8")
    meta: dict[str, str] = {}
    if text.startswith("---\n"):
        head, sep, body = text[4:].partition("\n---\n")
        if sep:
            for line in head.splitlines():
                key, colon, value = line.partition(":")
                if colon:
                    meta[key.strip()] = value.strip()
            text = body
    return meta, text.strip()


class Command(BaseCommand):
    help = "Load a folder of Markdown files into a course's tutor knowledge base."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", required=True, help="Tenant id (slug)")
        parser.add_argument("--course", required=True, help="Course id or exact title")
        parser.add_argument("--dir", default=str(DEFAULT_DIR), help="Folder of .md files")
        parser.add_argument("--approved-by", help="Email of the approving admin/instructor")
        parser.add_argument("--dry-run", action="store_true", help="List, change nothing.")

    def handle(self, *args, tenant, course, dir, approved_by, dry_run, **options):
        folder = Path(dir)
        files = sorted(folder.glob("*.md"))
        if not files:
            raise CommandError(f"No .md files in {folder}")
        with rls.bypass():
            target = Course.objects.filter(tenant_id=tenant).filter(title=course).first()
            if target is None:
                try:
                    target = Course.objects.filter(tenant_id=tenant, pk=uuid.UUID(course)).first()
                except ValueError:
                    target = None
            if target is None:
                raise CommandError(f"No course {course!r} in tenant {tenant!r}")
            staff = Member.objects.filter(
                tenant_id=tenant,
                role__in=[Role.TENANT_ADMIN, Role.INSTRUCTOR],
                status=Member.Status.ACTIVE,
            )
            approver = (staff.filter(email__iexact=approved_by) if approved_by else staff).first()
            if approver is None:
                raise CommandError("No active tenant admin or instructor to approve the sources")
            provider = None if dry_run else current()
            for path in files:
                meta, body = read_source(path)
                label = (meta.get("label") or path.stem)[:300]
                pages = [(None, body)]
                digest = content_hash(pages)
                parts = split_pages(pages)
                source_id = uuid.uuid5(NAMESPACE, f"{tenant}:{target.pk}:{path.name}")
                old = Source.objects.filter(pk=source_id).first()
                if (
                    old
                    and old.content_hash == digest
                    and old.embedding_digest == settings.COACH_EMBED_DIGEST
                    and old.title == label
                ):
                    self.stdout.write(f"unchanged {path.name}")
                    continue
                if dry_run:
                    self.stdout.write(f"would load {path.name}: {label} ({len(parts)} chunks)")
                    continue
                with inference_slot(require_enabled=False):
                    provider.verify_models()
                    vectors = []
                    for start in range(0, len(parts), 16):
                        vectors.extend(provider.embed([t for _, t in parts[start : start + 16]]))
                with transaction.atomic():
                    source, _ = Source.objects.update_or_create(
                        pk=source_id,
                        tenant_id=tenant,
                        defaults={
                            "course": target,
                            "module": None,
                            "title": label,
                            "content_hash": digest,
                            "embedding_digest": settings.COACH_EMBED_DIGEST,
                            "approved_by": approver,
                            "agent": "general",
                            "reference_url": meta.get("reference", "")[:2048],
                            "edition": meta.get("edition", "")[:200],
                        },
                    )
                    source.chunks.all().delete()
                    Chunk.objects.bulk_create(
                        Chunk(
                            tenant_id=tenant,
                            source=source,
                            ordinal=i,
                            page=page,
                            text=text,
                            embedding=vector,
                        )
                        for i, ((page, text), vector) in enumerate(zip(parts, vectors, strict=True))
                    )
                    record(
                        action="coach.source.approved",
                        actor=approver,
                        tenant=target.tenant,
                        target=source,
                        chunks=len(parts),
                        content_hash=digest,
                        agent=source.agent,
                        reference_url=source.reference_url,
                        edition=source.edition,
                    )
                self.stdout.write(f"loaded {path.name}: {label} ({len(parts)} chunks)")
