from rest_framework import serializers


class IssueSerializer(serializers.Serializer):
    severity = serializers.ChoiceField(choices=["blocker", "warning"])
    code = serializers.CharField()
    message = serializers.CharField()
    slideId = serializers.CharField(allow_null=True)
    blockId = serializers.CharField(allow_null=True)


class StatsSerializer(serializers.Serializer):
    slides = serializers.IntegerField()
    visibleSlides = serializers.IntegerField()
    words = serializers.IntegerField()
    narrationChars = serializers.IntegerField()
    narratedSlides = serializers.IntegerField()
    questions = serializers.IntegerField()
    videos = serializers.IntegerField()
    pictures = serializers.IntegerField()
    estimatedMinutes = serializers.IntegerField()


class DraftSerializer(serializers.Serializer):
    lessonId = serializers.UUIDField()
    deck = serializers.JSONField()
    revision = serializers.IntegerField(help_text="0 until the first save.")
    publishedVersion = serializers.IntegerField(allow_null=True)
    issues = IssueSerializer(many=True)
    stats = StatsSerializer()


class DraftWriteSerializer(serializers.Serializer):
    deck = serializers.JSONField()
    revision = serializers.IntegerField(
        min_value=0, help_text="The revision this edit is based on; 0 for a new deck."
    )


class PublishSerializer(serializers.Serializer):
    revision = serializers.IntegerField(min_value=1)


class VersionSerializer(serializers.Serializer):
    number = serializers.IntegerField()
    sha256 = serializers.CharField()
    publishedAt = serializers.DateTimeField()
    publishedBy = serializers.CharField(allow_null=True)


class PublishedDeckSerializer(serializers.Serializer):
    lessonId = serializers.UUIDField()
    version = serializers.IntegerField()
    deck = serializers.JSONField()
