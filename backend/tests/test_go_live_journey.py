"""Go-live journey: one customer from provisioning to a learner's certificate, through
the public API only, the way the apps drive it.

Nothing here is created behind the API except the platform superadmin (made with
`grant_superadmin` + `set_member_password` in production). Two-step sign-in is enforced,
as it is in production, so staff enrol an authenticator before they can work.

Each step asserts what a person would see, and the edges between steps (a learner in
another tenant, a deactivated worker, a wrong PIN) are checked where they arise.
"""

import re
import urllib.parse
import uuid

import pytest
from django.core import mail
from rest_framework.test import APIClient

from apps.accounts import mfa
from apps.accounts.models import Member, Role
from apps.audit.models import AuditEntry
from apps.learning.models import Enrollment
from apps.tenants import rls
from tests.content import CHECK_QUESTIONS, GRADED_QUESTIONS

pytestmark = pytest.mark.django_db

ROOT_PASSWORD = "platform owner passphrase 1"
ADMIN_PASSWORD = "admin passphrase for acme"
LEARNER_PASSWORD = "learner passphrase 22"

forge_deck = pytest.importorskip("forge_deck")
forge_sync = pytest.importorskip("forge_sync")

SORT_CONFIG = {
    "kind": "sort_buckets",
    "title": "Tag or OK?",
    "passMark": 100,
    "cards": [
        {"id": "c1", "label": "Frayed lift chain"},
        {"id": "c2", "label": "Horn works"},
        {"id": "c3", "label": "Hydraulic leak"},
    ],
    "buckets": [
        {"id": "tag", "label": "Tag out", "correctCardIds": ["c1", "c3"]},
        {"id": "ok", "label": "OK to use", "correctCardIds": ["c2"]},
    ],
}


@pytest.fixture(autouse=True)
def production_like(settings):
    settings.MFA_ENFORCED = True


def _bearer(client: APIClient, access: str, tenant: str | None = None) -> APIClient:
    headers = {"HTTP_AUTHORIZATION": f"Bearer {access}"}
    if tenant:
        headers["HTTP_X_FORGE_TENANT"] = tenant
    client.credentials(**headers)
    return client


def _token_from(link: str) -> str:
    return urllib.parse.parse_qs(urllib.parse.urlparse(link).query)["token"][0]


def _sign_in(email: str, password: str, tenant: str = "") -> dict:
    res = APIClient().post(
        "/api/auth/login",
        {"email": email, "password": password, "tenant": tenant},
        format="json",
        HTTP_X_FORGE_CLIENT="web",
    )
    assert res.status_code == 200, res.content
    return res.json()


def _enrol_authenticator(client: APIClient, probe: str = "/api/members") -> str:
    """Staff first sign-in: set up the authenticator app, as the admin app walks them."""
    blocked = client.get(probe)
    assert blocked.status_code == 403
    assert blocked.json()["detail"] == "Set up two-step sign-in to continue."
    setup = client.post("/api/auth/mfa/setup")
    assert setup.status_code == 200, setup.content
    secret = setup.json()["secret"]
    confirm = client.post(
        "/api/auth/mfa/confirm",
        {"code": mfa.code_at(secret, mfa.current_step())},
        format="json",
    )
    assert confirm.status_code == 200, confirm.content
    return secret


def _staff_session(email: str, password: str, tenant: str = "") -> APIClient:
    """Sign in a member who already has an authenticator: password, then a code."""
    first = _sign_in(email, password, tenant)
    assert first == {"mfaRequired": True, "challenge": first["challenge"]}
    with rls.bypass():
        member = Member.objects.get(email=email, tenant_id=tenant or None)
        secret = mfa.decrypt(member.mfa_factor.secret)
        # The enrolment used this step's code; the next code comes from the next step.
        type(member.mfa_factor).objects.filter(pk=member.mfa_factor.pk).update(
            last_step=mfa.current_step() - 2
        )
    res = APIClient().post(
        "/api/auth/mfa/verify",
        {"challenge": first["challenge"], "code": mfa.code_at(secret, mfa.current_step())},
        format="json",
    )
    assert res.status_code == 200, res.content
    return _bearer(APIClient(), res.json()["access"], tenant or None)


@pytest.fixture
def superadmin(db):
    with rls.bypass():
        root = Member.objects.create(
            tenant=None, email="owner@forge.example", role=Role.SUPERADMIN, status="active"
        )
        root.set_password(ROOT_PASSWORD)
        root.save()
    return root


