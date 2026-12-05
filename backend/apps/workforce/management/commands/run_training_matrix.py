"""Daily training-matrix job: unlock scheduled training, then send reminders.

Run once a day (e.g. a Railway cron service: `python manage.py run_training_matrix`).
Safe to re-run: enrollments are idempotent and each reminder is sent once.
"""

from datetime import date

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.accounts.models import Member
from apps.tenants import rls
from apps.tenants.models import Tenant
from apps.workforce import notify, services
from apps.workforce.models import PositionAssignment

MODULE = "training_matrix"


class Command(BaseCommand):
    help = "Unlock scheduled position training and send due/overdue reminders."

    def add_arguments(self, parser):
        parser.add_argument("--date", help="Run as if today were YYYY-MM-DD (testing).")
        parser.add_argument("--no-email", action="store_true", help="Only unlock training.")

    def handle(self, *args, **opts):
        today = date.fromisoformat(opts["date"]) if opts.get("date") else timezone.localdate()
        with rls.bypass():
            tenants = [
                t
                for t in Tenant.objects.filter(status=Tenant.Status.ACTIVE)
                if t.has_module(MODULE)
            ]
        for tenant in tenants:
            enrolled = sent = 0
            rls.set_tenant(tenant.pk)
            try:
                ids = (
                    PositionAssignment.objects.filter(tenant=tenant)
                    .values_list("member_id", flat=True)
                    .distinct()
                )
                for member in Member.objects.filter(pk__in=ids, status=Member.Status.ACTIVE):
                    enrolled += services.sync_member(member, today=today).enrolled
                if not opts["no_email"]:
                    sent = notify.send_reminders(tenant, today)
            except Exception as exc:  # one tenant's trouble mustn't stop the others
                self.stderr.write(f"{tenant.pk}: {exc!r}")
            finally:
                rls.set_tenant(None)
            self.stdout.write(f"{tenant.pk}: {enrolled} enrolled, {sent} emails")
