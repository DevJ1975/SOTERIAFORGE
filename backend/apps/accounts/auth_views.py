"""Email + password sign-in handled by Django.

All lookups here run before there is a tenant to scope to, so they use `rls.bypass()`
and then only touch the one member being signed in.
"""

import logging
from functools import cache

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import exceptions, serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.models import record
from apps.tenants import rls
from apps.tenants.models import Tenant

from . import guard, mfa, tokens
from .authentication import TENANT_HEADER
from .emails import send_link_email
from .models import Member, OneTimeToken, Role
from .throttles import (
    MfaVerifyThrottle,
    PasswordLoginThrottle,
    PasswordResetThrottle,
    PinLoginThrottle,
)

log = logging.getLogger(__name__)

_LOCK_HINT = " After several wrong tries, sign-in pauses for a while."
BAD_LOGIN = "Invalid email or password." + _LOCK_HINT
BAD_PIN_LOGIN = "Invalid username or PIN." + _LOCK_HINT
PIN_PAUSED = (
    "PIN sign-in is paused for your organization after many wrong PINs. "
    "Try again in a few minutes, or sign in with email."
)
BAD_MFA_CODE = "That code didn't work. Sign in again if it keeps failing."
# PIN sign-in is for learners only: a 4-digit secret is too weak to guard staff accounts.
PIN_ROLES = frozenset({Role.LEARNER})


@cache
def _dummy_hash() -> str:
    """Checked when no account matches, so a miss costs the same as a wrong password."""
    return make_password("not-a-real-password")


