"""The storefront's "Talk to us" form."""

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

from . import events
from .models import Lead


class PublicLeadThrottle(AnonRateThrottle):
    scope = "public_lead"


class LeadSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=200)
    email = serializers.EmailField()
    company = serializers.CharField(max_length=200)
    phone = serializers.CharField(max_length=40, required=False, allow_blank=True, default="")
    teamSize = serializers.ChoiceField(
        choices=Lead.TeamSize.choices, required=False, allow_blank=True, default=""
    )
    message = serializers.CharField(max_length=2000, required=False, allow_blank=True, default="")
    interest = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")
    marketingOptIn = serializers.BooleanField(default=False)
    # Honeypot: hidden from people, so only bots fill it in.
    website = serializers.CharField(required=False, allow_blank=True, default="")


class LeadResultSerializer(serializers.Serializer):
    received = serializers.BooleanField()


class PublicLeadView(APIView):
    """Someone asks about Forge for their team. Stored here, then synced to the CRM."""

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
