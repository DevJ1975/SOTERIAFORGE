"""Push notifications to the Forge Immersive apps (docs/forge-immersive.md, "Phase 8").

A `PushDevice` is one signed-in app install. `PushMessage` is an outbox: rows are
written in the same transaction as the event (training assigned, a class starting),
then sent to Apple by `manage.py send_push` (a cron) or right after the commit.
"""

import uuid

from django.db import models


class PushDevice(models.Model):
    class Environment(models.TextChoices):
        PRODUCTION = "production"
        SANDBOX = "sandbox"

    class Platform(models.TextChoices):
        IOS = "ios"  # Apple (APNs)
        ANDROID = "android"  # Google (Firebase Cloud Messaging)

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE)
    member = models.ForeignKey(
        "accounts.Member", on_delete=models.CASCADE, related_name="push_devices"
    )
    # The device's push token: APNs hex on Apple, an FCM registration token on Android
    # (case matters there). One install signs in as one member at a time.
    token = models.CharField(max_length=500, unique=True)
    platform = models.CharField(max_length=10, choices=Platform, default=Platform.IOS)
    environment = models.CharField(
        max_length=10, choices=Environment, default=Environment.PRODUCTION
    )
    bundle_id = models.CharField(max_length=120)
    created_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField(auto_now=True)
    # Set when Apple or Google says the token is no longer valid, or on sign-out.
    disabled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["member", "disabled_at"])]

    def __str__(self) -> str:
        return f"{self.bundle_id} device {self.token[:8]}…"


class PushMessage(models.Model):
    class Kind(models.TextChoices):
        TRAINING_ASSIGNED = "training_assigned"
        TRAINING_DUE = "training_due"
        CLASS_STARTED = "class_started"
        ANNOUNCEMENT = "announcement"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE)
    member = models.ForeignKey(
        "accounts.Member", on_delete=models.CASCADE, related_name="push_messages"
    )
    kind = models.CharField(max_length=20, choices=Kind)
    # Sending the same key twice is a no-op (a re-run, a double click).
    key = models.CharField(max_length=200)
    title = models.CharField(max_length=120)
    body = models.CharField(max_length=300)
    # Where a tap goes in the app: `forgeimmersive://...`.
    link = models.CharField(max_length=300, blank=True, default="")
    attempts = models.PositiveIntegerField(default=0)
    next_attempt_at = models.DateTimeField()
    sent_at = models.DateTimeField(null=True, blank=True)
    # Nothing to send to (no devices, or push is off for this kind).
    skipped = models.BooleanField(default=False)
    last_error = models.CharField(max_length=200, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "member", "key"], name="push_once")
        ]
        indexes = [models.Index(fields=["sent_at", "next_attempt_at"])]

    def __str__(self) -> str:
        return f"{self.kind} to {self.member_id}"


class Announcement(models.Model):
    """A message to everyone (or a group) in one company, shown in the app's Messages
    and, when asked, sent as a push.

    Two senders write these:
    - the company's own admins, for their people ("Site closed Friday", "New forklift
      course is assigned");
    - Soteria Forge, from the console, for every company or the ones picked ("A new
      version of the app is out", planned maintenance). A Forge message is stored as one
      row per company (same `batch`), so every row stays tenant-owned under row-level
      security like everything else, and a company's admins can see what Forge told
      their people.
    """

    class Audience(models.TextChoices):
        EVERYONE = "everyone", "Everyone"
        LEARNERS = "learners", "Learners"
        STAFF = "staff", "Admins and instructors"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE)
    # Rows written together by one Forge send share this id (the console lists by it).
    batch = models.UUIDField(default=uuid.uuid4, db_index=True)
    from_platform = models.BooleanField(default=False)
    audience = models.CharField(max_length=10, choices=Audience, default=Audience.EVERYONE)
    title = models.CharField(max_length=120)
    body = models.TextField(max_length=1000)
    # Optional "Open" button: an https page (the App Store listing, a policy, a form).
    link = models.URLField(max_length=500, blank=True, default="")
    sent_push = models.BooleanField(default=False)
    # How many people had the app with notifications on when it was sent.
    pushed_to = models.PositiveIntegerField(default=0)
    created_by = models.ForeignKey(
        "accounts.Member", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    # Taken down by an admin: gone from the app, kept for the record.
    removed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["tenant", "created_at"])]
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.title} ({self.tenant_id})"
