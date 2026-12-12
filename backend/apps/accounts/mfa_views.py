"""Managing two-step sign-in: a member's own authenticator, and staff resetting one."""

from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import exceptions, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.models import record
from apps.tenants import rls

from . import mfa, tokens
from .models import Member, Passkey, Role
from .permissions import HasTenantRole, IsActiveMember


class MfaStatusSerializer(serializers.Serializer):
    enabled = serializers.BooleanField()
    required = serializers.BooleanField()
    # True when the API serves this member nothing but sign-in and enrolment.
    enrolmentPending = serializers.BooleanField()  # noqa: N815
    recoveryCodesLeft = serializers.IntegerField()  # noqa: N815


def mfa_status(member: Member) -> dict:
    with rls.bypass():
        return {
            "enabled": mfa.is_enabled(member),
            "required": mfa.is_required(member),
            "enrolmentPending": mfa.enrolment_pending(member),
            "recoveryCodesLeft": mfa.recovery_codes_left(member),
        }


class MfaSetupSerializer(serializers.Serializer):
    secret = serializers.CharField()
    otpauthUri = serializers.CharField()  # noqa: N815
    qrSvg = serializers.CharField()  # noqa: N815


class CodeSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=32)


class RecoveryCodesSerializer(serializers.Serializer):
    recoveryCodes = serializers.ListField(child=serializers.CharField())  # noqa: N815


class DisableSerializer(serializers.Serializer):
    password = serializers.CharField(trim_whitespace=False)
    code = serializers.CharField(max_length=32)


class _Self(APIView):
    # Reachable while enrolment is pending: IsActiveMember lets /api/auth/ through.
    permission_classes = [IsActiveMember]


class MfaStatusView(_Self):
    @extend_schema(responses=MfaStatusSerializer)
    def get(self, request):
        return Response(mfa_status(request.user))


class MfaSetupView(_Self):
    """Start enrolment: a new secret to add to an authenticator app."""

    @extend_schema(request=None, responses=MfaSetupSerializer)
    def post(self, request):
        member = request.user
        with rls.bypass(), transaction.atomic():
            if mfa.is_enabled(member):
                raise exceptions.ValidationError(
                    {"detail": "Two-step sign-in is already on. Turn it off first to change apps."}
                )
            secret = mfa.begin_setup(member)
        uri = mfa.provisioning_uri(member, secret)
        return Response({"secret": secret, "otpauthUri": uri, "qrSvg": mfa.qr_svg(uri)})


class MfaConfirmView(_Self):
    """Finish enrolment with a code from the app; returns recovery codes (shown once)."""

    @extend_schema(request=CodeSerializer, responses=RecoveryCodesSerializer)
    def post(self, request):
        body = CodeSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        member = request.user
        with rls.bypass(), transaction.atomic():
            codes = mfa.confirm_setup(member, body.validated_data["code"])
            if codes is None:
                raise exceptions.ValidationError(
                    {"code": "That code didn't match. Try the next one."}
                )
            record(action="auth.mfa.enabled", actor=member, tenant=member.tenant, target=member)
        return Response({"recoveryCodes": codes})


class MfaRecoveryCodesView(_Self):
    """Replace the recovery codes (needs a current code)."""

    @extend_schema(request=CodeSerializer, responses=RecoveryCodesSerializer)
    def post(self, request):
        body = CodeSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        member = request.user
        with rls.bypass(), transaction.atomic():
            if mfa.verify(member, body.validated_data["code"]) is None:
                raise exceptions.ValidationError({"code": "That code didn't match."})
            codes = mfa.issue_recovery_codes(member)
            record(
                action="auth.mfa.recovery_codes.reset",
                actor=member,
                tenant=member.tenant,
                target=member,
            )
        return Response({"recoveryCodes": codes})


class MfaDisableView(_Self):
    """Turn two-step sign-in off (not allowed for roles that require it)."""

    @extend_schema(request=DisableSerializer, responses={204: None})
    def post(self, request):
        body = DisableSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        member = request.user
        if mfa.is_required(member):
            raise exceptions.PermissionDenied("Your role requires two-step sign-in.")
        if not member.check_password(body.validated_data["password"]):
            raise exceptions.ValidationError({"password": "Password is incorrect."})
        with rls.bypass(), transaction.atomic():
            if mfa.verify(member, body.validated_data["code"]) is None:
                raise exceptions.ValidationError({"code": "That code didn't match."})
            mfa.disable(member)
            record(action="auth.mfa.disabled", actor=member, tenant=member.tenant, target=member)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MemberMfaResetView(APIView):
    """Staff clear a member's authenticator (lost phone). Signs them out everywhere.

    Tenant admins reset members of their tenant; only a superadmin may reset another
    tenant admin, so one admin can't strip a peer's second factor.
    """

    permission_classes = [IsActiveMember, HasTenantRole]
    tenant_roles = (Role.TENANT_ADMIN,)

    @extend_schema(request=None, responses={204: None})
    def post(self, request, member_id):
        with transaction.atomic():
            target = get_object_or_404(
                Member.objects.select_for_update(), pk=member_id, tenant=request.tenant
            )
            if target.pk == request.user.pk:
                raise exceptions.PermissionDenied("Use your own security settings instead.")
            if target.role == Role.TENANT_ADMIN and not request.user.is_superadmin:
                raise exceptions.PermissionDenied("Ask a platform admin to reset another admin.")
            with rls.bypass():
                mfa.disable(target)
                # A lost or stolen device: its passkeys go too (Face ID / Touch ID).
                passkeys = Passkey.objects.filter(member=target).delete()[0]
                tokens.revoke_all(target)
            record(
                action="auth.mfa.reset",
                actor=request.user,
                tenant=request.tenant,
                target=target,
                passkeys_removed=passkeys,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)
