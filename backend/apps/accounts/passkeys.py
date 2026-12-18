"""Passkeys (WebAuthn): sign in with Face ID, Touch ID, Windows Hello or a phone.

How it fits the rest of sign-in (docs/passkeys.md):

- One passkey works on every Forge site: it belongs to the root domain
  (`PASSKEY_RP_ID`, soteriaforge.online), and the API accepts answers only from our
  app origins (the CORS allow-list), never from SCORM content or file hosts.
- Every ceremony requires *user verification* (the face, finger or device passcode),
  so a passkey is two factors in one: something you have (the device) and something
  you are or know. Signing in with one skips the authenticator-app step. Admins still
  keep an authenticator app, because their password sign-in still needs it.
- The password stays: it is the fallback on any device without the passkey.
- Members without an email (PIN sign-in on shared tablets) and demo testers (shared
  logins) can't add passkeys: a passkey on a shared device opens for anyone who knows
  that device's passcode.
- Challenges are stored in Postgres and used once. Adding, renaming, removing and
  signing in with a passkey are audit-logged (`auth.passkey.*`, `auth.login via=passkey`).
"""

import json
import logging
import re
import secrets
from datetime import timedelta
from urllib.parse import urlsplit

from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import exceptions, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView
from webauthn import (
    base64url_to_bytes,
    generate_authentication_options,
    generate_registration_options,
    options_to_json,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers.exceptions import InvalidAuthenticationResponse, InvalidRegistrationResponse
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    AuthenticatorTransport,
    PublicKeyCredentialDescriptor,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from apps.audit.models import record
from apps.tenants import rls

from .auth_views import TokenResponseSerializer, _Public, _signed_in, _tenant_closed
from .authentication import TENANT_HEADER
from .models import Member, Passkey, PasskeyChallenge
from .permissions import IsActiveMember
from .throttles import PasskeySignInThrottle

log = logging.getLogger(__name__)

BAD_PASSKEY = "That passkey didn't work. Try again, or sign in with your password."
WRONG_SITE = (
    "That passkey belongs to a different organization. Sign in on your organization's "
    "own Forge site."
)
NOT_HERE = "Passkeys can't be used from this page."
OFF = "Passkey sign-in is turned off."


# --- where a ceremony may happen -------------------------------------------------
def _origin_allowed(origin: str) -> bool:
    if origin in settings.CORS_ALLOWED_ORIGINS and origin.startswith(("https://", "http://")):
        return True
    return any(re.match(pattern, origin) for pattern in settings.CORS_ALLOWED_ORIGIN_REGEXES)


def rp_for(request) -> tuple[str, str]:
    """`(rp_id, origin)` for this request, from its Origin header.

    The browser sets Origin; a page can't fake it. Anything outside our app origins is
    refused, so a page on content.<root> can't start or finish a ceremony even though
    the passkey's domain (the root) covers it.
    """
    if not settings.PASSKEYS_ENABLED:
        raise exceptions.PermissionDenied(OFF)
    origin = request.META.get("HTTP_ORIGIN", "")
    host = (urlsplit(origin).hostname or "").lower()
    if not origin or not host or not _origin_allowed(origin):
        raise exceptions.PermissionDenied(NOT_HERE)
    rp_id = settings.PASSKEY_RP_ID.lower()
    if host == rp_id or host.endswith(f".{rp_id}"):
        return rp_id, origin
    if settings.DEBUG and (host == "localhost" or host.endswith(".localhost")):
        return "localhost", origin
    raise exceptions.PermissionDenied(NOT_HERE)


def expected_origins(origin: str) -> list[str]:
    """Origins a signed answer may carry: the page's own, or the Forge Android app.

    Android's Credential Manager signs a native app's answer for
    "android:apk-key-hash:<signing cert>", not a web origin. Only an app signed with one
    of our certificates (settings.PASSKEY_ANDROID_ORIGINS) can produce that, and only
    after assetlinks.json on the root domain names it, so accepting it here doesn't let
    any other app or page relay an answer.
    """
    return [origin, *settings.PASSKEY_ANDROID_ORIGINS]


def _new_challenge(purpose: str, rp_id: str, member: Member | None = None) -> PasskeyChallenge:
    return PasskeyChallenge.objects.create(
        purpose=purpose,
        challenge=secrets.token_bytes(32),
        member=member,
        rp_id=rp_id,
        expires_at=timezone.now() + timedelta(seconds=settings.PASSKEY_CHALLENGE_TTL),
    )


def _take_challenge(challenge_id, purpose: str, rp_id: str) -> PasskeyChallenge | None:
    """The challenge, marked used (one try each), or None when stale or unknown."""
    try:
        found = (
            PasskeyChallenge.objects.select_for_update()
            .filter(pk=challenge_id, purpose=purpose, rp_id=rp_id, used_at__isnull=True)
            .first()
        )
    except (ValueError, exceptions.ValidationError):
        return None
    if found is None:
        return None
    found.used_at = timezone.now()
    found.save(update_fields=["used_at"])
    return found if found.expires_at > found.used_at else None


def _transports(values) -> list[AuthenticatorTransport]:
    known = {t.value for t in AuthenticatorTransport}
    return [AuthenticatorTransport(v) for v in values or [] if v in known]


def _descriptor(passkey: Passkey) -> PublicKeyCredentialDescriptor:
    return PublicKeyCredentialDescriptor(
        id=bytes(passkey.credential_id), transports=_transports(passkey.transports)
    )


def device_name(user_agent: str) -> str:
    """A friendly default name from the browser, e.g. "iPhone" or "Mac"."""
    ua = user_agent or ""
    for needle, name in (
        ("iPhone", "iPhone"),
        ("iPad", "iPad"),
        ("Android", "Android phone"),
        ("Macintosh", "Mac"),
        ("Windows", "Windows PC"),
        ("CrOS", "Chromebook"),
        ("Linux", "Linux computer"),
    ):
        if needle in ua:
            return name
    return "Passkey"


def _summary(passkey: Passkey) -> dict:
    return {
        "id": str(passkey.id),
        "name": passkey.name,
        "synced": passkey.backed_up,
        "createdAt": passkey.created_at,
        "lastUsedAt": passkey.last_used_at,
    }


def can_add(member: Member) -> str | None:
    """Why this member can't add a passkey, or None when they can."""
    if not member.email:
        return "Passkeys need an account with an email address."
    if member.demo_tester:
        return "Demo logins are shared, so they can't have passkeys."
    return None


# --- serializers -----------------------------------------------------------------
class PasskeyOptionsResponseSerializer(serializers.Serializer):
    challengeId = serializers.UUIDField()  # noqa: N815
    # The WebAuthn options as JSON (PublicKeyCredential{Creation,Request}OptionsJSON).
    publicKey = serializers.JSONField()  # noqa: N815


class PasskeySignInOptionsSerializer(serializers.Serializer):
    tenant = serializers.CharField(required=False, allow_blank=True)


class PasskeySignInSerializer(serializers.Serializer):
    challengeId = serializers.UUIDField()  # noqa: N815
    credential = serializers.JSONField()
    tenant = serializers.CharField(required=False, allow_blank=True)
    client = serializers.ChoiceField(choices=["web", "mobile"], default="web")
    device = serializers.CharField(required=False, allow_blank=True, max_length=4096)


class PasskeyRegisterOptionsSerializer(serializers.Serializer):
    # Asked for when the member has a password: a stolen session alone can't add one.
    password = serializers.CharField(required=False, allow_blank=True, trim_whitespace=False)


class PasskeyRegisterSerializer(serializers.Serializer):
    challengeId = serializers.UUIDField()  # noqa: N815
    credential = serializers.JSONField()
    name = serializers.CharField(required=False, allow_blank=True, max_length=60)


class PasskeySerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()
    synced = serializers.BooleanField()
    createdAt = serializers.DateTimeField()  # noqa: N815
    lastUsedAt = serializers.DateTimeField(allow_null=True)  # noqa: N815


class PasskeyListSerializer(serializers.Serializer):
    passkeys = PasskeySerializer(many=True)
    canAdd = serializers.BooleanField()  # noqa: N815
    reason = serializers.CharField(allow_blank=True)
    # True when adding one asks for the current password first.
    needsPassword = serializers.BooleanField()  # noqa: N815


class PasskeyRenameSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=60)


