"""Sign in with a work email and an emailed 6-digit code (the iPhone / iPad app).

On a personal phone the employee never types a Tenant ID. They type their work email,
we email a code, and the code proves they read that mailbox. The tenant then comes
from the members that share that email:

- one learner account: signed in;
- several (emails are unique per tenant, not across tenants): the app shows a
  "Which company?" picker and finishes with `auth/email/choose`.

Rules that keep this from leaking who is a customer:

- `auth/email/start` always answers 202 with the same body, whether or not the email
  has an account.
- The code is checked before anything about tenants is returned.
- Each code allows `AUTH_EMAIL_CODE_ATTEMPTS` tries, expires after
  `AUTH_EMAIL_CODE_TTL`, and a new code replaces the old one.

Only learners sign in this way, like the PIN sign-in: staff accounts keep password +
authenticator (SOC 2 CC6.1), and get an email saying so instead of a code.
"""

import hashlib
import hmac
import logging
import secrets
from datetime import timedelta

from django.conf import settings
from django.core import signing
from django.db import transaction
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import exceptions, serializers, status
from rest_framework.response import Response

from apps.audit.models import record
from apps.identity.policy import sso_required_for
from apps.tenants import rls
from apps.tenants.models import Tenant

from . import tokens
from .auth_views import TokenResponseSerializer, _Public, _tokens_response
from .emails import (
    send_sign_in_code_email,
    send_use_company_sign_in_email,
    send_use_password_email,
)
from .models import EmailSignInCode, Member, Role
from .throttles import EmailCodeStartThrottle, EmailCodeVerifyThrottle

log = logging.getLogger(__name__)

BAD_CODE = "That code didn't work. Check the latest email or ask for a new code."
CODE_ROLES = frozenset({Role.LEARNER})
TICKET_SALT = "forge.email-code.choose.v1"
TICKET_MAX_AGE = 300  # seconds to pick a company after a right code


def _hash(code_id, code: str) -> str:
    key = settings.SECRET_KEY.encode()
    return hmac.new(key, f"{code_id}:{code}".encode(), hashlib.sha256).hexdigest()


def _new_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def _members_for(email: str):
    """Every account this email may sign in to: active members of active tenants."""
    return (
        Member.objects.select_related("tenant")
        .filter(
            tenant__isnull=False,
            tenant__status=Tenant.Status.ACTIVE,
            email__iexact=email,
        )
        .exclude(status=Member.Status.DEACTIVATED)
        .order_by("tenant__name")
    )


def _activate(member: Member) -> None:
    """A right code proves the mailbox, so an invited learner becomes active."""
    member.failed_logins = 0
    if member.status == Member.Status.INVITED:
        member.status = Member.Status.ACTIVE
    member.save(update_fields=["failed_logins", "status", "updated_at"])
    record(action="auth.login", actor=member, tenant=member.tenant, target=member, via="email_code")


def _tenant_choice(member: Member) -> dict:
    tenant = member.tenant
    return {"id": tenant.id, "name": tenant.name, "branding": tenant.branding or {}}


# --- start -----------------------------------------------------------------------
class EmailCodeStartSerializer(serializers.Serializer):
    email = serializers.EmailField()


