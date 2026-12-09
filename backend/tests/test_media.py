"""Uploads checked by their bytes, pictures processed, videos converted (forge_media)."""

import shutil
import subprocess
from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.utils import timezone

from apps.accounts.models import Role
from apps.assets import media, worker
from apps.assets.models import Asset
from apps.audit.models import AuditEntry
from conftest import client_for, make_member, sign_in
from tests import media_samples as samples

pytestmark = pytest.mark.skipif(not media.available(), reason="forge_media wheel not installed")
needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")


@pytest.fixture
def staff(lakewood, settings, tmp_path):
    settings.DEBUG = True
    settings.STANDARDS_LOCAL_ROOT = str(tmp_path)
    make_member(lakewood, "ta", role=Role.INSTRUCTOR)
    return client_for(sign_in("ta"), tenant="lakewood")


def upload(client, name, data, content_type):
    return client.post(
        "/api/assets",
        {"file": SimpleUploadedFile(name, data, content_type=content_type)},
        format="multipart",
    )


def fetch(client, url: str) -> bytes:
    res = client_for().get(url.removeprefix("http://testserver"))
    assert res.status_code == 200
    return b"".join(res.streaming_content)


def test_pictures_are_shrunk_re_encoded_and_get_a_thumbnail(staff, tmp_path):
    res = upload(staff, "site.png", samples.png(3000, 1500), "image/png")
    assert res.status_code == 201, res.json()
    body = res.json()
    assert body["contentType"] == "image/jpeg" and body["filename"] == "site.jpg"
    assert (body["width"], body["height"]) == (1920, 960)
    assert body["mediaStatus"] == "ready" and body["hasThumb"] and not body["hasPoster"]
    asset = Asset.objects.get(pk=body["id"])
    stored = (tmp_path / asset.key).read_bytes()
    assert stored[:3] == b"\xff\xd8\xff" and asset.size == len(stored)
    thumb_url = staff.get(f"/api/assets/{asset.pk}/url?variant=thumb").json()["url"]
    assert fetch(staff, thumb_url)[:3] == b"\xff\xd8\xff"
    assert staff.get(f"/api/assets/{asset.pk}/url?variant=poster").status_code == 404
    assert staff.get(f"/api/assets/{asset.pk}/url?variant=../x").status_code == 404
    # A thumbnail signature doesn't open the full picture, or the other way round.
    assert client_for().get(thumb_url.replace("variant=thumb", "variant=poster")).status_code == 404


@pytest.mark.parametrize(
    ("name", "data", "declared", "message"),
    [
        ("a.png", b"<svg onload=alert(1)>", "image/png", "run code"),
        ("a.png", b"<!doctype html><script>", "image/png", "run code"),
        ("a.mp4", samples.png(), "video/mp4", "don't match"),
        ("a.pdf", b"just text", "application/pdf", "don't match"),
        ("blob", b"\x00\x01\x02\x03\xfe", "application/octet-stream", "isn't accepted"),
        ("a.heic", b"\0\0\0\x18ftypheic\0\0\0\0mif1heic", "image/heic", "JPEG"),
        ("a.png", b"\x89PNG\r\n\x1a\n" + b"\0" * 40, "image/png", "could not be read"),
    ],
)
def test_the_bytes_decide_what_is_accepted(staff, name, data, declared, message):
    res = upload(staff, name, data, declared)
    assert res.status_code == 400
    assert message in res.json()["file"][0]
    assert Asset.objects.count() == 0


def test_a_mislabelled_video_is_stored_as_what_it_is(staff):
    mov = b"\0\0\0\x14ftypqt  \0\0\0\0qt  \0\0\0\x08free"
    body = upload(staff, "clip.mp4", mov, "video/mp4").json()
    assert body["contentType"] == "video/quicktime" and body["mediaStatus"] == "pending"