def _credential_dict(value) -> dict:
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            value = None
    if not isinstance(value, dict):
        raise exceptions.ValidationError({"credential": "Not a passkey response."})
    return value


# --- sign-in ---------------------------------------------------------------------
class PasskeySignInOptionsView(_Public):
    """Step 1: a challenge for the browser's passkey prompt (any passkey on the device)."""

    throttle_classes = [PasskeySignInThrottle]

    @extend_schema(
        request=PasskeySignInOptionsSerializer, responses=PasskeyOptionsResponseSerializer
    )
    def post(self, request):
        rp_id, _origin = rp_for(request)
        with rls.bypass():
            challenge = _new_challenge(PasskeyChallenge.Purpose.SIGN_IN, rp_id)
        options = generate_authentication_options(
            rp_id=rp_id,
            challenge=bytes(challenge.challenge),
            timeout=settings.PASSKEY_CHALLENGE_TTL * 1000,
            user_verification=UserVerificationRequirement.REQUIRED,
        )
        return Response(
            {"challengeId": str(challenge.id), "publicKey": json.loads(options_to_json(options))}
        )


def verify_sign_in(
    request, challenge_id, credential: dict, tenant_id: str, *, any_tenant: bool = False
) -> tuple[Member | None, str]:
    """`(member, "")` when the passkey checks out, else `(None, reason)`.

    `any_tenant` is for the Forge iPhone/iPad app on a personal device: it has no
    tenant subdomain to tell us the organization before sign-in, so the passkey itself
    decides (a passkey belongs to exactly one member, and that member to one tenant).
    A tenant the app does send (a shared iPad set up for one organization) is still
    enforced.
    """
    rp_id, origin = rp_for(request)
    with rls.bypass(), transaction.atomic():
        challenge = _take_challenge(challenge_id, PasskeyChallenge.Purpose.SIGN_IN, rp_id)
        if challenge is None:
            return None, "stale_challenge"
        try:
            raw_id = base64url_to_bytes(str(credential.get("rawId") or credential.get("id")))
        except (ValueError, TypeError):
            return None, "bad_response"
        passkey = (
            Passkey.objects.select_for_update(of=("self",))
            .select_related("member", "member__tenant")
            .filter(credential_id=raw_id)
            .first()
        )
        if passkey is None:
            return None, "unknown_passkey"
        member = passkey.member
        handle = (credential.get("response") or {}).get("userHandle")
        if handle:
            try:
                if base64url_to_bytes(handle) != member.id.bytes:
                    return None, "user_mismatch"
            except (ValueError, TypeError):
                return None, "bad_response"
        try:
            verified = verify_authentication_response(
                credential=credential,
                expected_challenge=bytes(challenge.challenge),
                expected_rp_id=rp_id,
                expected_origin=expected_origins(origin),
                credential_public_key=bytes(passkey.public_key),
                credential_current_sign_count=passkey.sign_count,
                require_user_verification=True,
            )
        except (InvalidAuthenticationResponse, ValueError, KeyError, TypeError) as exc:
            log.info("Passkey sign-in refused: %s", exc)
            record(
                action="auth.passkey.failed",
                actor=member,
                tenant=member.tenant,
                target=passkey,
                reason="bad_signature",
            )
            return None, "bad_signature"
        if tenant_id and member.tenant_id is not None and str(member.tenant_id) != tenant_id:
            return None, "wrong_tenant"
        if not tenant_id and member.tenant_id is not None and not any_tenant:
            # The platform console (no tenant) only signs in platform admins.
            return None, "wrong_tenant"
        if (
            member.status == Member.Status.DEACTIVATED
            or member.access_expired
            or _tenant_closed(member)
        ):
            return None, "inactive"
        passkey.sign_count = verified.new_sign_count
        passkey.backed_up = verified.credential_backed_up
        passkey.last_used_at = timezone.now()
        passkey.save(update_fields=["sign_count", "backed_up", "last_used_at"])
        if member.status == Member.Status.INVITED:
            member.status = Member.Status.ACTIVE
            member.save(update_fields=["status", "updated_at"])
        # The face / finger / device passcode is the second factor: no code step.
        record(
            action="auth.login",
            actor=member,
            tenant=member.tenant,
            target=member,
            via="passkey",
            passkey=str(passkey.id),
        )
        return member, ""