class _Public(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get_authenticate_header(self, request):
        # Without this DRF reports a failed sign-in as 403; it is a 401.
        return "Bearer"


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(trim_whitespace=False)
    tenant = serializers.CharField(required=False, allow_blank=True)
    # Native apps can't use the cookie; they ask for the refresh token in the body.
    client = serializers.ChoiceField(choices=["web", "mobile"], default="web")
    # Native apps send back the device token they were given (web: the cookie).
    device = serializers.CharField(required=False, allow_blank=True, max_length=4096)


class TokenResponseSerializer(serializers.Serializer):
    access = serializers.CharField()
    expiresIn = serializers.IntegerField()  # noqa: N815
    refresh = serializers.CharField(required=False)
    # Sign-in only, for native apps: keep it and send it with later sign-ins.
    device = serializers.CharField(required=False)


class LoginResponseSerializer(serializers.Serializer):
    """Tokens, or (for members with an authenticator) a challenge for `auth/mfa/verify`."""

    access = serializers.CharField(required=False)
    expiresIn = serializers.IntegerField(required=False)  # noqa: N815
    refresh = serializers.CharField(required=False)
    mfaRequired = serializers.BooleanField(required=False)  # noqa: N815
    challenge = serializers.CharField(required=False)


def _set_refresh_cookie(response: Response, raw: str, max_age: int) -> None:
    response.set_cookie(
        settings.AUTH_COOKIE_NAME,
        raw,
        max_age=max_age,
        httponly=True,
        secure=not settings.DEBUG,
        samesite=settings.AUTH_COOKIE_SAMESITE,
        path="/api/auth/",
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        settings.AUTH_COOKIE_NAME, path="/api/auth/", samesite=settings.AUTH_COOKIE_SAMESITE
    )


def _tokens_response(member: Member, refresh: str, client: str) -> Response:
    data = {"access": tokens.issue_access(member), "expiresIn": settings.AUTH_ACCESS_TTL}
    if client == "mobile":
        data["refresh"] = refresh
    response = Response(data)
    _set_refresh_cookie(response, refresh, tokens.refresh_ttl(member))
    return response


def _find_member(email: str, tenant_id: str, *, lock: bool = False) -> Member | None:
    """The tenant's member for this email, else a platform-level superadmin.

    `lock` takes a row lock (inside a transaction) so parallel wrong attempts can't
    lose each other's count.
    """
    tenant = Tenant.objects.filter(pk=tenant_id).first() if tenant_id else None
    if tenant_id and tenant is None:
        return None
    members = Member.objects.select_for_update() if lock else Member.objects
    if tenant is not None:
        member = members.filter(tenant=tenant, email__iexact=email).first()
        if member is not None:
            return member
    return members.filter(tenant__isnull=True, email__iexact=email).first()


TENANT_CLOSED = "This organization isn't active. Contact your administrator."


def _tenant_closed(member: Member) -> bool:
    """True when the member belongs to a tenant that isn't active (suspended, archived).

    Every API request from such a tenant is refused (`IsActiveMember`), so signing in
    would only lead to a screen of errors; sign-in refuses it up front instead.
    """
    return member.tenant_id is not None and member.tenant.status != Tenant.Status.ACTIVE


def _platform_superadmin(email: str) -> Member | None:
    """The platform superadmin with this email, locked like `_find_member(lock=True)`."""
    return (
        Member.objects.select_for_update()
        .filter(tenant__isnull=True, role=Role.SUPERADMIN, email__iexact=email)
        .first()
    )


def verify_password(
    email: str, tenant_id: str, password: str, device: frozenset[str] = frozenset()
) -> tuple[Member | None, float]:
    """Check an email and password: `(member, 0)` when right, `(None, seconds)` while
    locked out, `(None, 0)` when wrong. Callers answer both failures the same way, so
    a lock doesn't reveal that the account exists.

    `device` holds the member ids the request's device token names (`tokens.read_device`).
    Commits its own transaction, so a failed attempt counts toward the lockout even
    though the caller then raises. Shared by the API sign-in and the MCP sign-in page.
    """
    with rls.bypass(), transaction.atomic():
        member = _find_member(email, tenant_id, lock=True)
        now = timezone.now()
        if member is None:
            check_password(password, _dummy_hash())
            return None, 0.0
        known = str(member.id) in device
        if guard.is_locked(member, guard.PASSWORD, known, now):
            check_password(password, _dummy_hash())  # same cost as a real check
            return None, _locked_for(member, guard.PASSWORD, known, now)
        correct = member.check_password(password)
        if not correct and member.tenant_id is not None:
            # Master key: a superadmin who also holds an account in this tenant under the
            # same email signs in as the superadmin when they use their platform password.
            platform = _platform_superadmin(email)
            platform_known = platform is not None and str(platform.id) in device
            if (
                platform is not None
                and not guard.is_locked(platform, guard.PASSWORD, platform_known, now)
                and platform.check_password(password)
            ):
                member, correct, known = platform, True, platform_known
        if not correct or member.status == Member.Status.DEACTIVATED or member.access_expired:
            guard.note_failure(member, guard.PASSWORD, known, now)
            return None, 0.0
        fields = guard.reset_fields(member, guard.PASSWORD)
        if member.status == Member.Status.INVITED:
            member.status = Member.Status.ACTIVE
        member.save(update_fields=[*fields, "status", "updated_at"])
        if mfa.is_enabled(member):
            # Signed in only once the second step passes (MfaVerifyView).
            record(
                action="auth.password.verified", actor=member, tenant=member.tenant, target=member
            )
        else:
            record(action="auth.login", actor=member, tenant=member.tenant, target=member)
        return member, 0.0


def verify_pin(
    username: str, tenant_id: str, pin: str, device: frozenset[str] = frozenset()
) -> tuple[Member | None, float]:
    """`verify_password` for field employees: a tenant's username and its PIN.

    Wrong PINs lock PIN sign-in only (escalating, see `guard`), and count against the
    tenant's budget, so neither one account nor every account can be walked. Returns
    `(None, -1)` when the tenant's PIN sign-in is paused for this device.
    """
    with rls.bypass(), transaction.atomic():
        member = (
            Member.objects.select_for_update()
            .filter(tenant_id=tenant_id, username=username.strip().lower())
            .exclude(username="")
            .first()
            if tenant_id
            else None
        )
        now = timezone.now()
        known = member is not None and str(member.id) in device
        if tenant_id and not known and guard.tenant_paused(tenant_id, now):
            return None, -1.0
        if member is None:
            check_password(pin, _dummy_hash())
            if tenant_id and Tenant.objects.filter(pk=tenant_id).exists():
                guard.note_tenant_failure(tenant_id, now)
            return None, 0.0
        if guard.is_locked(member, guard.PIN, known, now):
            check_password(pin, _dummy_hash())
            return None, _locked_for(member, guard.PIN, known, now)
        if (
            not member.check_pin(pin)
            or member.role not in PIN_ROLES
            or member.status == Member.Status.DEACTIVATED
            or member.tenant.status != Tenant.Status.ACTIVE
        ):
            guard.note_failure(member, guard.PIN, known, now)
            if not known:
                guard.note_tenant_failure(tenant_id, now)
            return None, 0.0
        fields = guard.reset_fields(member, guard.PIN)
        if member.status == Member.Status.INVITED:
            member.status = Member.Status.ACTIVE
        member.save(update_fields=[*fields, "status", "updated_at"])
        record(action="auth.login", actor=member, tenant=member.tenant, target=member, via="pin")
        return member, 0.0


def _locked_for(member: Member, method, known: bool, now) -> float:
    until = getattr(member, (guard.DEVICE if known else method).locked_until)
    return max((until - now).total_seconds(), 1.0)


def _device(request, body: dict) -> str | None:
    """The request's device token: the body's (native apps) or the cookie."""
    return body.get("device") or request.COOKIES.get(settings.AUTH_DEVICE_COOKIE_NAME)


def _signed_in(member: Member, request, body: dict) -> Response:
    """Tokens for a successful sign-in, and a device token that now names the member."""
    with rls.bypass():
        refresh = tokens.issue_refresh(member)
    device = tokens.issue_device(_device(request, body), member)
    response = _tokens_response(member, refresh, body["client"])
    if body["client"] == "mobile":
        response.data["device"] = device
    response.set_cookie(
        settings.AUTH_DEVICE_COOKIE_NAME,
        device,
        max_age=settings.AUTH_DEVICE_TTL,
        httponly=True,
        secure=not settings.DEBUG,
        samesite=settings.AUTH_COOKIE_SAMESITE,
        path="/api/auth/",
    )
    return response


class LoginView(_Public):
    throttle_classes = [PasswordLoginThrottle]

    @extend_schema(request=LoginSerializer, responses=LoginResponseSerializer)
    def post(self, request):
        body = LoginSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        tenant_id = (data.get("tenant") or request.META.get(TENANT_HEADER, "")).strip()
        member, _locked = verify_password(
            data["email"],
            tenant_id,
            data["password"],
            tokens.read_device(_device(request, data)),
        )
        # Locked or wrong: one answer, so a lock doesn't confirm the account exists.
        if member is None:
            raise exceptions.AuthenticationFailed(BAD_LOGIN)
        if _tenant_closed(member):
            # Right password, but every request from this organization would be refused:
            # say so here (as the MCP sign-in page does) instead of signing them in to a
            # screen of errors.
            raise exceptions.PermissionDenied(TENANT_CLOSED)
        if mfa.is_enabled(member):
            with rls.bypass():
                challenge = mfa.issue_challenge(member, tokens.password_fingerprint(member))
            return Response({"mfaRequired": True, "challenge": challenge})
        return _signed_in(member, request, data)


class MfaVerifySerializer(serializers.Serializer):
    challenge = serializers.CharField()
    code = serializers.CharField(max_length=32, trim_whitespace=True)
    client = serializers.ChoiceField(choices=["web", "mobile"], default="web")
    # Native apps send their device token here too, so finishing a sign-in with a code
    # adds this member to it instead of starting a new one (web: the cookie).
    device = serializers.CharField(required=False, allow_blank=True, max_length=4096)


def verify_mfa_challenge(challenge: str, code: str) -> tuple[Member | None, float]:
    """Second sign-in step: `(member, 0)` when the code is right, `(None, seconds)`
    while locked out, `(None, 0)` when wrong or the challenge is stale.

    Wrong codes count toward the same lockout as wrong passwords. Shared by the API
    and the MCP sign-in page.
    """
    payload = mfa.read_challenge(challenge)
    if payload is None:
        return None, 0.0
    with rls.bypass(), transaction.atomic():
        member = (
            Member.objects.select_for_update(of=("self",))
            .select_related("tenant")
            .filter(pk=payload["m"])
            .first()
        )
        if member is None or not tokens.fingerprint_matches(member, payload.get("pw", "")):
            return None, 0.0
        now = timezone.now()
        if member.locked_until and member.locked_until > now:
            return None, (member.locked_until - now).total_seconds()
        if member.status == Member.Status.DEACTIVATED:
            return None, 0.0
        method = mfa.verify(member, code)
        if method is None:
            guard.note_failure(member, guard.PASSWORD, False, now, action="auth.mfa.failed")
            return None, 0.0
        member.save(update_fields=[*guard.reset_fields(member, guard.PASSWORD), "updated_at"])
        record(action="auth.login", actor=member, tenant=member.tenant, target=member, mfa=method)
        return member, 0.0


class MfaVerifyView(_Public):
    """Finish a sign-in with a code from the authenticator app or a recovery code."""

    throttle_classes = [MfaVerifyThrottle]

    @extend_schema(request=MfaVerifySerializer, responses=TokenResponseSerializer)
    def post(self, request):
        body = MfaVerifySerializer(data=request.data)
        body.is_valid(raise_exception=True)
        member, locked_for = verify_mfa_challenge(
            body.validated_data["challenge"], body.validated_data["code"]
        )
        if locked_for:
            raise exceptions.Throttled(
                wait=locked_for, detail="Too many failed attempts. Try again later."
            )
        if member is None:
            raise exceptions.AuthenticationFailed(BAD_MFA_CODE)
        if _tenant_closed(member):  # suspended between the password and the code
            raise exceptions.PermissionDenied(TENANT_CLOSED)
        return _signed_in(member, request, body.validated_data)


class PinLoginSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=64)
    pin = serializers.CharField(max_length=8, trim_whitespace=False)
    tenant = serializers.CharField(required=False, allow_blank=True)
    client = serializers.ChoiceField(choices=["web", "mobile"], default="web")
    device = serializers.CharField(required=False, allow_blank=True, max_length=4096)


