"""Tenant admins manage their members; data-rights requests (export, erasure).

Ports of the `inviteMember`, `deactivateMember`, `exportUserData` and `deleteUserData`
Cloud Functions.
"""

from django.contrib.auth import get_user_model
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.assessments.models import CheckAnswer, QuizAttempt
from apps.audit.models import record
from apps.coach.models import Exchange
from apps.crm import events as crm_events
from apps.engage.models import Attendance
from apps.engage.models import Response as EngageResponse
from apps.gamification.models import ActivityDay, BadgeAward, CrewMembership, XpEvent
from apps.learning.models import (
    CompletionRecord,
    Enrollment,
    IssuedCertificate,
    LessonProgress,
    SyncReceipt,
)
from apps.mailer import ghl_transport
from apps.mailer.models import OutboundEmail
from apps.practical.models import PracticalEvaluation
from apps.programs.models import Registration, Seat, SeatInvite
from apps.tenants import rls
from apps.workforce.models import EmployeeProfile, PositionAssignment, TrainingAssignment

from . import avatars, services, tokens
from .emails import pin_sign_in_url
from .models import ASSIGNABLE_ROLES, Member, OneTimeToken, Role
from .permissions import HasTenantRole, IsActiveMember
from .serializers import MemberSerializer


class TenantAdminView(APIView):
    permission_classes = [IsActiveMember, HasTenantRole]
    tenant_roles = (Role.TENANT_ADMIN,)


class InviteSerializer(serializers.Serializer):
    email = serializers.EmailField()
    role = serializers.ChoiceField(choices=ASSIGNABLE_ROLES)
    displayName = serializers.CharField(max_length=200, required=False, allow_blank=True)
    # Language of the emails they get: "" = this organization's default (else English).
    emailLanguage = serializers.ChoiceField(  # noqa: N815
        choices=["", "en", "es"], default="", required=False
    )


class InviteResultSerializer(serializers.Serializer):
    member = MemberSerializer()
    # The same link the email carries, so an admin can pass it on while email
    # delivery isn't configured.
    inviteLink = serializers.CharField()
    # "sent", "queued" (the mail queue will retry), "not_configured" (no mail host).
    email = serializers.CharField()


class InviteView(TenantAdminView):
    """Invite someone to the acting tenant; they set a password from the emailed link."""

    @extend_schema(request=InviteSerializer, responses={201: InviteResultSerializer})
    def post(self, request):
        body = InviteSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        with transaction.atomic():
            member, raw = services.invite(
                request.user,
                request.tenant,
                email=data["email"],
                role=data["role"],
                display_name=data.get("displayName", ""),
                email_language=data.get("emailLanguage", ""),
            )
        email = services.send_invite(member, raw)
        return Response(
            {
                "member": MemberSerializer(member).data,
                "inviteLink": services.invite_link(member, raw),
                "email": email,
            },
            status=status.HTTP_201_CREATED,
        )


class ResendInviteView(TenantAdminView):
    """Email someone who hasn't accepted yet a fresh invite link ("Resend invite").

    The old link stops working. The answer carries the new link too, for when the
    email doesn't arrive (a typo in the address, a spam folder).
    """

    @extend_schema(request=None, responses=InviteResultSerializer)
    def post(self, request, member_id):
        services.forbid_demo_tester(request.user)
        with transaction.atomic():
            member = get_object_or_404(
                Member.objects.select_for_update(), pk=member_id, tenant=request.tenant
            )
            if member.status != Member.Status.INVITED:
                raise ValidationError(
                    "They've accepted already. They can use Forgot password to get back in."
                )
            if not member.email:
                raise ValidationError("They have no email address to send to.")
            raw = tokens.issue_one_time(member, OneTimeToken.Purpose.INVITE)
            record(
                action="member.invite.reissued",
                actor=request.user,
                tenant=request.tenant,
                target=member,
                emailed=True,
            )
        # After the commit, so the emailed link is the one that works.
        email = services.send_invite(member, raw)
        response = Response(
            {
                "member": MemberSerializer(member).data,
                "inviteLink": services.invite_link(member, raw),
                "email": email,
            }
        )
        response["Cache-Control"] = "no-store"  # the link signs someone up
        return response


class EmailLanguageSerializer(serializers.Serializer):
    # "" = this organization's default (else English).
    emailLanguage = serializers.ChoiceField(choices=["", "en", "es"])  # noqa: N815