class PasskeySignInView(_Public):
    """Step 2: the browser's signed answer; returns the usual token pair."""

    throttle_classes = [PasskeySignInThrottle]

    @extend_schema(request=PasskeySignInSerializer, responses=TokenResponseSerializer)
    def post(self, request):
        body = PasskeySignInSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        tenant_id = (data.get("tenant") or request.META.get(TENANT_HEADER, "")).strip()
        member, reason = verify_sign_in(
            request,
            data["challengeId"],
            _credential_dict(data["credential"]),
            tenant_id,
            any_tenant=data["client"] == "mobile",
        )
        if reason == "wrong_tenant":
            raise exceptions.PermissionDenied({"detail": WRONG_SITE, "code": "other_organization"})
        if member is None:
            raise exceptions.AuthenticationFailed(BAD_PASSKEY)
        return _signed_in(member, request, data)


# --- managing your own passkeys --------------------------------------------------
class _Self(APIView):
    # Under /api/auth/, so reachable while an admin still has to set up an authenticator.
    permission_classes = [IsActiveMember]


class PasskeyListView(_Self):
    @extend_schema(responses=PasskeyListSerializer)
    def get(self, request):
        member = request.user
        with rls.bypass():
            passkeys = [_summary(p) for p in Passkey.objects.filter(member=member)]
        reason = can_add(member) or ""
        return Response(
            {
                "passkeys": passkeys,
                "canAdd": not reason,
                "reason": reason,
                "needsPassword": bool(member.password),
            }
        )


