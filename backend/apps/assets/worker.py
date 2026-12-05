"""Turning uploaded videos into web-safe MP4s, run by `manage.py process_media`.

Each pending video is copied to a temporary folder, converted by forge_media (H.264 /
AAC MP4, at most 720p, metadata dropped; a video that already fits is only remuxed),
given a poster frame and a thumbnail, and stored in place of the upload. The uploaded
original is deleted once the new file is recorded. Until then the original plays, so
a learner never waits on the worker.
"""

import io
import json
import logging
import tempfile
from datetime import timedelta
from pathlib import Path

from django.db import transaction
from django.utils import timezone

from apps.audit.models import record
from apps.standards import storage
from apps.tenants.rls import bypass

from . import media
from .models import Asset

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
# A run longer than the ffmpeg time limit means the worker was killed.
STALE_AFTER = timedelta(minutes=45)


def recover_stale() -> int:
    """Put videos whose worker died back in the queue (or fail them after 3 tries)."""
    cutoff = timezone.now() - STALE_AFTER
    stale = Asset.objects.filter(
        media_status=Asset.MediaStatus.PROCESSING, media_updated_at__lt=cutoff
    )
    failed = stale.filter(media_attempts__gte=MAX_ATTEMPTS).update(
        media_status=Asset.MediaStatus.FAILED,
        media_error="Processing was interrupted too many times.",
        media_updated_at=timezone.now(),
    )
    retried = stale.update(media_status=Asset.MediaStatus.PENDING)
    return failed + retried


def claim() -> Asset | None:
    """Take the oldest pending video, so that no other worker takes it too."""
    with transaction.atomic():
        asset = (
            Asset.objects.select_for_update(skip_locked=True)
            .filter(media_status=Asset.MediaStatus.PENDING)
            .order_by("created_at")
            .first()
        )
        if asset is None:
            return None
        asset.media_status = Asset.MediaStatus.PROCESSING
        asset.media_attempts += 1
        asset.media_updated_at = timezone.now()
        asset.save(update_fields=["media_status", "media_attempts", "media_updated_at"])
        return asset


def _put_file(key: str, path: Path, content_type: str) -> None:
    with path.open("rb") as stream:
        storage.put_stream(key, stream, content_type)


def process(asset: Asset) -> Asset:
    """Convert one claimed video. Never raises for a bad video: it is marked failed."""
    fm = media.forge_media
    old_key = asset.key
    try:
        if fm is None:
            raise RuntimeError("The forge_media module is not installed.")
        with tempfile.TemporaryDirectory(prefix="forge-media-") as tmp:
            src, dst = Path(tmp) / "upload", Path(tmp) / "web.mp4"
            storage.download_to(old_key, src, limit=media.MAX_VIDEO_BYTES)
            with src.open("rb") as stream:
                sniffed = fm.sniff(stream.read(media.HEAD_LEN))
            if not sniffed or not sniffed.startswith("video/"):
                raise fm.MediaFailed("no_video", "The file is not a video.")
            result = json.loads(fm.transcode_video(src, dst, sniffed, **media.video_options()))
            frame = fm.video_frame(dst, "video/mp4", 1000, ffmpeg=media.video_options()["ffmpeg"])
            pictures = fm.process_image(frame, max_side=1280, thumb_side=media.THUMB_SIDE)
            new_key = f"{old_key}.web.mp4"
            _put_file(new_key, dst, "video/mp4")
            poster, thumb = pictures["main"], pictures["thumb"]
            poster_key = media.preview_key(old_key, "poster", poster["contentType"])
            thumb_key = media.preview_key(old_key, "thumb", thumb["contentType"])
            storage.put_stream(poster_key, io.BytesIO(poster["bytes"]), poster["contentType"])
            storage.put_stream(thumb_key, io.BytesIO(thumb["bytes"]), thumb["contentType"])
            out = result["output"]
            asset.key = new_key
            asset.content_type = "video/mp4"
            asset.filename = media.with_extension(asset.filename, "video/mp4")
            asset.size = dst.stat().st_size
            asset.width, asset.height = _display_size(out)
            asset.duration_ms = out["durationMs"]
            asset.poster_key, asset.thumb_key = poster_key, thumb_key
            asset.media_status = Asset.MediaStatus.READY
            asset.media_error = ""
            plan = result["plan"]["action"]
    except Exception as exc:  # noqa: BLE001 - every failure is recorded on the asset
        if fm is not None and isinstance(exc, fm.MediaFailed):  # the video itself is bad
            asset.media_status = Asset.MediaStatus.FAILED
            asset.media_error = media.reason(exc, media.FAILED, media.FAILED["tool"])
        else:
            logger.exception("Video %s failed to process", asset.pk)
            if asset.media_attempts < MAX_ATTEMPTS:
                asset.media_status = Asset.MediaStatus.PENDING
                asset.media_error = "Processing failed; it will be retried."
            else:
                asset.media_status = Asset.MediaStatus.FAILED
                asset.media_error = "Processing failed. The original upload is still used."
        asset.media_updated_at = timezone.now()
        Asset.objects.filter(pk=asset.pk).update(
            media_status=asset.media_status,
            media_error=asset.media_error,
            media_updated_at=asset.media_updated_at,
        )
        return asset
    asset.media_updated_at = timezone.now()
    with transaction.atomic():
        updated = Asset.objects.filter(
            pk=asset.pk, media_status=Asset.MediaStatus.PROCESSING
        ).update(
            key=asset.key,
            content_type=asset.content_type,
            filename=asset.filename,
            size=asset.size,
            width=asset.width,
            height=asset.height,
            duration_ms=asset.duration_ms,
            poster_key=asset.poster_key,
            thumb_key=asset.thumb_key,
            media_status=asset.media_status,
            media_error="",
            media_updated_at=asset.media_updated_at,
        )
        if updated:
            record(
                action="assets.video.processed",
                actor=None,
                tenant=asset.tenant,
                target=asset,
                plan=plan,
                size=asset.size,
            )
            transaction.on_commit(lambda: _forget(old_key))
    return asset


def _display_size(info: dict) -> tuple[int, int]:
    w, h = info["width"], info["height"]
    return (h, w) if info.get("rotation", 0) % 180 == 90 else (w, h)


def _forget(key: str) -> None:
    try:
        storage.delete(key)
    except storage.StorageUnavailable:
        logger.warning("Could not delete a replaced video upload.")


def run(limit: int) -> list[Asset]:
    """Process up to `limit` pending videos. Returns them."""
    done = []
    with bypass():
        recover_stale()
        for _ in range(limit):
            asset = claim()
            if asset is None:
                break
            done.append(process(asset))
    return done
