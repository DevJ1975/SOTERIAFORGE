"""Load the Forge Immersive demo for a tenant: the forklift pre-op lesson (lesson
format 2) published as a slide lesson, a classroom to run it in, and a Hazard Board.

    python manage.py seed_immersive_demo --tenant <id> --author <email>

The lesson is `data/immersive_demo/forklift-preop.lesson.json`, the same file as the
Rust and Swift test fixture (CI checks the copies match). Start a session on it from
the Mac presenter, or with `POST /api/engage/classrooms/<id>/sessions` and
`{"lessonId": "<lesson id>"}`.

Idempotent: matched by tenant + title. A changed lesson file is published as a new
version; an unchanged one is left alone. The course stays a draft: the lesson is for
live classes, not the catalog.
"""

import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts.models import Member
from apps.builder import deck as rules
from apps.builder.models import Deck, DeckVersion
from apps.engage import board
from apps.engage.models import Classroom, HazardBoard
from apps.learning.models import Course, Lesson, Module, PublishStatus
from apps.tenants import rls
from apps.tenants.models import Tenant

DATA = Path(settings.BASE_DIR) / "data" / "immersive_demo"
COURSE = "Forge Immersive demo"
MODULE = "Live classes"
LESSON = "Forklift pre-op walkaround"
ROOM = "Forge Immersive demo room"
BOARD = "Forklift Hazard Board"


class Command(BaseCommand):
    help = "Load the Forge Immersive demo lesson and classroom for a tenant."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", required=True)
        parser.add_argument(
            "--author", required=True, help="Email of a staff member in the tenant."
        )

    def handle(self, *args, tenant, author, **options):
        doc = json.loads((DATA / "forklift-preop.lesson.json").read_text())
        with transaction.atomic(), rls.bypass():
            try:
                tenant_obj = Tenant.objects.get(pk=tenant)
                member = Member.objects.get(tenant=tenant_obj, email__iexact=author)
            except (Tenant.DoesNotExist, Member.DoesNotExist) as err:
                raise CommandError(f"No tenant {tenant!r} with a member {author!r}.") from err
            course, _ = Course.objects.get_or_create(
                tenant=tenant_obj, title=COURSE, defaults={"status": PublishStatus.DRAFT}
            )
            module, _ = Module.objects.get_or_create(tenant=tenant_obj, course=course, title=MODULE)
            lesson, _ = Lesson.objects.get_or_create(
                tenant=tenant_obj,
                module=module,
                title=LESSON,
                defaults={"content_type": "slides", "order": 1},
            )
            deck, _ = Deck.objects.get_or_create(
                lesson=lesson,
                defaults={
                    "tenant": tenant_obj,
                    "draft": doc,
                    "format_version": doc["format"],
                    "updated_by": member,
                },
            )
            digest = rules.sha256(doc)
            if not (deck.published and deck.published.sha256 == digest):
                last = deck.versions.order_by("-number").first()
                version = DeckVersion.objects.create(
                    tenant=tenant_obj,
                    deck=deck,
                    number=(last.number + 1) if last else 1,
                    doc=doc,
                    format_version=doc["format"],
                    sha256=digest,
                    published_by=member,
                )
                deck.draft, deck.format_version, deck.published = doc, doc["format"], version
                deck.save(update_fields=["draft", "format_version", "published", "updated_at"])
            room, _ = Classroom.objects.get_or_create(
                tenant=tenant_obj, title=ROOM, defaults={"created_by": member}
            )
            categories = json.loads((DATA / "forklift.board.json").read_text())
            HazardBoard.objects.update_or_create(
                tenant=tenant_obj,
                title=BOARD,
                defaults={"categories": board.normalize(categories), "created_by": member},
            )
        self.stdout.write(
            f"Lesson {lesson.pk} (version {deck.published.number}) and classroom {room.pk} "
            f"are ready in {tenant}."
        )
