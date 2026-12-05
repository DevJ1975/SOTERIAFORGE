from rest_framework import serializers

from apps.accounts.serializers import MemberSerializer
from apps.learning.models import PublishStatus

from . import services
from .models import LiveClass, Offering, Program, Registration

# --- shared read shapes ------------------------------------------------------


class LiveClassSerializer(serializers.ModelSerializer):
    startsAt = serializers.DateTimeField(source="starts_at")
    durationMinutes = serializers.IntegerField(
        source="duration_minutes", min_value=5, max_value=720
    )

    class Meta:
        model = LiveClass
        fields = ["id", "title", "description", "startsAt", "durationMinutes"]
        read_only_fields = ["id"]


class ModuleSummarySerializer(serializers.Serializer):
    """A program course, as the landing page lists it."""

    id = serializers.UUIDField(source="course.id")
    title = serializers.CharField(source="course.title")
    description = serializers.CharField(source="course.description")


class OfferingSerializer(serializers.ModelSerializer):
    startsOn = serializers.DateField(source="starts_on")
    endsOn = serializers.DateField(source="ends_on", allow_null=True, required=False)
    registrationClosesAt = serializers.DateTimeField(
        source="registration_closes_at", allow_null=True, required=False
    )
    liveClasses = LiveClassSerializer(source="live_classes", many=True, read_only=True)
    seatsLeft = serializers.SerializerMethodField()
    registrationOpen = serializers.SerializerMethodField()

    class Meta:
        model = Offering
        fields = [
            "id",
            "name",
            "startsOn",
            "endsOn",
            "timezone",
            "capacity",
            "registrationClosesAt",
            "status",
            "liveClasses",
            "seatsLeft",
            "registrationOpen",
        ]
        read_only_fields = ["id", "liveClasses", "seatsLeft", "registrationOpen"]

    def get_seatsLeft(self, obj) -> int | None:  # noqa: N802
        return services.seats_left(obj)

    def get_registrationOpen(self, obj) -> bool:  # noqa: N802
        return services.registration_open(obj)


class PublicProgramSerializer(serializers.ModelSerializer):
    priceCents = serializers.IntegerField(source="price_cents")
    modules = serializers.SerializerMethodField()
    offerings = serializers.SerializerMethodField()

    class Meta:
        model = Program
        fields = [
            "id",
            "slug",
            "title",
            "kind",
            "summary",
            "description",
            "hours",
            "priceCents",
            "modules",
            "offerings",
        ]
        read_only_fields = fields

    def get_modules(self, obj) -> list[dict]:
        rows = obj.program_courses.select_related("course").filter(
            course__status=PublishStatus.PUBLISHED
        )
        return ModuleSummarySerializer(rows, many=True).data

    def get_offerings(self, obj) -> list[dict]:
        upcoming = self.context["upcoming"](obj)
        return OfferingSerializer(upcoming, many=True).data


# --- superadmin authoring ----------------------------------------------------


class ProgramAdminSerializer(serializers.ModelSerializer):
    priceCents = serializers.IntegerField(source="price_cents", min_value=0, required=False)
    courseIds = serializers.ListField(
        child=serializers.UUIDField(), write_only=True, required=False
    )
    modules = serializers.SerializerMethodField()
    offeringCount = serializers.SerializerMethodField()

    class Meta:
        model = Program
        fields = [
            "id",
            "slug",
            "title",
            "kind",
            "summary",
            "description",
            "hours",
            "priceCents",
            "status",
            "courseIds",
            "modules",
            "offeringCount",
        ]
        read_only_fields = ["id", "modules", "offeringCount"]

    def get_modules(self, obj) -> list[dict]:
        return [
            {"id": str(pc.course_id), "title": pc.course.title, "status": pc.course.status}
            for pc in obj.program_courses.select_related("course")
        ]

    def get_offeringCount(self, obj) -> int:  # noqa: N802
        return obj.offerings.count()


class SeatSerializer(serializers.Serializer):
    member = MemberSerializer()


class RegistrationAdminSerializer(serializers.ModelSerializer):
    contact = MemberSerializer(read_only=True)
    companyName = serializers.CharField(source="company_name")
    createdAt = serializers.DateTimeField(source="created_at")
    seatsUsed = serializers.IntegerField(read_only=True)

    class Meta:
        model = Registration
        fields = [
            "id",
            "kind",
            "contact",
            "companyName",
            "phone",
            "seats",
            "seatsUsed",
            "status",
            "createdAt",
        ]
        read_only_fields = fields


# --- sign-up -----------------------------------------------------------------


class RegisterSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=Registration.Kind.choices)
    companyName = serializers.CharField(max_length=200, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=40, required=False, allow_blank=True)
    seats = serializers.IntegerField(min_value=1, max_value=500, default=1)
    # Company coordinators may book seats only for their employees.
    attending = serializers.BooleanField(default=True)
    # "Send me training news and offers": unticked unless they tick it.
    marketingOptIn = serializers.BooleanField(default=False)


class PublicRegisterSerializer(RegisterSerializer):
    """Sign-up from the landing page: also creates the academy account."""

    displayName = serializers.CharField(max_length=200)
    email = serializers.EmailField()
    password = serializers.CharField(trim_whitespace=False, write_only=True)


class AttendeeSerializer(serializers.Serializer):
    displayName = serializers.CharField(max_length=200)
    # With an email they get an invite; without one, a username and PIN.
    email = serializers.EmailField(required=False, allow_blank=True)
    username = serializers.CharField(max_length=64, required=False, allow_blank=True)
    pin = serializers.CharField(max_length=8, required=False, allow_blank=True)


class AttendeeResultSerializer(serializers.Serializer):
    member = MemberSerializer(required=False)
    pin = serializers.CharField(required=False)
    invited = serializers.BooleanField(required=False)
    # The email already has an academy account: they're asked, and seated if they accept.
    pendingConsent = serializers.BooleanField(required=False)


class SeatInviteAnswerSerializer(serializers.Serializer):
    accept = serializers.BooleanField()
