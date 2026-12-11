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
CONTENT_TYPES = ["video", "scorm", "cmi5", "quiz", "game", "unity", "slides"]
# Launched as cmi5 Assignable Units; only their xAPI statements complete them.
AU_CONTENT_TYPES = {"cmi5", "unity"}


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
    # An extra line printed above the standard disclaimer on the certificate, e.g. what
    # outside standard the course covers. See docs/completion-delivery.md.
    certificate_note = models.CharField(max_length=300, blank=True, default="")
    # Provenance (apps/library/packs.py): the content pack entry this course came from,
    # kept on library copies so a tenant can see when the library has a newer version.
    content_key = models.CharField(max_length=200, blank=True, default="", db_index=True)
    content_version = models.CharField(max_length=40, blank=True, default="")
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


class CompletionSettings(models.Model):
    """What happens when someone in this tenant finishes a course, beyond issuing the
    certificate (docs/completion-delivery.md). One row per tenant, made on first save;
    a tenant without one gets the defaults below."""

    class HrMode(models.TextChoices):
        OFF = "off"
        EACH = "each"  # one email per completion
        DAILY = "daily"  # one digest a day of yesterday's completions

    tenant = models.OneToOneField(
        "tenants.Tenant", on_delete=models.CASCADE, primary_key=True, related_name="+"
    )
    # Email the learner's supervisor (workforce.EmployeeProfile.supervisor).
    notify_supervisor = models.BooleanField(default=True)
    # HR addresses, comma separated; nothing is sent while empty.
    hr_emails = models.CharField(max_length=1000, blank=True, default="")
    hr_mode = models.CharField(max_length=8, choices=HrMode, default=HrMode.EACH)
    # Attach the wallet card PDF to the learner's certificate email.
    attach_wallet_card = models.BooleanField(default=True)
    # Show learners an "Add to LinkedIn" button (they choose; Forge never posts).
    linkedin_enabled = models.BooleanField(default=True)
    # The company's LinkedIn page id, so the certification links to its page.
    linkedin_organization_id = models.CharField(max_length=20, blank=True, default="")
    # POST each completion as JSON to another system (LMS, HRIS); HMAC-signed.
    webhook_url = models.URLField(max_length=500, blank=True, default="")
    # Fernet token (apps.accounts.mfa.encrypt) of the signing secret.
    webhook_secret = models.TextField(blank=True, default="")
    updated_by = models.ForeignKey(
        "accounts.Member", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"completion settings for {self.tenant_id}"

    def hr_addresses(self) -> list[str]:
        seen, found = set(), []
        for raw in self.hr_emails.replace(";", ",").split(","):
            address = raw.strip().lower()
            if address and address not in seen:
                seen.add(address)
                found.append(address)
        return found


class CompletionDelivery(models.Model):
    """What was done for one issued certificate: who was told, and the webhook's state.

    Made when the certificate is issued for a finished course. The daily HR digest
    reads rows with `hr_notified_at` empty; `send_completion_webhooks` retries rows
    whose webhook is pending."""

    class Webhook(models.TextChoices):
        OFF = "off"  # no webhook set up when the course was finished
        PENDING = "pending"
        SENT = "sent"
        FAILED = "failed"  # gave up after MAX attempts

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    certificate = models.OneToOneField(
        IssuedCertificate, on_delete=models.CASCADE, related_name="delivery"
    )
    learner_emailed_at = models.DateTimeField(null=True, blank=True)
    supervisor_notified_at = models.DateTimeField(null=True, blank=True)
    hr_notified_at = models.DateTimeField(null=True, blank=True)
    matrix_updated_at = models.DateTimeField(null=True, blank=True)
    # Required training the completion satisfied (workforce TrainingAssignment ids).
    matrix_assignments = models.JSONField(default=list, blank=True)
    webhook_status = models.CharField(max_length=8, choices=Webhook, default=Webhook.OFF)
    webhook_attempts = models.PositiveSmallIntegerField(default=0)
    webhook_next_at = models.DateTimeField(null=True, blank=True)
    webhook_error = models.CharField(max_length=200, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["webhook_status", "webhook_next_at"])]

    def __str__(self) -> str:
        return f"delivery of {self.certificate_id}"
