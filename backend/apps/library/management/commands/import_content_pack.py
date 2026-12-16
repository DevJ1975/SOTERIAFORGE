"""Compile content packs and load them into the course library.

    python manage.py import_content_pack content/packs/*.json \\
        --au-url https://games.<root>/forge-player/<version>/index.html [--dry-run] [--publish]

See docs/content-packs.md. Idempotent: run it again after editing a pack and only what
changed is written. `--dry-run` prints the diff and writes nothing. `--publish` needs a
pack whose review is approved by a qualified person.
"""

import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from rest_framework.exceptions import ValidationError

from apps.learning import versioning
from apps.library.packs import import_pack
from apps.tenants import rls
from apps.tenants.library import LIBRARY_TENANT_ID
from apps.tenants.models import Tenant


class Command(BaseCommand):
    help = "Compile content packs and upsert them into the library tenant."

    def add_arguments(self, parser):
        parser.add_argument("paths", nargs="+")
        parser.add_argument("--au-url", default=getattr(settings, "FORGE_PLAYER_URL", ""))
        parser.add_argument("--tenant", default=LIBRARY_TENANT_ID)
        parser.add_argument("--publish", action="store_true")
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, paths, au_url, tenant, publish, dry_run, **options):
        with rls.bypass():
            target = Tenant.objects.filter(pk=tenant).first()
            if target is None:
                raise CommandError(f"No tenant {tenant!r}.")
            for raw in paths:
                path = Path(raw)
                try:
                    pack = json.loads(path.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError) as err:
                    raise CommandError(f"{path}: {err}") from err
                try:
                    # <pack>.CHANGELOG.md beside the pack, when there is one.
                    content = versioning.pack_version(path)
                except versioning.VersionError as err:
                    raise CommandError(f"{path}: {err}") from err
                try:
                    report = import_pack(
                        pack,
                        tenant=target,
                        au_url=au_url,
                        publish=publish,
                        dry_run=dry_run,
                        changelog=content.changelog if content else None,
                    ).as_json()
                except ValidationError as err:
                    raise CommandError(f"{path}: {err.detail}") from err
                counts = ", ".join(f"{n} {a}" for a, n in sorted(report["counts"].items()))
                flag = " (dry run)" if dry_run else ""
                review = "approved" if report["approved"] else "DRAFT: not reviewed"
                self.stdout.write(
                    f"{report['pack']} {report['version']}{flag}: {counts} [{review}]"
                )
                for change in report["changes"]:
                    if change["action"] != "unchanged":
                        self.stdout.write(
                            f"  {change['action']:9} {change['kind']:7} {change['key']}"
                        )
                for key in report["orphaned"]:
                    self.stdout.write(f"  orphaned  lesson  {key} (no longer in the pack)")
