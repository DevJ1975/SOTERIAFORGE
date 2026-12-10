import logging
from datetime import timedelta

import requests
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.crm import order_sync
from apps.crm.ghl import Client, GhlError
from apps.crm.models import CrmEvent
from apps.crm.sync import HANDLERS, Skip
from apps.tenants.rls import bypass

logger = logging.getLogger(__name__)

BATCH = 50


class Command(BaseCommand):
    help = (
        "Send up to 50 due CRM outbox events to GoHighLevel, then apply new paid and "
        "refunded GHL orders (run from a cron)."
    )

    def handle(self, *args, **options):
        self._events()
        self._orders()

    def _orders(self):
        """Paid orders unlock Forge, refunds take access back. Needs only the token."""
        if not (settings.GHL_TOKEN and settings.GHL_LOCATION_ID):
            return
        try:
            with requests.Session() as session:
                counts = order_sync.sync(Client(session))
        except GhlError as error:
            logger.error("GHL order sync failed: %s", error)
            self.stdout.write(f"Order sync failed: {error}")
            return
        self.stdout.write("Order sync: " + ", ".join(f"{k} {v}" for k, v in counts.items()))

    def _events(self):
        due = CrmEvent.objects.filter(delivered_at__isnull=True)
        if not settings.GHL_ENABLED:
            # Erasures queued before the sync was switched off still need sending.
            due = due.filter(kind=CrmEvent.Kind.CONTACT_DELETE)
        if not (settings.GHL_TOKEN and settings.GHL_LOCATION_ID):
            if settings.GHL_ENABLED:
                raise CommandError("Set GHL_TOKEN and GHL_LOCATION_ID, or GHL_ENABLED=false.")
            self.stdout.write("GoHighLevel sync is off.")
            return
        sent = failed = 0
        with bypass(), requests.Session() as session:
            client = Client(session)
            for _ in range(BATCH):
                # Row lock keeps two overlapping runs from sending the same event.
                with transaction.atomic():
                    event = (
                        due.select_for_update(skip_locked=True)
                        .filter(next_attempt_at__lte=timezone.now())
                        .order_by("created_at")
                        .first()
                    )
                    if event is None:
                        break
                    event.attempts += 1
                    try:
                        HANDLERS[event.kind](client, event)
                    except Skip:
                        event.skipped = True
                        event.last_error = ""
                        event.delivered_at = timezone.now()
                    except GhlError as error:
                        event.last_error = str(error)[:200]
                        failed += 1
                        logger.error("CRM event %s failed: %s", event.pk, event.last_error)
                    else:
                        event.last_error = ""
                        event.delivered_at = timezone.now()
                        sent += 1
                    event.next_attempt_at = timezone.now() + timedelta(
                        seconds=min(6 * 3600, 60 * 2 ** min(event.attempts, 8))
                    )
                    event.save(
                        update_fields=[
                            "attempts",
                            "delivered_at",
                            "skipped",
                            "next_attempt_at",
                            "last_error",
                        ]
                    )
        self.stdout.write(f"CRM pass complete: {sent} sent, {failed} failed.")
