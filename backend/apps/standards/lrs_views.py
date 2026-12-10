"""A tenant admin connects the organization's own LRS (docs/scorm-cmi5.md, "Your own LRS").

The secret is write-only: it is stored encrypted and never sent back. Changing the
address needs the secret typed again, so a stored secret can't be pointed elsewhere.
"""

from django.db import transaction
from django.db.models import Count, Max, Min, Q
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle

from apps.accounts.mfa import decrypt, encrypt
from apps.accounts.models import Role
from apps.accounts.permissions import HasTenantRole, IsActiveMember
from apps.audit.models import record
from apps.learning.access import acting_tenant

from . import lrs
from .models import LrsConnection, Statement
from .views import PrivateView


class LrsCheckThrottle(UserRateThrottle):
    scope = "lrs_check"


class LrsInputSerializer(serializers.Serializer):
    endpoint = serializers.CharField(max_length=500)
    key = serializers.CharField(max_length=300)
    # Blank keeps the stored secret (only while the address stays the same).
    secret = serializers.CharField(max_length=1000, allow_blank=True, required=False)
    enabled = serializers.BooleanField(default=True)
    identifyBy = serializers.ChoiceField(
        choices=LrsConnection.IdentifyBy.choices, default=LrsConnection.IdentifyBy.ACCOUNT
    )


class LrsDeliverySerializer(serializers.Serializer):
    pending = serializers.IntegerField()
    failing = serializers.IntegerField()
    delivered = serializers.IntegerField()
    lastDeliveredAt = serializers.DateTimeField(allow_null=True)
    oldestPendingAt = serializers.DateTimeField(allow_null=True)
    lastError = serializers.CharField()


class LrsCheckSerializer(serializers.Serializer):
    ok = serializers.BooleanField(allow_null=True)
    message = serializers.CharField()
    checkedAt = serializers.DateTimeField(allow_null=True)


class LrsSettingsSerializer(serializers.Serializer):
    connected = serializers.BooleanField()
    endpoint = serializers.CharField()
    key = serializers.CharField()
    hasSecret = serializers.BooleanField()
    enabled = serializers.BooleanField()
    identifyBy = serializers.ChoiceField(choices=LrsConnection.IdentifyBy.choices)
    lastCheck = LrsCheckSerializer()
    delivery = LrsDeliverySerializer()
    events = serializers.ListField(child=serializers.CharField())


# What Forge sends while connected (kept in step with apps/standards/events.py).
EVENTS = [
    "Course started (attempted)",
    "Lesson completed, with its score",
    "Quiz passed or failed, with the score and attempt number",
    "Simulator and game results, as replayed and scored by the server",
    "Course completed",
]


def _delivery(tenant) -> dict:
    rows = Statement.objects.filter(tenant=tenant)
    totals = rows.aggregate(
        pending=Count("id", filter=Q(delivered_at__isnull=True)),
        failing=Count("id", filter=Q(delivered_at__isnull=True) & ~Q(last_error="")),
        delivered=Count("id", filter=Q(delivered_at__isnull=False)),
        last_delivered=Max("delivered_at"),
        oldest_pending=Min("created_at", filter=Q(delivered_at__isnull=True)),
    )
    failing = (
        rows.filter(delivered_at__isnull=True)
        .exclude(last_error="")
        .order_by("-created_at")
        .values_list("last_error", flat=True)
        .first()
    )
    return {
        "pending": totals["pending"],
        "failing": totals["failing"],
        "delivered": totals["delivered"],
        "lastDeliveredAt": totals["last_delivered"],
        "oldestPendingAt": totals["oldest_pending"],
        "lastError": failing or "",
    }


def _json(tenant, row: LrsConnection | None) -> dict:
    return {
        "connected": row is not None,
        "endpoint": row.endpoint if row else "",
        "key": row.key if row else "",
        "hasSecret": bool(row and row.secret),
        "enabled": bool(row and row.enabled),
        "identifyBy": row.identify_by if row else LrsConnection.IdentifyBy.ACCOUNT,
        "lastCheck": {
            "ok": row.last_check_ok if row else None,
            "message": row.last_check_message if row else "",
            "checkedAt": row.last_checked_at if row else None,
        },
        "delivery": _delivery(tenant),
        "events": EVENTS,
    }


