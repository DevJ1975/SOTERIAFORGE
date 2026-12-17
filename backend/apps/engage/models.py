import secrets
import uuid

from django.db import models

MAX_PARTICIPANTS = 21


POLL_POINTS = 5

DEFAULT_STAGES = [
    {"key": "teach", "label": "Teach", "minutes": 10},
    {"key": "hunt", "label": "Hunt", "minutes": 3},
    {"key": "huddle", "label": "Huddle", "minutes": 6},
    {"key": "report", "label": "Report", "minutes": 6},
    {"key": "debrief", "label": "Debrief", "minutes": 5},
]


def default_stages() -> list[dict]:
    return [dict(stage) for stage in DEFAULT_STAGES]


# Join codes skip look-alike characters (0/O, 1/I/L) so they read well off a projector.
JOIN_CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
JOIN_CODE_LENGTH = 6


def new_join_code() -> str:
    return "".join(secrets.choice(JOIN_CODE_ALPHABET) for _ in range(JOIN_CODE_LENGTH))


class Classroom(models.Model):
    """A reusable room. With a cohort set, only that cohort's learners (and staff) join."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    created_by = models.ForeignKey("accounts.Member", on_delete=models.PROTECT)
    title = models.CharField(max_length=120)
    cohort = models.ForeignKey(
        "gamification.Cohort", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.title

    @property
    def room_name(self) -> str:
        return f"forge-{self.tenant_id}-{self.pk}"


class MicPolicy(models.TextChoices):
    """Class-wide microphone rule (the forge-live crate's `MicPolicy`)."""

    OPEN = "open", "Anyone may unmute"
    HANDS_ONLY = "hands_only", "Only the person called on"
    OFF = "off", "Trainers only"


class CameraPolicy(models.TextChoices):
    ALLOWED = "allowed", "Cameras allowed"
    OFF = "off", "Cameras off"


class ScreenPolicy(models.TextChoices):
    TRAINERS_ONLY = "trainers_only", "Trainers share"
    EVERYONE = "everyone", "Anyone may share"


class SeatRole(models.TextChoices):
    """A person's part in one session. The host is not stored here: hosting comes from
    the account (sessions.is_host), so a trainer can never demote themselves."""

    LEARNER = "learner", "Learner"
    # Another trainer helping run this class: same room controls as the host, except
    # changing roles.
    COHOST = "cohost", "Co-host"
    # A company admin watching. Never publishes; the class sees an "Observer" badge.
    OBSERVER = "observer", "Observer"


class FollowMode(models.TextChoices):
    """What learner devices do in a Forge Immersive session."""

    FOLLOW = "follow", "Follow the presenter"
    FREE = "free", "Explore freely"
    EYES_UP = "eyes_up", "Eyes on the big screen"


class Session(models.Model):
    """One live class in a classroom: the block bar, activities, notes and attendance.

    Every time the shared state changes `version` goes up, and clients refetch when they
    see a newer one. All times are the server's.
    """

    class Status(models.TextChoices):
        LIVE = "live", "Live"
        ENDED = "ended", "Ended"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    classroom = models.ForeignKey(Classroom, on_delete=models.CASCADE, related_name="sessions")
    title = models.CharField(max_length=120)
    status = models.CharField(max_length=8, choices=Status, default=Status.LIVE)
    started_by = models.ForeignKey("accounts.Member", on_delete=models.PROTECT, related_name="+")
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    stages = models.JSONField(default=default_stages)
    block_count = models.PositiveSmallIntegerField(default=4)
    block = models.PositiveSmallIntegerField(default=1)  # 1-based
    stage = models.PositiveSmallIntegerField(default=0)  # index into `stages`
    stage_started_at = models.DateTimeField()
    version = models.PositiveIntegerField(default=1)
    # Set when the session runs on Zoom (ENGAGE_VIDEO_PROVIDER=zoom). The passcode and
    # join URL go only to members allowed to join, through the zoom endpoint.
    zoom_meeting_number = models.CharField(max_length=20, blank=True, default="")
    zoom_passcode = models.CharField(max_length=10, blank=True, default="")
    zoom_join_url = models.URLField(max_length=1024, blank=True, default="")
    # Devices in the room type this (or scan it as a QR code) to join while it is live.
    join_code = models.CharField(max_length=8, blank=True, default="")

    # Forge Immersive: the published lesson the class follows and where it is now.
    # `pointer_seq` goes up on every move, so a device can tell an old move from a new one.
    deck_version = models.ForeignKey(
        "builder.DeckVersion", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    scene_id = models.CharField(max_length=64, blank=True, default="")
    beat_index = models.PositiveSmallIntegerField(default=0)
    beat_started_at = models.DateTimeField(null=True, blank=True)
    follow_mode = models.CharField(max_length=8, choices=FollowMode, default=FollowMode.FOLLOW)
    pointer_seq = models.PositiveIntegerField(default=0)

    # Room control (live classroom Phase 1, docs/forge-live-classroom.md). The media
    # rules mirror the forge-live crate's MediaPolicy; engage/room.py turns them into
    # the exact sources each person may publish and hands that to the media server.
    mic_policy = models.CharField(max_length=10, choices=MicPolicy, default=MicPolicy.OPEN)
    camera_policy = models.CharField(
        max_length=8, choices=CameraPolicy, default=CameraPolicy.ALLOWED
    )
    screen_policy = models.CharField(
        max_length=14, choices=ScreenPolicy, default=ScreenPolicy.TRAINERS_ONLY
    )
    # Locked: nobody new gets in (people already admitted can still rejoin).
    locked = models.BooleanField(default=False)
    # Lobby (waiting room): new people wait until a trainer admits them.
    lobby = models.BooleanField(default=False)
    # "Eyes up": learners' screens hide the activity panels and point at the trainer.
    eyes_up = models.BooleanField(default=False)
    # The one tile everyone sees first and large.
    spotlight = models.ForeignKey(
        "accounts.Member", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    # Who has the floor from the hand queue. Under "hands only" this is the one learner
    # whose microphone works.
    called_on = models.ForeignKey(
        "accounts.Member", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    # A class timer the trainer runs on its own ("2 minutes to find the hazards"),
    # separate from the stage clock on the block bar.
    timer_ends_at = models.DateTimeField(null=True, blank=True)
    timer_label = models.CharField(max_length=60, blank=True, default="")

    class Meta:
        ordering = ["-started_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["classroom"],
                condition=models.Q(status="live"),
                name="one_live_session_per_classroom",
            ),
            models.UniqueConstraint(
                fields=["tenant", "join_code"],
                condition=models.Q(status="live") & ~models.Q(join_code=""),
                name="one_live_session_per_join_code",
            ),
        ]

    def __str__(self) -> str:
        return self.title

    @property
    def video_provider(self) -> str:
        return "zoom" if self.zoom_meeting_number else "livekit"


class Activity(models.Model):
    """A live poll or a Threat Hunt. It opens when created and closes on its own."""

    class Kind(models.TextChoices):
        POLL = "poll", "Live poll"
        HUNT = "hunt", "Threat Hunt"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    session = models.ForeignKey(Session, on_delete=models.CASCADE, related_name="activities")
    kind = models.CharField(max_length=8, choices=Kind)
    prompt = models.CharField(max_length=300)
    # [{"id": "a", "label": ..., "detail": ...}]
    options = models.JSONField()
    # Hunts only. Never sent to learners while the hunt is open.
    correct_option = models.CharField(max_length=8, blank=True, default="")
    xp = models.PositiveSmallIntegerField(default=0)
    block = models.PositiveSmallIntegerField()
    opens_at = models.DateTimeField()
    closes_at = models.DateTimeField()
    created_by = models.ForeignKey("accounts.Member", on_delete=models.PROTECT, related_name="+")

    class Meta:
        ordering = ["opens_at", "id"]

    def __str__(self) -> str:
        return self.prompt


class Response(models.Model):
    """One member's answer. `answered_at` is the server's clock: it decides order."""

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    activity = models.ForeignKey(Activity, on_delete=models.CASCADE, related_name="responses")
    member = models.ForeignKey("accounts.Member", on_delete=models.PROTECT, related_name="+")
    option = models.CharField(max_length=8)
    correct = models.BooleanField(null=True)  # null for polls
    points = models.PositiveSmallIntegerField(default=0)
    answered_at = models.DateTimeField()

    class Meta:
        ordering = ["answered_at", "id"]
        constraints = [
            models.UniqueConstraint(fields=["activity", "member"], name="one_response_per_member")
        ]

    def __str__(self) -> str:
        return f"{self.activity_id}:{self.member_id}"


class HuddleNote(models.Model):
    """A crew's shared notes for one block of a session."""

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    session = models.ForeignKey(Session, on_delete=models.CASCADE, related_name="notes")
    crew = models.ForeignKey("gamification.Crew", on_delete=models.CASCADE, related_name="+")
    block = models.PositiveSmallIntegerField()
    text = models.TextField(blank=True, default="")
    updated_by = models.ForeignKey("accounts.Member", on_delete=models.PROTECT, related_name="+")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["session", "crew", "block"], name="one_note_per_crew_block"
            )
        ]

    def __str__(self) -> str:
        return f"{self.session_id}:{self.crew_id}:{self.block}"


class Attendance(models.Model):
    """Who was present in a session, from authenticated heartbeats while connected."""

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    session = models.ForeignKey(Session, on_delete=models.CASCADE, related_name="attendance")
    member = models.ForeignKey("accounts.Member", on_delete=models.PROTECT, related_name="+")
    first_joined_at = models.DateTimeField()
    last_seen_at = models.DateTimeField()
    seconds = models.PositiveIntegerField(default=0)
    hand_raised_at = models.DateTimeField(null=True, blank=True)
    # Set when a host removes them: they cannot rejoin this session.
    removed_at = models.DateTimeField(null=True, blank=True)
    role = models.CharField(max_length=8, choices=SeatRole, default=SeatRole.LEARNER)
    # False while they wait in the lobby. Rows made before the lobby existed, and
    # everyone who joins while the lobby is off, are admitted.
    admitted = models.BooleanField(default=True)
    waiting_since = models.DateTimeField(null=True, blank=True)
    # Per-person exceptions to the class media rules: None follows the class, True
    # allows, False blocks (forge-live `Override`).
    mic_override = models.BooleanField(null=True, blank=True)
    camera_override = models.BooleanField(null=True, blank=True)
    screen_override = models.BooleanField(null=True, blank=True)

    class Meta:
        ordering = ["first_joined_at", "id"]
        constraints = [
            models.UniqueConstraint(fields=["session", "member"], name="one_attendance_row")
        ]

    def __str__(self) -> str:
        return f"{self.session_id}:{self.member_id}"


class BeatAnswer(models.Model):
    """One device's answer to a beat's interaction in a live Forge Immersive class.

    Graded on the server (`forge_deck.lesson_grade`); `result` is the grade. A beat can
    be run more than once in a session (the presenter goes back): each run is a round,
    named by the pointer's `beat_started_at`. The first answer of a round stands.
    """

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    session = models.ForeignKey(Session, on_delete=models.CASCADE, related_name="beat_answers")
    member = models.ForeignKey("accounts.Member", on_delete=models.PROTECT, related_name="+")
    scene_id = models.CharField(max_length=64)
    beat_id = models.CharField(max_length=64)
    round_started_at = models.DateTimeField()
    kind = models.CharField(max_length=10)
    answer = models.JSONField()
    result = models.JSONField()
    passed = models.BooleanField(null=True)  # null for votes
    xp = models.PositiveSmallIntegerField(default=0)
    answered_at = models.DateTimeField()

    class Meta:
        ordering = ["answered_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["session", "member", "beat_id", "round_started_at"],
                name="one_beat_answer_per_round",
            )
        ]

    def __str__(self) -> str:
        return f"{self.session_id}:{self.beat_id}:{self.member_id}"


