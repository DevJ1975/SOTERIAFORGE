"""Company sign-in: start at the provider, come back, hand the session to the app.

1. The sign-in page lists the tenant's providers (`GET auth/sso/providers`, tenant
   from `X-Forge-Tenant` like every pre-sign-in call).
2. The button opens `GET auth/sso/<provider>/start?origin=<app origin>&returnUrl=...`,
   which records an `SsoAttempt` (state, nonce, PKCE verifier) and redirects to the
   provider.
3. The provider sends the browser back to `auth/sso/oidc/callback` (GET) or
   `auth/sso/saml/acs` (POST). We check the answer, find or create the member, and
   redirect to `<origin>/login?sso=<one-time code>`.
4. The sign-in page posts the code to `auth/sso/exchange` and gets the usual tokens
   (or the authenticator-app challenge, for members who set one up).

The hand-off code is single use, lives two minutes and is stored only as a hash. The
browser never carries tokens in a URL.
"""

import hashlib
import logging
import re
import secrets
from datetime import timedelta
from urllib.parse import urlencode, urlparse

from django.conf import settings
from django.db import IntegrityError, transaction
from django.http import HttpResponse, HttpResponseRedirect
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import exceptions, serializers
from rest_framework.response import Response

from apps.accounts import mfa, tokens
from apps.accounts.auth_views import LoginResponseSerializer, _Public, _signed_in
from apps.accounts.authentication import TENANT_HEADER
from apps.accounts.models import Member, Role
from apps.audit.models import record
from apps.tenants import rls
from apps.tenants.models import Tenant

from . import oidc, saml
from .models import (
    DirectoryProfile,
    DirectorySettings,
    ExternalIdentity,
    IdentityProvider,
    SsoAttempt,
)
from .throttles import SsoExchangeThrottle, SsoStartThrottle

log = logging.getLogger(__name__)

ATTEMPT_TTL = timedelta(minutes=10)
HANDOFF_TTL = timedelta(minutes=2)
# Roles a provider may give a new person; anything else needs an admin.
AUTO_ROLES = frozenset({Role.LEARNER, Role.INSTRUCTOR})
SAFE_PATH = re.compile(r"^/[A-Za-z0-9/_\-.?=&%]*$")


