from rest_framework import serializers

from .models import MAX_PARTICIPANTS, Activity, Classroom, FollowMode


class ClassroomSerializer(serializers.ModelSerializer):
    createdBy = serializers.UUIDField(source="created_by_id", read_only=True)
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    maxParticipants = serializers.IntegerField(default=MAX_PARTICIPANTS, read_only=True)
    # Only this cohort's learners may join; null means anyone in the tenant.
    cohortId = serializers.UUIDField(source="cohort_id", required=False, allow_null=True)
    cohortName = serializers.SerializerMethodField()
    liveSessionId = serializers.SerializerMethodField()

    class Meta:
        model = Classroom
        fields = [
            "id",
            "title",
            "createdBy",
            "createdAt",
            "maxParticipants",
            "cohortId",
            "cohortName",
            "liveSessionId",
        ]
        read_only_fields = ["id"]

    def get_cohortName(self, room) -> str | None:
        return room.cohort.name if room.cohort_id else None

    def get_liveSessionId(self, room) -> str | None:
        live = self.context.get("live", {})
        return live.get(room.pk)


class JoinSerializer(serializers.Serializer):
    provider = serializers.ChoiceField(choices=["livekit", "zoom"])
    # LiveKit only: Zoom sessions join through sessions/<id>/zoom once one is live.
    serverUrl = serializers.URLField(required=False)
    token = serializers.CharField(required=False)
    canScreenShare = serializers.BooleanField()
    sessionId = serializers.UUIDField(allow_null=True)
    # True while the class lobby holds this person: no credentials yet. The app asks
    # again every few seconds until a trainer admits them (or turns them away, 403).
    waiting = serializers.BooleanField(required=False)


class ConnectionCheckSerializer(serializers.Serializer):
    """Credentials for the site connection check. Zoom classes have nothing to check here."""

    provider = serializers.ChoiceField(choices=["livekit", "zoom"])
    # LiveKit only.
    serverUrl = serializers.URLField(required=False)
    token = serializers.CharField(required=False)


class ZoomJoinSerializer(serializers.Serializer):
    """What the browser's Meeting SDK joins with. Only for members allowed in the session."""

    sdkKey = serializers.CharField()
    signature = serializers.CharField()
    meetingNumber = serializers.CharField()
    passcode = serializers.CharField(allow_blank=True)
    joinUrl = serializers.CharField(allow_blank=True)
    userName = serializers.CharField()
    userEmail = serializers.CharField(allow_blank=True)
    role = serializers.ChoiceField(choices=[0, 1])
    zak = serializers.CharField(required=False, help_text="Hosts only.")


class StageSerializer(serializers.Serializer):
    key = serializers.SlugField(max_length=20)
    label = serializers.CharField(max_length=20)
    minutes = serializers.IntegerField(min_value=1, max_value=60)


class SessionStartSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=120, required=False, allow_blank=True)
    blocks = serializers.IntegerField(min_value=1, max_value=8, default=4)
    stages = StageSerializer(many=True, required=False, min_length=1, max_length=8)
    # Forge Immersive: the class follows this lesson's published deck.
    lessonId = serializers.UUIDField(required=False)


class PointerSerializer(serializers.Serializer):
    sceneId = serializers.CharField(max_length=64)
    beatIndex = serializers.IntegerField(min_value=0, max_value=999, default=0)
    followMode = serializers.ChoiceField(choices=FollowMode.choices, required=False)


class TapSerializer(serializers.Serializer):
    x = serializers.IntegerField(min_value=0, max_value=1000)
    y = serializers.IntegerField(min_value=0, max_value=1000)


class BeatAnswerSerializer(serializers.Serializer):
    """An answer to the current beat. Send the field the interaction needs: `taps` for a
    hunt, `order` for a sequence, `opened` for an inspection, `optionId` for a vote."""

    beatId = serializers.CharField(max_length=64)
    taps = TapSerializer(many=True, required=False, max_length=60)
    order = serializers.ListField(
        child=serializers.CharField(max_length=64), required=False, max_length=30
    )
    opened = serializers.ListField(
        child=serializers.CharField(max_length=64), required=False, max_length=60
    )
    optionId = serializers.CharField(max_length=64, required=False)

    def validate(self, attrs):
        given = [k for k in ("taps", "order", "opened", "optionId") if k in attrs]
        if len(given) != 1:
            raise serializers.ValidationError("Send exactly one of taps, order, opened, optionId.")
        return attrs


