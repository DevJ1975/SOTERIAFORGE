"""Completion delivery endpoints (docs/completion-delivery.md).

- GET  /api/reports/my-certificates           the learner's certificates, card, badge, LinkedIn
- GET  /api/reports/cards/<enrollmentId>       wallet card PDF (own, or tenant staff)
- GET  /api/public/certificates/<code>/badge.svg   the digital badge, for anyone with the code
- GET/PUT /api/reports/completion-settings     tenant admin: who hears about completions
- POST /api/reports/completion-settings/test   tenant admin: send a sample webhook
"""

from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.http import Http404, HttpResponse
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle
from rest_framework.views import APIView

from apps.accounts.mfa import encrypt
from apps.accounts.models import Role
from apps.accounts.permissions import TENANT_STAFF, HasTenantRole, IsActiveMember
from apps.audit.models import record
from apps.learning import certificates as issued
from apps.learning import delivery
from apps.learning.access import acting_tenant
from apps.learning.models import (
    CompletionDelivery,
    CompletionSettings,
    Enrollment,
    IssuedCertificate,
)
from apps.tenants import rls

from . import certificates, forge_design


class _Private(APIView):
    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "no-store"
        return response


def badge_state(cert: IssuedCertificate, status: str, today) -> str:
    if status != issued.Status.CURRENT:
        return status
    warn = max(settings.CERTIFICATE_REMIND_DAYS or [90])
    if cert.expires_on and cert.expires_on <= today + timedelta(days=warn):
        return "expiring"
    return "current"


# --- Learner -----------------------------------------------------------------------


class MyCertificateSerializer(serializers.Serializer):
    code = serializers.CharField()
    enrollmentId = serializers.UUIDField()
    course = serializers.CharField()
    completedOn = serializers.DateField()
    expiresOn = serializers.DateField(allow_null=True)
    status = serializers.CharField()
    badgeState = serializers.CharField()
    certificateUrl = serializers.CharField()
    cardUrl = serializers.CharField()
    badgeUrl = serializers.CharField()
    verifyUrl = serializers.CharField()
    linkedinUrl = serializers.CharField(allow_blank=True)


class MyCertificatesView(_Private):
    """Every certificate the signed-in learner holds in this tenant, newest first. Only
    the latest pass of each course is listed (older ones show as renewed on /verify)."""

    permission_classes = [IsActiveMember]

    @extend_schema(
        operation_id="reports_my_certificates", responses=MyCertificateSerializer(many=True)
    )
    def get(self, request):
        tenant = acting_tenant(request)
        member = request.user
        finished = list(
            Enrollment.objects.select_related("member", "course").filter(
                tenant=tenant, member=member, completed_at__isnull=False
            )
        )
        issued.issue_many(finished)  # completions from before certificates were issued
        certs = list(
            IssuedCertificate.objects.filter(
                tenant=tenant, enrollment__member=member, revoked_at__isnull=True
            ).order_by("enrollment_id", "-cycle")
        )
        latest = {}
        for cert in certs:
            latest.setdefault(cert.enrollment_id, cert)
        setup = delivery.settings_for(tenant.pk)
        today = timezone.localdate()
        rows = []
        for cert in sorted(latest.values(), key=lambda c: c.completed_at, reverse=True):
            status = issued.status_of(cert, today)
            rows.append(
                {
                    "code": issued.display_code(cert.code),
                    "enrollmentId": cert.enrollment_id,
                    "course": cert.course_title,
                    "completedOn": timezone.localtime(cert.completed_at).date(),
                    "expiresOn": cert.expires_on,
                    "status": status,
                    "badgeState": badge_state(cert, status, today),
                    "certificateUrl": f"/api/reports/certificates/{cert.enrollment_id}",
                    "cardUrl": f"/api/reports/cards/{cert.enrollment_id}",
                    "badgeUrl": f"/api/public/certificates/{cert.code}/badge.svg",
                    "verifyUrl": issued.verify_url(cert.code),
                    "linkedinUrl": (
                        delivery.linkedin_url(cert, setup, tenant.name)
                        if setup.linkedin_enabled
                        else ""
                    ),
                }
            )
        return Response(rows)


