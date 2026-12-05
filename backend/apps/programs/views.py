"""Public programs API.

- `public/...`: no sign-in. The storefront landing page lists programs and signs
  people up (creating their academy account).
- `programs/...`: academy members. Their classes, signing up again, and company
  coordinators seating their employees.
- `programs/admin/...`: superadmins schedule programs, offerings and live classes.
"""

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts import services as member_services
from apps.accounts.models import Member, Role
from apps.accounts.permissions import IsActiveMember
from apps.accounts.serializers import MemberSerializer
from apps.accounts.throttles import PublicSignUpThrottle
from apps.audit.models import record
from apps.learning.models import Course, Enrollment
from apps.tenants import rls
from apps.tenants.library import PUBLIC_TENANT_ID

from . import services
from .models import LiveClass, Offering, Program, ProgramCourse, Registration, Seat, SeatInvite
from .serializers import (
    AttendeeResultSerializer,
    AttendeeSerializer,
    LiveClassSerializer,
    OfferingSerializer,
    ProgramAdminSerializer,
    PublicProgramSerializer,
    PublicRegisterSerializer,
    RegisterSerializer,
    RegistrationAdminSerializer,
    SeatInviteAnswerSerializer,
)


def _upcoming(program: Program):
    """Offerings still worth showing: not cancelled and not over."""
    today = timezone.localdate()
    return (
        program.offerings.exclude(status=Offering.Status.CANCELLED)
        .filter(Q(ends_on__gte=today) | Q(ends_on__isnull=True, starts_on__gte=today))
        .prefetch_related("live_classes")
    )


def _portal_url() -> str:
    from apps.accounts.emails import _base_url

    return _base_url(Member(tenant=services.public_tenant()))