def _hash(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def allowed_origin(origin: str) -> bool:
    """Only our own apps may receive the hand-off (the same rule as CORS)."""
    parsed = urlparse(origin)
    if not parsed.scheme or not parsed.netloc or parsed.path not in ("", "/"):
        return False
    origin = f"{parsed.scheme}://{parsed.netloc}"
    if origin in settings.CORS_ALLOWED_ORIGINS:
        return parsed.scheme == "https" or settings.DEBUG
    return any(re.match(p, origin) for p in settings.CORS_ALLOWED_ORIGIN_REGEXES)


def _back_to_app(return_to: str, **params) -> HttpResponseRedirect:
    parsed = urlparse(return_to)
    query = parsed.query
    extra = urlencode(params)
    url = f"{parsed.scheme}://{parsed.netloc}{parsed.path}?{query + '&' if query else ''}{extra}"
    # return_to was built from a checked origin; check again so a stored value can
    # never send anyone (or a hand-off code) to another site.
    origin = f"{parsed.scheme}://{parsed.netloc}"
    hosts = {parsed.netloc} if allowed_origin(origin) else set()
    if not url_has_allowed_host_and_scheme(url, allowed_hosts=hosts):
        raise exceptions.PermissionDenied("That app address isn't allowed.")
    return HttpResponseRedirect(url)


class ProviderButtonSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()
    preset = serializers.CharField()


class ProvidersSerializer(serializers.Serializer):
    providers = ProviderButtonSerializer(many=True)
    # Members with an email must use one of these (tenant admins may still use a password).
    required = serializers.BooleanField()


class ProvidersView(_Public):
    """The company sign-in buttons for the tenant named by `X-Forge-Tenant`."""

    @extend_schema(responses=ProvidersSerializer)
    def get(self, request):
        tenant_id = request.META.get(TENANT_HEADER, "").strip()
        providers, required = [], False
        if tenant_id:
            with rls.bypass():
                rows = IdentityProvider.objects.filter(
                    tenant_id=tenant_id, enabled=True, tenant__status=Tenant.Status.ACTIVE
                )
                providers = [{"id": p.id, "name": p.name, "preset": p.preset} for p in rows]
                required = (
                    bool(providers)
                    and DirectorySettings.objects.filter(
                        tenant_id=tenant_id, sso_required=True
                    ).exists()
                )
        return Response(ProvidersSerializer({"providers": providers, "required": required}).data)


class StartView(_Public):
    """Send the browser to the company's identity provider."""

    throttle_classes = [SsoStartThrottle]

    @extend_schema(
        parameters=[
            OpenApiParameter("origin", str, required=True),
            OpenApiParameter("returnUrl", str, required=False),
            OpenApiParameter("loginHint", str, required=False),
        ],
        responses={302: None},
    )
    def get(self, request, provider_id):
        origin = request.query_params.get("origin", "").rstrip("/")
        if not allowed_origin(origin):
            raise exceptions.ValidationError({"origin": "Not one of our apps."})
        return_to = f"{origin}/login"
        path = request.query_params.get("returnUrl", "")
        if path and SAFE_PATH.match(path) and not path.startswith("//"):
            return_to += "?" + urlencode({"returnUrl": path})
        with rls.bypass():
            provider = (
                IdentityProvider.objects.select_related("tenant")
                .filter(pk=provider_id, enabled=True, tenant__status=Tenant.Status.ACTIVE)
                .first()
            )
            if provider is None:
                return _back_to_app(return_to, sso_error="unavailable")
            state = secrets.token_urlsafe(32)
            attempt = SsoAttempt(
                tenant=provider.tenant,
                provider=provider,
                state_hash=_hash(state),
                return_to=return_to,
                expires_at=timezone.now() + ATTEMPT_TTL,
            )
            try:
                if provider.kind == IdentityProvider.Kind.OIDC:
                    verifier, challenge = oidc.pkce_pair()
                    attempt.verifier, attempt.nonce = verifier, secrets.token_urlsafe(24)
                    url = oidc.authorization_url(
                        provider,
                        state=state,
                        nonce=attempt.nonce,
                        challenge=challenge,
                        login_hint=request.query_params.get("loginHint", "")[:200],
                    )
                else:
                    attempt.verifier = saml.new_request_id()
                    url = saml.authn_request_url(
                        provider, request_id=attempt.verifier, relay_state=state
                    )
            except (oidc.OidcError, saml.SamlError):
                log.exception("SSO start failed for provider %s", provider.pk)
                return _back_to_app(return_to, sso_error="unavailable")
            # Old attempts are useless after their TTL; sweep a few as we go.
            SsoAttempt.objects.filter(expires_at__lt=timezone.now() - timedelta(days=1)).delete()
            attempt.save()
        return HttpResponseRedirect(url)


def _attempt_for(state: str) -> SsoAttempt | None:
    """The waiting attempt for `state`, marked as returned (so it can't be replayed)."""
    if not state:
        return None
    attempt = (
        SsoAttempt.objects.select_for_update()
        .select_related("provider", "tenant")
        .filter(state_hash=_hash(state))
        .first()
    )
    if attempt is None or attempt.returned_at or attempt.expires_at < timezone.now():
        return None
    attempt.returned_at = timezone.now()
    attempt.save(update_fields=["returned_at"])
    return attempt


class SignInRefused(Exception):
    def __init__(self, code: str, reason: str):
        super().__init__(reason)
        self.code = code
        self.reason = reason


def resolve_member(provider: IdentityProvider, person: dict) -> Member:
    """The member a verified provider answer signs in as (linked, matched or created)."""
    tenant = provider.tenant
    now = timezone.now()
    link = (
        ExternalIdentity.objects.select_related("member")
        .filter(provider=provider, subject=person["subject"])
        .first()
    )
    email = person["email"]
    member = link.member if link else None
    if member is None:
        if not email or not provider.allows_domain(email):
            raise SignInRefused("not_allowed", "email domain not allowed for this provider")
        member = Member.objects.filter(tenant=tenant, email__iexact=email).first()
        if member is None:
            if not provider.auto_create:
                raise SignInRefused("no_account", "no account and auto-create is off")
            member = _create_member(provider, person)
        if member.role == Role.SUPERADMIN or member.tenant_id != tenant.pk:
            raise SignInRefused("not_allowed", "not a member of this tenant")
        try:
            with transaction.atomic():
                link = ExternalIdentity.objects.create(
                    tenant=tenant, provider=provider, member=member, subject=person["subject"]
                )
        except IntegrityError as exc:
            # This member is already linked to another person at the provider.
            raise SignInRefused("not_allowed", "account linked to another identity") from exc
    if member.status == Member.Status.DEACTIVATED or member.tenant_id != tenant.pk:
        raise SignInRefused("deactivated", "account deactivated")
    link.email = email or link.email
    link.last_sign_in_at = now
    link.save(update_fields=["email", "last_sign_in_at"])
    fields = ["updated_at"]
    if member.status == Member.Status.INVITED:
        member.status = Member.Status.ACTIVE
        fields.append("status")
    if not member.display_name and person.get("name"):
        member.display_name = person["name"][:200]
        fields.append("display_name")
    member.save(update_fields=fields)
    return member


def _create_member(provider: IdentityProvider, person: dict) -> Member:
    tenant = provider.tenant
    directory = DirectorySettings.objects.filter(tenant=tenant).first()
    role = directory.default_role if directory else Role.LEARNER
    member = Member.objects.create(
        tenant=tenant,
        email=person["email"],
        display_name=person.get("name", "")[:200],
        role=role if role in AUTO_ROLES else Role.LEARNER,
        status=Member.Status.ACTIVE,
    )
    DirectoryProfile.objects.create(
        member=member,
        tenant=tenant,
        given_name=person.get("given_name", "")[:100],
        family_name=person.get("family_name", "")[:100],
        source=DirectoryProfile.Source.SSO,
    )
    record(
        action="member.created",
        actor=None,
        tenant=tenant,
        target=member,
        role=member.role,
        via="sso",
        provider=str(provider.pk),
    )
    return member


def _finish(attempt: SsoAttempt, person: dict | None, error: Exception | None):
    """Resolve the member and issue the hand-off code, or send the app an error."""
    provider = attempt.provider
    if person is not None:
        try:
            with transaction.atomic():
                member = resolve_member(provider, person)
                code = secrets.token_urlsafe(32)
                attempt.member = member
                attempt.handoff_hash = _hash(code)
                attempt.handoff_expires_at = timezone.now() + HANDOFF_TTL
                attempt.save(update_fields=["member", "handoff_hash", "handoff_expires_at"])
                record(
                    action="auth.sso.verified",
                    actor=member,
                    tenant=attempt.tenant,
                    target=member,
                    provider=str(provider.pk),
                )
            return _back_to_app(attempt.return_to, sso=code)
        except SignInRefused as refused:
            error, error_code = refused, refused.code
    else:
        error_code = "failed"
    log.warning("SSO sign-in refused via provider %s: %s", provider.pk, error)
    record(
        action="auth.sso.failed",
        actor=None,
        tenant=attempt.tenant,
        target=provider,
        reason=str(error)[:300],
    )
    return _back_to_app(attempt.return_to, sso_error=error_code)


class OidcCallbackView(_Public):
    """Where OpenID Connect providers send the browser back (`redirect_uri`)."""

    @extend_schema(exclude=True)
    def get(self, request):
        with rls.bypass(), transaction.atomic():
            attempt = _attempt_for(request.query_params.get("state", ""))
        if attempt is None or attempt.provider.kind != IdentityProvider.Kind.OIDC:
            return HttpResponse("This sign-in link has expired. Go back and try again.", status=400)
        person, error = None, None
        if request.query_params.get("error"):
            error = oidc.OidcError(f"provider said {request.query_params.get('error')[:80]}")
        else:
            try:
                claims = oidc.exchange_code(
                    attempt.provider,
                    code=request.query_params.get("code", ""),
                    verifier=attempt.verifier,
                    nonce=attempt.nonce,
                )
                person = oidc.person_from_claims(attempt.provider, claims)
            except oidc.OidcError as exc:
                error = exc
        with rls.bypass():
            return _finish(attempt, person, error)


class SamlAcsView(_Public):
    """Assertion Consumer Service: SAML providers POST the response here."""

    @extend_schema(exclude=True)
    def post(self, request):
        with rls.bypass(), transaction.atomic():
            attempt = _attempt_for(request.data.get("RelayState", ""))
        if attempt is None or attempt.provider.kind != IdentityProvider.Kind.SAML:
            return HttpResponse(
                "This sign-in has expired, or was started from the identity provider's "
                "portal. Start from the Soteria Forge sign-in page.",
                status=400,
            )
        person, error = None, None
        try:
            person = saml.parse_response(
                attempt.provider,
                request.data.get("SAMLResponse", ""),
                request_id=attempt.verifier,
            )
        except saml.SamlError as exc:
            error = exc
        with rls.bypass():
            return _finish(attempt, person, error)


class SamlMetadataView(_Public):
    """The service-provider metadata an admin uploads to Entra ID / Okta."""

    @extend_schema(exclude=True)
    def get(self, request, provider_id):
        with rls.bypass():
            provider = IdentityProvider.objects.filter(
                pk=provider_id, kind=IdentityProvider.Kind.SAML
            ).first()
        if provider is None:
            raise exceptions.NotFound()
        return HttpResponse(
            saml.metadata_xml(provider), content_type="application/samlmetadata+xml"
        )


class ExchangeSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=200)
    client = serializers.ChoiceField(choices=["web", "mobile"], default="web")
    device = serializers.CharField(required=False, allow_blank=True, max_length=4096)