class EmailCodeStartView(_Public):
    """Email a sign-in code. Always 202, so it never reveals which emails have accounts."""

    throttle_classes = [EmailCodeStartThrottle]

    @extend_schema(request=EmailCodeStartSerializer, responses={202: None})
    def post(self, request):
        body = EmailCodeStartSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        email = body.validated_data["email"].strip().lower()
        try:
            self._send(email)
        except Exception:  # never let a mail failure tell the caller anything
            log.exception("sign-in code email failed")
        return Response({"detail": "If that email has an account, we sent a code."}, status=202)

    @staticmethod
    def _send(email: str) -> None:
        now = timezone.now()
        with rls.bypass(), transaction.atomic():
            members = list(_members_for(email))
            if not members:
                return
            learners = [m for m in members if m.role in CODE_ROLES]
            if not learners:
                send_use_password_email(email)
                return
            # Organizations that require company sign-in don't get codes either.
            learners = [m for m in learners if not sso_required_for(m)]
            if not learners:
                send_use_company_sign_in_email(email)
                return
            latest = EmailSignInCode.objects.filter(email=email, used_at__isnull=True).first()
            resend = timedelta(seconds=settings.AUTH_EMAIL_CODE_RESEND_SECONDS)
            if latest and latest.created_at > now - resend:
                return  # one just went out; don't flood the inbox
            # A new code replaces any earlier one still waiting.
            EmailSignInCode.objects.filter(email=email, used_at__isnull=True).update(used_at=now)
            code = _new_code()
            row = EmailSignInCode(
                email=email, expires_at=now + timedelta(seconds=settings.AUTH_EMAIL_CODE_TTL)
            )
            row.code_hash = _hash(row.id, code)
            row.save()
            for member in learners:
                record(
                    action="auth.email_code.sent", actor=None, tenant=member.tenant, target=member
                )
        send_sign_in_code_email(email, code, settings.AUTH_EMAIL_CODE_TTL // 60)


# --- verify ----------------------------------------------------------------------
class EmailCodeVerifySerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.CharField(max_length=12, trim_whitespace=True)
    client = serializers.ChoiceField(choices=["web", "mobile"], default="mobile")


class TenantChoiceSerializer(serializers.Serializer):
    id = serializers.CharField()
    name = serializers.CharField()
    branding = serializers.DictField()


class EmailCodeVerifyResponseSerializer(serializers.Serializer):
    """Tokens, or (for an email in several tenants) a ticket and the tenants to pick from."""

    access = serializers.CharField(required=False)
    expiresIn = serializers.IntegerField(required=False)  # noqa: N815
    refresh = serializers.CharField(required=False)
    chooseTenant = serializers.BooleanField(required=False)  # noqa: N815
    ticket = serializers.CharField(required=False)
    tenants = TenantChoiceSerializer(many=True, required=False)


def verify_code(email: str, code: str) -> EmailSignInCode | None:
    """The waiting code row when `code` is right; counts a wrong try against it."""
    now = timezone.now()
    with rls.bypass(), transaction.atomic():
        row = (
            EmailSignInCode.objects.select_for_update()
            .filter(email=email, used_at__isnull=True, verified_at__isnull=True)
            .first()
        )
        if row is None or row.expires_at <= now:
            return None
        if row.attempts >= settings.AUTH_EMAIL_CODE_ATTEMPTS:
            return None
        digits = "".join(ch for ch in code if ch.isdigit())
        if not hmac.compare_digest(row.code_hash, _hash(row.id, digits)):
            row.attempts += 1
            if row.attempts >= settings.AUTH_EMAIL_CODE_ATTEMPTS:
                row.used_at = now  # burned: they must ask for a new code
            row.save(update_fields=["attempts", "used_at"])
            return None
        row.verified_at = now
        row.save(update_fields=["verified_at"])
        return row


class EmailCodeVerifyView(_Public):
    """Check the emailed code and sign in, or ask which company when there are several."""

    throttle_classes = [EmailCodeVerifyThrottle]

    @extend_schema(request=EmailCodeVerifySerializer, responses=EmailCodeVerifyResponseSerializer)
    def post(self, request):
        body = EmailCodeVerifySerializer(data=request.data)
        body.is_valid(raise_exception=True)
        email = body.validated_data["email"].strip().lower()
        row = verify_code(email, body.validated_data["code"])
        if row is None:
            raise exceptions.AuthenticationFailed(BAD_CODE)
        with rls.bypass(), transaction.atomic():
            learners = [
                m for m in _members_for(email) if m.role in CODE_ROLES and not sso_required_for(m)
            ]
            if not learners:
                EmailSignInCode.objects.filter(pk=row.pk).update(used_at=timezone.now())
                raise exceptions.AuthenticationFailed(BAD_CODE)
            if len(learners) > 1:
                ticket = signing.dumps({"c": str(row.pk), "e": email}, salt=TICKET_SALT)
                return Response(
                    {
                        "chooseTenant": True,
                        "ticket": ticket,
                        "tenants": [_tenant_choice(m) for m in learners],
                    }
                )
            EmailSignInCode.objects.filter(pk=row.pk).update(used_at=timezone.now())
            member = learners[0]
            _activate(member)
            refresh = tokens.issue_refresh(member)
        return _tokens_response(member, refresh, body.validated_data["client"])


# --- choose ----------------------------------------------------------------------
class EmailCodeChooseSerializer(serializers.Serializer):
    ticket = serializers.CharField()
    tenant = serializers.CharField()
    client = serializers.ChoiceField(choices=["web", "mobile"], default="mobile")


class EmailCodeChooseView(_Public):
    """Finish an email-code sign-in in the tenant the person picked."""

    throttle_classes = [EmailCodeVerifyThrottle]

    @extend_schema(request=EmailCodeChooseSerializer, responses=TokenResponseSerializer)
    def post(self, request):
        body = EmailCodeChooseSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            ticket = signing.loads(
                body.validated_data["ticket"], salt=TICKET_SALT, max_age=TICKET_MAX_AGE
            )
        except signing.BadSignature as exc:
            raise exceptions.AuthenticationFailed("Sign in again.") from exc
        now = timezone.now()
        with rls.bypass(), transaction.atomic():
            member = (
                _members_for(ticket["e"])
                .filter(tenant_id=body.validated_data["tenant"].strip(), role__in=CODE_ROLES)
                .first()
            )
            if member is None or sso_required_for(member):
                # Checked before the ticket is spent, so a wrong pick can be retried.
                return Response(
                    {"detail": "That company isn't one of yours."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            # The ticket works once: the code row it names must be verified and unused.
            claimed = EmailSignInCode.objects.filter(
                pk=ticket["c"], email=ticket["e"], verified_at__isnull=False, used_at__isnull=True
            ).update(used_at=now)
            if not claimed:
                raise exceptions.AuthenticationFailed("Sign in again.")
            _activate(member)
            refresh = tokens.issue_refresh(member)
        return _tokens_response(member, refresh, body.validated_data["client"])
