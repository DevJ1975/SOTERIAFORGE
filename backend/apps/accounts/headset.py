"""Sign a VR headset (Meta Quest) in to Forge with a short code.

A headset has no keyboard anyone wants to type a password on, so it borrows a sign-in
the learner already has (the OAuth "device code" pattern, RFC 8628):

1. The headset calls `auth/headset/start` and gets a long `deviceCode` (kept secret on
   the headset) and a short `userCode` such as `KQ7F-M3TX`, which it shows in VR.
2. The learner opens the Forge app on their phone or computer, where they are already
   signed in, and types the short code on the "Link a headset" page
   (`auth/headset/approve`).
3. Meanwhile the headset polls `auth/headset/token` with the long code. Once approved
   it receives an access token and a refresh token (client "mobile", so the refresh
   token comes in the body) exactly once. From then on it refreshes and signs out with
   the normal `auth/refresh` and `auth/logout`.

Rules:

- Codes expire after `HEADSET_CODE_TTL` seconds and can be spent once.
- Only hashes of the device secret are stored; the short code is useless without it.
- Approval needs a signed-in member (so any authenticator check already happened) and
  is recorded in the audit trail. The member can end the headset's sign-in like any
  other session (Security page, "Sign out everywhere").
"""

import hashlib
import hmac
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import exceptions, serializers, status
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle
from rest_framework.views import APIView

from apps.audit.models import record
from apps.tenants import rls

from . import tokens
from .auth_views import _Public, _tokens_response
from .models import HeadsetCode, Member

# No 0/O, 1/I/L, 2/Z, 5/S, 8/B: easy to read off a headset and type on a phone.
ALPHABET = "ACDEFGHJKMNPQRTUVWXY3467"
BAD_CODE = "That code didn't work. Check the code on the headset, or start again there."


class HeadsetStartThrottle(AnonRateThrottle):
    scope = "headset_start"


class HeadsetPollThrottle(AnonRateThrottle):
    scope = "headset_poll"


class HeadsetApproveThrottle(UserRateThrottle):
    scope = "headset_approve"


def _hash(secret: str) -> str:
    key = settings.SECRET_KEY.encode()
    return hmac.new(key, f"headset:{secret}".encode(), hashlib.sha256).hexdigest()


def _new_user_code() -> str:
    raw = "".join(secrets.choice(ALPHABET) for _ in range(8))
    return f"{raw[:4]}-{raw[4:]}"


def normalize(code: str) -> str:
    """What the learner typed, as stored: upper case, any spaces or dashes ignored."""
    raw = "".join(ch for ch in code.upper() if ch.isalnum())
    return f"{raw[:4]}-{raw[4:]}" if len(raw) == 8 else ""


class StartSerializer(serializers.Serializer):
    label = serializers.CharField(required=False, allow_blank=True, max_length=80, default="")


class StartResponseSerializer(serializers.Serializer):
    deviceCode = serializers.CharField()  # noqa: N815
    userCode = serializers.CharField()  # noqa: N815
    verifyUrl = serializers.CharField(allow_blank=True)  # noqa: N815
    expiresIn = serializers.IntegerField()  # noqa: N815
    interval = serializers.IntegerField()


class HeadsetStartView(_Public):
    throttle_classes = [HeadsetStartThrottle]

    @extend_schema(request=StartSerializer, responses={201: StartResponseSerializer})
    def post(self, request):
        body = StartSerializer(data=request.data or {})
        body.is_valid(raise_exception=True)
        device = secrets.token_urlsafe(32)
        with rls.bypass():
            # Clear out codes nobody used, so the table stays small.
            HeadsetCode.objects.filter(expires_at__lt=timezone.now() - timedelta(days=1)).delete()
            for _ in range(5):
                user_code = _new_user_code()
                live = HeadsetCode.objects.filter(
                    user_code=user_code, expires_at__gt=timezone.now(), used_at__isnull=True
                )
                if not live.exists():
                    break
            HeadsetCode.objects.create(
                user_code=user_code,
                device_hash=_hash(device),
                label=body.validated_data["label"].strip(),
                expires_at=timezone.now() + timedelta(seconds=settings.HEADSET_CODE_TTL),
            )
        return Response(
            {
                "deviceCode": device,
                "userCode": user_code,
                "verifyUrl": settings.HEADSET_VERIFY_URL,
                "expiresIn": settings.HEADSET_CODE_TTL,
                "interval": settings.HEADSET_POLL_INTERVAL,
            },
            status=status.HTTP_201_CREATED,
        )


class TokenSerializer(serializers.Serializer):
    deviceCode = serializers.CharField(max_length=200)  # noqa: N815


class HeadsetTokenView(_Public):
    """202 while waiting for the learner, 200 with tokens once, then 400."""

    throttle_classes = [HeadsetPollThrottle]

    @extend_schema(request=TokenSerializer, responses={200: None, 202: None, 400: None})
    def post(self, request):
        body = TokenSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        now = timezone.now()
        with rls.bypass(), transaction.atomic():
            code = (
                HeadsetCode.objects.select_for_update(of=("self",))
                .select_related("member", "member__tenant")
                .filter(device_hash=_hash(body.validated_data["deviceCode"]))
                .first()
            )
            if code is None or code.used_at is not None:
                raise exceptions.ValidationError({"status": "invalid"})
            if code.approved_at is None:
                if code.expires_at <= now:
                    raise exceptions.ValidationError({"status": "expired"})
                return Response({"status": "pending"}, status=status.HTTP_202_ACCEPTED)
            member = code.member
            if member is None or member.status != Member.Status.ACTIVE:
                raise exceptions.ValidationError({"status": "invalid"})
            code.used_at = now
            code.save(update_fields=["used_at"])
            refresh = tokens.issue_refresh(member)
            record(
                action="auth.headset.signed_in",
                actor=member,
                tenant=member.tenant,
                target=member,
                label=code.label,
            )
        response = _tokens_response(member, refresh, "mobile")
        response.data["member"] = {"id": str(member.pk), "name": member.label}
        # A superadmin has no tenant of their own: the headset sends this tenant in
        # X-Forge-Tenant, the one they were visiting when they approved it.
        response.data["tenant"] = (
            member.tenant_id if member.tenant_id else code.tenant_id_at_approval or None
        )
        return response


class ApproveSerializer(serializers.Serializer):
    userCode = serializers.CharField(max_length=20)  # noqa: N815


class HeadsetApproveView(APIView):
    """The signed-in learner types the code the headset shows."""

    throttle_classes = [HeadsetApproveThrottle]

    @extend_schema(request=ApproveSerializer, responses={200: None, 404: None})
    def post(self, request):
        body = ApproveSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        user_code = normalize(body.validated_data["userCode"])
        if not user_code:
            raise exceptions.NotFound(BAD_CODE)
        now = timezone.now()
        member = request.user
        tenant = getattr(request, "tenant", None)
        with rls.bypass(), transaction.atomic():
            code = (
                HeadsetCode.objects.select_for_update()
                .filter(
                    user_code=user_code,
                    approved_at__isnull=True,
                    used_at__isnull=True,
                    expires_at__gt=now,
                )
                .first()
            )
            if code is None:
                raise exceptions.NotFound(BAD_CODE)
            code.member = member
            code.tenant_id_at_approval = tenant.pk if tenant is not None else ""
            code.approved_at = now
            code.save(update_fields=["member", "tenant_id_at_approval", "approved_at"])
            record(
                action="auth.headset.approved",
                actor=member,
                tenant=tenant,
                target=member,
                label=code.label,
            )
        return Response({"label": code.label or "Headset", "name": member.label})
