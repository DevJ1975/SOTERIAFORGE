import json
import logging
from datetime import timedelta

import requests
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.standards import lrs
from apps.standards.models import LrsConnection, Statement
from apps.tenants.rls import bypass

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = (
        "Deliver up to 50 due outbox statements: each tenant's to its own LRS when a "
        "tenant admin connected one, the rest to the platform's XAPI_LRS_ENDPOINT."
    )

    def handle(self, *args, **options):
        platform = lrs.platform_configured()
        with bypass():
            connections = {c.tenant_id: c for c in LrsConnection.objects.filter(enabled=True)}
        if not platform and not connections:
            raise CommandError(
                "No LRS to deliver to: set the HTTPS XAPI_LRS_ENDPOINT and secret "
                "XAPI_LRS_AUTH, or connect a tenant's LRS in the admin app."
            )
        due = Statement.objects.filter(delivered_at__isnull=True)
        if not platform:
            due = due.filter(tenant_id__in=list(connections))
        endpoint = settings.XAPI_LRS_ENDPOINT.rstrip("/") + "/statements"
        with bypass(), requests.Session() as session:
            for _ in range(50):
                # Row lock prevents simultaneous workers sending conflicting copies.
                with transaction.atomic():
                    statement = (
                        due.select_for_update(skip_locked=True)
                        .filter(next_attempt_at__lte=timezone.now())
                        .order_by("created_at")
                        .first()
                    )
                    if statement is None:
                        break
                    statement.attempts += 1
                    connection = connections.get(statement.tenant_id)
                    if connection is not None:
                        statement.last_error = lrs.deliver(connection, statement)
                    else:
                        statement.last_error = self._platform(session, endpoint, statement)
                    if statement.last_error:
                        logger.error(
                            "xAPI delivery %s failed: %s", statement.pk, statement.last_error
                        )
                    else:
                        statement.delivered_at = timezone.now()
                    statement.next_attempt_at = timezone.now() + timedelta(
                        seconds=min(3600, 30 * 2 ** min(statement.attempts, 7))
                    )
                    statement.save(
                        update_fields=[
                            "attempts",
                            "delivered_at",
                            "next_attempt_at",
                            "last_error",
                        ]
                    )
        self.stdout.write("xAPI delivery pass complete.")

    @staticmethod
    def _platform(session, endpoint: str, statement: Statement) -> str:
        """PUT to the platform LRS. "" when stored, else the error for the row."""
        try:
            response = session.put(
                endpoint,
                params={"statementId": str(statement.pk)},
                headers={
                    "Authorization": settings.XAPI_LRS_AUTH,
                    "X-Experience-API-Version": "1.0.3",
                    "Content-Type": "application/json",
                },
                data=json.dumps(statement.payload, allow_nan=False).encode(),
                timeout=(5, 20),
                allow_redirects=False,
                stream=True,
            )
            with response:
                return "" if response.status_code == 204 else f"LRS HTTP {response.status_code}"
        except requests.RequestException as error:
            return f"LRS transport: {type(error).__name__}"