class ExchangeView(_Public):
    """Trade the one-time hand-off code for a session (or the authenticator step)."""

    throttle_classes = [SsoExchangeThrottle]

    @extend_schema(request=ExchangeSerializer, responses=LoginResponseSerializer)
    def post(self, request):
        body = ExchangeSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        with rls.bypass(), transaction.atomic():
            attempt = (
                SsoAttempt.objects.select_for_update(of=("self",))
                .select_related("member", "member__tenant")
                .filter(handoff_hash=_hash(data["code"]))
                .first()
            )
            now = timezone.now()
            if (
                attempt is None
                or attempt.handoff_used_at
                or attempt.handoff_expires_at is None
                or attempt.handoff_expires_at < now
            ):
                raise exceptions.AuthenticationFailed("This sign-in has expired. Sign in again.")
            attempt.handoff_used_at = now
            attempt.save(update_fields=["handoff_used_at"])
            member = attempt.member
            if member.status != Member.Status.ACTIVE:
                raise exceptions.AuthenticationFailed("This account is switched off.")
            if mfa.is_enabled(member):
                # A member who set up an authenticator app still uses it.
                challenge = mfa.issue_challenge(member, tokens.password_fingerprint(member))
                return Response({"mfaRequired": True, "challenge": challenge})
            record(
                action="auth.login",
                actor=member,
                tenant=member.tenant,
                target=member,
                via="sso",
                provider=str(attempt.provider_id),
            )
        return _signed_in(member, request, data)