class BeatAnswerResultSerializer(serializers.Serializer):
    beatId = serializers.CharField()
    answeredAt = serializers.DateTimeField()
    revealed = serializers.BooleanField()
    result = serializers.DictField()


class BeatResultsSerializer(serializers.Serializer):
    beatId = serializers.CharField()
    kind = serializers.CharField(allow_null=True)
    prompt = serializers.CharField()
    answered = serializers.IntegerField()
    present = serializers.IntegerField()
    passed = serializers.IntegerField()
    averageXp = serializers.FloatField()
    options = serializers.ListField(child=serializers.DictField(), required=False)
    targets = serializers.ListField(child=serializers.DictField(), required=False)
    steps = serializers.ListField(child=serializers.DictField(), required=False)
    averageInPlace = serializers.FloatField(required=False)


class JoinCodeSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=20)


class JoinCodeAnswerSerializer(serializers.Serializer):
    sessionId = serializers.UUIDField()
    classroomId = serializers.UUIDField()
    title = serializers.CharField()
    hasLesson = serializers.BooleanField()


class SessionLessonSerializer(serializers.Serializer):
    """A Forge Immersive lesson (rust/forge-deck `immersive`). Hosts get the full lesson;
    everyone else gets the learner copy, with no hunt targets, answers or notes."""

    lessonId = serializers.UUIDField()
    deckVersionId = serializers.UUIDField()
    deckVersion = serializers.IntegerField()
    full = serializers.BooleanField()
    lesson = serializers.DictField()


class LiveLessonSerializer(serializers.Serializer):
    lessonId = serializers.UUIDField()
    title = serializers.CharField()
    courseTitle = serializers.CharField()
    deckVersion = serializers.IntegerField()
    format = serializers.IntegerField()


class EventsTicketSerializer(serializers.Serializer):
    ticket = serializers.CharField()
    path = serializers.CharField()
    expiresIn = serializers.IntegerField()


class AdvanceSerializer(serializers.Serializer):
    block = serializers.IntegerField(min_value=1, required=False)
    stage = serializers.IntegerField(min_value=0, required=False)


class OptionSerializer(serializers.Serializer):
    label = serializers.CharField(max_length=80)
    detail = serializers.CharField(max_length=160, required=False, allow_blank=True, default="")


class ActivityCreateSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=Activity.Kind.choices)
    prompt = serializers.CharField(max_length=300)
    options = OptionSerializer(many=True, min_length=2, max_length=8)
    correctIndex = serializers.IntegerField(min_value=0, required=False)
    seconds = serializers.IntegerField(min_value=10, max_value=600, required=False)
    xp = serializers.IntegerField(min_value=0, max_value=200, default=40)

    def validate(self, attrs):
        hunt = attrs["kind"] == Activity.Kind.HUNT
        if hunt and not 0 <= attrs.get("correctIndex", -1) < len(attrs["options"]):
            raise serializers.ValidationError(
                {"correctIndex": ["A Threat Hunt needs one correct option."]}
            )
        if not hunt and "correctIndex" in attrs:
            raise serializers.ValidationError({"correctIndex": ["A poll has no correct option."]})
        attrs.setdefault("seconds", 180 if hunt else 60)
        return attrs


class RespondSerializer(serializers.Serializer):
    optionId = serializers.CharField(max_length=8)


class HuddleSerializer(serializers.Serializer):
    text = serializers.CharField(max_length=2000, allow_blank=True, trim_whitespace=False)


class HandSerializer(serializers.Serializer):
    raised = serializers.BooleanField()


RIGHT_CHOICES = ["allow", "block", "class"]


