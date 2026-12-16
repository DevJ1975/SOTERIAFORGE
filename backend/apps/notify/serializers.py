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


class AnnouncementSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=120)
    body = serializers.CharField(max_length=1000)
    link = serializers.URLField(max_length=500, required=False, allow_blank=True, default="")
    audience = serializers.ChoiceField(
        choices=["everyone", "learners", "staff"], default="everyone"
    )
    push = serializers.BooleanField(default=True, help_text="Also send it as a notification.")

    def validate_title(self, value):
        value = " ".join(value.split())
        if not value:
            raise serializers.ValidationError("Give it a short title.")
        return value

    def validate_body(self, value):
        if not value.strip():
            raise serializers.ValidationError("Write the message.")
        return value.strip()

    def validate_link(self, value):
        # Only web pages: a tap opens it in Safari, never another app's scheme.
        if value and not value.lower().startswith("https://"):
            raise serializers.ValidationError("Use an https:// link.")
        return value


class PlatformAnnouncementSerializer(AnnouncementSerializer):
    # Empty = every active company.
    tenants = serializers.ListField(
        child=serializers.CharField(max_length=64), required=False, default=list
    )
