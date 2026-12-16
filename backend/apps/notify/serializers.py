from rest_framework import serializers

from .models import PushDevice


class PushDeviceSerializer(serializers.Serializer):
    token = serializers.RegexField(
        r"^[0-9a-fA-F]{32,200}$", help_text="The APNs device token, hex."
    )
    environment = serializers.ChoiceField(
        choices=PushDevice.Environment.choices, default=PushDevice.Environment.PRODUCTION
    )
    bundleId = serializers.RegexField(r"^[A-Za-z0-9.\-]{3,120}$")


class AnnouncementInSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=120, trim_whitespace=True)
    body = serializers.CharField(max_length=500, trim_whitespace=True)
    url = serializers.URLField(max_length=300, required=False, allow_blank=True, default="")

    def validate_url(self, value: str) -> str:
        if value and not value.lower().startswith("https://"):
            raise serializers.ValidationError("Use an https:// link.")
        return value


class AnnouncementSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    title = serializers.CharField()
    body = serializers.CharField()
    url = serializers.CharField()
    createdAt = serializers.DateTimeField(source="created_at")
    # "forge" (Soteria Forge, to everyone) or "organization" (this tenant's admins).
    source = serializers.SerializerMethodField()
    sourceName = serializers.SerializerMethodField()

    def get_source(self, obj) -> str:
        return "organization" if obj.tenant_id else "forge"

    def get_sourceName(self, obj) -> str:
        return obj.tenant.name if obj.tenant_id else "Soteria Forge"


class SentAnnouncementSerializer(AnnouncementSerializer):
    """For the people who send them: who it reached."""

    audience = serializers.IntegerField()
    pushed = serializers.IntegerField()
    sentBy = serializers.SerializerMethodField()

    def get_sentBy(self, obj) -> str:
        member = obj.created_by
        if member is None:
            return ""
        return getattr(member, "display_name", "") or member.email or member.username
