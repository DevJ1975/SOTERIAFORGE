"""Print the staff and admin access list as CSV (SOC 2 CC6.2 access review).

manage.py access_review                # whole platform
manage.py access_review --tenant acme  # one tenant
"""

from django.core.management.base import BaseCommand, CommandError

from apps.accounts.access_review import as_csv, review_rows
from apps.tenants import rls
from apps.tenants.models import Tenant


class Command(BaseCommand):
    help = "Print staff and admin memberships with last sign-in and two-step status, as CSV."

    def add_arguments(self, parser):
        parser.add_argument("--tenant", default="", help="Tenant id (default: every tenant)")

    def handle(self, *args, tenant: str, **options):
        scope = None
        if tenant:
            with rls.bypass():
                scope = Tenant.objects.filter(pk=tenant).first()
            if scope is None:
                raise CommandError(f"No tenant {tenant!r}.")
        self.stdout.write(as_csv(review_rows(scope)), ending="")
