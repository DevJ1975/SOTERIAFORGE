"""Re-embed approved tutor sources with the current embedding model.

Search only matches sources embedded with the configured model (`COACH_EMBED_DIGEST`),
so after changing COACH_PROVIDER or the embedding model, existing sources stop being
found until this runs. It reuses each source's stored chunk text, so nobody has to
re-upload anything. Sources already on the current model are skipped. Covers every
tenant (`--tenant` narrows it) and runs as the database owner.
"""

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.coach.models import Chunk, Source
from apps.coach.provider import current, inference_slot
from apps.tenants import rls


class Command(BaseCommand):
    help = "Re-embed tutor sources that were embedded with a different model."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", help="Only this tenant id.")
        parser.add_argument("--dry-run", action="store_true", help="List, change nothing.")

    def handle(self, *args, tenant=None, dry_run=False, **options):
        digest = settings.COACH_EMBED_DIGEST
        with rls.bypass():
            stale = Source.objects.exclude(embedding_digest=digest).order_by("tenant_id", "pk")
            if tenant:
                stale = stale.filter(tenant_id=tenant)
            stale = list(stale)
            if dry_run or not stale:
                for source in stale:
                    self.stdout.write(
                        f"would re-embed {source.tenant_id} {source.pk} {source.title}"
                    )
                self.stdout.write(f"{len(stale)} sources to re-embed")
                return
            provider = current()
            done = 0
            for source in stale:
                with inference_slot(require_enabled=False):
                    provider.verify_models()
                    chunks = list(source.chunks.order_by("ordinal"))
                    vectors = []
                    for start in range(0, len(chunks), 16):
                        vectors.extend(provider.embed([c.text for c in chunks[start : start + 16]]))
                for chunk, vector in zip(chunks, vectors, strict=True):
                    chunk.embedding = vector
                with transaction.atomic():
                    Chunk.objects.bulk_update(chunks, ["embedding"])
                    Source.objects.filter(pk=source.pk).update(embedding_digest=digest)
                done += 1
                self.stdout.write(
                    f"re-embedded {source.tenant_id} {source.pk} ({len(chunks)} chunks)"
                )
        self.stdout.write(f"Re-embedded {done} sources")
