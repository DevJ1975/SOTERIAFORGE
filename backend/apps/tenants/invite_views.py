"""Superadmin console: invite anyone to any tenant, and reset a demo tenant.

- `GET  /api/tenants/<id>/invites`: people waiting to accept, and the tenant's demo testers.
- `POST /api/tenants/<id>/invites`: invite someone with a role. The answer carries the
  invite link to copy and paste, and whether an email went out (it doesn't while no mail
  host is set up, so the link is the way in).
- `POST /api/tenants/<id>/invites/<member>/link`: a fresh link (the old one stops working),
  emailed to them too when the body says `{"sendEmail": true}` ("Resend email").
- `DELETE /api/tenants/<id>/invites/<member>`: take back an invite, or end a demo
  tester's access.
- `POST /api/tenants/<id>/demo-reset`: the "Reset demo" button (demo tenants only).

A "Demo tester" is offered only for a demo tenant (plan "demo"): a prospect who gets a
tenant admin's view for a few days, can't change people, and needs no authenticator app.
"""

from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema, extend_schema_field
from rest_framework import serializers, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.accounts import services as member_services
from apps.accounts import tokens
from apps.accounts.models import ASSIGNABLE_ROLES, Member, OneTimeToken, Role
from apps.accounts.serializers import InviteEmailSerializer, MemberSerializer
from apps.audit.models import record
from apps.mailer import outbox

from . import demo, rls
from .admin_views import SuperadminView
from .library import LIBRARY_TENANT_ID
from .models import DemoBaseline, Tenant

DEMO_TESTER = "demo_tester"
INVITE_ROLES = [r for r in ASSIGNABLE_ROLES if r != Role.B2C_CUSTOMER] + [DEMO_TESTER]
DEMO_TESTER_DAYS = (3, 7, 14, 30)
STAFF_ROLES = (Role.TENANT_ADMIN, Role.INSTRUCTOR)


def _tenant(tenant_id: str) -> Tenant:
    if tenant_id == LIBRARY_TENANT_ID:
        raise ValidationError("The course library isn't an organization people join.")
    return get_object_or_404(Tenant, pk=tenant_id)


def sign_in_url(member: Member) -> str:
    """Where they sign in after setting a password: the admin app for staff."""
    tenant = member.tenant
    if member.role in STAFF_ROLES:
        return f"https://{tenant.id}.{settings.ADMIN_ROOT_DOMAIN}/login"
    return f"https://{tenant.custom_domain or f'{tenant.id}.{settings.ROOT_DOMAIN}'}/login"


class InviteRowSerializer(MemberSerializer):
    signInUrl = serializers.SerializerMethodField()  # noqa: N815
    invitedAt = serializers.DateTimeField(source="created_at", read_only=True)  # noqa: N815
    inviteEmail = serializers.SerializerMethodField()  # noqa: N815

    class Meta(MemberSerializer.Meta):
        fields = [*MemberSerializer.Meta.fields, "signInUrl", "invitedAt", "inviteEmail"]
        read_only_fields = fields

    def get_signInUrl(self, obj: Member) -> str:  # noqa: N802
        return sign_in_url(obj)

    @extend_schema_field(InviteEmailSerializer(allow_null=True))
    def get_inviteEmail(self, obj: Member) -> dict | None:  # noqa: N802
        return member_services.last_invite_email(obj)


class InviteListSerializer(serializers.Serializer):
    tenantId = serializers.CharField()  # noqa: N815
    isDemo = serializers.BooleanField()  # noqa: N815
    roles = serializers.ListField(child=serializers.CharField())
    emailDelivers = serializers.BooleanField()  # noqa: N815
    lastResetAt = serializers.DateTimeField(allow_null=True)  # noqa: N815
    invites = InviteRowSerializer(many=True)