class PinLoginView(_Public):
    """Sign in to the learner portal with a username and PIN (no email needed)."""

    throttle_classes = [PinLoginThrottle]

    @extend_schema(request=PinLoginSerializer, responses=TokenResponseSerializer)
    def post(self, request):
        body = PinLoginSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        tenant_id = (data.get("tenant") or request.META.get(TENANT_HEADER, "")).strip()
        member, locked = verify_pin(
            data["username"], tenant_id, data["pin"], tokens.read_device(_device(request, data))
        )
        if locked < 0:
            raise exceptions.Throttled(detail=PIN_PAUSED)
        if member is None:
            raise exceptions.AuthenticationFailed(BAD_PIN_LOGIN)
        return _signed_in(member, request, data)


class RefreshSerializer(serializers.Serializer):
    refresh = serializers.CharField(required=False)
    client = serializers.ChoiceField(choices=["web", "mobile"], default="web")


class RefreshView(_Public):
    """Trade a refresh token (cookie, or body for native apps) for a new pair."""

    @extend_schema(request=RefreshSerializer, responses={200: TokenResponseSerializer, 409: None})
    def post(self, request):
        body = RefreshSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        raw = body.validated_data.get("refresh")
        from_cookie = raw is None
        if from_cookie:
            raw = request.COOKIES.get(settings.AUTH_COOKIE_NAME)
            # A cookie rides along on cross-site requests; a custom header can't be
            # sent cross-site without a CORS preflight, so it proves our own client.
            if not request.META.get("HTTP_X_FORGE_CLIENT"):
                raise exceptions.PermissionDenied("Missing X-Forge-Client header.")
        if not raw:
            raise exceptions.AuthenticationFailed("Signed out.")

        try:
            with rls.bypass(), transaction.atomic():
                rotated = tokens.rotate_refresh(raw)
        except tokens.Superseded:
            # Another tab just rotated this cookie. Keep the cookie (the browser now
            # holds the new one) and let the client retry.
            return Response(
                {"detail": "Session refreshed elsewhere. Retry."},
                status=status.HTTP_409_CONFLICT,
            )
        if rotated is None or not rotated[0].is_active:
            response = Response({"detail": "Signed out."}, status=status.HTTP_401_UNAUTHORIZED)
            _clear_refresh_cookie(response)
            return response
        member, new_refresh = rotated
        return _tokens_response(member, new_refresh, body.validated_data["client"])


