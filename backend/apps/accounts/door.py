"""A private, unlisted sign-in page for platform superadmins.

Reached at `https://app.<root>/door#<key>`. The key (`FORGE_SUPERADMIN_DOOR_KEY`) sits
after `#`, so browsers never send it in the URL and it stays out of proxy and server
logs; the page posts it in the request body. The key alone grants nothing: it only
lets the form appear. Signing in still takes a platform superadmin's email and
password and, when they have one, their authenticator code, with the same account
lockout as every other sign-in.

SOC 2 (CC6.1, CC6.6, CC7.2): no key configured means the page is off; a wrong key
answers 404 like any unknown path; requests are rate limited per IP far more tightly
than the public sign-in (`FORGE_SUPERADMIN_DOOR_RATE`); and every attempt, right or
wrong, is written to the audit trail as `auth.door.*`.
"""

import hmac

from django.conf import settings
from django.db import transaction
from drf_spectacular.utils import extend_schema
from rest_framework import exceptions, serializers
from rest_framework.response import Response

from apps.audit.models import record
from apps.tenants import rls

from . import mfa, tokens
from .auth_views import (
    BAD_LOGIN,
    LoginResponseSerializer,
    _device,
    _Public,
    _signed_in,
    verify_password,
)
from .models import Role
from .throttles import SuperadminDoorThrottle


def door_open(key: str) -> bool:
    """Whether `key` is the configured door key (constant time)."""
    expected = settings.SUPERADMIN_DOOR_KEY
    if len(expected) < settings.SUPERADMIN_DOOR_MIN_KEY_LENGTH:
        return False  # off, or too short to be safe
    return hmac.compare_digest(key.encode(), expected.encode())


def _audit(action: str, **details) -> None:
    with rls.bypass(), transaction.atomic():
        record(action=action, **details)


class DoorKeySerializer(serializers.Serializer):
    key = serializers.CharField(max_length=256, trim_whitespace=True)


class DoorLoginSerializer(DoorKeySerializer):
    email = serializers.EmailField()
    password = serializers.CharField(trim_whitespace=False)
    client = serializers.ChoiceField(choices=["web", "mobile"], default="web")
    device = serializers.CharField(required=False, allow_blank=True, max_length=4096)


def _check_key(request, serializer_class):
    body = serializer_class(data=request.data)
    if not body.is_valid() or not door_open(body.validated_data["key"]):
        _audit("auth.door.denied", reason="key")
        raise exceptions.NotFound()
    return body.validated_data


class DoorCheckView(_Public):
    """Whether the page's key is right, so it can show the form (204) or a 404."""

    throttle_classes = [SuperadminDoorThrottle]

    @extend_schema(request=DoorKeySerializer, responses={204: None, 404: None})
    def post(self, request):
        _check_key(request, DoorKeySerializer)
        return Response(status=204)


class DoorLoginView(_Public):
    """Sign in a platform superadmin through the private page.

    Answers like `auth/login`: tokens, or an MFA challenge for `auth/mfa/verify`.
    Only members with no tenant and the superadmin role get in; anyone else gets the
    same wrong-password answer.
    """

    throttle_classes = [SuperadminDoorThrottle]

    @extend_schema(request=DoorLoginSerializer, responses=LoginResponseSerializer)
    def post(self, request):
        data = _check_key(request, DoorLoginSerializer)
        member, _locked = verify_password(
            data["email"], "", data["password"], tokens.read_device(_device(request, data))
        )
        if member is None or member.tenant_id is not None or member.role != Role.SUPERADMIN:
            _audit(
                "auth.door.failed",
                actor=member,
                target=member,
                email=data["email"].strip().lower(),
            )
            raise exceptions.AuthenticationFailed(BAD_LOGIN)
        _audit("auth.door.used", actor=member, target=member, mfa=mfa.is_enabled(member))
        if mfa.is_enabled(member):
            with rls.bypass():
                challenge = mfa.issue_challenge(member, tokens.password_fingerprint(member))
            return Response({"mfaRequired": True, "challenge": challenge})
        return _signed_in(member, request, data)
