import json

from rest_framework import serializers

from apps.assets.models import Asset, parse_asset_ref
from apps.gamification.models import Badge

from .models import CONTENT_TYPES, Course, Enrollment, Lesson, Module, PublishStatus

short_labels = serializers.ListField(
    child=serializers.CharField(max_length=100), max_length=30, required=False
)


class KeyPointSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    body = serializers.CharField(max_length=2000, allow_blank=True, required=False, default="")


class CourseSerializer(serializers.ModelSerializer):
    status = serializers.ChoiceField(choices=PublishStatus.choices, required=False)
    tags = short_labels
    availableOffline = serializers.BooleanField(source="available_offline", required=False)
    # Months a completion certificate stays current (null: never expires).
    validForMonths = serializers.IntegerField(
        source="valid_for_months", required=False, allow_null=True, min_value=1, max_value=120
    )
    summary = serializers.CharField(max_length=300, allow_blank=True, required=False)
    coverRef = serializers.CharField(
        source="cover_ref", max_length=1024, allow_blank=True, required=False
    )
    # "video" or "image": how the card shows its cover ("" without one).
    coverKind = serializers.SerializerMethodField()
    # The content version ("0.4.0"; "" for courses built in the admin app). Set by the
    # seed commands and pack imports from the content's own files, never edited here,
    # so it always matches the changelog. See apps/learning/versioning.py.
    version = serializers.CharField(source="content_version", read_only=True)
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)

    class Meta:
        model = Course
        fields = [
            "id",
            "title",
            "description",
            "summary",
            "coverRef",
            "coverKind",
            "status",
            "tags",
            "availableOffline",
            "validForMonths",
            "version",
            "createdAt",
            "updatedAt",
        ]
        read_only_fields = ["id"]

    def get_coverKind(self, course: Course) -> str:
        asset_id = parse_asset_ref(course.cover_ref)
        if not asset_id:
            return ""
        content_type = (
            Asset.objects.filter(tenant_id=course.tenant_id, pk=asset_id)
            .values_list("content_type", flat=True)
            .first()
        ) or ""
        kind = content_type.split("/", 1)[0]
        return kind if kind in ("image", "video") else ""

    def validate_coverRef(self, value: str) -> str:
        """Blank, or a picture or short video the acting tenant uploaded."""
        if not value:
            return value
        request = self.context.get("request")
        asset_id = parse_asset_ref(value)
        found = (
            Asset.objects.filter(tenant=getattr(request, "tenant", None), pk=asset_id).first()
            if asset_id
            else None
        )
        if found is None or not found.content_type.startswith(("image/", "video/")):
            raise serializers.ValidationError("Pick an uploaded picture or video.")
        return value


class ModuleSerializer(serializers.ModelSerializer):
    courseId = serializers.UUIDField(source="course_id", read_only=True)

    class Meta:
        model = Module
        fields = ["id", "courseId", "title", "label", "order"]
        read_only_fields = ["id"]


class LessonWriteSerializer(serializers.ModelSerializer):
    contentType = serializers.ChoiceField(source="content_type", choices=CONTENT_TYPES)
    assetRef = serializers.CharField(
        source="asset_ref", max_length=1024, allow_blank=True, required=False
    )
    externalUrl = serializers.URLField(
        source="external_url", max_length=2048, allow_blank=True, required=False
    )
    scormVersion = serializers.ChoiceField(
        source="scorm_version", choices=["1.2", "2004"], allow_blank=True, required=False
    )
    estimatedMinutes = serializers.IntegerField(
        source="estimated_minutes", min_value=0, allow_null=True, required=False
    )
    xpReward = serializers.IntegerField(
        source="xp_reward", min_value=0, max_value=1000, required=False
    )
    frameworkTags = serializers.ListField(
        source="framework_tags",
        child=serializers.CharField(max_length=100),
        max_length=30,
        required=False,
    )
    keyPoints = KeyPointSerializer(source="key_points", many=True, required=False)
    transcript = serializers.CharField(
        max_length=100_000, allow_blank=True, required=False, trim_whitespace=False
    )
    # Resolved against the acting tenant's quizzes by the view.
    quizId = serializers.UUIDField(allow_null=True, required=False, write_only=True)

    class Meta:
        model = Lesson
        fields = [
            "title",
            "order",
            "contentType",
            "assetRef",
            "externalUrl",
            "scormVersion",
            "estimatedMinutes",
            "xpReward",
            "frameworkTags",
            "keyPoints",
            "transcript",
            "quizId",
        ]

    def validate_keyPoints(self, value):  # noqa: N802 (DRF naming)
        if len(value) > 20:
            raise serializers.ValidationError("At most 20 key points.")
        return [dict(kp) for kp in value]


