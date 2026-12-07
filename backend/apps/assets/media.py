"""Upload checks and media processing, done in Rust (`forge_media`, rust/forge-media).

- `check_upload`: the file's real type, read from its bytes. Runs on every upload.
- `process_picture`: pictures are turned upright, shrunk to 1920 px, re-encoded (camera
  metadata such as GPS position is dropped) and get a 480 px thumbnail, in the request.
- Videos are stored as uploaded and marked pending; `manage.py process_media` (a cron
  job, like `process_scorm`) turns them into a web-safe H.264 MP4 with a poster frame.
- `avatar_photo`: a square 512 px JPEG profile photo with no metadata.

Without the `forge_media` wheel (rust-wheels.lock), uploads fall back to the declared
type check that came before it, pictures are stored as uploaded and videos are not
queued, so nothing that worked before breaks.
"""

import io
import logging

from django.conf import settings
from rest_framework.exceptions import ValidationError

from apps.standards import storage

from .models import Asset
from .service import MAX_UPLOAD_BYTES, check_content_type, guess_type, new_key

try:  # The Rust module; see the docstring.
    import forge_media
except ImportError:  # pragma: no cover - depends on the image
    forge_media = None

logger = logging.getLogger(__name__)

HEAD_LEN = 4096
# Pictures bigger than this are stored as uploaded rather than decoded in the request.
MAX_PICTURE_BYTES = 40 * 1024 * 1024
# Videos bigger than this are not processed (the upload limit is lower today).
MAX_VIDEO_BYTES = MAX_UPLOAD_BYTES
PICTURE_MAX_SIDE = 1920
THUMB_SIDE = 480
AVATAR_SIDE = 512

EXTENSIONS = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "video/mp4": ".mp4",
}


# What people are told, by forge_media's reason code. The Rust messages can quote a
# decoder or ffmpeg, so they go to the log, never to the response.
REJECTED = {
    "active": "This file can run code in a browser, so it can't be uploaded.",
    "mismatch": "This file's contents don't match its type.",
    "heic": "iPhone HEIC photos can't be shown in most browsers. "
    "Export it as a JPEG and upload that.",
    "unknown": "This kind of file isn't accepted. Upload a picture, video, audio, PDF, "
    "ZIP or plain text file.",
    "empty": "The file is empty.",
}
FAILED = {
    "decode": "The picture could not be read. Save it again as a JPEG or PNG and upload that.",
    "encode": "The picture could not be saved.",
    "unsupported": "This kind of file can't be processed.",
    "too_large": "It is too big. Pictures can be at most 64 megapixels and videos 8192 px.",
    "too_long": "The video is too long. Put longer videos on Vimeo.",
    "no_video": "The file has no video picture in it.",
    "probe": "The video could not be read.",
    "tool": "The video could not be converted.",
    "timeout": "The video took too long to convert.",
}


def reason(exc: Exception, table: dict[str, str], fallback: str) -> str:
    """The message to show for a forge_media exception, logged in full."""
    code = exc.args[0] if exc.args else ""
    logger.info("forge_media: %s", exc.args[1] if len(exc.args) > 1 else exc)
    return table.get(code, fallback)


def failure_code(exc: Exception) -> str:
    return exc.args[0] if exc.args else ""


def available() -> bool:
    return forge_media is not None


def read_head(stream) -> bytes:
    """The first bytes of a file-like object, which is left at its start."""
    stream.seek(0)
    head = stream.read(HEAD_LEN)
    stream.seek(0)
    return head


def check_upload(stream, declared: str, filename: str) -> tuple[str, str]:
    """The type to store an upload as, and its family ("image", "video", ...).

    The bytes decide; the browser's type and the file name only have to agree with
    them. Raises ValidationError with a message for the person uploading.
    """
    named = guess_type(filename)
    if named:  # a name like run.js or tool.exe is refused, whatever the bytes are
        check_content_type(named)
    declared = declared or named
    if forge_media is None:
        base = check_content_type(declared)
        return base, base.split("/", 1)[0]
    try:
        verdict = forge_media.check_upload(declared, read_head(stream))
    except forge_media.Rejected as exc:
        message = reason(exc, REJECTED, REJECTED["unknown"])
        raise ValidationError({"file": [message]}) from None
    return verdict["contentType"], verdict["family"]