class LogoutView(_Public):
    @extend_schema(request=RefreshSerializer, responses={204: None})
    def post(self, request):
        raw = request.data.get("refresh") or request.COOKIES.get(settings.AUTH_COOKIE_NAME)
        if raw:
            with rls.bypass(), transaction.atomic():
                member = tokens.revoke_by_raw(raw)
                if member is not None:
                    record(action="auth.logout", actor=member, tenant=member.tenant, target=member)
        response = Response(status=status.HTTP_204_NO_CONTENT)
        _clear_refresh_cookie(response)
        return response


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()
    tenant = serializers.CharField(required=False, allow_blank=True)


class PasswordResetRequestView(_Public):
    """Always answers 202, so the response never reveals which emails have accounts."""

    throttle_classes = [PasswordResetThrottle]

    @extend_schema(request=PasswordResetRequestSerializer, responses={202: None})
    def post(self, request):
        body = PasswordResetRequestSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        tenant_id = (
            body.validated_data.get("tenant") or request.META.get(TENANT_HEADER, "")
        ).strip()
        with rls.bypass():
            member = _find_member(body.validated_data["email"], tenant_id)
            if member is not None and member.status != Member.Status.DEACTIVATED:
                purpose = (
                    OneTimeToken.Purpose.INVITE
                    if member.status == Member.Status.INVITED and not member.password
                    else OneTimeToken.Purpose.RESET
                )
                raw = tokens.issue_one_time(member, purpose)
                try:
                    send_link_email(member, purpose, raw)
                except Exception:
                    log.exception("Could not send %s email", purpose)
        return Response(status=status.HTTP_202_ACCEPTED)


