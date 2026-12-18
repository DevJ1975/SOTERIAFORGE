"""Announcements: a company's admins (and Soteria Forge, to every company) send a
message that lands in the app's Messages and, when asked, as a push. Plus the public
"is there a newer app?" endpoint the iPhone/iPad app asks on launch."""

import pytest

from apps.accounts.models import Member, Role
from apps.accounts.tokens import issue_access
from apps.audit.models import AuditEntry
from apps.notify import announcements
from apps.notify.models import Announcement, PushDevice, PushMessage
from apps.tenants.models import Tenant
from conftest import client_for, make_member, sign_in

pytestmark = pytest.mark.django_db
API = "/api/announcements"
PLATFORM = "/api/platform/announcements"


def as_(uid):
    return client_for(sign_in(uid))


def give_app(member: Member, n: int) -> None:
    """Pretend `member` has the app installed with notifications on."""
    PushDevice.objects.create(
        tenant=member.tenant,
        member=member,
        token=f"{n:064x}",
        bundle_id="com.soteriaforge.learner",
        environment="sandbox",
    )


@pytest.fixture
def company(lakewood):
    people = {
        "boss": make_member(lakewood, "boss", Role.TENANT_ADMIN),
        "teach": make_member(lakewood, "teach", Role.INSTRUCTOR),
        "ann": make_member(lakewood, "ann"),
        "bo": make_member(lakewood, "bo"),
    }
    for n, uid in enumerate(("boss", "teach", "ann"), start=1):
        give_app(people[uid], n)
    return people


@pytest.fixture
def root(db):
    return client_for(
        issue_access(Member.objects.create(email="root@example.com", role=Role.SUPERADMIN))
    )


def post(uid, **body):
    return as_(uid).post(
        API, {"title": "Shutdown Friday", "body": "Plant closed.", **body}, format="json"
    )


def test_an_admin_sends_to_everyone_and_people_with_the_app_get_a_push(company):
    res = post("boss")
    assert res.status_code == 201, res.content
    sent = res.json()
    # Three people have the app (boss, teach, ann); Bo doesn't, so Bo only sees it in Messages.
    assert sent["pushedTo"] == 3 and sent["sentPush"] is True
    pushes = PushMessage.objects.filter(kind=PushMessage.Kind.ANNOUNCEMENT)
    assert pushes.count() == 3
    assert all(m.link.endswith(f"messages?id={sent['id']}") for m in pushes)
    # Everyone sees it in their Messages, with or without the app.
    for uid in ("ann", "bo", "teach"):
        inbox = as_(uid).get(API).json()
        assert [a["title"] for a in inbox["announcements"]] == ["Shutdown Friday"]
        assert inbox["canSend"] is False
    assert AuditEntry.objects.filter(action="notify.announcement.sent").count() == 1


def test_without_push_it_only_lands_in_messages(company):
    sent = post("boss", push=False).json()
    assert sent["pushedTo"] == 0 and PushMessage.objects.count() == 0
    assert len(as_("ann").get(API).json()["announcements"]) == 1


def test_audience_keeps_staff_notes_away_from_learners(company):
    post("boss", title="Instructors: new roster", audience="staff")
    post("boss", title="Learners: new course", audience="learners")
    assert [a["title"] for a in as_("ann").get(API).json()["announcements"]] == [
        "Learners: new course"
    ]
    assert [a["title"] for a in as_("teach").get(API).json()["announcements"]] == [
        "Instructors: new roster"
    ]
    # Pushes follow the audience too: one to the instructor (and the admin), one to Ann.
    staff = PushMessage.objects.filter(title="Instructors: new roster")
    assert {m.member.email for m in staff} == {"boss@example.com", "teach@example.com"}


def test_only_admins_send_and_links_must_be_https(company):
    assert post("ann").status_code == 403
    assert post("teach").status_code == 403
    assert post("boss", link="http://example.com").status_code == 400
    assert post("boss", link="https://example.com/notice").status_code == 201