def with_extension(filename: str, content_type: str) -> str:
    """`filename` with the extension that matches a converted file's type."""
    ext = EXTENSIONS.get(content_type)
    if not ext:
        return filename
    stem, dot, old = filename.rpartition(".")
    current = f".{old.lower()}" if dot else ""
    if current == ext or (ext == ".jpg" and current == ".jpeg"):
        return filename
    base = stem if dot else filename
    return base[: 255 - len(ext)] + ext


def process_picture(data: bytes) -> dict | None:
    """Shrink, turn upright and strip a picture; make its thumbnail.

    Returns forge_media.process_image's result, or None when the picture should be
    stored as uploaded (no Rust module, too big to decode here, or a format it can't
    decode, such as AVIF). A picture that fails to decode is refused.
    """
    if forge_media is None or len(data) > MAX_PICTURE_BYTES:
        return None
    try:
        return forge_media.process_image(data, max_side=PICTURE_MAX_SIDE, thumb_side=THUMB_SIDE)
    except forge_media.MediaFailed as exc:
        if failure_code(exc) == "unsupported":
            return None
        raise ValidationError({"file": [reason(exc, FAILED, FAILED["decode"])]}) from None


def avatar_photo(data: bytes) -> bytes | None:
    """A square JPEG profile photo with no metadata, or None without the Rust module."""
    if forge_media is None:
        return None
    try:
        return forge_media.avatar(data, side=AVATAR_SIDE)["bytes"]
    except forge_media.MediaFailed as exc:
        raise ValidationError({"file": [reason(exc, FAILED, FAILED["decode"])]}) from None


PREVIEW_TYPES = {".jpg": "image/jpeg", ".png": "image/png"}


def preview_type(key: str) -> str:
    """The type of a thumbnail or poster, from the extension its key ends in."""
    return PREVIEW_TYPES.get(key[key.rfind(".") :], "image/jpeg")


def preview_key(key: str, name: str, content_type: str) -> str:
    return f"{key}.{name}{EXTENSIONS.get(content_type, '.jpg')}"


def store_upload(tenant_id, stream, content_type: str, family: str, filename: str, size: int):
    """Store a checked upload; pictures are processed first. Returns `register` kwargs.

    Slow (storage, and decoding a picture): call it outside a database transaction.
    """
    asset_id, key = new_key(tenant_id)
    fields: dict = {}
    done = None
    if family == "image" and size <= MAX_PICTURE_BYTES:
        stream.seek(0)
        done = process_picture(stream.read(MAX_PICTURE_BYTES + 1))
    if done is not None:
        main = done["main"]
        if main is not None:
            content_type = main["contentType"]
            filename = with_extension(filename, content_type)
            size = len(main["bytes"])
            storage.put_stream(key, io.BytesIO(main["bytes"]), content_type)
            width, height = main["width"], main["height"]
        else:  # kept as uploaded (animated GIF)
            stream.seek(0)
            storage.put_stream(key, stream, content_type)
            width, height = done["width"], done["height"]
        thumb = done["thumb"]
        thumb_key = preview_key(key, "thumb", thumb["contentType"])
        storage.put_stream(thumb_key, io.BytesIO(thumb["bytes"]), thumb["contentType"])
        fields = {
            "media_status": Asset.MediaStatus.READY,
            "width": width,
            "height": height,
            "thumb_key": thumb_key,
        }
    else:
        stream.seek(0)
        storage.put_stream(key, stream, content_type)
        if family == "video" and available():
            fields = {"media_status": Asset.MediaStatus.PENDING}
    return {
        "asset_id": asset_id,
        "key": key,
        "filename": filename,
        "content_type": content_type,
        "size": size,
        "media_fields": fields,
    }


def video_options() -> dict:
    return {
        "ffmpeg": settings.FORGE_MEDIA_FFMPEG,
        "ffprobe": settings.FORGE_MEDIA_FFPROBE,
        "max_duration_s": settings.FORGE_MEDIA_MAX_VIDEO_SECONDS,
        "timeout_s": settings.FORGE_MEDIA_VIDEO_TIMEOUT,
        "threads": settings.FORGE_MEDIA_THREADS,
    }