class SuperInviteSerializer(serializers.Serializer):
    email = serializers.EmailField()
    displayName = serializers.CharField(max_length=200, required=False, allow_blank=True)  # noqa: N815
    role = serializers.ChoiceField(choices=INVITE_ROLES)
    sendEmail = serializers.BooleanField(default=True)  # noqa: N815
    # Demo testers only: how long their access lasts.
    accessDays = serializers.ChoiceField(choices=DEMO_TESTER_DAYS, default=14)  # noqa: N815
    # Language of the emails they get: "" = the tenant's default (else English).
    emailLanguage = serializers.ChoiceField(  # noqa: N815
        choices=["", "en", "es"], default="", required=False
    )


class NewLinkSerializer(serializers.Serializer):
    # True: also email the new link ("Resend email"). False: only show it to copy.
    sendEmail = serializers.BooleanField(default=False)  # noqa: N815


class InviteLinkSerializer(serializers.Serializer):
    member = InviteRowSerializer()
    inviteLink = serializers.CharField()  # noqa: N815
    signInUrl = serializers.CharField()  # noqa: N815
    # "sent", "queued" (will retry), "not_configured" (no mail host yet), "skipped".
    email = serializers.CharField()


def _email_outcome(member: Member, raw: str, send: bool) -> str:
    if not send:
        return "skipped"
    return member_services.send_invite(member, raw)


def _link_answer(member: Member, raw: str, email: str, code=status.HTTP_200_OK) -> Response:
    response = Response(
        {
            "member": InviteRowSerializer(member).data,
            "inviteLink": member_services.invite_link(member, raw),
            "signInUrl": sign_in_url(member),
            "email": email,
        },
        status=code,
    )
    response["Cache-Control"] = "no-store"  # the link signs someone up
    return response


class TenantInvitesView(SuperadminView):
    @extend_schema(responses=InviteListSerializer)
    def get(self, request, tenant_id):
        tenant = _tenant(tenant_id)
        with rls.bypass():
            rows = Member.objects.filter(tenant=tenant).filter(
                status=Member.Status.INVITED
            ) | Member.objects.filter(tenant=tenant, demo_tester=True)
            rows = rows.order_by("-created_at")[:200]
            baseline = DemoBaseline.objects.filter(tenant=tenant).first()
            data = {
                "tenantId": tenant.pk,
                "isDemo": demo.is_demo(tenant),
                "roles": INVITE_ROLES if demo.is_demo(tenant) else INVITE_ROLES[:-1],
                "emailDelivers": outbox.delivers(),
                "lastResetAt": baseline.last_reset_at if baseline else None,
                "invites": InviteRowSerializer(rows, many=True).data,
            }
        return Response(data)

    @extend_schema(request=SuperInviteSerializer, responses={201: InviteLinkSerializer})
    def post(self, request, tenant_id):
        body = SuperInviteSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        tester = data["role"] == DEMO_TESTER
        with transaction.atomic(), rls.bypass():
            tenant = _tenant(tenant_id)
            if tester and not demo.is_demo(tenant):
                raise ValidationError({"role": ["Demo tester is only for a demo tenant."]})
            existing = Member.objects.filter(tenant=tenant, email__iexact=data["email"]).first()
            if existing is not None:
                hint = (
                    " Use New link in the list below."
                    if existing.status == Member.Status.INVITED
                    else " They can sign in already (or use Forgot password)."
                )
                raise ValidationError({"email": ["This email already has an account here." + hint]})
            member, raw = member_services.invite(
                request.user,
                tenant,
                email=data["email"],
                role=Role.TENANT_ADMIN if tester else data["role"],
                display_name=data.get("displayName", ""),
                email_language=data.get("emailLanguage", ""),
            )
            if tester:
                member.demo_tester = True
                member.access_expires_at = timezone.now() + timedelta(days=data["accessDays"])
                member.save(update_fields=["demo_tester", "access_expires_at", "updated_at"])
                record(
                    action="member.demo_tester.invited",
                    actor=request.user,
                    tenant=tenant,
                    target=member,
                    days=data["accessDays"],
                )
        email = _email_outcome(member, raw, data["sendEmail"])
        return _link_answer(member, raw, email, status.HTTP_201_CREATED)