def _run_check(row: LrsConnection) -> None:
    """Check the saved connection and keep the result on it. Called outside a
    transaction: it waits on the network."""
    ok, message = lrs.check(row.endpoint, row.key, decrypt(row.secret))
    row.last_checked_at = timezone.now()
    row.last_check_ok = ok
    row.last_check_message = message[:200]
    row.save(update_fields=["last_checked_at", "last_check_ok", "last_check_message"])


class LrsView(PrivateView):
    """The tenant's own LRS. Tenant admins only."""

    permission_classes = [IsActiveMember, HasTenantRole]
    tenant_roles = (Role.TENANT_ADMIN,)

    def get_throttles(self):
        # Saving checks the connection, which reaches out to the LRS.
        return [LrsCheckThrottle()] if self.request.method == "PUT" else []

    @extend_schema(responses=LrsSettingsSerializer)
    def get(self, request):
        tenant = acting_tenant(request)
        return Response(_json(tenant, LrsConnection.objects.filter(tenant=tenant).first()))

    @extend_schema(request=LrsInputSerializer, responses=LrsSettingsSerializer)
    def put(self, request):
        tenant = acting_tenant(request)
        body = LrsInputSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        try:
            endpoint = lrs.normalized(data["endpoint"])
        except lrs.Refused as error:
            raise serializers.ValidationError({"endpoint": [lrs.describe(error)]}) from None
        key = data["key"].strip()
        secret = data.get("secret", "").strip()
        if not key:
            raise serializers.ValidationError({"key": ["Enter the key your LRS issued."]})
        with transaction.atomic():
            row = LrsConnection.objects.select_for_update().filter(tenant=tenant).first()
            if not secret and (row is None or row.endpoint != endpoint):
                raise serializers.ValidationError(
                    {"secret": ["Enter the secret. It is needed again when the address changes."]}
                )
            if row is None:
                row = LrsConnection(tenant=tenant)
            changed = row.pk is None or row.endpoint != endpoint or row.key != key or secret
            row.endpoint = endpoint
            row.key = key
            if secret:
                row.secret = encrypt(secret)
            row.enabled = data["enabled"]
            row.identify_by = data["identifyBy"]
            row.updated_by = request.user
            if changed:
                row.last_checked_at = None
                row.last_check_ok = None
                row.last_check_message = ""
            row.save()
            record(
                action="standards.lrs.saved",
                actor=request.user,
                tenant=tenant,
                target=row,
                endpoint=endpoint,
                enabled=row.enabled,
                identifyBy=row.identify_by,
                secretChanged=bool(secret),
            )
        if row.enabled:
            _run_check(row)
        return Response(_json(tenant, row))

    @extend_schema(responses={204: None})
    def delete(self, request):
        tenant = acting_tenant(request)
        with transaction.atomic():
            row = LrsConnection.objects.select_for_update().filter(tenant=tenant).first()
            if row is not None:
                record(
                    action="standards.lrs.removed",
                    actor=request.user,
                    tenant=tenant,
                    target=row,
                    endpoint=row.endpoint,
                )
                row.delete()
        return Response(status=204)


class LrsCheckView(PrivateView):
    """Test the saved connection again (reads one statement; writes nothing)."""

    permission_classes = [IsActiveMember, HasTenantRole]
    tenant_roles = (Role.TENANT_ADMIN,)
    throttle_classes = [LrsCheckThrottle]

    @extend_schema(request=None, responses=LrsSettingsSerializer)
    def post(self, request):
        tenant = acting_tenant(request)
        row = LrsConnection.objects.filter(tenant=tenant).first()
        if row is None:
            raise serializers.ValidationError({"detail": "Connect an LRS first."})
        _run_check(row)
        return Response(_json(tenant, row))


class LrsRetryView(PrivateView):
    """Send failed statements again on the next delivery run."""

    permission_classes = [IsActiveMember, HasTenantRole]
    tenant_roles = (Role.TENANT_ADMIN,)

    @extend_schema(request=None, responses=LrsSettingsSerializer)
    def post(self, request):
        tenant = acting_tenant(request)
        with transaction.atomic():
            count = Statement.objects.filter(tenant=tenant, delivered_at__isnull=True).update(
                next_attempt_at=timezone.now()
            )
            record(action="standards.lrs.retry", actor=request.user, tenant=tenant, count=count)
        return Response(_json(tenant, LrsConnection.objects.filter(tenant=tenant).first()))