class ModerateSerializer(serializers.Serializer):
    """One trainer action on one person.

    - mute / lower_hand / remove: as before.
    - admit / deny: let someone in from the lobby, or turn them away for this session.
    - set_role: host only; `role` is learner, cohost or observer.
    - set_rights: a per-person exception to the class rules. Each of mic, camera and
      screen is "allow", "block" or "class" (follow the class rule again); leave one
      out to keep it as it is.
    """

    action = serializers.ChoiceField(
        choices=["mute", "remove", "lower_hand", "admit", "deny", "set_role", "set_rights"]
    )
    role = serializers.ChoiceField(choices=["learner", "cohost", "observer"], required=False)
    mic = serializers.ChoiceField(choices=RIGHT_CHOICES, required=False)
    camera = serializers.ChoiceField(choices=RIGHT_CHOICES, required=False)
    screen = serializers.ChoiceField(choices=RIGHT_CHOICES, required=False)

    def validate(self, attrs):
        if attrs["action"] == "set_role" and "role" not in attrs:
            raise serializers.ValidationError({"role": ["Choose learner, cohost or observer."]})
        if attrs["action"] == "set_rights" and not {"mic", "camera", "screen"} & set(attrs):
            raise serializers.ValidationError("Say which right to change: mic, camera or screen.")
        return attrs


class RoomControlSerializer(serializers.Serializer):
    """One trainer action on the whole room (POST sessions/<id>/room).

    - policy: set any of micPolicy, cameraPolicy, screenPolicy.
    - mute_all: microphones off for every learner and no exceptions (it sticks: the media
      server refuses to let them unmute until the trainer opens mics again).
    - lock / unlock, lobby_on / lobby_off, eyes_up / eyes_down.
    - timer (seconds, optional label) / clear_timer.
    - spotlight (memberId) / clear_spotlight.
    - call_on (memberId) / clear_call_on: give someone the floor from the hand queue.
    """

    action = serializers.ChoiceField(
        choices=[
            "policy",
            "mute_all",
            "lock",
            "unlock",
            "lobby_on",
            "lobby_off",
            "eyes_up",
            "eyes_down",
            "timer",
            "clear_timer",
            "spotlight",
            "clear_spotlight",
            "call_on",
            "clear_call_on",
        ]
    )
    micPolicy = serializers.ChoiceField(choices=["open", "hands_only", "off"], required=False)
    cameraPolicy = serializers.ChoiceField(choices=["allowed", "off"], required=False)
    screenPolicy = serializers.ChoiceField(choices=["trainers_only", "everyone"], required=False)
    seconds = serializers.IntegerField(min_value=10, max_value=3600, required=False)
    label = serializers.CharField(max_length=60, required=False, allow_blank=True, default="")
    memberId = serializers.UUIDField(required=False)

    def validate(self, attrs):
        action = attrs["action"]
        if action == "policy" and not {"micPolicy", "cameraPolicy", "screenPolicy"} & set(attrs):
            raise serializers.ValidationError("Send micPolicy, cameraPolicy or screenPolicy.")
        if action == "timer" and "seconds" not in attrs:
            raise serializers.ValidationError({"seconds": ["How long should the timer run?"]})
        if action in ("spotlight", "call_on") and "memberId" not in attrs:
            raise serializers.ValidationError({"memberId": ["Who?"]})
        return attrs


class SessionStateSerializer(serializers.Serializer):
    """The session document (apps/engage/sessions.py `state`). Nested shapes are
    documented in docs/video-classrooms.md."""

    id = serializers.UUIDField()
    classroomId = serializers.UUIDField()
    title = serializers.CharField()
    status = serializers.ChoiceField(choices=["live", "ended"])
    provider = serializers.ChoiceField(choices=["livekit", "zoom"])
    version = serializers.IntegerField()
    serverTime = serializers.DateTimeField()
    block = serializers.DictField()
    activity = serializers.DictField(allow_null=True)
    crew = serializers.DictField(allow_null=True)
    huddle = serializers.DictField(allow_null=True)
    me = serializers.DictField()
    hands = serializers.ListField(child=serializers.DictField())
    room = serializers.DictField()
    people = serializers.ListField(child=serializers.DictField())
    lobby = serializers.ListField(child=serializers.DictField())
    joinCode = serializers.CharField(allow_null=True)
    pointer = serializers.DictField(allow_null=True)
    board = serializers.DictField(allow_null=True)
    game = serializers.DictField(allow_null=True)
    crewMemberIds = serializers.ListField(child=serializers.UUIDField())