class MemberEmailLanguageView(TenantAdminView):
    """Set the language of the emails Forge sends someone (People page)."""

    @extend_schema(request=EmailLanguageSerializer, responses=MemberSerializer)
    def put(self, request, member_id):
        body = EmailLanguageSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        services.forbid_demo_tester(request.user)
        with transaction.atomic():
            member = get_object_or_404(
                Member.objects.select_for_update(), pk=member_id, tenant=request.tenant
            )
            member.email_language = body.validated_data["emailLanguage"]
            member.save(update_fields=["email_language", "updated_at"])
        return Response(MemberSerializer(member).data)


class PinMemberSerializer(serializers.Serializer):
    displayName = serializers.CharField(max_length=200)
    # Generated from the name / at random when left out.
    username = serializers.CharField(max_length=64, required=False, allow_blank=True)
    pin = serializers.CharField(max_length=8, required=False, allow_blank=True)
    # Optional: a field employee who has an email can also use password sign-in later.
    email = serializers.EmailField(required=False, allow_blank=True)


class PinResultSerializer(serializers.Serializer):
    member = MemberSerializer()
    # Shown once so the admin can hand it over; only its hash is kept.
    pin = serializers.CharField()
    # Where the worker signs in: their tenant's learner portal, on the PIN tab.
    signInUrl = serializers.CharField()  # noqa: N815


def _pin_result(member: Member, pin: str, status_code: int = 200) -> Response:
    response = Response(
        {"member": MemberSerializer(member).data, "pin": pin, "signInUrl": pin_sign_in_url(member)},
        status=status_code,
    )
    response["Cache-Control"] = "no-store"
    return response


class PinMemberView(TenantAdminView):
    """Add a learner with no email, who signs in with a username and 4-digit PIN."""

    @extend_schema(
        operation_id="members_pin_member_create",
        request=PinMemberSerializer,
        responses={201: PinResultSerializer},
    )
    def post(self, request):
        body = PinMemberSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        with transaction.atomic():
            member, pin = services.add_pin_member(
                request.user,
                request.tenant,
                display_name=data["displayName"],
                username=data.get("username", ""),
                pin=data.get("pin") or None,
                email=data.get("email", ""),
            )
        return _pin_result(member, pin, status.HTTP_201_CREATED)


class PinSetSerializer(serializers.Serializer):
    pin = serializers.CharField(max_length=8, required=False, allow_blank=True)
    username = serializers.CharField(max_length=64, required=False, allow_blank=True)


class MemberPinView(TenantAdminView):
    """Set or reset a learner's PIN (POST; generated when not given), or turn it off (DELETE)."""

    @extend_schema(request=PinSetSerializer, responses=PinResultSerializer)
    def post(self, request, member_id):
        body = PinSetSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        with transaction.atomic():
            target = get_object_or_404(
                Member.objects.select_for_update(), pk=member_id, tenant=request.tenant
            )
            pin = services.set_pin(
                request.user,
                request.tenant,
                target,
                pin=body.validated_data.get("pin") or None,
                username=body.validated_data.get("username", ""),
            )
        return _pin_result(target, pin)

    @extend_schema(request=None, responses=MemberSerializer)
    def delete(self, request, member_id):
        with transaction.atomic():
            target = get_object_or_404(
                Member.objects.select_for_update(), pk=member_id, tenant=request.tenant
            )
            services.clear_pin(request.user, request.tenant, target)
        return Response(MemberSerializer(target).data)


class MemberStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=[Member.Status.ACTIVE, Member.Status.DEACTIVATED])


class MemberStatusView(TenantAdminView):
    """Deactivate a member (ending their sessions) or reactivate them."""

    @extend_schema(request=MemberStatusSerializer, responses=MemberSerializer)
    def patch(self, request, member_id):
        body = MemberStatusSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        new_status = body.validated_data["status"]
        with transaction.atomic():
            target = get_object_or_404(
                Member.objects.select_for_update(), pk=member_id, tenant=request.tenant
            )
            services.set_status(request.user, request.tenant, target, new_status)
        return Response(MemberSerializer(target).data)


def _subject(request, member_id) -> Member:
    """The member a data-rights request is about: yourself, or (as an admin) someone else."""
    if str(member_id) == str(request.user.pk):
        return request.user
    if request.user.is_superadmin:
        return get_object_or_404(Member, pk=member_id)
    services.forbid_demo_tester(request.user)
    if request.user.role == Role.TENANT_ADMIN:
        return get_object_or_404(Member, pk=member_id, tenant=request.tenant)
    raise PermissionDenied("You can only export your own data.")


def _coach_pseudonyms(member: Member) -> list[str]:
    """The member's stand-ins in the coach log, one per tenant they asked questions in."""
    from apps.coach.views import pseudonym  # coach imports accounts; avoid a cycle
    from apps.tenants.models import Tenant

    # Superadmins can ask in any tenant, so cover every tenant the log has rows for.
    ids = Exchange.objects.order_by().values_list("tenant_id", flat=True).distinct()
    return [pseudonym(member, t) for t in Tenant.objects.filter(pk__in=ids)]


