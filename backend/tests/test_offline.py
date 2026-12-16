"""Offline courses: what plays with no connection, the admin overview and file downloads."""

import pytest

from apps.accounts.models import Role
from apps.assets.models import Asset
from apps.builder import deck as rules
from apps.builder.models import SlideNarration
from apps.learning.models import Lesson
from apps.learning.offline import link_reason
from conftest import client_for, make_member, sign_in
from tests.content import build_course

pytestmark = pytest.mark.django_db

VIMEO = "https://vimeo.com/76979871"
YOUTUBE = "https://www.youtube.com/watch?v=abc"


def asset(tenant, name="clip.mp4", content_type="video/mp4", size=9, key=None):
    return Asset.objects.create(
        tenant=tenant,
        key=key or f"{tenant.pk}/{name}",
        filename=name,
        content_type=content_type,
        size=size,
    )


@pytest.fixture
def world(lakewood, acme):
    teacher = make_member(lakewood, "teacher", Role.INSTRUCTOR)
    make_member(lakewood, "learner")
    make_member(acme, "wile", Role.TENANT_ADMIN)
    return build_course(lakewood, teacher)


def as_(uid):
    return client_for(sign_in(uid))


def offline(course, uid="learner"):
    res = as_(uid).get(f"/api/courses/{course.pk}/offline")
    assert res.status_code == 200, res.content
    return res.json()


def by_title(body):
    return {row["title"]: row for row in body["lessons"]}


@pytest.mark.parametrize(
    ("url", "reason"),
    [
        (VIMEO, "vimeo"),
        ("https://player.vimeo.com/video/1", "vimeo"),
        (YOUTUBE, "youtube"),
        ("https://youtu.be/abc", "youtube"),
        ("https://example.com/talk.mp4", "link"),
        ("", "link"),
    ],
)
def test_link_reasons(url, reason):
    assert link_reason(url) == reason


def test_uploaded_videos_play_offline_and_vimeo_needs_a_connection(world, lakewood):
    upload = asset(lakewood, size=1234)
    world.video.asset_ref = upload.ref
    world.video.save()
    world.checked.external_url = VIMEO
    world.checked.save()

    body = offline(world.course)
    lessons = by_title(body)
    assert lessons["Why it works"]["availability"] == "full"
    assert lessons["Why it works"]["assetRefs"] == [upload.ref]
    assert lessons["How prompt injection hijacks an AI assistant"]["availability"] == "none"
    assert lessons["How prompt injection hijacks an AI assistant"]["reasons"] == ["vimeo"]
    assert lessons["How prompt injection hijacks an AI assistant"]["answersNeedConnection"]
    assert lessons["Finding report"]["reasons"] == ["quiz"]
    assert body["offlineReady"] is False
    assert (body["fullLessons"], body["partialLessons"], body["onlineLessons"]) == (1, 0, 2)
    assert body["assets"] == [{"ref": upload.ref, "size": 1234, "contentType": "video/mp4"}]
    assert (body["fileCount"], body["totalBytes"]) == (1, 1234)


def test_a_course_of_uploaded_videos_is_offline_ready(world, lakewood):
    for lesson, name in ((world.video, "a.mp4"), (world.checked, "b.mp4")):
        lesson.asset_ref = asset(lakewood, name).ref
        lesson.save()
    world.exam.delete()
    body = offline(world.course)
    assert body["offlineReady"] is True
    assert body["answersNeedConnection"] is True  # the knowledge check
    assert body["fileCount"] == 2


def test_other_tenants_assets_are_never_listed(world, acme):
    world.video.asset_ref = asset(acme).ref
    world.video.save()
    body = offline(world.course)
    assert by_title(body)["Why it works"]["assetRefs"] == []
    assert body["assets"] == []


def test_sims_and_packages_need_a_connection(world, lakewood):
    Lesson.objects.create(
        tenant=lakewood, module=world.module, title="Forklift sim", order=9, content_type="unity"
    )
    Lesson.objects.create(
        tenant=lakewood, module=world.module, title="Old SCORM", order=10, content_type="scorm"
    )
    lessons = by_title(offline(world.course))
    assert lessons["Forklift sim"]["reasons"] == ["simulation"]
    assert lessons["Old SCORM"]["reasons"] == ["package"]