class PasskeyRegisterOptionsView(_Self):
    """Start adding a passkey for this device (asks for the password when there is one)."""

    @extend_schema(
        request=PasskeyRegisterOptionsSerializer, responses=PasskeyOptionsResponseSerializer
    )
    def post(self, request):
        body = PasskeyRegisterOptionsSerializer(data=request.data or {})
        body.is_valid(raise_exception=True)
        member = request.user
        rp_id, _origin = rp_for(request)
        reason = can_add(member)
        if reason:
            raise exceptions.PermissionDenied(reason)
        if member.password and not member.check_password(body.validated_data.get("password", "")):
            raise exceptions.ValidationError({"password": "Enter your current password."})
        with rls.bypass(), transaction.atomic():
            existing = list(Passkey.objects.filter(member=member))
            if len(existing) >= settings.PASSKEYS_PER_MEMBER:
                raise exceptions.ValidationError(
                    {"detail": "You have the most passkeys allowed. Remove one first."}
                )
            challenge = _new_challenge(PasskeyChallenge.Purpose.REGISTER, rp_id, member)
        options = generate_registration_options(
            rp_id=rp_id,
            rp_name=settings.PASSKEY_RP_NAME,
            user_id=member.id.bytes,
            user_name=member.email,
            user_display_name=member.display_name or member.email,
            challenge=bytes(challenge.challenge),
            timeout=settings.PASSKEY_CHALLENGE_TTL * 1000,
            authenticator_selection=AuthenticatorSelectionCriteria(
                resident_key=ResidentKeyRequirement.REQUIRED,
                user_verification=UserVerificationRequirement.REQUIRED,
            ),
            exclude_credentials=[_descriptor(p) for p in existing],
        )
        return Response(
            {"challengeId": str(challenge.id), "publicKey": json.loads(options_to_json(options))}
        )


