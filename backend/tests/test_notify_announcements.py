"""Announcements: news pushed to the apps by an organization's admins (to their members)
or by Soteria Forge (to everyone), and the Updates feed the apps read them from."""

import pytest

from apps.accounts.models import Member, Role
from apps.audit.models import AuditEntry
from apps.notify.models import Announcement, PushDevice, PushMessage
from apps.notify.views_announce import PER_DAY
from apps.tenants import rls
from apps.tenants.models import Tenant
from conftest import client_for, make_member, sign_in

pytestmark = pytest.mark.django_db
TENANT = "/api/notify/announcements"
PLATFORM = "/api/notify/platform-announcements"
UPDATES = "/api/notify/updates"
DEVICES = "/api/notify/devices"


def as_(uid):
    return client_for(sign_in(uid))


def has_app(uid: str, n: int):
    body = {"token": f"{n:064x}", "bundleId": "com.soteriaforge.learner", "environment": "sandbox"}
    assert as_(uid).post(DEVICES, body, format="json").status_code == 204


@pytest.fixture
def people(lakewood, acme):
    make_member(lakewood, "boss", Role.TENANT_ADMIN)
    make_member(lakewood, "teacher", Role.INSTRUCTOR)
    make_member(lakewood, "ann")
    make_member(lakewood, "bo")
    make_member(lakewood, "gone", status=Member.Status.DEACTIVATED)
    make_member(acme, "zed")
    make_member(None, "root", Role.SUPERADMIN)
    Tenant.objects.create(id="closed", name="Closed Co", status="suspended")
    make_member(Tenant.objects.get(id="closed"), "shut")
    return {"lakewood": lakewood, "acme": acme}


def test_an_admin_tells_their_organization(people):
    has_app("ann", 1)
    has_app("zed", 2)
    res = as_("boss").post(
        TENANT, {"title": "Safety stand-down", "body": "Friday 7am, dock 3."}, format="json"
    )
    assert res.status_code == 201, res.content
    sent = res.json()
    # Everyone active in Lakewood (boss, teacher, ann, bo); only Ann has the app.
    assert sent["audience"] == 4 and sent["pushed"] == 1 and sent["source"] == "organization"
    [message] = PushMessage.objects.all()
    assert message.member.email == "ann@example.com" and message.kind == "announcement"
    assert message.title == "Safety stand-down"
    assert message.link == f"forgeimmersive://updates?id={sent['id']}"
    # Acme never hears of it, in the feed or by push.
    assert as_("zed").get(UPDATES).json() == []
    feed = as_("ann").get(UPDATES).json()
    assert [u["title"] for u in feed] == ["Safety stand-down"]
    assert feed[0]["sourceName"] == "Lakewood University"
    entry = AuditEntry.objects.get(action="notify.announcement.sent")
    assert entry.tenant_id == "lakewood" and entry.details["pushed"] == 1


def test_only_admins_send_for_an_organization(people):
    body = {"title": "Hi", "body": "There"}
    assert as_("ann").post(TENANT, body, format="json").status_code == 403
    assert as_("teacher").post(TENANT, body, format="json").status_code == 403
    assert as_("ann").get(TENANT).status_code == 403
    assert as_("boss").post(PLATFORM, body, format="json").status_code == 403
    assert Announcement.objects.count() == 0


def test_soteria_forge_tells_everyone(people):
    has_app("ann", 1)
    has_app("zed", 2)
    res = as_("root").post(
        PLATFORM,
        {
            "title": "New in Forge",
            "body": "Arcade season 2.",
            "url": "https://soteriaforge.com/new",
        },
        format="json",
    )
    assert res.status_code == 201, res.content
    sent = res.json()
    # Every active member of every active organization (5), not the suspended one's,
    # not the deactivated one, and not the superadmin (no organization).
    assert sent["audience"] == 5 and sent["pushed"] == 2 and sent["source"] == "forge"
    pushed = sorted((m.member.email, m.tenant_id) for m in PushMessage.objects.all())
    assert pushed == [("ann@example.com", "lakewood"), ("zed@example.com", "acme")]
    for uid in ("ann", "zed"):
        [item] = as_(uid).get(UPDATES).json()
        assert item["title"] == "New in Forge" and item["sourceName"] == "Soteria Forge"
        assert item["url"] == "https://soteriaforge.com/new"
    assert [a["title"] for a in as_("root").get(PLATFORM).json()] == ["New in Forge"]
    # An organization's history lists only its own.
    assert as_("boss").get(TENANT).json() == []


def test_the_feed_mixes_both_newest_first_and_rls_keeps_tenants_apart(people):
    as_("root").post(PLATFORM, {"title": "Global", "body": "b"}, format="json")
    as_("boss").post(TENANT, {"title": "Lakewood only", "body": "b"}, format="json")
    assert [u["title"] for u in as_("bo").get(UPDATES).json()] == ["Lakewood only", "Global"]
    assert [u["title"] for u in as_("zed").get(UPDATES).json()] == ["Global"]
    # Row-level security, not just the view's filter: Acme's session sees no Lakewood row.
    with rls.request_scope():
        rls.set_bypass(False)
        rls.set_tenant("acme")
        assert sorted(Announcement.objects.values_list("title", flat=True)) == ["Global"]
        rls.set_tenant("lakewood")
        assert sorted(Announcement.objects.values_list("title", flat=True)) == [
            "Global",
            "Lakewood only",
        ]


def test_links_must_be_https_and_sizes_are_capped(people):
    bad = as_("boss").post(
        TENANT, {"title": "x", "body": "y", "url": "http://example.com"}, format="json"
    )
    assert bad.status_code == 400
    long = as_("boss").post(TENANT, {"title": "x" * 121, "body": "y"}, format="json")
    assert long.status_code == 400


def test_a_day_has_a_limit(people):
    for n in range(PER_DAY):
        assert (
            as_("boss").post(TENANT, {"title": f"#{n}", "body": "b"}, format="json").status_code
            == 201
        )
    assert (
        as_("boss").post(TENANT, {"title": "one more", "body": "b"}, format="json").status_code
        == 429
    )


def test_a_signed_out_device_gets_no_announcement(people):
    has_app("ann", 1)
    as_("ann").delete(DEVICES, {"token": f"{1:064x}"}, format="json")
    assert PushDevice.objects.get().disabled_at is not None
    sent = as_("boss").post(TENANT, {"title": "t", "body": "b"}, format="json").json()
    assert sent["pushed"] == 0 and PushMessage.objects.count() == 0


def test_a_long_message_is_cut_in_the_notification_but_whole_in_updates(people):
    has_app("ann", 1)
    body = "word " * 100  # 500 characters
    as_("boss").post(TENANT, {"title": "Long", "body": body.strip()}, format="json")
    message = PushMessage.objects.get()
    assert len(message.body) == 300 and message.body.endswith("…")
    assert as_("ann").get(UPDATES).json()[0]["body"] == body.strip()