def lesson_summary(lesson: Lesson, completed_ids: set) -> dict:
    return {
        "id": str(lesson.pk),
        "title": lesson.title,
        "order": lesson.order,
        "contentType": lesson.content_type,
        "estimatedMinutes": lesson.estimated_minutes,
        "frameworkTags": lesson.framework_tags,
        "hasQuiz": lesson.quiz_id is not None,
        "completed": lesson.pk in completed_ids,
        "alternativeFor": str(lesson.alternative_for_id) if lesson.alternative_for_id else None,
    }


class EnrollmentSerializer(serializers.ModelSerializer):
    courseId = serializers.UUIDField(source="course_id", read_only=True)
    memberId = serializers.UUIDField(source="member_id", read_only=True)
    assigned = serializers.SerializerMethodField()
    dueAt = serializers.DateTimeField(source="due_at", read_only=True, allow_null=True)
    progressPct = serializers.IntegerField(source="progress_pct", read_only=True)
    completedAt = serializers.DateTimeField(source="completed_at", read_only=True, allow_null=True)
    # The course version this pass was finished on ("" while unfinished).
    completedVersion = serializers.CharField(source="completed_version", read_only=True)
    lastActivityAt = serializers.DateTimeField(
        source="last_activity_at", read_only=True, allow_null=True
    )
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)

    class Meta:
        model = Enrollment
        fields = [
            "id",
            "courseId",
            "memberId",
            "assigned",
            "dueAt",
            "progressPct",
            "completedAt",
            "completedVersion",
            "lastActivityAt",
            "createdAt",
        ]

    def get_assigned(self, obj) -> bool:
        return obj.assigned_by_id is not None


class AssignSerializer(serializers.Serializer):
    memberIds = serializers.ListField(
        child=serializers.UUIDField(), min_length=1, max_length=500, allow_empty=False
    )
    dueAt = serializers.DateTimeField(required=False, allow_null=True)


class CompleteSerializer(serializers.Serializer):
    score = serializers.IntegerField(min_value=0, max_value=100, required=False)


class SeatTimeSerializer(serializers.Serializer):
    """A player heartbeat: seconds the lesson was open and in view since the last one."""

    seconds = serializers.IntegerField(min_value=1, max_value=600)


class SeatTimeResultSerializer(serializers.Serializer):
    secondsSpent = serializers.IntegerField()


class RuntimeSerializer(serializers.Serializer):
    """SCORM/cmi5 runtime state for one lesson (bookmark, suspend data, ...)."""

    cmi = serializers.DictField()

    def validate_cmi(self, value):
        if len(json.dumps(value)) > 64_000:
            raise serializers.ValidationError("Runtime data is too large.")
        return value


# --- Response shapes built by the views (documented for OpenAPI) -------------


class LessonSummarySerializer(serializers.Serializer):
    id = serializers.UUIDField()
    title = serializers.CharField()
    order = serializers.IntegerField()
    contentType = serializers.ChoiceField(choices=CONTENT_TYPES)
    estimatedMinutes = serializers.IntegerField(allow_null=True)
    frameworkTags = serializers.ListField(child=serializers.CharField())
    hasQuiz = serializers.BooleanField()
    completed = serializers.BooleanField()
    alternativeFor = serializers.UUIDField(allow_null=True)


class ModuleOutlineSerializer(ModuleSerializer):
    lessons = LessonSummarySerializer(many=True)

    class Meta(ModuleSerializer.Meta):
        fields = [*ModuleSerializer.Meta.fields, "lessons"]


class ChangeGroupSerializer(serializers.Serializer):
    section = serializers.ChoiceField(choices=["Added", "Changed", "Fixed", "Removed"])
    items = serializers.ListField(child=serializers.CharField())


class ReleaseSerializer(serializers.Serializer):
    """One version in a course's changelog (versioning.Release.as_json)."""

    version = serializers.CharField()
    date = serializers.DateField()
    kind = serializers.ChoiceField(choices=["major", "minor", "patch"])
    changes = ChangeGroupSerializer(many=True)


class CourseOutlineSerializer(CourseSerializer):
    modules = ModuleOutlineSerializer(many=True)
    enrollment = EnrollmentSerializer(allow_null=True)
    # What changed in each version, newest first. The learner app shows the newest
    # entry as "What's new"; the admin app shows them all.
    changelog = ReleaseSerializer(many=True, read_only=True)

    class Meta(CourseSerializer.Meta):
        fields = [*CourseSerializer.Meta.fields, "changelog", "modules", "enrollment"]


class VersionCountSerializer(serializers.Serializer):
    version = serializers.CharField()
    learners = serializers.IntegerField()