def _mcp_users(member: Member):
    """The OAuth shadow users (`mcp:<member>:<tenant>`) behind the member's MCP sign-ins."""
    from apps.mcp.principal import USERNAME_PREFIX

    return get_user_model().objects.filter(username__startswith=f"{USERNAME_PREFIX}{member.pk}:")


class DataExportView(APIView):
    """Everything Forge holds about one member (data portability)."""

    @extend_schema(responses={200: None})
    def get(self, request, member_id):
        member = _subject(request, member_id)
        enrollments = Enrollment.objects.filter(member=member)
        data = {
            "exportedAt": timezone.now().isoformat(),
            "member": MemberSerializer(member).data
            | {
                "createdAt": member.created_at.isoformat(),
                "marketingOptInAt": member.marketing_opt_in_at.isoformat()
                if member.marketing_opt_in_at
                else None,
            },
            "enrollments": list(
                enrollments.values(
                    "id",
                    "course_id",
                    "course__title",
                    "progress_pct",
                    "completed_at",
                    "completed_version",
                    "due_at",
                    "created_at",
                )
            ),
            # Earlier passes through a course, archived when a refresher reopened it.
            "completionHistory": list(
                CompletionRecord.objects.filter(enrollment__in=enrollments).values(
                    "enrollment__course__title",
                    "cycle",
                    "completed_at",
                    "course_version",
                    "lessons",
                    "reason",
                )
            ),
            # Certificates as issued, with the code anyone can check them by.
            "certificates": list(
                IssuedCertificate.objects.filter(enrollment__in=enrollments).values(
                    "code",
                    "recipient",
                    "course_title",
                    "course_version",
                    "completed_at",
                    "expires_on",
                    "revoked_at",
                )
            ),
            "lessonProgress": list(
                LessonProgress.objects.filter(enrollment__in=enrollments).values(
                    "lesson_id",
                    "lesson__title",
                    "score",
                    "completed_at",
                    "updated_at",
                    "sync_state",
                )
            ),
            "offlineSync": list(
                SyncReceipt.objects.filter(member=member).values(
                    "item_id", "kind", "lesson_id", "recorded_at", "received_at", "flags"
                )
            ),
            "knowledgeChecks": list(
                CheckAnswer.objects.filter(enrollment__in=enrollments).values(
                    "lesson_id",
                    "question_id",
                    "first_response",
                    "first_correct",
                    "first_answered_at",
                    "attempts",
                    "solved_at",
                )
            ),
            "quizAttempts": list(
                QuizAttempt.objects.filter(enrollment__in=enrollments).values(
                    "lesson_id", "number", "responses", "score_pct", "passed", "created_at"
                )
            ),
            "xpEvents": list(
                XpEvent.objects.filter(member=member).values(
                    "amount", "source", "source_id", "created_at"
                )
            ),
            "activityDays": [
                d.isoformat()
                for d in ActivityDay.objects.filter(member=member).values_list("day", flat=True)
            ],
            "crews": list(
                CrewMembership.objects.filter(member=member).values("crew__name", "cohort__name")
            ),
            # Public programs (academy): sign-ups they made, and classes they hold a seat in.
            "programRegistrations": list(
                Registration.objects.filter(contact=member).values(
                    "id",
                    "offering__program__title",
                    "offering__name",
                    "kind",
                    "company_name",
                    "phone",
                    "seats",
                    "status",
                    "created_at",
                )
            ),
            "programSeats": list(
                Seat.objects.filter(member=member).values(
                    "offering__program__title", "offering__name", "created_at"
                )
            ),
            "programSeatInvites": list(
                SeatInvite.objects.filter(member=member).values(
                    "registration__company_name",
                    "registration__offering__program__title",
                    "registration__offering__name",
                    "status",
                    "created_at",
                    "responded_at",
                )
            ),
            "badgeAwards": list(
                BadgeAward.objects.filter(member=member).values("badge__name", "awarded_at")
            ),
            "practicalEvaluations": list(
                PracticalEvaluation.objects.filter(operator=member).values(
                    "id",
                    "truck_type",
                    "truck_model",
                    "site",
                    "training_date",
                    "evaluation_date",
                    "skills",
                    "result",
                    "notes",
                    "next_evaluation_due",
                    "evaluator__display_name",
                )
            ),
            "liveClassAttendance": list(
                Attendance.objects.filter(member=member).values(
                    "session_id", "first_joined_at", "last_seen_at", "seconds", "removed_at"
                )
            ),
            "liveClassResponses": list(
                EngageResponse.objects.filter(member=member).values(
                    "activity_id", "option", "correct", "points", "answered_at"
                )
            ),
            "coachQuestions": list(
                Exchange.objects.filter(learner__in=_coach_pseudonyms(member)).values(
                    "course_id", "question", "answer", "rating", "rating_note", "created_at"
                )
            ),
            # Training matrix: who they report to, positions held, required training.
            "employeeProfile": list(
                EmployeeProfile.objects.filter(member=member).values(
                    "supervisor_id", "hire_date", "notify_route"
                )
            ),
            "positions": list(
                PositionAssignment.objects.filter(member=member).values(
                    "position__name", "starts_on", "ends_on"
                )
            ),
            "requiredTraining": list(
                TrainingAssignment.objects.filter(member=member).values(
                    "course_id", "course__title", "available_on", "due_on", "status"
                )
            ),
            "connectedApps": list(
                _mcp_users(member).values("username", "date_joined", "last_login")
            ),
        }
        with transaction.atomic():
            record(
                action="data.export",
                actor=request.user,
                tenant=member.tenant,
                target=member,
            )
        response = Response(data)
        response["Cache-Control"] = "no-store"
        return response


