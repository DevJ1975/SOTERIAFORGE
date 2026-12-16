"""Superadmin console: the outgoing email log ("Email" page).

- `GET  /api/platform/email`: how email is set up (mail host, From address, sending
  limits, whether it's paused), today's counts, and the newest emails, filterable by
  status, tenant, kind and recipient.
- `POST /api/platform/email/test`: send a test email now ("Send test email").
- `POST /api/platform/email/<id>/retry`: try a queued email again now instead of
  waiting for the next minute's run.
- `POST /api/platform/email/unsuppress`: take an address off the do-not-send list
  (after a bounce, once the person fixed their mailbox).

Bodies are never shown: they can hold sign-in links and codes, and they are blanked
once an email is sent anyway. The log keeps EMAIL_LOG_RETENTION_DAYS of rows.
"""

from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.tenants import rls
from apps.tenants.admin_views import SuperadminView

from . import content, outbox
from .models import EmailSuppression, OutboundEmail

PAGE = 100


class EmailRowSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    createdAt = serializers.DateTimeField(source="created_at")  # noqa: N815
    sentAt = serializers.DateTimeField(source="sent_at", allow_null=True)  # noqa: N815
    tenantId = serializers.CharField(source="tenant_id", allow_null=True)  # noqa: N815
    tenantName = serializers.SerializerMethodField()  # noqa: N815
    kind = serializers.CharField()
    to = serializers.CharField(source="to_email")
    subject = serializers.CharField()
    status = serializers.CharField()
    attempts = serializers.IntegerField()
    lastError = serializers.CharField(source="last_error")  # noqa: N815
    urgent = serializers.BooleanField()

    def get_tenantName(self, obj) -> str:  # noqa: N802
        return obj.tenant.name if obj.tenant_id else ""


class EmailSetupSerializer(serializers.Serializer):
    transport = serializers.CharField()
    host = serializers.CharField()
    fromAddress = serializers.CharField()  # noqa: N815
    replyTo = serializers.CharField()  # noqa: N815
    delivers = serializers.BooleanField()
    perHour = serializers.IntegerField()  # noqa: N815
    perDay = serializers.IntegerField()  # noqa: N815
    pausedUntil = serializers.DateTimeField(allow_null=True)  # noqa: N815
    supportNotify = serializers.ListField(child=serializers.CharField())  # noqa: N815


class EmailCountsSerializer(serializers.Serializer):
    sentLastHour = serializers.IntegerField()  # noqa: N815
    sentToday = serializers.IntegerField()  # noqa: N815
    queued = serializers.IntegerField()
    failedThisWeek = serializers.IntegerField()  # noqa: N815


class EmailLogSerializer(serializers.Serializer):
    setup = EmailSetupSerializer()
    counts = EmailCountsSerializer()
    kinds = serializers.ListField(child=serializers.CharField())
    suppressed = serializers.ListField(child=serializers.DictField())
    emails = EmailRowSerializer(many=True)


class TestEmailSerializer(serializers.Serializer):
    to = serializers.EmailField()
    language = serializers.ChoiceField(choices=["en", "es"], default="en")


class AddressSerializer(serializers.Serializer):
    email = serializers.EmailField()


def _setup() -> dict:
    ghl = settings.EMAIL_TRANSPORT == "ghl"
    until = outbox.paused_until()
    return {
        "transport": settings.EMAIL_TRANSPORT,
        "host": "GoHighLevel" if ghl else (settings.MAIL_HOST_LABEL or "none (log only)"),
        "fromAddress": (settings.GHL_EMAIL_FROM if ghl else "") or settings.DEFAULT_FROM_EMAIL,
        "replyTo": settings.EMAIL_REPLY_TO,
        "delivers": outbox.delivers(),
        "perHour": settings.EMAIL_PER_HOUR,
        "perDay": settings.EMAIL_PER_DAY,
        "pausedUntil": until if until and until > timezone.now() else None,
        # Who hears about new support tickets (FORGE_SUPPORT_NOTIFY_EMAIL).
        "supportNotify": list(settings.SUPPORT_NOTIFY_EMAILS),
    }


