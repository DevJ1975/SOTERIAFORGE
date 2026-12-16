"""Courses → modules → lessons, and learner enrollments (platform plan Phase 2).

Every table carries `tenant` so the RLS policy applies to it directly. Content
(modules, lessons) is deleted with its course; learner records protect the
content they point at, so deleting a lesson someone completed fails instead of
silently dropping their history.
"""

import uuid

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

# Keep aligned with CONTENT_TYPES in libs/shared/src/lib/constants.ts.
CONTENT_TYPES = ["video", "scorm", "cmi5", "quiz", "game", "unity", "slides", "signoff"]
# Launched as cmi5 Assignable Units; only their xAPI statements complete them.
AU_CONTENT_TYPES = {"cmi5", "unity"}
# A supervisor's floor check: the learner shows the skills on the job and a staff member
# ticks the checklist (the lesson's key points) and signs it off. Only that sign-off
# completes the lesson (apps/learning/floor_checks.py); the learner can't mark it done.
SIGNOFF = "signoff"


class PublishStatus(models.TextChoices):
    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class Course(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    title = models.CharField(max_length=300)
    description = models.TextField(max_length=5000, blank=True, default="")
    # The course card: a sentence or two and a picture (an uploaded image, "asset:<id>").
    # The full description stays on the course page.
    summary = models.CharField(max_length=300, blank=True, default="")
    cover_ref = models.CharField(max_length=1024, blank=True, default="")
    status = models.CharField(max_length=20, choices=PublishStatus, default=PublishStatus.DRAFT)
    tags = models.JSONField(default=list, blank=True)
    # Author opt-in (MO-07): learners may download cacheable content for offline use.
    available_offline = models.BooleanField(default=False)
    # How long a completion certificate stays current, e.g. 36 for a three-year forklift
    # certification. Blank: certificates never expire. See apps/learning/certificates.py.
    valid_for_months = models.PositiveSmallIntegerField(null=True, blank=True)
    # Titles of other courses in the same tenant that finishing this one also completes,
    # e.g. the full HazCom course covers Forge Manufacturing's short HazCom lesson, so a
    # learner never has to take both (progress.credit_other_courses).
    also_completes = models.JSONField(default=list, blank=True)
    # Courses to enroll a learner in when they finish this one, optionally only at sites
    # in a given US state: [{"course": "<title>", "whenState": "CA"}]. HazCom uses it to
    # switch on its California add-on for California sites (progress.start_follow_ups).
    follow_ups = models.JSONField(default=list, blank=True)
    # Provenance (apps/library/packs.py): the content pack entry this course came from,
    # kept on library copies so a tenant can see when the library has a newer version.
    content_key = models.CharField(max_length=200, blank=True, default="", db_index=True)
    # The content's version ("0.4.0"), from the content folder's VERSION file (seeded
    # courses) or the pack's version (library copies). Blank for courses built in the
    # admin app. See apps/learning/versioning.py for what the numbers mean.
    content_version = models.CharField(max_length=40, blank=True, default="")
    # What changed in each version, newest first, as versioning.ContentVersion.changelog
    # builds it from the folder's CHANGELOG.md: [{"version", "date", "kind",
    # "changes": [{"section", "items"}]}]. Stored so the apps can show "What's changed"
    # without the content folder (it isn't on every server).
    changelog = models.JSONField(default=list, blank=True)
    created_by = models.ForeignKey(
        "accounts.Member", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["title"]
        indexes = [models.Index(fields=["tenant", "status", "title"])]

    def __str__(self) -> str:
        return self.title


class Module(models.Model):
    """A unit of a course, e.g. "Module 5.1 · Prompt Injection"."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="modules")
    title = models.CharField(max_length=300)
    # Grouping shown above the title, e.g. "Week 5 · Secure I".
    label = models.CharField(max_length=100, blank=True, default="")
    order = models.PositiveIntegerField(default=0)
    content_key = models.CharField(max_length=200, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["order", "created_at"]

    def __str__(self) -> str:
        return self.title


class Lesson(models.Model):
    """One piece of content in a module: a video, SCORM package, game, quiz or slide deck.

    A `slides` lesson is built in the course builder; its deck is `builder.Deck`.

    `key_points` is a list of `{"title", "body"}`; `framework_tags` holds labels
    such as "OWASP LLM01:2025". `quiz` is graded as a whole when
    `content_type == "quiz"` (port of `submitQuiz`); on any other lesson it is a
    knowledge check answered one question at a time.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    module = models.ForeignKey(Module, on_delete=models.CASCADE, related_name="lessons")
    title = models.CharField(max_length=300)
    order = models.PositiveIntegerField(default=0)
    content_type = models.CharField(max_length=20, choices=[(c, c) for c in CONTENT_TYPES])
    asset_ref = models.CharField(max_length=1024, blank=True, default="")
    external_url = models.URLField(max_length=2048, blank=True, default="")
    scorm_version = models.CharField(
        max_length=4, choices=[("1.2", "1.2"), ("2004", "2004")], blank=True, default=""
    )
    estimated_minutes = models.PositiveIntegerField(null=True, blank=True)
    # XP for the first completion (quiz points are added on top); see gamification.awards.
    xp_reward = models.PositiveIntegerField(default=20)
    framework_tags = models.JSONField(default=list, blank=True)
    key_points = models.JSONField(default=list, blank=True)
    # The narration script or transcript of a video/audio lesson (plain text or Markdown).
    transcript = models.TextField(max_length=100_000, blank=True, default="")
    quiz = models.ForeignKey(
        "assessments.Quiz", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    # Provenance: "<pack>/<lesson slug>" for pack content, kept on copies. Also the
    # arcade game this lesson's runs count towards (apps/arcade).
    content_key = models.CharField(max_length=200, blank=True, default="", db_index=True)
    # SHA-256 of the pack entry as imported, so drift from the library is visible.
    content_hash = models.CharField(max_length=64, blank=True, default="")
    # An accessible alternative to another lesson in the same course (a text version of a
    # simulator). Doing either one completes that place in the course; see progress.py.
    alternative_for = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="alternatives"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["order", "created_at"]

    def __str__(self) -> str:
        return self.title


class Enrollment(models.Model):
    """A member's place in a course. Progress is recomputed by the server only."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    course = models.ForeignKey(Course, on_delete=models.PROTECT, related_name="enrollments")
    member = models.ForeignKey("accounts.Member", on_delete=models.PROTECT, related_name="+")
    assigned_by = models.ForeignKey(
        "accounts.Member", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    due_at = models.DateTimeField(null=True, blank=True)
    progress_pct = models.PositiveSmallIntegerField(
        default=0, validators=[MinValueValidator(0), MaxValueValidator(100)]
    )
    completed_at = models.DateTimeField(null=True, blank=True)
    # The course's content_version when this pass finished: the version the learner was
    # actually trained on. Kept even after the course moves on, so a records request or
    # an audit can show it, and so the admin app can list who finished before a safety
    # change (versioning.retraining_due). Blank while unfinished, and for passes finished
    # before versions were recorded.
    completed_version = models.CharField(max_length=40, blank=True, default="")
    last_activity_at = models.DateTimeField(null=True, blank=True)
    # Which pass through the course this is. A refresher (recertification) archives the
    # finished pass in `CompletionRecord` and starts the next cycle (progress.start_new_cycle).
    cycle = models.PositiveSmallIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-last_activity_at", "-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["course", "member"], name="enrollment_unique"),
            models.CheckConstraint(
                condition=models.Q(progress_pct__lte=100), name="enrollment_progress_max_100"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.member_id} in {self.course_id}"


class CompletionRecord(models.Model):
    """A finished pass through a course, kept when the enrollment starts a refresher cycle.

    The enrollment then holds only the current cycle; this keeps the proof that the
    earlier certification was earned (when, and each lesson's score).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    enrollment = models.ForeignKey(
        Enrollment, on_delete=models.PROTECT, related_name="completion_records"
    )
    cycle = models.PositiveSmallIntegerField()
    completed_at = models.DateTimeField()
    # [{"lessonId", "score", "completedAt"}] as they stood when the cycle closed.
    lessons = models.JSONField(default=list, blank=True)
    reason = models.CharField(max_length=40, blank=True, default="")
    # The course version this archived pass was finished on (Enrollment.completed_version).
    course_version = models.CharField(max_length=40, blank=True, default="")
    archived_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["enrollment", "cycle"]
        constraints = [
            models.UniqueConstraint(
                fields=["enrollment", "cycle"], name="completion_record_cycle_unique"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.enrollment_id} cycle {self.cycle}"


class IssuedCertificate(models.Model):
    """A Certificate of Completion as issued: one per finished pass (enrollment cycle).

    `code` is printed on the certificate and in its QR code; anyone with it can check the
    certificate on the public verification page (apps/learning/certificates.py). The
    name, course and dates are kept as issued, so a later rename doesn't change what a
    printed certificate is checked against.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    enrollment = models.ForeignKey(
        Enrollment, on_delete=models.PROTECT, related_name="certificates"
    )
    cycle = models.PositiveSmallIntegerField()
    # 12 characters from an unambiguous alphabet, shown as XXXX-XXXX-XXXX.
    code = models.CharField(max_length=12, unique=True)
    recipient = models.CharField(max_length=300)
    course_title = models.CharField(max_length=300)
    # The course version the learner finished, printed small on the certificate and shown
    # on the public check page. Blank for courses without a version.
    course_version = models.CharField(max_length=40, blank=True, default="")
    completed_at = models.DateTimeField()
    # Null: never expires.
    expires_on = models.DateField(null=True, blank=True, db_index=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    revoked_reason = models.CharField(max_length=300, blank=True, default="")
    # The smallest reminder threshold (days before expiry) already sent; 0 = the
    # "expired" notice. Null: none yet. See apps/learning/expiry.py.
    reminded_days = models.SmallIntegerField(null=True, blank=True)
    issued_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-completed_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["enrollment", "cycle"], name="issued_certificate_cycle_unique"
            ),
        ]
        indexes = [models.Index(fields=["tenant", "expires_on"])]

    def __str__(self) -> str:
        return f"{self.code} ({self.course_title})"


class LessonProgress(models.Model):
    """Per-lesson state: SCORM/cmi5 runtime data, score and first completion time."""

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    enrollment = models.ForeignKey(Enrollment, on_delete=models.PROTECT, related_name="lessons")
    lesson = models.ForeignKey(Lesson, on_delete=models.PROTECT, related_name="+")
    runtime = models.JSONField(default=dict, blank=True)
    score = models.PositiveSmallIntegerField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    # What the learner app's offline queue reported, combined by `forge_sync.merge`
    # (rust/forge-sync): furthest percent, first completion time on the device, and
    # where the learner left off. Times are the device's, in ms since the epoch.
    sync_state = models.JSONField(default=dict, blank=True)
    # Seat time: seconds the lesson was open and in view, from the player's heartbeats
    # (`progress.add_seat_time`). Each beat is capped by the wall clock since the last.
    seconds_spent = models.PositiveIntegerField(default=0)
    last_beat_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["enrollment", "lesson"], name="lesson_progress_unique")
        ]

    def __str__(self) -> str:
        return f"{self.enrollment_id} {self.lesson_id}"


class SyncReceipt(models.Model):
    """One offline queue item the server has applied (`POST /api/sync/batch`).

    The id comes from the device, so a resend of the same item is recognised and never
    counts twice. `recorded_at` is when it happened by the device's clock; `received_at`
    when it reached us. Flags (e.g. "stale") mark items an admin may want to review.
    """

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    member = models.ForeignKey(
        "accounts.Member", on_delete=models.CASCADE, related_name="sync_receipts"
    )
    item_id = models.UUIDField()
    kind = models.CharField(max_length=20)
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="+")
    recorded_at = models.DateTimeField()
    received_at = models.DateTimeField(auto_now_add=True)
    flags = models.JSONField(default=list, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["member", "item_id"], name="sync_receipt_unique")
        ]

    def __str__(self) -> str:
        return f"{self.kind} {self.item_id}"


class CourseFolder(models.Model):
    """A shelf on the learner's Courses page that holds related courses in order.

    Why this exists: Forge Manufacturing is fourteen one-lesson courses plus a final exam,
    and forklift and HazCom each come as several courses too. Shown as one flat list the
    learner sees twenty-odd cards sorted by title ("Lesson 10" before "Lesson 2"). A folder
    puts them back together the way they were designed: one card with a short preview
    video, and inside it the courses in teaching order with the learner's progress.

    A folder only groups. Each course keeps its own enrollment, completion, certificate,
    xAPI statements, offline copy and training-matrix requirement, so nothing downstream
    has to know folders exist. Folders are per tenant (row-level security like every other
    table here); `manage.py seed_course_folders` loads the standard three.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    # Stable name used in the learner's URL (/courses/folders/<slug>) and by the seed
    # command to find the folder again when it is re-run.
    slug = models.SlugField(max_length=80)
    title = models.CharField(max_length=200)
    # One or two sentences for the folder card.
    summary = models.CharField(max_length=300, blank=True, default="")
    # "Before you start": shown at the top of the folder. Used for the things an adult
    # learner should know up front, e.g. that the forklift courses don't certify anyone.
    intro = models.TextField(max_length=2000, blank=True, default="")
    # The preview: a short muted video ("asset:<id>") and the still shown before it plays,
    # or instead of it when the learner asked for reduced motion.
    trailer_ref = models.CharField(max_length=1024, blank=True, default="")
    poster_ref = models.CharField(max_length=1024, blank=True, default="")
    # Folders show in this order, before any course that isn't in a folder.
    order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["order", "title"]
        constraints = [
            models.UniqueConstraint(fields=["tenant", "slug"], name="course_folder_slug_unique"),
        ]

    def __str__(self) -> str:
        return self.title


class CourseFolderEntry(models.Model):
    """One course in a folder, at its place in the teaching order."""

    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    folder = models.ForeignKey(CourseFolder, on_delete=models.CASCADE, related_name="entries")
    # Deleting a course just takes it out of its folder; the folder never blocks it.
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="+")
    order = models.PositiveIntegerField(default=0)
    # A short tag on the course's row: "Start here", "California sites", "Refresher"...
    note = models.CharField(max_length=60, blank=True, default="")

    class Meta:
        ordering = ["order", "id"]
        constraints = [
            # A course sits in one folder at most, so the Courses page never shows it twice
            # and "which folder is this in" always has one answer.
            models.UniqueConstraint(fields=["course"], name="course_folder_entry_once"),
        ]

    def __str__(self) -> str:
        return f"{self.folder_id} / {self.course_id}"