# --- public ------------------------------------------------------------------
class _Public(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        rls.set_tenant(PUBLIC_TENANT_ID)  # RlsMiddleware clears it after the request


def _published():
    return Program.objects.filter(tenant_id=PUBLIC_TENANT_ID, status=Program.Status.PUBLISHED)


class PublicProgramListView(_Public):
    """Published programs and their upcoming cohorts, for the landing page."""

    @extend_schema(responses=PublicProgramSerializer(many=True))
    def get(self, request):
        data = PublicProgramSerializer(
            _published(), many=True, context={"upcoming": _upcoming}
        ).data
        response = Response(data)
        response["Cache-Control"] = "public, max-age=60"
        return response


class PublicProgramDetailView(_Public):
    @extend_schema(responses=PublicProgramSerializer)
    def get(self, request, slug):
        program = get_object_or_404(_published(), slug=slug)
        response = Response(PublicProgramSerializer(program, context={"upcoming": _upcoming}).data)
        response["Cache-Control"] = "public, max-age=60"
        return response


class RegistrationResultSerializer(serializers.Serializer):
    registrationId = serializers.UUIDField()
    portalUrl = serializers.CharField()


class PublicRegisterView(_Public):
    """Sign up for an offering from the landing page, creating an academy account.

    Someone who already has one signs in and registers from the portal instead.
    """

    throttle_classes = [PublicSignUpThrottle]

    @extend_schema(request=PublicRegisterSerializer, responses={201: RegistrationResultSerializer})
    def post(self, request, offering_id):
        body = PublicRegisterSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        with transaction.atomic():
            offering = get_object_or_404(Offering, pk=offering_id, tenant_id=PUBLIC_TENANT_ID)
            tenant = offering.tenant
            if Member.objects.filter(tenant=tenant, email__iexact=data["email"]).exists():
                raise ValidationError(
                    {"email": ["This email already has an academy account. Sign in to register."]}
                )
            contact = Member(
                tenant=tenant,
                email=data["email"],
                display_name=data["displayName"],
                role=Role.LEARNER
                if data["kind"] == Registration.Kind.INDIVIDUAL
                else Role.B2C_CUSTOMER,
                status=Member.Status.ACTIVE,
                marketing_opt_in_at=timezone.now() if data["marketingOptIn"] else None,
            )
            try:
                validate_password(data["password"], user=contact)
            except DjangoValidationError as exc:
                raise ValidationError({"password": list(exc.messages)}) from exc
            contact.set_password(data["password"])
            try:
                with transaction.atomic():
                    contact.save()
            except IntegrityError as exc:  # raced with another sign-up for this email
                raise ValidationError({"email": ["This email already has an account."]}) from exc
            record(action="member.signed_up", actor=contact, tenant=tenant, target=contact)
            registration = _register(offering, contact, data)
        return Response(
            {"registrationId": registration.pk, "portalUrl": _portal_url()},
            status=status.HTTP_201_CREATED,
        )


def _register(offering: Offering, contact: Member, data: dict) -> Registration:
    if data.get("marketingOptIn") and contact.marketing_opt_in_at is None:
        contact.marketing_opt_in_at = timezone.now()
        contact.save(update_fields=["marketing_opt_in_at", "updated_at"])
    return services.register(
        offering,
        contact,
        kind=data["kind"],
        company_name=data.get("companyName", ""),
        phone=data.get("phone", ""),
        seats=data.get("seats", 1),
        attending=data.get("attending", True),
    )


# --- academy members ---------------------------------------------------------
class _Academy(APIView):
    permission_classes = [IsActiveMember]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        tenant = getattr(request, "tenant", None)
        if tenant is None or tenant.id != PUBLIC_TENANT_ID:
            raise PermissionDenied("Public programs are in the academy portal.")


class RegisterView(_Academy):
    """A signed-in academy member signs up for another offering."""

    @extend_schema(request=RegisterSerializer, responses={201: RegistrationResultSerializer})
    def post(self, request, offering_id):
        body = RegisterSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        with transaction.atomic():
            offering = get_object_or_404(Offering, pk=offering_id, tenant=request.tenant)
            registration = _register(offering, request.user, body.validated_data)
        return Response(
            {"registrationId": registration.pk, "portalUrl": _portal_url()},
            status=status.HTTP_201_CREATED,
        )


def _offering_summary(offering: Offering) -> dict:
    program = offering.program
    return {
        **OfferingSerializer(offering).data,
        "classroomId": str(offering.classroom_id),
        "program": {
            "id": str(program.pk),
            "slug": program.slug,
            "title": program.title,
            "kind": program.kind,
            "hours": program.hours,
        },
    }


class MyProgramsView(_Academy):
    """The classes I hold a seat in, and the company registrations I coordinate."""

    @extend_schema(responses={200: None})
    def get(self, request):
        me = request.user
        seats = (
            Seat.objects.filter(member=me)
            .select_related("offering__program", "registration__crew")
            .prefetch_related("offering__live_classes")
        )
        classes = []
        for seat in seats:
            offering = seat.offering
            course_ids = list(
                ProgramCourse.objects.filter(program=offering.program).values_list(
                    "course_id", flat=True
                )
            )
            enrollments = {
                e.course_id: e
                for e in Enrollment.objects.filter(
                    member=me, course_id__in=course_ids
                ).select_related("course")
            }
            classes.append(
                {
                    **_offering_summary(offering),
                    "crew": seat.registration.crew.name,
                    "modules": [
                        {
                            "courseId": str(cid),
                            "title": enrollments[cid].course.title,
                            "progressPct": enrollments[cid].progress_pct,
                            "completedAt": enrollments[cid].completed_at,
                        }
                        for cid in course_ids
                        if cid in enrollments
                    ],
                }
            )
        coordinating = []
        for reg in (
            Registration.objects.filter(contact=me, kind=Registration.Kind.COMPANY)
            .select_related("offering__program")
            .prefetch_related("offering__live_classes")
        ):
            attendees = Member.objects.filter(
                pk__in=Seat.objects.filter(registration=reg).values("member_id")
            )
            coordinating.append(
                {
                    "id": str(reg.pk),
                    "companyName": reg.company_name,
                    "seats": reg.seats,
                    "status": reg.status,
                    "offering": _offering_summary(reg.offering),
                    "attendees": MemberSerializer(attendees, many=True).data,
                    "pendingInvites": SeatInvite.objects.filter(
                        registration=reg, status=SeatInvite.Status.PENDING
                    ).count(),
                }
            )
        invites = [
            {
                "id": str(inv.pk),
                "companyName": inv.registration.company_name,
                "offering": _offering_summary(inv.registration.offering),
            }
            for inv in SeatInvite.objects.filter(
                member=me, status=SeatInvite.Status.PENDING
            ).select_related("registration__offering__program")
        ]
        return Response({"classes": classes, "coordinating": coordinating, "invites": invites})


def _my_registration(request, registration_id) -> Registration:
    registration = get_object_or_404(
        Registration.objects.select_for_update(), pk=registration_id, tenant=request.tenant
    )
    if registration.contact_id != request.user.pk:
        raise NotFound
    return registration


class AttendeeView(_Academy):
    """A company coordinator seats an employee (with an email, or a username + PIN)."""

    @extend_schema(request=AttendeeSerializer, responses={201: AttendeeResultSerializer})
    def post(self, request, registration_id):
        body = AttendeeSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        with transaction.atomic():
            registration = _my_registration(request, registration_id)
            result = services.add_attendee(
                request.user,
                registration,
                display_name=data["displayName"],
                email=data.get("email", ""),
                username=data.get("username", ""),
                pin=data.get("pin") or None,
            )
        if result.get("pendingConsent"):
            # They already have an account: share nothing about it until they accept.
            payload = {"pendingConsent": True}
        else:
            payload = {**result, "member": MemberSerializer(result["member"]).data}
        response = Response(payload, status=status.HTTP_201_CREATED)
        response["Cache-Control"] = "no-store"
        return response


class AttendeePinView(_Academy):
    """A coordinator gives one of their PIN-only attendees a new PIN."""

    @extend_schema(request=None, responses=AttendeeResultSerializer)
    def post(self, request, registration_id, member_id):
        with transaction.atomic():
            registration = _my_registration(request, registration_id)
            seat = get_object_or_404(
                Seat.objects.select_related("member"),
                registration=registration,
                member_id=member_id,
            )
            if seat.member.email:
                raise ValidationError("This attendee signs in with their email and password.")
            pin = member_services.set_pin(request.user, request.tenant, seat.member)
        response = Response({"member": MemberSerializer(seat.member).data, "pin": pin})
        response["Cache-Control"] = "no-store"
        return response


class SeatInviteView(_Academy):
    """An academy learner accepts or declines a company's offer of a seat."""

    @extend_schema(request=SeatInviteAnswerSerializer, responses={204: None})
    def post(self, request, invite_id):
        body = SeatInviteAnswerSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        with transaction.atomic():
            invite = get_object_or_404(
                SeatInvite.objects.select_for_update(),
                pk=invite_id,
                tenant=request.tenant,
                member=request.user,
            )
            services.respond_to_invite(request.user, invite, accept=body.validated_data["accept"])
        return Response(status=status.HTTP_204_NO_CONTENT)


# --- superadmin --------------------------------------------------------------
class _Admin(APIView):
    permission_classes = [IsActiveMember]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if not request.user.is_superadmin:
            raise PermissionDenied("Superadmin only.")
        rls.set_bypass(False)
        rls.set_tenant(PUBLIC_TENANT_ID)
        self.tenant = services.public_tenant()


def _set_courses(program: Program, course_ids) -> None:
    courses = {c.pk: c for c in Course.objects.filter(tenant=program.tenant, pk__in=course_ids)}
    missing = [str(c) for c in course_ids if c not in courses]
    if missing:
        raise ValidationError({"courseIds": [f"Not an academy course: {', '.join(missing)}."]})
    ProgramCourse.objects.filter(program=program).exclude(course_id__in=course_ids).delete()
    for order, cid in enumerate(course_ids):
        ProgramCourse.objects.update_or_create(
            tenant=program.tenant, program=program, course=courses[cid], defaults={"order": order}
        )
    services.sync_program_enrollments(program)


class AdminProgramListView(_Admin):
    @extend_schema(responses=ProgramAdminSerializer(many=True))
    def get(self, request):
        programs = Program.objects.filter(tenant=self.tenant).prefetch_related("program_courses")
        return Response(ProgramAdminSerializer(programs, many=True).data)

    @extend_schema(request=ProgramAdminSerializer, responses={201: ProgramAdminSerializer})
    def post(self, request):
        body = ProgramAdminSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        course_ids = body.validated_data.pop("courseIds", [])
        with transaction.atomic():
            if Program.objects.filter(
                tenant=self.tenant, slug=body.validated_data["slug"]
            ).exists():
                raise ValidationError({"slug": ["Another program uses this slug."]})
            program = body.save(tenant=self.tenant)
            _set_courses(program, course_ids)
            record(action="program.created", actor=request.user, tenant=self.tenant, target=program)
        return Response(ProgramAdminSerializer(program).data, status=status.HTTP_201_CREATED)


class AdminProgramDetailView(_Admin):
    @extend_schema(request=ProgramAdminSerializer, responses=ProgramAdminSerializer)
    def patch(self, request, program_id):
        with transaction.atomic():
            program = get_object_or_404(
                Program.objects.select_for_update(), pk=program_id, tenant=self.tenant
            )
            body = ProgramAdminSerializer(program, data=request.data, partial=True)
            body.is_valid(raise_exception=True)
            course_ids = body.validated_data.pop("courseIds", None)
            slug = body.validated_data.get("slug")
            if (
                slug
                and Program.objects.filter(tenant=self.tenant, slug=slug)
                .exclude(pk=program.pk)
                .exists()
            ):
                raise ValidationError({"slug": ["Another program uses this slug."]})
            body.save()
            if course_ids is not None:
                _set_courses(program, course_ids)
            record(action="program.updated", actor=request.user, tenant=self.tenant, target=program)
        return Response(ProgramAdminSerializer(program).data)


class OfferingWriteSerializer(OfferingSerializer):
    def validate(self, attrs):
        starts, ends = attrs.get("starts_on"), attrs.get("ends_on")
        if self.instance is not None:
            starts = starts or self.instance.starts_on
            ends = attrs.get("ends_on", self.instance.ends_on)
        if starts and ends and ends < starts:
            raise ValidationError({"endsOn": ["Ends before it starts."]})
        capacity = attrs.get("capacity")
        if self.instance is not None and capacity is not None:
            taken = services.seats_taken(self.instance)
            if capacity < taken:
                raise ValidationError(
                    {
                        "capacity": [
                            f"{taken} seats are already taken; capacity can't go below that."
                        ]
                    }
                )
        return attrs


class AdminOfferingListView(_Admin):
    @extend_schema(responses=OfferingSerializer(many=True))
    def get(self, request, program_id):
        program = get_object_or_404(Program, pk=program_id, tenant=self.tenant)
        offerings = program.offerings.prefetch_related("live_classes")
        return Response(
            [{**OfferingSerializer(o).data, "classroomId": str(o.classroom_id)} for o in offerings]
        )

    @extend_schema(request=OfferingWriteSerializer, responses={201: OfferingSerializer})
    def post(self, request, program_id):
        body = OfferingWriteSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        with transaction.atomic():
            program = get_object_or_404(Program, pk=program_id, tenant=self.tenant)
            offering = services.create_offering(request.user, program, **body.validated_data)
        return Response(OfferingSerializer(offering).data, status=status.HTTP_201_CREATED)


class AdminOfferingDetailView(_Admin):
    @extend_schema(request=OfferingWriteSerializer, responses=OfferingSerializer)
    def patch(self, request, offering_id):
        with transaction.atomic():
            offering = get_object_or_404(
                Offering.objects.select_for_update(), pk=offering_id, tenant=self.tenant
            )
            body = OfferingWriteSerializer(offering, data=request.data, partial=True)
            body.is_valid(raise_exception=True)
            body.save()
            # The cohort (leaderboards, classroom access) runs on the offering's dates.
            cohort = offering.cohort
            if (cohort.starts_on, cohort.ends_on) != (offering.starts_on, offering.ends_on):
                cohort.starts_on, cohort.ends_on = offering.starts_on, offering.ends_on
                cohort.save(update_fields=["starts_on", "ends_on"])
            record(
                action="program.offering.updated",
                actor=request.user,
                tenant=self.tenant,
                target=offering,
            )
        return Response(OfferingSerializer(offering).data)


class AdminLiveClassListView(_Admin):
    """Schedule a live class in an offering (POST); they are listed on the offering."""

    @extend_schema(request=LiveClassSerializer, responses={201: LiveClassSerializer})
    def post(self, request, offering_id):
        body = LiveClassSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        with transaction.atomic():
            offering = get_object_or_404(Offering, pk=offering_id, tenant=self.tenant)
            live = body.save(tenant=self.tenant, offering=offering)
            record(
                action="program.live_class.scheduled",
                actor=request.user,
                tenant=self.tenant,
                target=live,
            )
        return Response(LiveClassSerializer(live).data, status=status.HTTP_201_CREATED)


class AdminLiveClassDetailView(_Admin):
    @extend_schema(request=LiveClassSerializer, responses=LiveClassSerializer)
    def patch(self, request, live_class_id):
        with transaction.atomic():
            live = get_object_or_404(
                LiveClass.objects.select_for_update(), pk=live_class_id, tenant=self.tenant
            )
            body = LiveClassSerializer(live, data=request.data, partial=True)
            body.is_valid(raise_exception=True)
            body.save()
        return Response(LiveClassSerializer(live).data)

    @extend_schema(request=None, responses={204: None})
    def delete(self, request, live_class_id):
        with transaction.atomic():
            live = get_object_or_404(LiveClass, pk=live_class_id, tenant=self.tenant)
            record(
                action="program.live_class.removed",
                actor=request.user,
                tenant=self.tenant,
                target=live,
            )
            live.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminRegistrationListView(_Admin):
    @extend_schema(responses=RegistrationAdminSerializer(many=True))
    def get(self, request, offering_id):
        offering = get_object_or_404(Offering, pk=offering_id, tenant=self.tenant)
        rows = (
            offering.registrations.select_related("contact")
            .annotate(seatsUsed=Count("held_seats"))
            .order_by("-created_at")
        )
        return Response(RegistrationAdminSerializer(rows, many=True).data)


class AdminCourseOptionsView(_Admin):
    """Academy courses a program can include (copy them in from the library first)."""

    @extend_schema(responses={200: None})
    def get(self, request):
        courses = Course.objects.filter(tenant=self.tenant).order_by("title")
        return Response([{"id": str(c.pk), "title": c.title, "status": c.status} for c in courses])
