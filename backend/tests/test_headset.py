"""Signing a VR headset in with a short code, and the headset's lesson list
(apps/accounts/headset.py, standards HeadsetLessonsView, docs/quest-headset.md)."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts.headset import normalize
from apps.accounts.models import HeadsetCode
from apps.audit.models import AuditEntry
from apps.learning.models import Course, Enrollment, Lesson, LessonProgress, Module, PublishStatus
from apps.tenants import rls
from conftest import client_for, make_member, sign_in

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _no_throttles(settings):
    settings.REST_FRAMEWORK = {
        **settings.REST_FRAMEWORK,
        "DEFAULT_THROTTLE_RATES": {
            **settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"],
            "headset_start": "1000/min",
            "headset_poll": "1000/min",
            "headset_approve": "1000/min",
        },
    }


def _start(label="Meta Quest 3"):
    response = client_for().post("/api/auth/headset/start", {"label": label}, format="json")
    assert response.status_code == 201, response.content
    return response.json()


def _poll(device):
    return client_for().post("/api/auth/headset/token", {"deviceCode": device}, format="json")


def _approve(uid, code, tenant=None):
    return client_for(sign_in(uid), tenant).post(
        "/api/auth/headset/approve", {"userCode": code}, format="json"
    )


def test_code_shape_and_normalizing():
    started = _start()
    code = started["userCode"]
    assert len(code) == 9 and code[4] == "-"
    assert started["interval"] > 0 and started["expiresIn"] > 0
    assert normalize(code.lower().replace("-", " ")) == code
    assert normalize("abc") == ""
    with rls.bypass():
        row = HeadsetCode.objects.get(user_code=code)
    # Only a hash of the secret the headset keeps.
    assert started["deviceCode"] not in row.device_hash
    assert row.label == "Meta Quest 3"


def test_full_link_gives_tokens_once(lakewood):
    make_member(lakewood, "ana", display_name="Ana Reyes")
    started = _start()
    assert _poll(started["deviceCode"]).status_code == 202

    approved = _approve("ana", started["userCode"].lower())
    assert approved.status_code == 200, approved.content
    assert approved.json()["name"] == "Ana Reyes"

    first = _poll(started["deviceCode"])
    assert first.status_code == 200, first.content
    body = first.json()
    assert body["access"] and body["refresh"]
    assert body["tenant"] == "lakewood"
    assert body["member"]["name"] == "Ana Reyes"

    # The access token works on the API, and the refresh token with the normal refresh.
    me = client_for(body["access"]).get("/api/me")
    assert me.status_code == 200
    refreshed = client_for().post(
        "/api/auth/refresh", {"refresh": body["refresh"], "client": "mobile"}, format="json"
    )
    assert refreshed.status_code == 200 and refreshed.json()["refresh"]

    # Spent: polling again is refused, and the code can't be approved twice.
    assert _poll(started["deviceCode"]).status_code == 400
    assert _approve("ana", started["userCode"]).status_code == 404
    with rls.bypass():
        actions = set(AuditEntry.objects.values_list("action", flat=True))
    assert {"auth.headset.approved", "auth.headset.signed_in"} <= actions


def test_wrong_and_expired_codes(lakewood):
    make_member(lakewood, "ana")
    assert _approve("ana", "AAAA-AAAA").status_code == 404
    started = _start()
    with rls.bypass():
        HeadsetCode.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    assert _approve("ana", started["userCode"]).status_code == 404
    expired = _poll(started["deviceCode"])
    assert expired.status_code == 400 and expired.json()["status"] == "expired"
    assert _poll("not-a-real-code").status_code == 400


def test_approve_needs_a_sign_in():
    started = _start()
    response = client_for().post(
        "/api/auth/headset/approve", {"userCode": started["userCode"]}, format="json"
    )
    assert response.status_code in (401, 403)


def test_deactivated_member_gets_no_tokens(lakewood):
    member = make_member(lakewood, "ana")
    started = _start()
    assert _approve("ana", started["userCode"]).status_code == 200
    with rls.bypass():
        member.status = member.Status.DEACTIVATED
        member.save(update_fields=["status"])
    assert _poll(started["deviceCode"]).status_code == 400


def _course(tenant, title="Fire extinguisher (PASS)"):
    course = Course.objects.create(tenant=tenant, title=title, status=PublishStatus.PUBLISHED)
    module = Module.objects.create(tenant=tenant, course=course, title="Fire", order=1)
    web = Lesson.objects.create(
        tenant=tenant,
        module=module,
        title="Coach Ray 04",
        content_type="unity",
        external_url="https://firetrainer.example.com/index.html?run=pass04",
        content_key="",
        order=1,
    )
    vr = Lesson.objects.create(
        tenant=tenant,
        module=module,
        title="Coach Ray 04 (VR headset)",
        content_type="unity",
        external_url="https://firetrainer.example.com/quest.html?run=pass04",
        content_key="fire-vr/pass04",
        alternative_for=web,
        order=2,
    )
    return course, web, vr


def test_headset_lists_enrolled_vr_lessons(lakewood, acme):
    ana = make_member(lakewood, "ana")
    course, web, vr = _course(lakewood)
    enrollment = Enrollment.objects.create(tenant=lakewood, course=course, member=ana)
    # Another tenant's VR lesson never shows.
    _course(acme)

    response = client_for(sign_in("ana")).get("/api/standards/headset/lessons?app=fire")
    assert response.status_code == 200, response.content
    rows = response.json()["lessons"]
    assert [r["id"] for r in rows] == [str(vr.pk)]
    assert rows[0]["run"] == "pass04" and rows[0]["completed"] is False

    LessonProgress.objects.create(
        tenant=lakewood, enrollment=enrollment, lesson=vr, completed_at=timezone.now()
    )
    rows = client_for(sign_in("ana")).get("/api/standards/headset/lessons?app=fire").json()
    assert rows["lessons"][0]["completed"] is True


def test_headset_lessons_need_enrollment_and_an_app(lakewood):
    make_member(lakewood, "ana")
    _course(lakewood)
    client = client_for(sign_in("ana"))
    assert client.get("/api/standards/headset/lessons?app=fire").json()["lessons"] == []
    assert client.get("/api/standards/headset/lessons").status_code == 400
    assert client.get("/api/standards/headset/lessons?app=../x").status_code == 400