class HazardBoard(models.Model):
    """A quiz-show board: categories across, clues of rising points down.

    `categories` is `[{"title": ..., "clues": [{"points": 100, "prompt": ...,
    "options": [{"id": "a", "text": ...}], "correct": "a", "explain": ...}]}]`. The
    correct option never reaches a device before the clue is revealed.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    title = models.CharField(max_length=120)
    categories = models.JSONField()
    created_by = models.ForeignKey("accounts.Member", on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self) -> str:
        return self.title


class BoardGame(models.Model):
    """A Hazard Board being played in a live session. One game at a time per session.

    `clue` is the clue on screen: `{"category": 0, "index": 2, "opensAt": iso,
    "closesAt": iso, "revealed": false}`, or null between clues. `used` lists the
    clues already played as "category:index".
    """

    class Status(models.TextChoices):
        PLAYING = "playing", "Playing"
        FINISHED = "finished", "Finished"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    session = models.ForeignKey(Session, on_delete=models.CASCADE, related_name="board_games")
    board = models.ForeignKey(HazardBoard, on_delete=models.PROTECT, related_name="+")
    # A copy of the board as it was when the game started: edits don't change a game.
    categories = models.JSONField()
    status = models.CharField(max_length=10, choices=Status, default=Status.PLAYING)
    clue = models.JSONField(null=True, blank=True)
    used = models.JSONField(default=list)
    started_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-started_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["session"],
                condition=models.Q(status="playing"),
                name="one_board_game_per_session",
            )
        ]

    def __str__(self) -> str:
        return f"{self.session_id}:{self.board_id}"


class BoardAnswer(models.Model):
    """One member's answer to one clue. The server's receipt time is the answer time."""

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    game = models.ForeignKey(BoardGame, on_delete=models.CASCADE, related_name="answers")
    member = models.ForeignKey("accounts.Member", on_delete=models.PROTECT, related_name="+")
    clue = models.CharField(max_length=8)  # "category:index"
    option = models.CharField(max_length=8)
    correct = models.BooleanField()
    points = models.PositiveIntegerField(default=0)
    answered_at = models.DateTimeField()

    class Meta:
        ordering = ["answered_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["game", "member", "clue"], name="one_board_answer_per_clue"
            )
        ]

    def __str__(self) -> str:
        return f"{self.game_id}:{self.clue}:{self.member_id}"


class GameSet(models.Model):
    """A crew game's content, kept for reuse: Hazard Bingo's hazards, Two Safe One Not's
    rounds or Tug-of-War's questions. `spec` is the forge-deck game JSON (with keys)."""

    class Kind(models.TextChoices):
        HAZARD_BINGO = "hazard_bingo", "Hazard Bingo"
        TWO_SAFE_ONE_NOT = "two_safe_one_not", "Two Safe, One Not"
        TUG_OF_WAR = "tug_of_war", "Safety Tug-of-War"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    kind = models.CharField(max_length=20, choices=Kind)
    title = models.CharField(max_length=200)
    spec = models.JSONField()
    created_by = models.ForeignKey("accounts.Member", on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self) -> str:
        return self.title