def test_unpublished_slides_need_a_connection(world, lakewood):
    Lesson.objects.create(
        tenant=lakewood, module=world.module, title="Slides", order=9, content_type="slides"
    )
    assert by_title(offline(world.course))["Slides"]["reasons"] == ["not_published"]


@pytest.mark.skipif(rules.forge_deck is None, reason="forge_deck wheel not installed")
def test_slide_media_is_listed_and_streamed_videos_make_it_partial(world, lakewood):
    lesson = Lesson.objects.create(
        tenant=lakewood, module=world.module, title="Slides", order=9, content_type="slides"
    )
    picture = asset(lakewood, "p.png", "image/png")
    background = asset(lakewood, "bg.jpg", "image/jpeg")
    clip = asset(lakewood, "c.mp4")
    voice = asset(lakewood, "n.mp3", "audio/mpeg")
    hidden_voice = asset(lakewood, "h.mp3", "audio/mpeg")
    doc = {
        "format": 1,
        "slides": [
            {
                "id": "s1",
                "title": "Picture and a clip",
                "background": {"kind": "picture", "assetRef": background.ref},
                "blocks": [
                    {"type": "picture", "id": "p", "assetRef": picture.ref, "alt": "Forklift"},
                    {"type": "video", "id": "v1", "url": VIMEO},
                ],
            },
            {
                "id": "s2",
                "title": "Streams from YouTube",
                "blocks": [{"type": "video", "id": "v2", "url": YOUTUBE}],
            },
            {"id": "s3", "title": "Hidden", "hidden": True, "blocks": []},
        ],
    }
    teacher = as_("teacher")
    base = f"/api/builder/lessons/{lesson.pk}"
    assert (
        teacher.put(f"{base}/deck", {"deck": doc, "revision": 0}, format="json").status_code == 200
    )
    assert teacher.put(f"{base}/clips/s1", {"assetRef": clip.ref}, format="json").status_code == 200
    assert teacher.post(f"{base}/publish", {"revision": 1}, format="json").status_code == 201
    SlideNarration.objects.create(tenant=lakewood, lesson=lesson, slide_id="s1", asset=voice)
    SlideNarration.objects.create(tenant=lakewood, lesson=lesson, slide_id="s3", asset=hidden_voice)

    row = by_title(offline(world.course))["Slides"]
    assert row["availability"] == "partial"
    assert row["reasons"] == ["youtube"]  # s1's Vimeo link is replaced by its clip
    assert set(row["assetRefs"]) == {background.ref, picture.ref, clip.ref, voice.ref}


def test_admin_overview_is_for_staff(world, lakewood):
    world.video.asset_ref = asset(lakewood).ref
    world.video.save()
    res = as_("teacher").get("/api/courses/offline")
    assert res.status_code == 200
    [row] = res.json()
    assert row["courseId"] == str(world.course.pk)
    assert row["fileCount"] == 1
    assert "assets" not in row
    assert as_("learner").get("/api/courses/offline").status_code == 403
    assert as_("wile").get("/api/courses/offline").json() == []


def test_other_tenants_cannot_read_a_course_report(world):
    assert as_("wile").get(f"/api/courses/{world.course.pk}/offline").status_code == 404


def test_members_download_the_file_through_the_api(world, lakewood, settings, tmp_path):
    settings.DEBUG = True
    settings.STANDARDS_LOCAL_ROOT = str(tmp_path)
    upload = asset(lakewood, size=11, key="lakewood/clip.mp4")
    (tmp_path / "lakewood").mkdir()
    (tmp_path / "lakewood" / "clip.mp4").write_bytes(b"hello video")

    res = as_("learner").get(f"/api/assets/{upload.pk}/file")
    assert res.status_code == 200
    assert b"".join(res.streaming_content) == b"hello video"
    assert res["Content-Type"] == "video/mp4"
    assert res["Content-Length"] == "11"
    assert res["Cache-Control"] == "private, no-store"
    assert as_("wile").get(f"/api/assets/{upload.pk}/file").status_code == 404


def test_profile_photos_are_not_downloadable_as_lesson_files(world, lakewood, settings, tmp_path):
    settings.DEBUG = True
    settings.STANDARDS_LOCAL_ROOT = str(tmp_path)
    photo = asset(lakewood, "me.jpg", "image/jpeg")
    photo.purpose = Asset.Purpose.AVATAR
    photo.save()
    assert as_("learner").get(f"/api/assets/{photo.pk}/file").status_code == 404
