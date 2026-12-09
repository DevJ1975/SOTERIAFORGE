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
