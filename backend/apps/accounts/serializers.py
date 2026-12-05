from django.utils import timezone
from rest_framework import serializers

from apps.tenants.models import Tenant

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
            "role",
            "status",
        ]
        read_only_fields = fields

    def get_hasPin(self, obj: Member) -> bool:  # noqa: N802
        return bool(obj.pin)

    def get_pinLocked(self, obj: Member) -> bool:  # noqa: N802
        return bool(obj.pin_locked_until and obj.pin_locked_until > timezone.now())

    def get_uid(self, obj: Member) -> str:
        return str(obj.id)


class MeSerializer(serializers.Serializer):
    member = MemberSerializer()
    tenant = TenantSummarySerializer(allow_null=True)
    canAuthor = serializers.BooleanField()


class RoleChangeSerializer(serializers.Serializer):
    # Superadmin is granted out-of-band (manage.py grant_superadmin), never here.
    role = serializers.ChoiceField(choices=ASSIGNABLE_ROLES)