class AttendanceRowSerializer(serializers.Serializer):
    memberId = serializers.UUIDField()
    name = serializers.CharField()
    crew = serializers.CharField(allow_null=True)
    firstJoinedAt = serializers.DateTimeField()
    lastSeenAt = serializers.DateTimeField()
    minutes = serializers.IntegerField()
    removed = serializers.BooleanField()


class HeatmapSerializer(serializers.Serializer):
    activities = serializers.ListField(child=serializers.DictField())
    crews = serializers.ListField(child=serializers.DictField())


class BoardClueSerializer(serializers.Serializer):
    points = serializers.IntegerField(min_value=50, max_value=2000)
    prompt = serializers.CharField(max_length=300)
    options = serializers.ListField(
        child=serializers.CharField(max_length=120), min_length=2, max_length=6
    )
    correctIndex = serializers.IntegerField(min_value=0)
    explain = serializers.CharField(max_length=300, required=False, allow_blank=True, default="")

    def validate(self, attrs):
        if attrs["correctIndex"] >= len(attrs["options"]):
            raise serializers.ValidationError({"correctIndex": ["Pick one of the options."]})
        return attrs


class BoardCategorySerializer(serializers.Serializer):
    title = serializers.CharField(max_length=60)
    clues = BoardClueSerializer(many=True, min_length=1, max_length=5)


class HazardBoardSerializer(serializers.Serializer):
    """A Hazard Board in its editable form. `categories` across, clues down."""

    id = serializers.UUIDField(read_only=True)
    title = serializers.CharField(max_length=120)
    categories = BoardCategorySerializer(many=True, min_length=1, max_length=6)
    updatedAt = serializers.DateTimeField(read_only=True)


class BoardStartSerializer(serializers.Serializer):
    boardId = serializers.UUIDField()


class BoardClueOpenSerializer(serializers.Serializer):
    category = serializers.IntegerField(min_value=0)
    index = serializers.IntegerField(min_value=0)
    seconds = serializers.IntegerField(min_value=5, max_value=120, default=30)


class BoardAnswerSerializer(serializers.Serializer):
    optionId = serializers.CharField(max_length=8)


# --- Crew games (Forge Immersive phase 7) -----------------------------------------------


class GameSetSerializer(serializers.Serializer):
    """A crew game's content. `spec` by kind (see docs/forge-immersive.md, Crew games):
    hazard_bingo `{items: [{id, text}], size}`, two_safe_one_not `{rounds: [{prompt,
    statements: [3], unsafeIndex, explain}]}`, tug_of_war `{questions: [{prompt,
    options, correctIndex}], pullToWin}`."""

    id = serializers.UUIDField(read_only=True)
    kind = serializers.ChoiceField(choices=["hazard_bingo", "two_safe_one_not", "tug_of_war"])
    title = serializers.CharField(max_length=200)
    spec = serializers.DictField()
    rounds = serializers.IntegerField(read_only=True)
    updatedAt = serializers.DateTimeField(read_only=True)


class CrewGameStartSerializer(serializers.Serializer):
    gameSetId = serializers.UUIDField(required=False)
    boardId = serializers.UUIDField(
        required=False, help_text="Play a Hazard Board's clues as Tug-of-War."
    )

    def validate(self, attrs):
        if ("gameSetId" in attrs) == ("boardId" in attrs):
            raise serializers.ValidationError("Send gameSetId or boardId.")
        return attrs


class CrewGameRoundSerializer(serializers.Serializer):
    seconds = serializers.IntegerField(min_value=5, max_value=120, default=20)


class CrewGameMoveSerializer(serializers.Serializer):
    optionId = serializers.CharField(max_length=8, required=False)
    cell = serializers.IntegerField(min_value=0, max_value=24, required=False)
