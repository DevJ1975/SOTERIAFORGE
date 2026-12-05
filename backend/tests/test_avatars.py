"""Profile pictures: preset industrial avatars and the member's own (small) photo."""

from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.accounts.avatars import PRESET_AVATARS
from apps.accounts.models import Member, Role
from apps.assets.models import Asset
from apps.audit.models import AuditEntry
from apps.tenants import rls
from conftest import client_for, make_member, sign_in

pytestmark = pytest.mark.django_db

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 200
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 200
SVG_DIR = Path(__file__).resolve().parents[2] / "apps/learner/public/assets/avatars"


@pytest.fixture
def local_storage(settings, tmp_path):
    settings.DEBUG = True
    settings.STANDARDS_LOCAL_ROOT = str(tmp_path)
    return tmp_path


@pytest.fixture
def people(lakewood):
    return {
        "learner": make_member(lakewood, "marcus"),
        "instructor": make_member(lakewood, "ta", Role.INSTRUCTOR),
    }


def as_(uid, tenant=None):
    return client_for(sign_in(uid), tenant=tenant)


def upload(client, data=JPEG, name="me.jpg", content_type="image/jpeg"):
    return client.post(
        "/api/me/avatar/photo",
        {"file": SimpleUploadedFile(name, data, content_type=content_type)},
        format="multipart",
    )


def fresh(member) -> Member:
    with rls.bypass():
        return Member.objects.get(pk=member.pk)


def test_every_preset_has_artwork():
    shipped = {p.stem for p in SVG_DIR.glob("*.svg")}
    assert set(PRESET_AVATARS) == shipped


def test_me_starts_with_initials(people):
    body = as_("marcus").get("/api/me").json()
    assert body["member"]["avatar"] == ""
    assert body["avatarUrl"] is None


def test_learner_picks_a_preset(people):
    res = as_("marcus").put("/api/me/avatar", {"preset": "welder"}, format="json")
    assert res.status_code == 200
    assert res.json() == {"avatar": "preset:welder", "avatarUrl": None}
    assert as_("marcus").get("/api/me").json()["member"]["avatar"] == "preset:welder"
    with rls.bypass():
        assert AuditEntry.objects.filter(action="member.avatar.set").exists()


def test_unknown_preset_is_refused(people):
    res = as_("marcus").put("/api/me/avatar", {"preset": "../../etc"}, format="json")
    assert res.status_code == 400
    assert fresh(people["learner"]).avatar == ""


def test_signed_out_cannot_set_an_avatar(people):
    assert client_for().put("/api/me/avatar", {"preset": "welder"}, format="json").status_code in (
        401,
        403,
    )


def test_learner_uploads_a_photo_in_their_tenant(people, local_storage):
    res = upload(as_("marcus"))
    assert res.status_code == 200, res.json()
    body = res.json()
    assert body["avatar"] == "photo"
    assert body["avatarUrl"].startswith("http://testserver/api/assets/")
    with rls.bypass():
        asset = Asset.objects.get()
    assert asset.tenant_id == "lakewood"
    assert asset.purpose == Asset.Purpose.AVATAR
    assert asset.created_by == people["learner"]
    assert asset.content_type == "image/jpeg"
    assert (local_storage / asset.key).read_bytes() == JPEG
    # The signed URL serves the photo; /api/me hands out a fresh one.
    served = client_for().get(body["avatarUrl"].removeprefix("http://testserver"))
    assert b"".join(served.streaming_content) == JPEG
    assert as_("marcus").get("/api/me").json()["avatarUrl"]


def test_profile_photos_stay_out_of_the_course_builder_library(people, local_storage):
    upload(as_("marcus"))
    assert as_("ta").get("/api/assets").json() == []


def test_new_photo_or_preset_replaces_the_old_photo(
    people, local_storage, django_capture_on_commit_callbacks
):
    upload(as_("marcus"))
    with rls.bypass():
        first = Asset.objects.get()
    with django_capture_on_commit_callbacks(execute=True):
        upload(as_("marcus"), data=PNG, name="me.png", content_type="image/png")
    with rls.bypass():
        second = Asset.objects.get()
    assert second.pk != first.pk and second.content_type == "image/png"
    assert not (local_storage / first.key).exists()

    with django_capture_on_commit_callbacks(execute=True):
        as_("marcus").put("/api/me/avatar", {"preset": "forklift"}, format="json")
    with rls.bypass():
        assert Asset.objects.count() == 0
    assert not (local_storage / second.key).exists()


def test_clearing_goes_back_to_initials(people, local_storage):
    upload(as_("marcus"))
    res = as_("marcus").delete("/api/me/avatar")
    assert res.json() == {"avatar": "", "avatarUrl": None}
    with rls.bypass():
        assert Asset.objects.count() == 0


@pytest.mark.parametrize(
    ("data", "name", "content_type"),
    [
        (b"<svg onload=alert(1)></svg>", "x.svg", "image/svg+xml"),
        (b"<html></html>", "x.jpg", "image/jpeg"),  # lies about its type
        (JPEG, "x.gif", "image/gif"),
        (b"GIF89a" + b"\x00" * 20, "x.gif", "image/gif"),
        (b"", "x.jpg", "image/jpeg"),
        (b"\xff\xd8\xff" + b"\x00" * (512 * 1024), "big.jpg", "image/jpeg"),
    ],
    ids=["svg", "html-as-jpeg", "jpeg-as-gif", "gif", "empty", "too-big"],
)
def test_bad_or_large_photos_are_refused(people, local_storage, data, name, content_type):
    res = upload(as_("marcus"), data=data, name=name, content_type=content_type)
    assert res.status_code == 400
    with rls.bypass():
        assert Asset.objects.count() == 0
    assert fresh(people["learner"]).avatar == ""


def test_photo_is_not_readable_from_another_tenant(people, local_storage, acme):
    upload(as_("marcus"))
    with rls.bypass():
        asset = Asset.objects.get()
    make_member(acme, "wile")
    assert as_("wile", tenant="acme").get(f"/api/assets/{asset.pk}/url").status_code == 404


def test_a_member_cannot_upload_into_another_tenant(people, local_storage, acme):
    # Naming another tenant in the header doesn't move where the photo is stored.
    res = upload(as_("marcus", tenant="acme"))
    if res.status_code == 200:
        with rls.bypass():
            assert Asset.objects.get().tenant_id == "lakewood"
    else:
        assert res.status_code in (403, 404)
        with rls.bypass():
            assert Asset.objects.count() == 0


def test_erasure_removes_the_photo(people, local_storage, settings):
    upload(as_("marcus"))
    Member.objects.create(email="root@example.com", role=Role.SUPERADMIN)
    res = as_("root").post(
        f"/api/members/{people['learner'].pk}/erase", {"confirm": True}, format="json"
    )
    assert res.status_code == 204
    assert fresh(people["learner"]).avatar == ""
    with rls.bypass():
        assert Asset.objects.count() == 0