def test_without_the_rust_module_uploads_work_as_before(staff, monkeypatch):
    monkeypatch.setattr(media, "forge_media", None)
    body = upload(staff, "clip.mp4", b"0123456789", "video/mp4").json()
    assert body["contentType"] == "video/mp4" and body["mediaStatus"] == ""
    big = upload(staff, "a.png", samples.png(3000, 10), "image/png").json()
    assert big["contentType"] == "image/png" and not big["hasThumb"]
    assert upload(staff, "a.svg", b"<svg/>", "image/svg+xml").status_code == 400


def make_video(path, size="1920x1080", seconds=2):
    subprocess.run(  # noqa: S603 - fixed arguments, test only
        [
            shutil.which("ffmpeg"), "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", f"testsrc=size={size}:rate=10:duration={seconds}",
            "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}",
            "-c:v", "mpeg4", "-c:a", "mp2", "-metadata", "location=+36.1-115.1/",
            str(path),
        ],
        check=True,
    )  # fmt: skip
    return path.read_bytes()


@needs_ffmpeg
def test_the_worker_converts_videos_and_makes_a_poster(
    staff, tmp_path, django_capture_on_commit_callbacks
):
    raw = make_video(tmp_path / "phone.mov")
    body = upload(staff, "phone.mov", raw, "video/quicktime").json()
    assert body["mediaStatus"] == "pending"
    asset = Asset.objects.get(pk=body["id"])
    original = tmp_path / asset.key
    assert original.exists()

    with django_capture_on_commit_callbacks(execute=True):
        call_command("process_media")

    asset.refresh_from_db()
    assert asset.media_status == "ready", asset.media_error
    assert asset.content_type == "video/mp4" and asset.filename == "phone.mp4"
    assert (asset.width, asset.height) == (1280, 720) and 1500 < asset.duration_ms < 2500
    out = (tmp_path / asset.key).read_bytes()
    assert out[4:8] == b"ftyp" and asset.size == len(out)
    assert b"+36.1-115.1" not in out  # location metadata dropped
    assert not original.exists()  # the upload is replaced
    poster = staff.get(f"/api/assets/{asset.pk}/url?variant=poster").json()["url"]
    assert fetch(staff, poster)[:3] == b"\xff\xd8\xff"
    listed = staff.get("/api/assets").json()[0]
    assert listed["hasPoster"] and listed["durationMs"] == asset.duration_ms
    entry = AuditEntry.objects.get(action="assets.video.processed")
    assert entry.details["plan"] == "transcode"


def test_a_broken_video_fails_with_a_reason_and_keeps_the_upload(staff, tmp_path):
    body = upload(staff, "clip.mp4", samples.MP4, "video/mp4").json()
    if shutil.which("ffmpeg") is None:
        pytest.skip("ffmpeg not installed")
    call_command("process_media")
    asset = Asset.objects.get(pk=body["id"])
    assert asset.media_status == "failed" and asset.media_error
    assert (tmp_path / asset.key).read_bytes() == samples.MP4
    assert staff.get(f"/api/assets/{asset.pk}/url").status_code == 200


def test_a_worker_that_died_is_retried_then_given_up(staff, tmp_path, monkeypatch):
    body = upload(staff, "clip.mp4", samples.MP4, "video/mp4").json()
    long_ago = timezone.now() - timedelta(hours=2)
    Asset.objects.filter(pk=body["id"]).update(
        media_status="processing", media_attempts=1, media_updated_at=long_ago
    )
    monkeypatch.setattr(worker, "process", lambda asset: asset)
    worker.run(limit=1)
    assert Asset.objects.get(pk=body["id"]).media_status == "processing"  # claimed again
    Asset.objects.filter(pk=body["id"]).update(media_attempts=3, media_updated_at=long_ago)
    worker.run(limit=1)
    asset = Asset.objects.get(pk=body["id"])
    assert asset.media_status == "failed" and "interrupted" in asset.media_error


def test_profile_photos_are_square_jpegs_without_metadata():
    out = media.avatar_photo(samples.png(900, 600))
    assert out[:3] == b"\xff\xd8\xff" and b"Exif" not in out