def test_a_company_has_a_daily_limit(company, lakewood):
    for _ in range(announcements.DAILY_LIMIT):
        Announcement.objects.create(tenant=lakewood, title="x", body="y")
    res = post("boss")
    assert res.status_code == 400 and "tomorrow" in res.json()["detail"]


def test_removing_one_takes_it_out_of_everyones_messages(company):
    sent = post("boss").json()
    assert as_("ann").delete(f"{API}/{sent['id']}").status_code == 403
    assert as_("boss").delete(f"{API}/{sent['id']}").status_code == 204
    assert as_("ann").get(API).json()["announcements"] == []
    # The admin's manage list still shows it, marked removed.
    managed = as_("boss").get(API, {"manage": "1"}).json()["announcements"]
    assert managed[0]["removed"] is True


def test_another_company_never_sees_it(company, acme):
    make_member(acme, "zed")
    post("boss")
    assert as_("zed").get(API).json()["announcements"] == []


def test_forge_sends_to_every_active_company(company, acme, root):
    make_member(acme, "zed")
    Tenant.objects.create(id="gone", name="Gone", status="suspended")
    res = root.post(PLATFORM, {"title": "New app version", "body": "Update today."}, format="json")
    assert res.status_code == 201, res.content
    # Lakewood, Acme and Forge's own Academy (people who bought a course themselves);
    # never a suspended company.
    assert res.json()["companies"] == 3 and res.json()["pushedTo"] == 3
    assert not Announcement.objects.filter(tenant_id="gone").exists()
    for uid in ("ann", "zed"):
        [msg] = as_(uid).get(API).json()["announcements"]
        assert msg["fromForge"] is True and msg["title"] == "New app version"
    [line] = root.get(PLATFORM).json()["sends"]
    assert line["companies"] == 3
    # Forge's sends don't eat into a company's own daily limit.
    assert announcements.sent_today("lakewood") == 0


def test_forge_can_pick_companies(company, acme, root):
    make_member(acme, "zed")
    res = root.post(
        PLATFORM, {"title": "Hi", "body": "Just Acme.", "tenants": ["acme"]}, format="json"
    )
    assert res.json()["companies"] == 1
    assert as_("ann").get(API).json()["announcements"] == []
    assert len(as_("zed").get(API).json()["announcements"]) == 1


def test_only_forge_staff_message_every_company(company):
    assert as_("boss").post(PLATFORM, {"title": "x", "body": "y"}, format="json").status_code == 403
    assert as_("boss").get(PLATFORM).status_code == 403


def test_the_app_asks_whether_it_is_out_of_date(client, settings):
    settings.FORGE_IOS_LATEST_VERSION = "1.4.0"
    settings.FORGE_IOS_MINIMUM_VERSION = "1.2.0"
    settings.FORGE_IOS_STORE_URL = "https://apps.apple.com/app/id1"
    settings.FORGE_IOS_UPDATE_NOTE = ""
    body = client.get("/api/app/ios").json()
    assert body == {
        "latestVersion": "1.4.0",
        "minimumVersion": "1.2.0",
        "storeUrl": "https://apps.apple.com/app/id1",
        "note": None,
    }


def test_the_android_app_asks_too(client, settings):
    # Same answer shape as app/ios, read from the FORGE_ANDROID_* settings.
    settings.FORGE_ANDROID_LATEST_VERSION = "0.2.0"
    settings.FORGE_ANDROID_MINIMUM_VERSION = ""
    settings.FORGE_ANDROID_UPDATE_NOTE = "New sign-in screens."
    body = client.get("/api/app/android").json()
    assert body["latestVersion"] == "0.2.0"
    assert body["minimumVersion"] is None
    assert body["storeUrl"].startswith("https://play.google.com/")
    assert body["note"] == "New sign-in screens."
