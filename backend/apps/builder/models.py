"""The course builder's slide decks (tenant-authored `slides` lessons).

A `Deck` holds the author's working draft of one lesson. Publishing freezes a copy as a
`DeckVersion`, which is what learners see; the draft can keep changing without touching
it. Deck JSON is always the canonical form `forge_deck.normalize` returns (see deck.py),
so a deck the editor would reject is never stored.
"""

import uuid

from django.db import models


class Deck(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    lesson = models.OneToOneField("learning.Lesson", on_delete=models.CASCADE, related_name="deck")
    draft = models.JSONField()
    format_version = models.PositiveSmallIntegerField()
    # Bumped on every save; a save must name the revision it was based on (409 if stale).
    revision = models.PositiveIntegerField(default=1)
    published = models.ForeignKey(
        "builder.DeckVersion", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    updated_by = models.ForeignKey(
        "accounts.Member", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"Deck for {self.lesson_id}"


class DeckVersion(models.Model):
    """A published, immutable copy of a deck."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    deck = models.ForeignKey(Deck, on_delete=models.CASCADE, related_name="versions")
    number = models.PositiveIntegerField()
    doc = models.JSONField()
    format_version = models.PositiveSmallIntegerField()
    sha256 = models.CharField(max_length=64)
    published_by = models.ForeignKey(
        "accounts.Member", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    published_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-number"]
        constraints = [
            models.UniqueConstraint(fields=["deck", "number"], name="builder_version_number_unique")
        ]

    def __str__(self) -> str:
        return f"Deck {self.deck_id} v{self.number}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise RuntimeError("Published deck versions are immutable")
        super().save(*args, **kwargs)


class SlideNarration(models.Model):
    """The recorded narration for one slide of a lesson's deck: an audio asset.

    Kept beside the deck, not in it: the deck document carries the script and the voice
    (and a published version never changes), while the recording is a file that can be
    replaced. Learners get the clip only for slides that are in the published deck.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    lesson = models.ForeignKey(
        "learning.Lesson", on_delete=models.CASCADE, related_name="slide_narrations"
    )
    slide_id = models.CharField(max_length=64)
    asset = models.ForeignKey("assets.Asset", on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["lesson", "slide_id"], name="builder_narration_slide_unique"
            )
        ]

    def __str__(self) -> str:
        return f"Narration for {self.lesson_id} / {self.slide_id}"


class SlideClip(models.Model):
    """A video clip stored on the platform for one slide of a lesson's deck.

    An exception to "video plays from Vimeo": short clips (a few seconds, a few MB) for a
    demo. Like narration it is kept beside the deck; the player shows it in place of the
    slide's picture. Learners get the clip only for slides that are in the published deck.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey("tenants.Tenant", on_delete=models.PROTECT)
    lesson = models.ForeignKey(
        "learning.Lesson", on_delete=models.CASCADE, related_name="slide_clips"
    )
    slide_id = models.CharField(max_length=64)
    asset = models.ForeignKey("assets.Asset", on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["lesson", "slide_id"], name="builder_clip_slide_unique")
        ]

    def __str__(self) -> str:
        return f"Clip for {self.lesson_id} / {self.slide_id}"