class CardView(_Private):
    """The wallet card for one finished enrollment: a two-page PDF (front, back) at
    credit-card size. Learners get their own; tenant staff anyone's in the tenant."""

    permission_classes = [IsActiveMember]

    @extend_schema(
        operation_id="reports_card_retrieve",
        responses={(200, "application/pdf"): OpenApiTypes.BINARY},
    )
    def get(self, request, enrollment_id):
        tenant = acting_tenant(request)
        enrollment = (
            Enrollment.objects.select_related("member", "course")
            .filter(tenant=tenant, pk=enrollment_id, completed_at__isnull=False)
            .first()
        )
        member = request.user
        staff = member.is_superadmin or member.role in TENANT_STAFF
        if enrollment is None or (enrollment.member_id != member.pk and not staff):
            raise Http404
        body = certificates.render_card(tenant, [enrollment])
        record(action="certificate.card_download", actor=member, tenant=tenant, target=enrollment)
        response = HttpResponse(body, content_type="application/pdf")
        name = certificates.card_filename(tenant, [enrollment])
        response["Content-Disposition"] = f'attachment; filename="{name}"'
        return response


# --- Public badge ------------------------------------------------------------------


class PublicBadgeThrottle(AnonRateThrottle):
    scope = "public_badge"


class PublicBadgeView(APIView):
    """The certificate's digital badge as SVG. It shows only what /verify shows (course,
    year, state), and greys out when the certificate is expired, revoked or renewed."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [PublicBadgeThrottle]

    @extend_schema(
        operation_id="public_certificate_badge",
        responses={(200, "image/svg+xml"): OpenApiTypes.BINARY},
    )
    def get(self, request, code):
        found = issued.check(code)
        if found is None:
            raise Http404
        cert = found.certificate
        state = badge_state(cert, found.status, timezone.localdate())
        svg = forge_design.badge_svg(
            cert.course_title,
            timezone.localtime(cert.completed_at).year,
            state,
            issued.display_code(cert.code),
        )
        response = HttpResponse(svg, content_type="image/svg+xml; charset=utf-8")
        response["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'"
        response["X-Content-Type-Options"] = "nosniff"
        response["Cache-Control"] = "public, max-age=3600"
        response["X-Robots-Tag"] = "noindex"
        if request.query_params.get("download"):
            response["Content-Disposition"] = (
                f'attachment; filename="forge-badge-{issued.display_code(cert.code)}.svg"'
            )
        return response


# --- Admin settings ----------------------------------------------------------------


class CompletionSettingsSerializer(serializers.Serializer):
    notifySupervisor = serializers.BooleanField()
    hrEmails = serializers.CharField(allow_blank=True, max_length=1000)
    hrMode = serializers.ChoiceField(choices=CompletionSettings.HrMode.choices)
    attachWalletCard = serializers.BooleanField()
    linkedinEnabled = serializers.BooleanField()
    linkedinOrganizationId = serializers.RegexField(
        r"^\d{0,20}$",
        allow_blank=True,
        max_length=20,
        error_messages={"invalid": "Use the number from your LinkedIn page's admin URL."},
    )
    webhookUrl = serializers.CharField(allow_blank=True, max_length=500)
    # Write-only; blank keeps the saved one. "-" clears it.
    webhookSecret = serializers.CharField(allow_blank=True, required=False, write_only=True)


class CompletionSettingsOut(CompletionSettingsSerializer):
    webhookSecretSet = serializers.BooleanField()
    webhookPending = serializers.IntegerField()
    webhookFailed = serializers.IntegerField()
    webhookLastError = serializers.CharField(allow_blank=True)
    lrsConnected = serializers.BooleanField()
    signatureReady = serializers.BooleanField()


def _json(tenant, setup: CompletionSettings) -> dict:
    from apps.standards.models import LrsConnection

    rows = CompletionDelivery.objects.filter(tenant=tenant)
    failed = rows.filter(webhook_status=CompletionDelivery.Webhook.FAILED)
    last = rows.exclude(webhook_error="").order_by("-created_at").first()
    return {
        "notifySupervisor": setup.notify_supervisor,
        "hrEmails": setup.hr_emails,
        "hrMode": setup.hr_mode,
        "attachWalletCard": setup.attach_wallet_card,
        "linkedinEnabled": setup.linkedin_enabled,
        "linkedinOrganizationId": setup.linkedin_organization_id,
        "webhookUrl": setup.webhook_url,
        "webhookSecretSet": bool(setup.webhook_secret),
        "webhookPending": rows.filter(webhook_status=CompletionDelivery.Webhook.PENDING).count(),
        "webhookFailed": failed.count(),
        "webhookLastError": last.webhook_error if last else "",
        "lrsConnected": LrsConnection.objects.filter(tenant=tenant, enabled=True).exists(),
        "signatureReady": forge_design.signature_png() is not None,
    }


def _valid_emails(raw: str) -> str:
    from django.core.validators import validate_email

    found = CompletionSettings(hr_emails=raw).hr_addresses()
    bad = []
    for address in found:
        try:
            validate_email(address)
        except Exception:
            bad.append(address)
    if bad:
        raise serializers.ValidationError({"hrEmails": [f"Not an email address: {', '.join(bad)}"]})
    if len(found) > 10:
        raise serializers.ValidationError({"hrEmails": ["Ten addresses at most."]})
    return ", ".join(found)


class CompletionSettingsView(_Private):
    permission_classes = [IsActiveMember, HasTenantRole]
    tenant_roles = (Role.TENANT_ADMIN,)

    @extend_schema(operation_id="reports_completion_settings", responses=CompletionSettingsOut)
    def get(self, request):
        tenant = acting_tenant(request)
        return Response(_json(tenant, delivery.settings_for(tenant.pk)))

    @extend_schema(
        operation_id="reports_completion_settings_update",
        request=CompletionSettingsSerializer,
        responses=CompletionSettingsOut,
    )
    def put(self, request):
        from apps.standards import lrs

        tenant = acting_tenant(request)
        body = CompletionSettingsSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        url = data["webhookUrl"].strip()
        if url:
            try:
                lrs.parse_endpoint(url)
            except lrs.Refused as error:
                raise serializers.ValidationError({"webhookUrl": [lrs.describe(error)]}) from None
        emails = _valid_emails(data["hrEmails"])
        with transaction.atomic():
            setup = CompletionSettings.objects.select_for_update().filter(
                tenant=tenant
            ).first() or CompletionSettings(tenant=tenant)
            setup.notify_supervisor = data["notifySupervisor"]
            setup.hr_emails = emails
            setup.hr_mode = data["hrMode"]
            setup.attach_wallet_card = data["attachWalletCard"]
            setup.linkedin_enabled = data["linkedinEnabled"]
            setup.linkedin_organization_id = data["linkedinOrganizationId"]
            secret = data.get("webhookSecret", "").strip()
            if secret == "-" or not url:  # noqa: S105 ("-" means clear it)
                setup.webhook_secret = ""
            elif secret:
                setup.webhook_secret = encrypt(secret)
            setup.webhook_url = url
            setup.updated_by = request.user
            setup.save()
            record(
                action="learning.completion_settings.saved",
                actor=request.user,
                tenant=tenant,
                notifySupervisor=setup.notify_supervisor,
                hrMode=setup.hr_mode,
                hrCount=len(setup.hr_addresses()),
                webhook=bool(setup.webhook_url),
                linkedin=setup.linkedin_enabled,
            )
        return Response(_json(tenant, setup))


class WebhookTestSerializer(serializers.Serializer):
    ok = serializers.BooleanField()
    message = serializers.CharField()


class WebhookCheckThrottle(UserRateThrottle):
    scope = "webhook_check"


class CompletionWebhookTestView(_Private):
    """POST a sample `test` event to the saved webhook address. Writes nothing."""

    permission_classes = [IsActiveMember, HasTenantRole]
    tenant_roles = (Role.TENANT_ADMIN,)
    throttle_classes = [WebhookCheckThrottle]

    @extend_schema(
        operation_id="reports_completion_webhook_test",
        request=None,
        responses=WebhookTestSerializer,
    )
    def post(self, request):
        tenant = acting_tenant(request)
        setup = delivery.settings_for(tenant.pk)
        if not setup.webhook_url:
            raise serializers.ValidationError({"detail": "Save a webhook address first."})
        sample = {
            "event": "test",
            "id": "test",
            "occurredAt": timezone.now().isoformat(),
            "tenant": {"id": str(tenant.pk), "name": tenant.name},
            "learner": {"id": "sample", "name": "Sample Learner", "email": None},
            "course": {"id": "sample", "title": "Sample course"},
            "cycle": 1,
            "certificate": {
                "code": "SAMP-LE00-0000",
                "verifyUrl": issued.verify_url(),
                "badgeUrl": "",
                "expiresOn": None,
            },
            "requiredTraining": [],
        }
        with rls.bypass():
            secret = delivery.webhook_secret(setup)
        error = delivery.post_webhook(setup.webhook_url, secret, "test", "test", sample)
        ok = not error
        return Response(
            {
                "ok": ok,
                "message": "Your system accepted the test event."
                if ok
                else f"Not accepted: {error}",
            }
        )