class RetrainLearnerSerializer(serializers.Serializer):
    enrollmentId = serializers.UUIDField()
    memberId = serializers.UUIDField()
    name = serializers.CharField()
    completedAt = serializers.DateTimeField()
    completedVersion = serializers.CharField()


class CourseVersionsSerializer(serializers.Serializer):
    """The admin app's "Versions" panel for one course."""

    version = serializers.CharField()
    changelog = ReleaseSerializer(many=True)
    # Finished passes by the version they were finished on, newest version first; ""
    # counts passes finished before versions were recorded.
    completions = VersionCountSerializer(many=True)
    # Learners whose finished pass is on an older major version (a safety or
    # assessment change since). Empty while the course is a 0.x draft.
    retrainingDue = RetrainLearnerSerializer(many=True)


class RetrainSerializer(serializers.Serializer):
    """Reopen finished passes for retraining after a major version."""

    enrollmentIds = serializers.ListField(
        child=serializers.UUIDField(), min_length=1, max_length=5000
    )
    dueOn = serializers.DateField()


class RetrainResultSerializer(serializers.Serializer):
    reopened = serializers.IntegerField()
    skipped = serializers.IntegerField()


class PublicImageSerializer(serializers.Serializer):
    """A quiz picture: an `asset:` ref (get a signed link from assets/<id>/url) or an
    https URL, and what it shows (screen readers and the Listen button say it)."""

    src = serializers.CharField()
    alt = serializers.CharField()


class PublicOptionSerializer(serializers.Serializer):
    id = serializers.CharField()
    text = serializers.CharField(help_text="Blank for a picture answer: its image.alt names it.")
    image = PublicImageSerializer(required=False)


class MatchingColumnsSerializer(serializers.Serializer):
    left = serializers.ListField(child=serializers.CharField())
    right = serializers.ListField(child=serializers.CharField())
    images = serializers.DictField(
        child=PublicImageSerializer(),
        required=False,
        help_text="Pictures by item text. A pictured left item is a photo to drop a word on.",
    )


class PublicQuestionSerializer(serializers.Serializer):
    id = serializers.CharField()
    type = serializers.CharField()
    prompt = serializers.CharField()
    points = serializers.IntegerField()
    options = PublicOptionSerializer(many=True)
    matching = MatchingColumnsSerializer(
        required=False, help_text='Matching only. Answer with "left:right" option ids.'
    )
    critical = serializers.BooleanField(
        required=False,
        help_text="Sent (true) only for a must-know question: missing it fails the attempt.",
    )
    image = PublicImageSerializer(required=False, help_text="A photo of what it asks about.")
    audio = serializers.CharField(
        required=False,
        help_text="A recorded Coach Ray clip reading the question (asset: ref or https URL).",
    )


class AnsweredSerializer(serializers.Serializer):
    firstCorrect = serializers.BooleanField()
    solved = serializers.BooleanField()


class LessonQuizSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    title = serializers.CharField()
    mode = serializers.ChoiceField(choices=["graded", "check"])
    passThreshold = serializers.IntegerField()
    maxAttempts = serializers.IntegerField(allow_null=True)
    questions = PublicQuestionSerializer(many=True)
    answered = serializers.DictField(child=AnsweredSerializer())
    # Optional in the schema so older clients and saved fixtures still parse.
    drawn = serializers.BooleanField(
        required=False,
        help_text="The questions are this attempt's draw from a bank; refetch for a retry.",
    )


class LessonProgressSerializer(serializers.Serializer):
    completedAt = serializers.DateTimeField(allow_null=True)
    score = serializers.IntegerField(allow_null=True)
    runtime = serializers.DictField()


class AlternativeSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    title = serializers.CharField()


class LessonDetailSerializer(serializers.Serializer):
    standardsManaged = serializers.BooleanField()
    xpReward = serializers.IntegerField()
    id = serializers.UUIDField()
    courseId = serializers.UUIDField()
    moduleId = serializers.UUIDField()
    moduleTitle = serializers.CharField()
    moduleLabel = serializers.CharField()
    title = serializers.CharField()
    order = serializers.IntegerField()
    contentType = serializers.ChoiceField(choices=CONTENT_TYPES)
    assetRef = serializers.CharField()
    externalUrl = serializers.CharField()
    scormVersion = serializers.CharField()
    estimatedMinutes = serializers.IntegerField(allow_null=True)
    frameworkTags = serializers.ListField(child=serializers.CharField())
    keyPoints = KeyPointSerializer(many=True)
    transcript = serializers.CharField(allow_blank=True)
    alternatives = AlternativeSerializer(many=True)
    alternativeFor = serializers.UUIDField(allow_null=True)
    quiz = LessonQuizSerializer(allow_null=True)
    progress = LessonProgressSerializer(allow_null=True)


class CourseRefSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    title = serializers.CharField()


class NextLessonSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    title = serializers.CharField()
    moduleTitle = serializers.CharField()
    moduleLabel = serializers.CharField()
    estimatedMinutes = serializers.IntegerField(allow_null=True)


class MyEnrollmentSerializer(EnrollmentSerializer):
    course = CourseRefSerializer()
    nextLesson = NextLessonSerializer(allow_null=True)

    class Meta(EnrollmentSerializer.Meta):
        fields = [*EnrollmentSerializer.Meta.fields, "course", "nextLesson"]


class AssignResultSerializer(serializers.Serializer):
    assigned = serializers.IntegerField()
    skipped = serializers.IntegerField()


class AwardBadgeSerializer(serializers.Serializer):
    id = serializers.CharField()
    key = serializers.CharField()
    name = serializers.CharField()
    icon = serializers.CharField()
    kind = serializers.ChoiceField(choices=Badge.Kind.choices)


class AwardSerializer(serializers.Serializer):
    """What a first completion earned, for the award overlay."""

    awarded = serializers.IntegerField()
    totalXp = serializers.IntegerField()
    level = serializers.IntegerField()
    leveledUp = serializers.BooleanField()
    streakDays = serializers.IntegerField()
    streakExtended = serializers.BooleanField()
    badges = AwardBadgeSerializer(many=True, help_text="Badges this completion earned.")


class CompletionSerializer(serializers.Serializer):
    progressPct = serializers.IntegerField()
    completed = serializers.BooleanField()
    firstCompletion = serializers.BooleanField()
    award = AwardSerializer(allow_null=True)


class ActivitySubmitSerializer(serializers.Serializer):
    """What the learner did in an activity (never a score). One of: `placements`
    {cardId: bucketId}, `verdicts` {spotId: "ok"|"defect"} with `decision`
    "remove"|"proceed", `choices` {scenarioId: choiceId}, `attempts`, `revealed`."""

    responses = serializers.DictField()


class ActivityItemSerializer(serializers.Serializer):
    id = serializers.CharField()
    correct = serializers.BooleanField()
    expected = serializers.ListField(child=serializers.CharField())
    feedback = serializers.CharField(required=False)


class ActivityGradeSerializer(serializers.Serializer):
    kind = serializers.CharField()
    totalItems = serializers.IntegerField()
    correctCount = serializers.IntegerField()
    score = serializers.IntegerField(allow_null=True)
    passMark = serializers.IntegerField(allow_null=True)
    passed = serializers.BooleanField()
    unsafe = serializers.BooleanField()
    items = ActivityItemSerializer(many=True)


class ActivityResultSerializer(serializers.Serializer):
    result = ActivityGradeSerializer()
    completion = CompletionSerializer(allow_null=True)


OFFLINE_REASONS = [
    "vimeo",
    "youtube",
    "link",
    "package",
    "simulation",
    "quiz",
    "game",
    "not_published",
]
OFFLINE_AVAILABILITY = ["full", "partial", "none"]


class OfflineLessonSerializer(serializers.Serializer):
    lessonId = serializers.UUIDField()
    title = serializers.CharField()
    contentType = serializers.CharField()
    availability = serializers.ChoiceField(
        choices=OFFLINE_AVAILABILITY,
        help_text="full: plays with no connection. partial: plays, but some slides stream a "
        "video or hold a game. none: needs a connection to open.",
    )
    reasons = serializers.ListField(
        child=serializers.ChoiceField(choices=OFFLINE_REASONS),
        help_text="What needs a connection: vimeo, youtube, link (another site), package "
        "(SCORM), simulation, quiz, game, not_published.",
    )
    answersNeedConnection = serializers.BooleanField(
        help_text="Knowledge check, slide questions or games: answered online (server-graded)."
    )
    assetRefs = serializers.ListField(child=serializers.CharField())


class OfflineAssetSerializer(serializers.Serializer):
    ref = serializers.CharField()
    size = serializers.IntegerField()
    contentType = serializers.CharField()


class CourseOfflineSummarySerializer(serializers.Serializer):
    courseId = serializers.UUIDField()
    title = serializers.CharField()
    status = serializers.CharField()
    offlineReady = serializers.BooleanField(
        help_text="Every lesson plays with no connection (answers aside)."
    )
    lessonCount = serializers.IntegerField()
    fullLessons = serializers.IntegerField()
    partialLessons = serializers.IntegerField()
    onlineLessons = serializers.IntegerField()
    answersNeedConnection = serializers.BooleanField()
    fileCount = serializers.IntegerField()
    totalBytes = serializers.IntegerField()
    lessons = OfflineLessonSerializer(many=True)


class CourseOfflineSerializer(CourseOfflineSummarySerializer):
    assets = OfflineAssetSerializer(many=True)