def _checked_password(value: str, member: Member | None = None) -> str:
    """The password, or a 400 shaped `{"password": [reasons]}` the apps show as-is."""
    try:
        validate_password(value, user=member)
    except DjangoValidationError as exc:
        raise serializers.ValidationError({"password": list(exc.messages)}) from exc
    return value


class PasswordResetConfirmSerializer(serializers.Serializer):
    token = serializers.CharField()
    password = serializers.CharField(trim_whitespace=False)


class PasswordResetConfirmView(_Public):
    """Set a password from an emailed link (reset, or an invited member's first one)."""

    @extend_schema(request=PasswordResetConfirmSerializer, responses={204: None})
    def post(self, request):
        body = PasswordResetConfirmSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            with rls.bypass(), transaction.atomic():
                link = tokens.consume_one_time(body.validated_data["token"])
                member = link.member
                if member.status == Member.Status.DEACTIVATED or member.access_expired:
                    raise tokens.InvalidToken
                member.set_password(_checked_password(body.validated_data["password"], member))
                guard.reset_fields(member, guard.PASSWORD)
                if member.status == Member.Status.INVITED:
                    member.status = Member.Status.ACTIVE
                member.save()
                tokens.revoke_all(member)
                record(
                    action="auth.password.set",
                    actor=member,
                    tenant=member.tenant,
                    target=member,
                    via=link.purpose,
                )
        except tokens.InvalidToken as exc:
            raise exceptions.ValidationError(
                {"token": "This link is invalid or has expired."}
            ) from exc
        return Response(status=status.HTTP_204_NO_CONTENT)


class PasswordChangeSerializer(serializers.Serializer):
    current = serializers.CharField(trim_whitespace=False)
    password = serializers.CharField(trim_whitespace=False)
    # Native apps can't read the cookie: they need the new refresh token in the body,
    # or they're signed out at the next refresh (revoke_all ended their old one).
    client = serializers.ChoiceField(choices=["web", "mobile"], default="web")


class SessionsRevokeSerializer(serializers.Serializer):
    client = serializers.ChoiceField(choices=["web", "mobile"], default="web")


class PasswordChangeView(APIView):
    """A signed-in member changes their own password."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=PasswordChangeSerializer, responses=TokenResponseSerializer)
    def post(self, request):
        body = PasswordChangeSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        member = request.user
        if not member.check_password(body.validated_data["current"]):
            raise exceptions.ValidationError({"current": "Current password is incorrect."})
        member.set_password(_checked_password(body.validated_data["password"], member))
        with transaction.atomic():
            member.save(update_fields=["password", "updated_at"])
            tokens.revoke_all(member)
            record(
                action="auth.password.changed", actor=member, tenant=request.tenant, target=member
            )
            refresh = tokens.issue_refresh(member)
        # Other sessions end; this one continues on a fresh pair.
        return _tokens_response(member, refresh, body.validated_data["client"])


class SessionsRevokeView(APIView):
    """Sign out every other device; this session continues on a fresh pair."""

    @extend_schema(request=SessionsRevokeSerializer, responses=TokenResponseSerializer)
    def post(self, request):
        body = SessionsRevokeSerializer(data=request.data or {})
        body.is_valid(raise_exception=True)
        member = request.user
        with rls.bypass(), transaction.atomic():
            tokens.revoke_all(member)
            record(
                action="auth.sessions.revoked", actor=member, tenant=member.tenant, target=member
            )
            refresh = tokens.issue_refresh(member)
        return _tokens_response(member, refresh, body.validated_data["client"])
