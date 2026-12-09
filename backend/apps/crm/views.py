"""The storefront's "Talk to us" form and the GoHighLevel payment webhook."""

import hmac

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from apps.audit.models import record
from apps.tenants import rls
from apps.tenants.library import PUBLIC_TENANT_ID

from . import events, payments
from .models import Lead


class PublicLeadThrottle(AnonRateThrottle):
    scope = "public_lead"


class LeadSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=Lead.Kind.choices, default=Lead.Kind.DEMO)
    name = serializers.CharField(max_length=200)
    email = serializers.EmailField()
    # Required for a demo request; a learner asking for help may not know it.
    company = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")
    phone = serializers.CharField(max_length=40, required=False, allow_blank=True, default="")
    teamSize = serializers.ChoiceField(
        choices=Lead.TeamSize.choices, required=False, allow_blank=True, default=""
    )
    message = serializers.CharField(max_length=2000, required=False, allow_blank=True, default="")
    interest = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")
    marketingOptIn = serializers.BooleanField(default=False)
    # Honeypot: hidden from people, so only bots fill it in.
    website = serializers.CharField(required=False, allow_blank=True, default="")

    def validate(self, data):
        if data["kind"] == Lead.Kind.DEMO and not data["company"].strip():
            raise serializers.ValidationError({"company": "Tell us your company."})
        if data["kind"] == Lead.Kind.SUPPORT and not data["message"].strip():
            raise serializers.ValidationError({"message": "Tell us what you need help with."})
        return data


class LeadResultSerializer(serializers.Serializer):
    received = serializers.BooleanField()


class PublicLeadView(APIView):
    """A demo or support request from the website. Stored here, then synced to the CRM."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [PublicLeadThrottle]

    @extend_schema(request=LeadSerializer, responses={201: LeadResultSerializer})
    def post(self, request):
        body = LeadSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        if data["website"]:
            # Look the same to the bot, keep nothing.
            return Response({"received": True}, status=status.HTTP_201_CREATED)
        rls.set_tenant(PUBLIC_TENANT_ID)  # RlsMiddleware clears it after the request
        with transaction.atomic():
            lead = Lead.objects.create(
                tenant_id=PUBLIC_TENANT_ID,
                kind=data["kind"],
                name=data["name"].strip(),
                email=data["email"],
                company=data["company"].strip(),
                phone=data["phone"].strip(),
                team_size=data["teamSize"],
                message=data["message"].strip(),
                interest=data["interest"].strip(),
                marketing_opt_in_at=timezone.now() if data["marketingOptIn"] else None,
            )
            record(action="crm.lead.created", tenant=lead.tenant, target=lead)
            events.lead_created(lead)
        return Response({"received": True}, status=status.HTTP_201_CREATED)


# --- GoHighLevel payments ------------------------------------------------------
def _first(data, *keys, default=""):
    """The first non-empty value among `keys`; GHL's merge fields vary by trigger."""
    for key in keys:
        value = data.get(key)
        if value not in (None, ""):
            return value
    return default


def _int(value, default: int) -> int:
    try:
        return int(float(str(value).replace(",", "").replace("$", "")))
    except (TypeError, ValueError):
        return default


def _cents(data) -> int:
    if data.get("amountCents") not in (None, ""):
        return max(_int(data["amountCents"], 0), 0)
    raw = str(_first(data, "amount", "total", default="0")).replace(",", "").replace("$", "")
    try:
        return max(round(float(raw) * 100), 0)
    except ValueError:
        return 0


class GhlPaymentSerializer(serializers.Serializer):
    """What the GHL workflow's Custom Webhook action sends (field names are ours)."""

    event = serializers.ChoiceField(choices=["paid", "refunded", "cancelled"], default="paid")
    orderId = serializers.CharField(max_length=100)
    priceId = serializers.CharField(max_length=64, required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)
    name = serializers.CharField(max_length=200, required=False, allow_blank=True)
    firstName = serializers.CharField(max_length=100, required=False, allow_blank=True)
    lastName = serializers.CharField(max_length=100, required=False, allow_blank=True)
    company = serializers.CharField(max_length=200, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=40, required=False, allow_blank=True)
    quantity = serializers.CharField(max_length=10, required=False, allow_blank=True)
    amount = serializers.CharField(max_length=20, required=False, allow_blank=True)
    amountCents = serializers.CharField(max_length=20, required=False, allow_blank=True)

    def to_internal_value(self, data):
        if hasattr(data, "dict"):
            data = data.dict()
        data = dict(data or {})
        # Accept snake_case too, so a hand-built webhook body still works.
        for camel, snake in (
            ("orderId", "order_id"),
            ("priceId", "price_id"),
            ("firstName", "first_name"),
            ("lastName", "last_name"),
            ("amountCents", "amount_cents"),
        ):
            if camel not in data and snake in data:
                data[camel] = data[snake]
        data = {
            k: ("" if v is None else str(v) if not isinstance(v, str) else v)
            for k, v in data.items()
        }
        return super().to_internal_value(data)


class GhlPaymentResultSerializer(serializers.Serializer):
    status = serializers.CharField()


class GhlPaymentWebhookView(APIView):
    """GoHighLevel tells Forge an order was paid (grant access) or refunded (revoke it).

    Authenticated by a shared secret in the `X-Forge-Webhook-Secret` header, set on the
    GHL workflow's Custom Webhook action and in `GHL_WEBHOOK_SECRET` here.
    """

    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(request=GhlPaymentSerializer, responses={200: GhlPaymentResultSerializer})
    def post(self, request):
        expected = settings.GHL_WEBHOOK_SECRET
        if not expected:
            return Response({"detail": "Payments are not connected."}, status=503)
        given = request.headers.get("X-Forge-Webhook-Secret", "")
        if not hmac.compare_digest(given.encode(), expected.encode()):
            return Response({"detail": "Bad secret."}, status=status.HTTP_403_FORBIDDEN)
        body = GhlPaymentSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        rls.set_tenant(PUBLIC_TENANT_ID)  # RlsMiddleware clears it after the request
        with transaction.atomic():
            if data["event"] == "paid":
                name = data.get("name") or " ".join(
                    p for p in (data.get("firstName", ""), data.get("lastName", "")) if p
                )
                payment = payments.paid(
                    payments.Order(
                        order_id=data["orderId"].strip(),
                        price_id=data.get("priceId", "").strip(),
                        email=data.get("email", ""),
                        name=name.strip(),
                        company=data.get("company", "").strip(),
                        phone=data.get("phone", "").strip(),
                        quantity=max(_int(data.get("quantity"), 1), 1),
                        amount_cents=_cents(data),
                    )
                )
            else:
                payment = payments.revoked(data["orderId"].strip(), data["event"])
                if payment is None:
                    return Response({"status": "unknown order"}, status=status.HTTP_200_OK)
        # 200 even when unmatched or failed: GHL retrying won't fix those, a person will.
        return Response({"status": payment.status}, status=status.HTTP_200_OK)
