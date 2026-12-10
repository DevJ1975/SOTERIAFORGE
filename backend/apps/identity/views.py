"""Tenant-admin settings: company sign-in providers, SCIM tokens and CSV import."""

import re

from django.conf import settings as django_settings
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from apps.accounts import mfa as crypto
from apps.accounts.admin_views import TenantAdminView
from apps.accounts.models import Role
from apps.audit.models import record

from . import hr_import, oidc, saml, scim
from .models import DirectorySettings, IdentityProvider, ScimToken

DOMAIN = re.compile(r"^(?=.{3,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
PUBLIC_DOMAINS = frozenset(
    {
        "gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "live.com", "msn.com",
        "yahoo.com", "icloud.com", "me.com", "aol.com", "proton.me", "protonmail.com",
        "gmx.com", "mail.com", "yandex.com", "zoho.com",
    }
)  # fmt: skip
MICROSOFT_ISSUER = re.compile(
    r"^https://login\.microsoftonline\.(com|us)/([0-9a-f-]{36})/v2\.0$", re.IGNORECASE
)


def sp_urls() -> dict:
    base = django_settings.PUBLIC_URL
    return {
        "oidcRedirectUri": oidc.callback_url(),
        "samlAcsUrl": saml.acs_url(),
        "scimBaseUrl": f"{base}/api/scim/v2",
    }


# --- settings ------------------------------------------------------------------------
class DirectorySettingsSerializer(serializers.Serializer):
    ssoRequired = serializers.BooleanField()
    defaultRole = serializers.ChoiceField(choices=[Role.LEARNER, Role.INSTRUCTOR])
    scimSendInvites = serializers.BooleanField()
    oidcRedirectUri = serializers.CharField(read_only=True)
    samlAcsUrl = serializers.CharField(read_only=True)
    scimBaseUrl = serializers.CharField(read_only=True)


def _settings_json(row: DirectorySettings) -> dict:
    return {
        "ssoRequired": row.sso_required,
        "defaultRole": row.default_role,
        "scimSendInvites": row.scim_send_invites,
        **sp_urls(),
    }


class DirectorySettingsView(TenantAdminView):
    @extend_schema(responses=DirectorySettingsSerializer)
    def get(self, request):
        row = DirectorySettings.objects.filter(tenant=request.tenant).first()
        return Response(_settings_json(row or DirectorySettings(tenant=request.tenant)))

    @extend_schema(request=DirectorySettingsSerializer, responses=DirectorySettingsSerializer)
    def put(self, request):
        body = DirectorySettingsSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        with transaction.atomic():
            row, _ = DirectorySettings.objects.get_or_create(tenant=request.tenant)
            if (
                data["ssoRequired"]
                and not IdentityProvider.objects.filter(
                    tenant=request.tenant, enabled=True
                ).exists()
            ):
                raise ValidationError(
                    {"ssoRequired": ["Add and switch on a sign-in provider first."]}
                )
            row.sso_required = data["ssoRequired"]
            row.default_role = data["defaultRole"]
            row.scim_send_invites = data["scimSendInvites"]
            row.save()
            record(
                action="directory.settings.updated",
                actor=request.user,
                tenant=request.tenant,
                target=request.tenant,
                sso_required=row.sso_required,
                default_role=row.default_role,
            )
        return Response(_settings_json(row))


# --- providers -----------------------------------------------------------------------
class ProviderSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    name = serializers.CharField(max_length=80)
    kind = serializers.ChoiceField(choices=IdentityProvider.Kind.choices)
    preset = serializers.ChoiceField(choices=IdentityProvider.Preset.choices)
    enabled = serializers.BooleanField(default=True)
    issuer = serializers.CharField(max_length=400, required=False, allow_blank=True)
    clientId = serializers.CharField(max_length=400, required=False, allow_blank=True)
    # Write only. Leave out (or blank) to keep the stored secret.
    clientSecret = serializers.CharField(
        max_length=2000, required=False, allow_blank=True, write_only=True
    )
    hasClientSecret = serializers.BooleanField(read_only=True)
    idpEntityId = serializers.CharField(max_length=400, required=False, allow_blank=True)
    idpSsoUrl = serializers.CharField(max_length=400, required=False, allow_blank=True)
    idpCertificate = serializers.CharField(max_length=20000, required=False, allow_blank=True)
    emailDomains = serializers.ListField(child=serializers.CharField(max_length=253))
    autoCreate = serializers.BooleanField(default=True)
    samlEntityId = serializers.CharField(read_only=True)
    samlMetadataUrl = serializers.CharField(read_only=True)
    linkedMembers = serializers.IntegerField(read_only=True)


def _provider_json(p: IdentityProvider) -> dict:
    return {
        "id": p.id,
        "name": p.name,
        "kind": p.kind,
        "preset": p.preset,
        "enabled": p.enabled,
        "issuer": p.issuer,
        "clientId": p.client_id,
        "hasClientSecret": bool(p.client_secret),
        "idpEntityId": p.idp_entity_id,
        "idpSsoUrl": p.idp_sso_url,
        "idpCertificate": p.idp_certificate,
        "emailDomains": p.email_domains,
        "autoCreate": p.auto_create,
        "samlEntityId": saml.entity_id(p) if p.kind == IdentityProvider.Kind.SAML else "",
        "samlMetadataUrl": (
            f"{saml.entity_id(p)}/metadata" if p.kind == IdentityProvider.Kind.SAML else ""
        ),
        "linkedMembers": p.identities.count(),
    }


def _clean_domains(values) -> list[str]:
    domains = []
    for raw in values:
        domain = raw.strip().lower().lstrip("@")
        if not domain:
            continue
        if not DOMAIN.match(domain):
            raise ValidationError({"emailDomains": [f"'{raw}' isn't a domain like acme.com."]})
        if domain in PUBLIC_DOMAINS:
            raise ValidationError(
                {"emailDomains": [f"{domain} is a public email service, not a company domain."]}
            )
        if domain not in domains:
            domains.append(domain)
    if not domains:
        raise ValidationError({"emailDomains": ["Add at least one company email domain."]})
    return domains


def _apply_provider(provider: IdentityProvider, data: dict) -> None:
    provider.name = data["name"].strip()
    provider.kind = data["kind"]
    provider.preset = data["preset"]
    provider.enabled = data["enabled"]
    provider.email_domains = _clean_domains(data["emailDomains"])
    provider.auto_create = data["autoCreate"]
    if provider.kind == IdentityProvider.Kind.OIDC:
        issuer = (data.get("issuer") or "").strip().rstrip("/")
        if provider.preset == IdentityProvider.Preset.GOOGLE:
            issuer = oidc.GOOGLE_ISSUER
        if not issuer.startswith("https://"):
            raise ValidationError({"issuer": ["The issuer is an https:// address."]})
        if provider.preset == IdentityProvider.Preset.MICROSOFT and not MICROSOFT_ISSUER.match(
            issuer
        ):
            raise ValidationError(
                {
                    "issuer": [
                        "Use https://login.microsoftonline.com/<your directory (tenant) ID>/v2.0"
                    ]
                }
            )
        client_id = (data.get("clientId") or "").strip()
        if not client_id:
            raise ValidationError({"clientId": ["Paste the client (application) ID."]})
        provider.issuer, provider.client_id = issuer, client_id
        if data.get("clientSecret"):
            provider.client_secret = crypto.encrypt(data["clientSecret"].strip())
        if not provider.client_secret:
            raise ValidationError({"clientSecret": ["Paste the client secret."]})
        provider.idp_entity_id = provider.idp_sso_url = provider.idp_certificate = ""
        try:
            oidc.discover(issuer)
        except oidc.OidcError as exc:
            raise ValidationError({"issuer": [exc.message]}) from exc
    else:
        sso_url = (data.get("idpSsoUrl") or "").strip()
        if not sso_url.startswith("https://"):
            raise ValidationError({"idpSsoUrl": ["The sign-in URL is an https:// address."]})
        entity = (data.get("idpEntityId") or "").strip()
        if not entity:
            raise ValidationError({"idpEntityId": ["Paste the identity provider's entity ID."]})
        try:
            certificate = saml.normalize_certificate(data.get("idpCertificate") or "")
        except saml.SamlError as exc:
            raise ValidationError({"idpCertificate": [exc.message]}) from exc
        if not certificate:
            raise ValidationError({"idpCertificate": ["Paste the signing certificate."]})
        provider.idp_sso_url, provider.idp_entity_id = sso_url, entity
        provider.idp_certificate = certificate
        provider.issuer = provider.client_id = provider.client_secret = ""


class ProviderListView(TenantAdminView):
    @extend_schema(responses=ProviderSerializer(many=True))
    def get(self, request):
        rows = IdentityProvider.objects.filter(tenant=request.tenant)
        return Response([_provider_json(p) for p in rows])

    @extend_schema(request=ProviderSerializer, responses={201: ProviderSerializer})
    def post(self, request):
        body = ProviderSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        provider = IdentityProvider(tenant=request.tenant)
        _apply_provider(provider, body.validated_data)
        with transaction.atomic():
            provider.save()
            record(
                action="directory.provider.created",
                actor=request.user,
                tenant=request.tenant,
                target=provider,
                kind=provider.kind,
                preset=provider.preset,
            )
        return Response(_provider_json(provider), status=status.HTTP_201_CREATED)


class ProviderDetailView(TenantAdminView):
    @extend_schema(request=ProviderSerializer, responses=ProviderSerializer)
    def put(self, request, provider_id):
        provider = get_object_or_404(IdentityProvider, pk=provider_id, tenant=request.tenant)
        body = ProviderSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        _apply_provider(provider, body.validated_data)
        with transaction.atomic():
            provider.save()
            _keep_sso_reachable(request)
            record(
                action="directory.provider.updated",
                actor=request.user,
                tenant=request.tenant,
                target=provider,
                enabled=provider.enabled,
            )
        return Response(_provider_json(provider))

    @extend_schema(responses={204: None})
    def delete(self, request, provider_id):
        provider = get_object_or_404(IdentityProvider, pk=provider_id, tenant=request.tenant)
        with transaction.atomic():
            record(
                action="directory.provider.deleted",
                actor=request.user,
                tenant=request.tenant,
                target=provider,
            )
            provider.delete()
            _keep_sso_reachable(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


def _keep_sso_reachable(request) -> None:
    """No switched-on provider left: "SSO required" turns off, so passwords work again."""
    if not IdentityProvider.objects.filter(tenant=request.tenant, enabled=True).exists():
        DirectorySettings.objects.filter(tenant=request.tenant).update(sso_required=False)


# --- SCIM tokens ---------------------------------------------------------------------
class ScimTokenSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    label = serializers.CharField(max_length=80, required=False, allow_blank=True)
    prefix = serializers.CharField(read_only=True)
    createdAt = serializers.DateTimeField(read_only=True)
    lastUsedAt = serializers.DateTimeField(read_only=True, allow_null=True)
    # Only in the response that creates it.
    token = serializers.CharField(read_only=True, required=False)


def _token_json(t: ScimToken) -> dict:
    return {
        "id": t.id,
        "label": t.label,
        "prefix": t.prefix,
        "createdAt": t.created_at,
        "lastUsedAt": t.last_used_at,
    }


class ScimTokenListView(TenantAdminView):
    @extend_schema(responses=ScimTokenSerializer(many=True))
    def get(self, request):
        rows = ScimToken.objects.filter(tenant=request.tenant, revoked_at__isnull=True)
        return Response([_token_json(t) for t in rows])

    @extend_schema(request=ScimTokenSerializer, responses={201: ScimTokenSerializer})
    def post(self, request):
        body = ScimTokenSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        raw = scim.new_token()
        with transaction.atomic():
            token = ScimToken.objects.create(
                tenant=request.tenant,
                label=body.validated_data.get("label", "") or "Directory sync",
                token_hash=scim.hash_token(raw),
                prefix=raw[: len(scim.TOKEN_PREFIX) + 4],
                created_by=request.user,
            )
            record(
                action="directory.scim_token.created",
                actor=request.user,
                tenant=request.tenant,
                target=token,
            )
        return Response({**_token_json(token), "token": raw}, status=status.HTTP_201_CREATED)


class ScimTokenDetailView(TenantAdminView):
    @extend_schema(responses={204: None})
    def delete(self, request, token_id):
        token = get_object_or_404(
            ScimToken, pk=token_id, tenant=request.tenant, revoked_at__isnull=True
        )
        with transaction.atomic():
            token.revoked_at = timezone.now()
            token.save(update_fields=["revoked_at"])
            record(
                action="directory.scim_token.revoked",
                actor=request.user,
                tenant=request.tenant,
                target=token,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


# --- CSV import ----------------------------------------------------------------------
class ImportRequestSerializer(serializers.Serializer):
    file = serializers.FileField(required=False)
    csv = serializers.CharField(required=False, allow_blank=True, max_length=hr_import.MAX_BYTES)
    dryRun = serializers.BooleanField(default=True)
    sendInvites = serializers.BooleanField(default=False)
    deactivateMissing = serializers.BooleanField(default=False)


class ImportRowSerializer(serializers.Serializer):
    row = serializers.IntegerField()
    action = serializers.CharField()
    name = serializers.CharField()
    email = serializers.CharField()
    username = serializers.CharField()
    errors = serializers.ListField(child=serializers.CharField())
    warnings = serializers.ListField(child=serializers.CharField())
    # New PIN-only members' PINs: shown once, after a real (not preview) import.
    pin = serializers.CharField()


class ImportResultSerializer(serializers.Serializer):
    dryRun = serializers.BooleanField()
    created = serializers.IntegerField()
    updated = serializers.IntegerField()
    unchanged = serializers.IntegerField()
    deactivated = serializers.IntegerField()
    errors = serializers.IntegerField()
    unknownColumns = serializers.ListField(child=serializers.CharField())
    rows = ImportRowSerializer(many=True)


class ImportView(TenantAdminView):
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    @extend_schema(request=ImportRequestSerializer, responses=ImportResultSerializer)
    def post(self, request):
        body = ImportRequestSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        upload = data.get("file")
        if upload is not None:
            if upload.size > hr_import.MAX_BYTES:
                raise ValidationError({"file": ["The file is larger than 2 MB."]})
            raw = upload.read()
            try:
                text = raw.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = raw.decode("cp1252", errors="replace")  # Excel's "CSV" on Windows
        else:
            text = data.get("csv") or ""
        if not text.strip():
            raise ValidationError({"file": ["Choose a CSV file."]})
        result = hr_import.run(
            request.tenant,
            text,
            actor=request.user,
            dry_run=data["dryRun"],
            send_invites=data["sendInvites"],
            deactivate_missing=data["deactivateMissing"],
        )
        return Response(
            {
                "dryRun": result.dry_run,
                "created": result.count("created"),
                "updated": result.count("updated"),
                "unchanged": result.count("unchanged"),
                "deactivated": result.count("deactivated"),
                "errors": result.count("error"),
                "unknownColumns": result.unknown_columns,
                "rows": [
                    {
                        "row": r.row,
                        "action": r.action,
                        "name": r.name,
                        "email": r.email,
                        "username": r.username,
                        "errors": r.errors,
                        "warnings": r.warnings,
                        "pin": r.pin,
                    }
                    for r in result.rows
                ],
            }
        )


class ImportTemplateView(TenantAdminView):
    @extend_schema(responses={(200, "text/csv"): str})
    def get(self, request):
        response = HttpResponse(hr_import.TEMPLATE, content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="forge-employee-import.csv"'
        return response
