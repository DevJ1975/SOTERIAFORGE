from rest_framework import serializers


class IssueSerializer(serializers.Serializer):
    severity = serializers.ChoiceField(choices=["blocker", "warning"])
    code = serializers.CharField()
    message = serializers.CharField()
    slideId = serializers.CharField(allow_null=True)
    blockId = serializers.CharField(allow_null=True)
    words = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        help_text="For `spelling`: words to underline.",
    )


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
    narration = serializers.DictField(
        child=serializers.CharField(),
        help_text="Recorded narration by slide id: an `asset:<uuid>` audio ref.",
    )
    clips = serializers.DictField(
        child=serializers.CharField(),
        help_text="Stored video clip by slide id (`asset:<uuid>`), shown in place of the "
        "slide's picture.",
    )


class VoiceSerializer(serializers.Serializer):
    id = serializers.CharField()
    name = serializers.CharField()
    gender = serializers.ChoiceField(choices=["female", "male"])
    language = serializers.CharField()
    lang = serializers.CharField(help_text="BCP 47 language tag.")
    style = serializers.CharField()


class SlideClipsSerializer(serializers.Serializer):
    clips = serializers.DictField(
        child=serializers.CharField(),
        help_text="Uploaded video clip by slide id: an `asset:<uuid>` ref.",
    )


class SlideClipWriteSerializer(serializers.Serializer):
    assetRef = serializers.CharField(
        max_length=64, help_text="`asset:<uuid>` of a video uploaded through the assets API."
    )
