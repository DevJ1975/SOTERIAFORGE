from rest_framework import serializers

from apps.learning.serializers import AwardSerializer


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


class OpsWriteSerializer(serializers.Serializer):
    baseRevision = serializers.IntegerField(
        min_value=1, help_text="The draft revision these edits were made against."
    )
    ops = serializers.ListField(
        child=serializers.DictField(),
        min_length=1,
        max_length=200,
        help_text="Edit ops (add_scene, update_beat, ...); see docs/forge-immersive.md.",
    )


class SceneKitSerializer(serializers.Serializer):
    """A scene kit as stored (see docs/forge-immersive.md, Scene kits)."""

    slug = serializers.CharField()
    title = serializers.CharField()
    kind = serializers.CharField()
    aspect = serializers.IntegerField()
    description = serializers.CharField(required=False)
    layers = serializers.ListField(child=serializers.DictField(), required=False)
    anchors = serializers.ListField(child=serializers.DictField())
    cameras = serializers.ListField(child=serializers.DictField())


class ImmersiveDraftSerializer(serializers.Serializer):
    lessonId = serializers.UUIDField()
    title = serializers.CharField()
    courseTitle = serializers.CharField()
    revision = serializers.IntegerField()
    publishedVersion = serializers.IntegerField(allow_null=True)
    updatedAt = serializers.DateTimeField()


class OpsResultSerializer(DraftSerializer):
    changedSceneIds = serializers.ListField(child=serializers.CharField())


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
    kits = serializers.ListField(
        child=serializers.DictField(),
        required=False,
        help_text="Forge Immersive lessons only: the scene kits its scenes use.",
    )


class VoiceSerializer(serializers.Serializer):
    id = serializers.CharField()
    name = serializers.CharField()
    gender = serializers.ChoiceField(choices=["female", "male"])
    language = serializers.CharField()
    lang = serializers.CharField(help_text="BCP 47 language tag.")
    style = serializers.CharField()


class AnswerSerializer(serializers.Serializer):
    blockId = serializers.RegexField(r"^[A-Za-z0-9_-]{1,64}$")
    choiceIds = serializers.ListField(
        child=serializers.RegexField(r"^[A-Za-z0-9_-]{1,64}$"), min_length=1, max_length=6
    )


class AnswerResultSerializer(serializers.Serializer):
    blockId = serializers.CharField()
    firstCorrect = serializers.BooleanField()
    solved = serializers.BooleanField()
    attempts = serializers.IntegerField()
    xpAwarded = serializers.IntegerField()
    correctChoiceIds = serializers.ListField(
        child=serializers.CharField(), help_text="Empty until the question is solved."
    )
    explain = serializers.CharField(allow_blank=True)
    correct = serializers.BooleanField(
        required=False, help_text="On a POST: whether this answer was right."
    )
    award = AwardSerializer(
        required=False, allow_null=True, help_text="On a right first answer: the XP it earned."
    )


class SlideClipsSerializer(serializers.Serializer):
    clips = serializers.DictField(
        child=serializers.CharField(),
        help_text="Uploaded video clip by slide id: an `asset:<uuid>` ref.",
    )


class SlideClipWriteSerializer(serializers.Serializer):
    assetRef = serializers.CharField(
        max_length=64, help_text="`asset:<uuid>` of a video uploaded through the assets API."
    )


class BeatAttemptSerializer(serializers.Serializer):
    beatId = serializers.CharField()
    kind = serializers.CharField()
    firstPassed = serializers.BooleanField(allow_null=True)
    passed = serializers.BooleanField()
    attempts = serializers.IntegerField()
    xpAwarded = serializers.IntegerField()
    result = serializers.DictField(help_text="The latest grade, answer key included.")
    sceneId = serializers.CharField(allow_null=True)
    reveal = serializers.ListField(
        child=serializers.DictField(),
        help_text="Elements the learner copy left out (a hunt's targets), to show now.",
    )
    award = serializers.DictField(allow_null=True, required=False)