def test_customer_journey_from_provisioning_to_certificate(superadmin):
    # --- 1. The platform owner signs in and sets up two-step sign-in --------------
    root = _bearer(APIClient(), _sign_in("owner@forge.example", ROOT_PASSWORD)["access"])
    _enrol_authenticator(root, "/api/tenants")

    # --- 2. ...provisions the customer, inviting its first admin -------------------
    res = root.post(
        "/api/tenants",
        {
            "id": "northwind",
            "name": "Northwind Logistics",
            "adminEmail": "Dana.Admin@Northwind.example",
            "adminName": "Dana",
        },
        format="json",
    )
    assert res.status_code == 201, res.content
    admin_invite = _token_from(res.json()["inviteLink"])
    assert res.json()["status"] == "active"

    # --- 3. The admin accepts the invite: a too-short password is refused ----------
    accept = APIClient().post(
        "/api/auth/password-reset/confirm",
        {"token": admin_invite, "password": "short"},
        format="json",
    )
    assert accept.status_code == 400 and "password" in accept.json()
    accept = APIClient().post(
        "/api/auth/password-reset/confirm",
        {"token": admin_invite, "password": ADMIN_PASSWORD},
        format="json",
    )
    assert accept.status_code == 204
    # The link works once.
    again = APIClient().post(
        "/api/auth/password-reset/confirm",
        {"token": admin_invite, "password": ADMIN_PASSWORD},
        format="json",
    )
    assert again.status_code == 400

    # Email is matched case-insensitively; the tenant comes from the portal.
    first = _sign_in("dana.admin@northwind.example", ADMIN_PASSWORD, "northwind")
    admin = _bearer(APIClient(), first["access"], "northwind")
    _enrol_authenticator(admin)
    # From now on the admin's password alone isn't enough.
    assert "access" not in _sign_in("dana.admin@northwind.example", ADMIN_PASSWORD, "northwind")
    admin = _staff_session("dana.admin@northwind.example", ADMIN_PASSWORD, "northwind")

    # --- 4. The admin builds a course: video, knowledge check, quiz, activity ------
    check = admin.post(
        "/api/quizzes", {"title": "Check", "questions": CHECK_QUESTIONS}, format="json"
    )
    assert check.status_code == 201, check.content
    graded = admin.post(
        "/api/quizzes",
        {
            "title": "Final",
            "questions": GRADED_QUESTIONS,
            "passThreshold": 100,
            "maxAttempts": 3,
        },
        format="json",
    )
    assert graded.status_code == 201, graded.content
    game = admin.post(
        "/api/games",
        {"title": "Tag or OK?", "engine": "phaser", "config": SORT_CONFIG},
        format="json",
    )
    assert game.status_code == 201, game.content
    # Learners never see the activity's answers.
    course = admin.post("/api/courses", {"title": "Forklift basics"}, format="json")
    assert course.status_code == 201, course.content
    course_id = course.json()["id"]
    assert course.json()["status"] == "draft"
    module = admin.post(
        f"/api/courses/{course_id}/modules",
        {"title": "Before you drive", "order": 1},
        format="json",
    )
    assert module.status_code == 201, module.content
    module_id = module.json()["id"]

    def lesson(title, order, content_type, **extra):
        res = admin.post(
            f"/api/modules/{module_id}/lessons",
            {"title": title, "order": order, "contentType": content_type, **extra},
            format="json",
        )
        assert res.status_code == 201, res.content
        return res.json()["id"]

    video = lesson("Walkaround", 1, "video")
    checked = lesson("Load charts", 2, "video", quizId=check.json()["id"])
    activity = lesson("Tag or OK?", 3, "game", assetRef=game.json()["id"])
    offline = lesson("Shutdown", 4, "video")
    exam = lesson("Final check", 5, "quiz", quizId=graded.json()["id"])

    # --- 5. The admin adds people: an emailed learner and a PIN field worker -------
    invite = admin.post(
        "/api/members/invite",
        {"email": "lee@northwind.example", "role": "learner", "displayName": "Lee"},
        format="json",
    )
    assert invite.status_code == 201, invite.content
    learner_invite = _token_from(invite.json()["inviteLink"])
    worker = admin.post(
        "/api/members/pin", {"displayName": "Sam Ortiz", "pin": "482913"}, format="json"
    )
    assert worker.status_code == 201, worker.content
    worker_id = worker.json()["member"]["id"]
    username = worker.json()["member"]["username"]
    assert worker.json()["pin"] == "482913"

    # A draft can't be assigned.
    members = admin.get("/api/members").json()
    lee_id = next(m["id"] for m in members if m["email"] == "lee@northwind.example")
    assign = {"memberIds": [lee_id, worker_id]}
    assert admin.post(f"/api/courses/{course_id}/assign", assign, format="json").status_code == 409
    assert (
        admin.patch(f"/api/courses/{course_id}", {"status": "published"}, format="json").status_code
        == 200
    )
    res = admin.post(f"/api/courses/{course_id}/assign", assign, format="json")
    assert res.json() == {"assigned": 2, "skipped": 0}
    # Assigning again keeps everyone's progress.
    res = admin.post(f"/api/courses/{course_id}/assign", assign, format="json")
    assert res.json() == {"assigned": 0, "skipped": 2}

    # --- 6. The PIN worker signs in on the shop-floor kiosk --------------------------
    wrong = APIClient().post(
        "/api/auth/pin", {"username": username, "pin": "000000", "tenant": "northwind"}
    )
    assert wrong.status_code == 401
    pin = APIClient().post(
        "/api/auth/pin", {"username": username.upper(), "pin": "482913", "tenant": "northwind"}
    )
    assert pin.status_code == 200, pin.content
    kiosk = _bearer(APIClient(), pin.json()["access"], "northwind")
    assert [e["course"]["title"] for e in kiosk.get("/api/enrollments/me").json()] == [
        "Forklift basics"
    ]
    # Staff screens stay closed to a PIN learner.
    assert kiosk.get("/api/members").status_code == 403
    assert kiosk.get("/api/quizzes").status_code == 403

    # --- 7. The emailed learner accepts and works through the course ---------------
    assert (
        APIClient()
        .post(
            "/api/auth/password-reset/confirm",
            {"token": learner_invite, "password": LEARNER_PASSWORD},
            format="json",
        )
        .status_code
        == 204
    )
    learner = _bearer(
        APIClient(),
        _sign_in("lee@northwind.example", LEARNER_PASSWORD, "northwind")["access"],
        "northwind",
    )
    home = learner.get("/api/enrollments/me").json()
    assert home[0]["nextLesson"]["id"] == video and home[0]["progressPct"] == 0

    # A lesson with a quiz can't just be marked complete.
    assert learner.post(f"/api/lessons/{exam}/complete", {}, format="json").status_code == 409
    assert learner.post(f"/api/lessons/{activity}/complete", {}, format="json").status_code == 409

    done = learner.post(f"/api/lessons/{video}/complete", {}, format="json").json()
    assert done["firstCompletion"] is True and done["progressPct"] == 20

    # Knowledge check: a wrong first try still lets the learner solve it.
    assert (
        learner.post(
            f"/api/lessons/{checked}/check",
            {"questionId": "q1", "selectedOptionIds": ["b"]},
            format="json",
        ).json()["correct"]
        is False
    )
    learner.post(
        f"/api/lessons/{checked}/check",
        {"questionId": "q1", "selectedOptionIds": ["a"]},
        format="json",
    )
    last = learner.post(
        f"/api/lessons/{checked}/check",
        {"questionId": "q2", "selectedOptionIds": ["f"]},
        format="json",
    ).json()
    assert last["completion"]["firstCompletion"] is True

    # Activity: a wrong run reveals no answers; a right one completes the lesson.
    wrong = learner.post(
        f"/api/lessons/{activity}/activity",
        {"responses": {"placements": {"c1": "ok", "c2": "ok", "c3": "tag"}}},
        format="json",
    ).json()
    assert wrong["result"]["passed"] is False and wrong["completion"] is None
    assert all(item["expected"] == [] for item in wrong["result"]["items"])
    right = learner.post(
        f"/api/lessons/{activity}/activity",
        {"responses": {"placements": {"c1": "tag", "c2": "ok", "c3": "tag"}}},
        format="json",
    ).json()
    assert right["result"]["passed"] is True and right["completion"]["progressPct"] == 60

    # Offline: the app queued "complete" for a lesson and an (invalid) activity.
    queued = [
        {
            "id": str(uuid.uuid4()),
            "kind": "completion",
            "lessonId": offline,
            "recordedAt": _now_ms() - 60_000,
            "payload": {},
        },
        {
            "id": str(uuid.uuid4()),
            "kind": "completion",
            "lessonId": exam,
            "recordedAt": _now_ms() - 60_000,
            "payload": {"score": 100},
        },
    ]
    synced = learner.post("/api/sync/batch", {"items": queued}, format="json")
    assert synced.status_code == 200, synced.content
    assert [r["status"] for r in synced.json()["results"]] == ["accept", "reject"]
    # Replaying the same batch (a flaky connection) changes nothing.
    replay = learner.post("/api/sync/batch", {"items": queued}, format="json").json()
    assert [r["status"] for r in replay["results"]] == ["duplicate", "reject"]

    # Final quiz: fail, then pass with an idempotent retry from the outbox.
    fail = learner.post(
        f"/api/lessons/{exam}/attempts",
        {"responses": [{"questionId": "g1", "selectedOptionIds": ["o2"]}]},
        format="json",
    ).json()
    assert fail["passed"] is False and fail["attemptsRemaining"] == 2
    # Not finished yet: no certificate.
    enrollment_id = learner.get("/api/enrollments/me").json()[0]["id"]
    assert learner.get(f"/api/reports/certificates/{enrollment_id}").status_code == 404
    passing = {"responses": [{"questionId": "g1", "selectedOptionIds": ["o1"]}]}
    passed = learner.post(
        f"/api/lessons/{exam}/attempts", passing, format="json", HTTP_IDEMPOTENCY_KEY="attempt-0002"
    ).json()
    assert passed["passed"] is True and passed["completion"]["completed"] is True
    retry = learner.post(
        f"/api/lessons/{exam}/attempts", passing, format="json", HTTP_IDEMPOTENCY_KEY="attempt-0002"
    ).json()
    assert retry["attemptsUsed"] == 2  # nothing extra spent

    # --- 8. Certificate: the learner and staff get it, nobody else -----------------
    home = learner.get("/api/enrollments/me").json()
    assert home[0]["progressPct"] == 100 and home[0]["nextLesson"] is None
    cert = learner.get(f"/api/reports/certificates/{enrollment_id}")
    assert cert.status_code == 200 and cert.content.startswith(b"%PDF")
    assert kiosk.get(f"/api/reports/certificates/{enrollment_id}").status_code == 404
    assert admin.get(f"/api/reports/certificates/{enrollment_id}").status_code == 200

    # --- 9. Another customer sees none of it ------------------------------------------
    other = root.post(
        "/api/tenants",
        {"id": "contoso", "name": "Contoso", "adminEmail": "ops@contoso.example"},
        format="json",
    )
    assert other.status_code == 201
    assert (
        APIClient()
        .post(
            "/api/auth/password-reset/confirm",
            {"token": _token_from(other.json()["inviteLink"]), "password": ADMIN_PASSWORD},
            format="json",
        )
        .status_code
        == 204
    )
    # Northwind's admin password doesn't open Contoso, and Contoso's admin can't
    # pick Northwind with the tenant header.
    assert (
        APIClient()
        .post(
            "/api/auth/login",
            {"email": "dana.admin@northwind.example", "password": ADMIN_PASSWORD},
            format="json",
            HTTP_X_FORGE_TENANT="contoso",
        )
        .status_code
        == 401
    )
    outsider_access = _sign_in("ops@contoso.example", ADMIN_PASSWORD, "contoso")["access"]
    outsider = _bearer(APIClient(), outsider_access, "northwind")
    assert outsider.get("/api/courses").status_code == 403
    outsider = _bearer(APIClient(), outsider_access, "contoso")
    _enrol_authenticator(outsider)
    assert outsider.get("/api/courses").json() == []
    assert outsider.get(f"/api/courses/{course_id}").status_code == 404
    assert outsider.get(f"/api/reports/certificates/{enrollment_id}").status_code == 404
    assert outsider.get(f"/api/games/{game.json()['id']}").status_code == 404

    # --- 10. Reports show the finished learner ---------------------------------------
    report = admin.get(f"/api/reports/enrollments?courseId={course_id}")
    assert report.status_code == 200, report.content
    rows = report.json()
    rows = rows.get("rows", rows) if isinstance(rows, dict) else rows
    by_member = {r.get("memberId") or r.get("member", {}).get("id"): r for r in rows}
    assert by_member[lee_id]["progressPct"] == 100

    # --- 11. Offboarding: the worker is deactivated and can't sign in again -----------
    off = admin.patch(f"/api/members/{worker_id}/status", {"status": "deactivated"}, format="json")
    assert off.status_code == 200
    assert kiosk.get("/api/enrollments/me").status_code in (401, 403)
    again = APIClient().post(
        "/api/auth/pin", {"username": username, "pin": "482913", "tenant": "northwind"}
    )
    assert again.status_code == 401

    # --- 12. Suspending the customer shuts everyone out --------------------------------
    assert (
        root.patch("/api/tenants/northwind", {"status": "suspended"}, format="json").status_code
        == 200
    )
    assert learner.get("/api/enrollments/me").status_code == 403
    assert (
        APIClient().post("/api/auth/email/start", {"email": "lee@northwind.example"}).status_code
        == 202
    )
    assert not [m for m in mail.outbox if "lee@northwind.example" in m.to and _has_code(m.body)]

    # The trail recorded the journey's key moments.
    actions = set(AuditEntry.objects.values_list("action", flat=True))
    assert {
        "tenant.provisioned",
        "member.invited",
        "auth.mfa.enabled",
        "learning.course.assigned",
        "learning.course.completed",
        "certificate.download",
        "member.status.set",
    } <= actions, actions
    assert Enrollment.objects.filter(completed_at__isnull=False).count() == 1


def _now_ms() -> int:
    from django.utils import timezone

    return int(timezone.now().timestamp() * 1000)


def _has_code(body: str) -> bool:
    return re.search(r"\b\d{6}\b", body) is not None