class CrewGame(models.Model):
    """A crew game being played in a live session. One at a time per session.

    `round` is the round on screen (-1 before the first). For Hazard Bingo a round is a
    call, and `round` counts the hazards called so far (the first `round + 1` items of
    the shuffled `calls` order). `teams` fixes Tug-of-War's two crews when it starts.
    """

    class Status(models.TextChoices):
        PLAYING = "playing", "Playing"
        FINISHED = "finished", "Finished"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    session = models.ForeignKey(Session, on_delete=models.CASCADE, related_name="crew_games")
    game_set = models.ForeignKey(
        GameSet, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    kind = models.CharField(max_length=20, choices=GameSet.Kind)
    # A copy of the content as it was when the game started.
    spec = models.JSONField()
    status = models.CharField(max_length=10, choices=Status, default=Status.PLAYING)
    round = models.IntegerField(default=-1)
    round_opens_at = models.DateTimeField(null=True, blank=True)
    round_closes_at = models.DateTimeField(null=True, blank=True)
    revealed = models.BooleanField(default=False)
    # Bingo: the order hazards are called in (item ids).
    calls = models.JSONField(default=list)
    # Tug-of-War: [{"id": crew id, "name": ...}, {...}].
    teams = models.JSONField(default=list)
    # Bingo: member ids in the order they got their first full line.
    winners = models.JSONField(default=list)
    started_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-started_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["session"],
                condition=models.Q(status="playing"),
                name="one_crew_game_per_session",
            )
        ]

    def __str__(self) -> str:
        return f"{self.session_id}:{self.kind}"


class CrewGameMove(models.Model):
    """One member's answer to a round, or (Hazard Bingo) one marked cell: `slot` is the
    round, or the cell. The first move in a slot stands; the server's clock decides."""

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    game = models.ForeignKey(CrewGame, on_delete=models.CASCADE, related_name="moves")
    member = models.ForeignKey("accounts.Member", on_delete=models.PROTECT, related_name="+")
    slot = models.PositiveSmallIntegerField()
    option = models.CharField(max_length=40)
    correct = models.BooleanField()
    points = models.PositiveIntegerField(default=0)
    answered_at = models.DateTimeField()

    class Meta:
        ordering = ["answered_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["game", "member", "slot"], name="one_crew_game_move_per_slot"
            )
        ]

    def __str__(self) -> str:
        return f"{self.game_id}:{self.slot}:{self.member_id}"
