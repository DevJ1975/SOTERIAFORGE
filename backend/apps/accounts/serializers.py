from django.utils import timezone
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.tenants.models import Tenant

from . import avatars
from .models import ASSIGNABLE_ROLES, Member


class TenantSummarySerializer(serializers.ModelSerializer):
    # The 6-digit Tenant ID people type to connect the desktop course builder.
    identityNumber = serializers.CharField(  # noqa: N815
        source="identity_number", read_only=True, allow_null=True
    )

    class Meta:
        model = Tenant
        fields = ["id", "name", "status", "branding", "modules", "identityNumber"]


class MemberSerializer(serializers.ModelSerializer):
    tenantId = serializers.CharField(source="tenant_id", read_only=True, allow_null=True)
    # Alias of `id`, kept for clients that still read `uid`.
    uid = serializers.SerializerMethodField()
    displayName = serializers.CharField(source="display_name", read_only=True)
    # Field employees sign in with `username` + PIN; the PIN itself never leaves the server.
    hasPin = serializers.SerializerMethodField()
    # PIN sign-in is locked for new devices after wrong PINs; resetting the PIN clears it.
    pinLocked = serializers.SerializerMethodField()
    # "" (initials), "preset:<slug>" or "photo".
    avatar = serializers.SerializerMethodField()
    # A prospect trying a demo tenant (can't change people); see Member.demo_tester.
    demoTester = serializers.BooleanField(source="demo_tester", read_only=True)  # noqa: N815
    accessExpiresAt = serializers.DateTimeField(  # noqa: N815
        source="access_expires_at", read_only=True, allow_null=True
    )
    # Language of the emails Forge sends them: "en", "es", "" = the tenant's default.
    emailLanguage = serializers.CharField(source="email_language", read_only=True)  # noqa: N815

    class Meta:
        model = Member
        fields = [
            "id",
            "uid",
            "tenantId",
            "email",
            "username",
            "hasPin",
            "pinLocked",
            "displayName",
            "avatar",
            "role",
            "status",
            "demoTester",
            "accessExpiresAt",
            "emailLanguage",
        ]
        read_only_fields = fields

    def get_hasPin(self, obj: Member) -> bool:  # noqa: N802
        return bool(obj.pin)

    def get_pinLocked(self, obj: Member) -> bool:  # noqa: N802
        return bool(obj.pin_locked_until and obj.pin_locked_until > timezone.now())

    def get_avatar(self, obj: Member) -> str:
        return avatars.public_value(obj)

    def get_uid(self, obj: Member) -> str:
        return str(obj.id)


class MeMfaSerializer(serializers.Serializer):
    enabled = serializers.BooleanField()
    required = serializers.BooleanField()
    enrolmentPending = serializers.BooleanField()  # noqa: N815
    recoveryCodesLeft = serializers.IntegerField()  # noqa: N815


class MeSerializer(serializers.Serializer):
    member = MemberSerializer()
    tenant = TenantSummarySerializer(allow_null=True)
    canAuthor = serializers.BooleanField()
    mfa = MeMfaSerializer()
    # Short-lived URL of the member's own photo, when `member.avatar` is "photo".
    avatarUrl = serializers.CharField(allow_null=True)  # noqa: N815


class AvatarSerializer(serializers.Serializer):
    """The member's profile picture after a change."""

    avatar = serializers.CharField()
    avatarUrl = serializers.CharField(allow_null=True)  # noqa: N815


class AvatarPresetSerializer(serializers.Serializer):
    preset = serializers.ChoiceField(choices=avatars.PRESET_AVATARS)


class AvatarPhotoSerializer(serializers.Serializer):
    file = serializers.FileField()


class RoleChangeSerializer(serializers.Serializer):
    # Superadmin is granted out-of-band (manage.py grant_superadmin), never here.
    role = serializers.ChoiceField(choices=ASSIGNABLE_ROLES)


class InviteEmailSerializer(serializers.Serializer):
    """The newest invite email to someone: queued / sent / failed / suppressed / bounced."""

    status = serializers.CharField()
    at = serializers.DateTimeField()
    error = serializers.CharField(allow_blank=True)


class MemberRowSerializer(MemberSerializer):
    """A row of the admin People page: adds the invite email's fate for invited people."""

    inviteEmail = serializers.SerializerMethodField()  # noqa: N815

    class Meta(MemberSerializer.Meta):
        fields = [*MemberSerializer.Meta.fields, "inviteEmail"]
        read_only_fields = fields

    @extend_schema_field(InviteEmailSerializer(allow_null=True))
    def get_inviteEmail(self, obj: Member) -> dict | None:  # noqa: N802
        # One query per invited person; everyone else skips it (most of the list).
        if obj.status != Member.Status.INVITED:
            return None
        from .services import last_invite_email

        return last_invite_email(obj)