class ErasureSerializer(serializers.Serializer):
    # Must be explicitly true: erasure can't be undone.
    confirm = serializers.BooleanField()

    def validate_confirm(self, value):
        if value is not True:
            raise serializers.ValidationError("Erasure must be confirmed.")
        return value


class DataErasureView(APIView):
    """Right to erasure (superadmin only).

    Removes the member's personal data and access, and keeps the non-identifying
    learning records (progress, scores, XP) that tenant reports and the audit trail
    rely on.
    """

    @extend_schema(request=ErasureSerializer, responses={204: None})
    def post(self, request, member_id):
        if not request.user.is_superadmin:
            raise PermissionDenied("Only a superadmin can erase a member's data.")
        ErasureSerializer(data=request.data).is_valid(raise_exception=True)
        with transaction.atomic():
            member = get_object_or_404(Member.objects.select_for_update(), pk=member_id)
            if member.pk == request.user.pk:
                raise PermissionDenied("You can't erase your own account.")
            # With GHL email, every recipient is a GHL contact holding copies of
            # their emails; delete it while we still know the address.
            ghl_forgotten = ghl_transport.forget(member.email) if member.email else True
            member.email = f"erased+{member.pk}@deleted.invalid"
            member.display_name = "Deleted user"
            member.password = ""
            member.username = ""
            member.pin = ""
            member.status = Member.Status.DEACTIVATED
            avatars.forget_photo(avatars.photo_asset(member))
            member.avatar = ""
            member.marketing_opt_in_at = None
            member.save()
            tokens.revoke_all(member)
            _leave_arcade(member)
            member.one_time_tokens.all().delete()
            member.passkeys.all().delete()
            # The outgoing email log holds their address and email subjects.
            with rls.bypass():
                OutboundEmail.objects.filter(member=member).delete()
            # Their certificates' public check would still show their name: withdraw them.
            IssuedCertificate.objects.filter(enrollment__member=member).update(
                recipient="Deleted user",
                revoked_at=timezone.now(),
                revoked_reason="data erasure",
            )
            CheckAnswer.objects.filter(enrollment__member=member).update(first_response={})
            QuizAttempt.objects.filter(enrollment__member=member).update(responses=[])
            # The sign-up's phone is theirs; the company name and seat count stay for the class.
            Registration.objects.filter(contact=member).update(phone="")
            crm_events.member_erased(member)  # and their GoHighLevel contact
            # Coach questions are free text about the learner's work.
            Exchange.objects.filter(learner__in=_coach_pseudonyms(member)).delete()
            # MCP shadow users hold the email; deleting them also deletes their OAuth
            # grants, access and refresh tokens (django-oauth-toolkit cascades).
            _mcp_users(member).delete()
            record(
                action="data.erasure",
                actor=request.user,
                tenant=member.tenant,
                target=member,
                **({} if ghl_forgotten else {"ghl_contact": "not deleted, delete it in GHL"}),
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


def _leave_arcade(member) -> None:
    """An erased member is taken off every arcade board (their name was on them)."""
    from apps.arcade import scoring
    from apps.arcade.models import ArcadeProfile
    from apps.tenants import rls

    with rls.bypass():  # a superadmin erases a member of any tenant
        ArcadeProfile.objects.filter(member=member).delete()
        scoring.refresh_visibility(member)
