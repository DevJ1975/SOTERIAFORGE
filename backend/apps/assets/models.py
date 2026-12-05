import uuid

from django.db import models

ASSET_REF_PREFIX = "asset:"


def parse_asset_ref(ref: str) -> uuid.UUID | None:
    """The asset id inside a lesson's `assetRef` ("asset:<id>"), else None."""
    if not ref.startswith(ASSET_REF_PREFIX):
        return None
    try:
        return uuid.UUID(ref[len(ASSET_REF_PREFIX) :])
    except ValueError:
        return None


class Asset(models.Model):
    """An uploaded file (video, audio, image, PDF, package) in the private bucket.

    Lessons store `ref` ("asset:<id>") in `asset_ref`; learners get a short-lived
    signed URL instead of the bucket key.
    """

    class Purpose(models.TextChoices):
        CONTENT = "content"  # lesson media, listed in the course builder
        AVATAR = "avatar"  # a member's profile photo, never listed

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    purpose = models.CharField(max_length=10, choices=Purpose, default=Purpose.CONTENT)
    key = models.CharField(max_length=1024)
    filename = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    size = models.PositiveBigIntegerField()
    created_by = models.ForeignKey(
        "accounts.Member", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    # Media processing (apps/assets/media.py). Pictures are processed during the
    # upload; videos wait for `manage.py process_media`.
    class MediaStatus(models.TextChoices):
        NONE = "", "Not processed"
        PENDING = "pending", "Waiting"
        PROCESSING = "processing", "Processing"
        READY = "ready", "Ready"
        FAILED = "failed", "Failed"

    media_status = models.CharField(
        max_length=10, choices=MediaStatus, default=MediaStatus.NONE, blank=True
    )
    media_error = models.CharField(max_length=300, blank=True)
    media_attempts = models.PositiveSmallIntegerField(default=0)
    media_updated_at = models.DateTimeField(null=True, blank=True)
    width = models.PositiveIntegerField(null=True, blank=True)
    height = models.PositiveIntegerField(null=True, blank=True)
    duration_ms = models.PositiveIntegerField(null=True, blank=True)
    # Small preview picture (pictures and videos) and a full-size video frame.
    thumb_key = models.CharField(max_length=1024, blank=True)
    poster_key = models.CharField(max_length=1024, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["media_status"],
                name="assets_media_queue",
                condition=models.Q(media_status__in=["pending", "processing"]),
            )
        ]

    def __str__(self) -> str:
        return self.filename

    @property
    def ref(self) -> str:
        return f"{ASSET_REF_PREFIX}{self.pk}"