def _invited(tenant_id, member_id) -> Member:
    return get_object_or_404(
        Member.objects.select_for_update(), pk=member_id, tenant=_tenant(tenant_id)
    )


class TenantInviteDetailView(SuperadminView):
    @extend_schema(request=None, responses={204: None})
    def delete(self, request, tenant_id, member_id):
        """Take back an unaccepted invite (deleted) or end a demo tester's access."""
        with transaction.atomic(), rls.bypass():
            member = _invited(tenant_id, member_id)
            if member.status == Member.Status.INVITED and not member.password:
                member.one_time_tokens.all().delete()
                record(
                    action="member.invite.revoked",
                    actor=request.user,
                    tenant=member.tenant,
                    target=member,
                )
                try:
                    with transaction.atomic():
                        member.delete()
                except Exception:  # named in the audit trail: keep the row, end access
                    member.status = Member.Status.DEACTIVATED
                    member.save(update_fields=["status", "updated_at"])
            elif member.demo_tester:
                member.status = Member.Status.DEACTIVATED
                member.access_expires_at = timezone.now()
                member.save(update_fields=["status", "access_expires_at", "updated_at"])
                tokens.revoke_all(member)
                record(
                    action="member.demo_tester.ended",
                    actor=request.user,
                    tenant=member.tenant,
                    target=member,
                )
            else:
                raise ValidationError("They've accepted already; manage them in the admin app.")
        return Response(status=status.HTTP_204_NO_CONTENT)


class TenantInviteLinkView(SuperadminView):
    @extend_schema(request=NewLinkSerializer, responses=InviteLinkSerializer)
    def post(self, request, tenant_id, member_id):
        """A new invite link for someone who hasn't accepted yet (the old one stops).

        With `sendEmail` the new link is emailed too: the console's "Resend email".
        """
        body = NewLinkSerializer(data=request.data or {})
        body.is_valid(raise_exception=True)
        with transaction.atomic(), rls.bypass():
            member = _invited(tenant_id, member_id)
            if member.status != Member.Status.INVITED:
                raise ValidationError(
                    "They've set a password already. They can use Forgot password to get back in."
                )
            raw = tokens.issue_one_time(member, OneTimeToken.Purpose.INVITE)
            record(
                action="member.invite.reissued",
                actor=request.user,
                tenant=member.tenant,
                target=member,
                emailed=body.validated_data["sendEmail"],
            )
        # After the commit, so the emailed link is the one that works.
        email = _email_outcome(member, raw, body.validated_data["sendEmail"])
        return _link_answer(member, raw, email)


class DemoResetSerializer(serializers.Serializer):
    # Typed back by the superadmin, so a reset is never one stray click.
    confirm = serializers.CharField()
    keepTesters = serializers.BooleanField(default=True)  # noqa: N815


class DemoResetResultSerializer(serializers.Serializer):
    resetAt = serializers.CharField()  # noqa: N815
    people = serializers.IntegerField()
    passwordsRestored = serializers.IntegerField()  # noqa: N815
    peopleRemoved = serializers.IntegerField()  # noqa: N815
    peopleDeactivated = serializers.IntegerField()  # noqa: N815
    hiddenCourses = serializers.IntegerField()  # noqa: N815
    enrollmentsWithHistory = serializers.IntegerField()  # noqa: N815
    cleared = serializers.IntegerField()


class DemoResetView(SuperadminView):
    @extend_schema(request=DemoResetSerializer, responses=DemoResetResultSerializer)
    def post(self, request, tenant_id):
        body = DemoResetSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        if body.validated_data["confirm"].strip().lower() != tenant_id:
            raise ValidationError({"confirm": [f"Type {tenant_id} to confirm the reset."]})
        summary = demo.reset_demo(
            tenant_id, request.user, keep_testers=body.validated_data["keepTesters"]
        )
        return Response(DemoResetResultSerializer(summary).data)