class PasskeyRegisterView(_Self):
    """Finish adding a passkey with the browser's answer."""

    @extend_schema(request=PasskeyRegisterSerializer, responses=PasskeySerializer)
    def post(self, request):
        body = PasskeyRegisterSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        member = request.user
        rp_id, origin = rp_for(request)
        credential = _credential_dict(body.validated_data["credential"])
        with rls.bypass(), transaction.atomic():
            challenge = _take_challenge(
                body.validated_data["challengeId"], PasskeyChallenge.Purpose.REGISTER, rp_id
            )
            if challenge is None or challenge.member_id != member.id:
                raise exceptions.ValidationError(
                    {"detail": "That took too long. Try adding the passkey again."}
                )
            try:
                verified = verify_registration_response(
                    credential=credential,
                    expected_challenge=bytes(challenge.challenge),
                    expected_rp_id=rp_id,
                    expected_origin=expected_origins(origin),
                    require_user_verification=True,
                )
            except (InvalidRegistrationResponse, ValueError, KeyError, TypeError) as exc:
                log.info("Passkey registration refused: %s", exc)
                raise exceptions.ValidationError(
                    {"detail": "This device's passkey couldn't be checked. Try again."}
                ) from exc
            if Passkey.objects.filter(credential_id=verified.credential_id).exists():
                raise exceptions.ValidationError({"detail": "That passkey is already added."})
            name = (body.validated_data.get("name") or "").strip() or device_name(
                request.META.get("HTTP_USER_AGENT", "")
            )
            passkey = Passkey.objects.create(
                member=member,
                credential_id=verified.credential_id,
                public_key=verified.credential_public_key,
                sign_count=verified.sign_count,
                transports=[
                    t
                    for t in (credential.get("response") or {}).get("transports") or []
                    if isinstance(t, str)
                ][:8],
                aaguid=str(verified.aaguid or "")[:36],
                backed_up=verified.credential_backed_up,
                name=name[:60],
            )
            record(
                action="auth.passkey.added",
                actor=member,
                tenant=member.tenant,
                target=passkey,
                name=passkey.name,
                synced=passkey.backed_up,
            )
            _tell_owner(member, passkey.name, added=True)
        return Response(_summary(passkey), status=status.HTTP_201_CREATED)


def _tell_owner(member, device: str, *, added: bool) -> None:
    """Security notice to the account's own address, after the commit.

    A new way to sign in is exactly what someone with a stolen password would add, so
    the owner hears about every add and remove (urgent: it skips the hourly reserve).
    """
    if not member.email:
        return
    from apps.accounts.emails import _base_url
    from apps.mailer import content, outbox
    from apps.mailer.i18n import lang_for

    message = content.passkey_changed(
        member.label, device, added, _base_url(member) + "/", lang=lang_for(member)
    )
    kind = "passkey_added" if added else "passkey_removed"

    def go() -> None:
        try:
            outbox.send(
                kind, member.email, message, tenant=member.tenant, member=member, urgent=True
            )
        except Exception:  # noqa: BLE001 - the passkey change itself already happened
            log.warning("passkey notice not queued", exc_info=True)

    transaction.on_commit(go)


class PasskeyDetailView(_Self):
    """Rename or remove one of your own passkeys."""

    def _own(self, request, passkey_id) -> Passkey:
        return get_object_or_404(
            Passkey.objects.select_for_update(), pk=passkey_id, member=request.user
        )

    @extend_schema(request=PasskeyRenameSerializer, responses=PasskeySerializer)
    def patch(self, request, passkey_id):
        body = PasskeyRenameSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        member = request.user
        with rls.bypass(), transaction.atomic():
            passkey = self._own(request, passkey_id)
            old = passkey.name
            passkey.name = body.validated_data["name"].strip()[:60] or old
            passkey.save(update_fields=["name"])
            record(
                action="auth.passkey.renamed",
                actor=member,
                tenant=member.tenant,
                target=passkey,
                old=old,
                new=passkey.name,
            )
        return Response(_summary(passkey))

    @extend_schema(request=None, responses={204: None})
    def delete(self, request, passkey_id):
        member = request.user
        with rls.bypass(), transaction.atomic():
            passkey = self._own(request, passkey_id)
            record(
                action="auth.passkey.removed",
                actor=member,
                tenant=member.tenant,
                target=passkey,
                name=passkey.name,
            )
            _tell_owner(member, passkey.name, added=False)
            passkey.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
