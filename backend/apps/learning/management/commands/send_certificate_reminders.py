"""Daily: remind learners and tenant admins before certificates expire.

Run once a day (cron: `python manage.py send_certificate_reminders`). Safe to re-run:
each certificate gets each reminder point once (apps/learning/expiry.py).
"""

from datetime import date

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.learning import expiry
from apps.tenants import rls
from apps.tenants.models import Tenant


class Command(BaseCommand):
    help = "Send certificate expiry reminders (default 90, 60 and 30 days before, and once after)."

    def add_arguments(self, parser):
        parser.add_argument("--date", help="Run as if today were YYYY-MM-DD (testing).")

    def handle(self, *args, **opts):
        today = date.fromisoformat(opts["date"]) if opts.get("date") else timezone.localdate()
        with rls.bypass():
            tenants = list(Tenant.objects.filter(status=Tenant.Status.ACTIVE))
        total = 0
        for tenant in tenants:
            rls.set_tenant(tenant.pk)
            try:
                sent = expiry.send_reminders(tenant, today, settings.CERTIFICATE_REMIND_DAYS)
            except Exception as exc:  # one tenant's trouble mustn't stop the others
                self.stderr.write(f"{tenant.pk}: {exc!r}")
                continue
            finally:
                rls.set_tenant(None)
            total += sent
            if sent:
                self.stdout.write(f"{tenant.pk}: {sent} emails")
        self.stdout.write(f"certificate reminders: {total} emails")
