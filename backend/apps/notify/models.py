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

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.CASCADE)
    member = models.ForeignKey(
        "accounts.Member", on_delete=models.CASCADE, related_name="push_devices"
    )
    # The APNs device token, hex. One install signs in as one member at a time.
    token = models.CharField(max_length=200, unique=True)
    environment = models.CharField(
        max_length=10, choices=Environment, default=Environment.PRODUCTION
    )
    bundle_id = models.CharField(max_length=120)
    created_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField(auto_now=True)
    # Set when Apple says the token is no longer valid (410), or on sign-out.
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