class EmailLogView(SuperadminView):
    @extend_schema(
        parameters=[
            OpenApiParameter("status", str, required=False),
            OpenApiParameter("tenant", str, required=False),
            OpenApiParameter("kind", str, required=False),
            OpenApiParameter("q", str, required=False, description="Part of the address"),
        ],
        responses=EmailLogSerializer,
    )
    def get(self, request):
        now = timezone.now()
        params = request.query_params
        # Platform-wide log: every tenant's rows, read by a superadmin.
        with rls.bypass():
            rows = OutboundEmail.objects.select_related("tenant").order_by("-created_at")
            if status := params.get("status"):
                rows = rows.filter(status=status)
            if tenant := params.get("tenant"):
                rows = rows.filter(tenant_id=tenant)
            if kind := params.get("kind"):
                rows = rows.filter(kind=kind)
            if q := params.get("q", "").strip():
                rows = rows.filter(to_email__icontains=q)
            emails = EmailRowSerializer(list(rows[:PAGE]), many=True).data
            counts = OutboundEmail.objects.aggregate(
                sentLastHour=Count("id", filter=Q(sent_at__gte=now - timedelta(hours=1))),
                sentToday=Count("id", filter=Q(sent_at__gte=now - timedelta(days=1))),
                queued=Count("id", filter=Q(status=OutboundEmail.Status.QUEUED)),
                failedThisWeek=Count(
                    "id",
                    filter=Q(
                        status=OutboundEmail.Status.FAILED,
                        created_at__gte=now - timedelta(days=7),
                    ),
                ),
            )
            kinds = sorted(set(OutboundEmail.objects.values_list("kind", flat=True).distinct()))
        suppressed = list(
            EmailSuppression.objects.order_by("-created_at").values(
                "email", "reason", "detail", "created_at"
            )[:50]
        )
        return Response(
            {
                "setup": _setup(),
                "counts": counts,
                "kinds": kinds,
                "suppressed": suppressed,
                "emails": emails,
            }
        )


class EmailTestView(SuperadminView):
    @extend_schema(request=TestEmailSerializer, responses=EmailRowSerializer)
    def post(self, request):
        body = TestEmailSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        message = content.test_message("", lang=body.validated_data["language"])
        email = outbox.send("test", body.validated_data["to"], message, urgent=True)
        if email is None:
            raise ValidationError({"to": ["That address is on the do-not-send list."]})
        return Response(EmailRowSerializer(email).data)


class EmailRetryView(SuperadminView):
    @extend_schema(request=None, responses=EmailRowSerializer)
    def post(self, request, email_id):
        with rls.bypass(), transaction.atomic():
            email = get_object_or_404(OutboundEmail.objects.select_for_update(), pk=email_id)
            if email.status != OutboundEmail.Status.QUEUED:
                # A sent or given-up email has no body left to send (it's blanked).
                raise ValidationError(
                    "Only a queued email can be retried. For an invite, use Resend email."
                )
            email.next_attempt_at = timezone.now()
            outbox.attempt(email)
        return Response(EmailRowSerializer(email).data)


class EmailUnsuppressView(SuperadminView):
    @extend_schema(request=AddressSerializer, responses={204: None})
    def post(self, request):
        body = AddressSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        address = body.validated_data["email"].strip().lower()
        deleted, _ = EmailSuppression.objects.filter(email=address).delete()
        if not deleted:
            raise ValidationError({"email": ["That address isn't on the do-not-send list."]})
        from apps.audit.models import record

        # The domain only: the audit trail outlives the person's right to erasure.
        record(action="email.unsuppressed", actor=request.user, domain=address.rpartition("@")[2])
        return Response(status=204)
