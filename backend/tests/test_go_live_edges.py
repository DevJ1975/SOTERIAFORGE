"""Edge cases found in the go-live debug pass (each one failed before its fix)."""

import re
import time
import uuid

import pytest
from django.core import mail

from apps.accounts.models import Role
from apps.games.models import Game
from apps.learning.models import Enrollment, Lesson, LessonProgress
from conftest import client_for, make_member, sign_in
from tests.content import build_course

pytestmark = pytest.mark.django_db


def as_(uid):
    return client_for(sign_in(uid))


@pytest.fixture
def content(lakewood):
    teacher = make_member(lakewood, "teacher", Role.INSTRUCTOR)
    make_member(lakewood, "learner")
    content = build_course(lakewood, teacher)
    assert as_("learner").post(f"/api/courses/{content.course.pk}/enroll").status_code == 201
    return content


# --- course completion only at 100% of lessons ------------------------------------
def test_a_long_course_is_not_finished_one_lesson_early(lakewood):
    """199 of 200 lessons rounds to 100%, which used to finish the course (and issue
    its certificate) with a lesson still to do."""
    teacher = make_member(lakewood, "teacher", Role.INSTRUCTOR)
    make_member(lakewood, "learner")
    content = build_course(lakewood, teacher)
    Lesson.objects.filter(module=content.module).delete()
    lessons = Lesson.objects.bulk_create(
        Lesson(
            tenant=lakewood,
            module=content.module,
            title=f"Part {n}",
            order=n,
            content_type="video",
        )
        for n in range(200)
    )
    learner = as_("learner")
    learner.post(f"/api/courses/{content.course.pk}/enroll")
    for lesson in lessons[:198]:
        LessonProgress.objects.create(
            tenant=lakewood,
            enrollment=Enrollment.objects.get(),
            lesson=lesson,
            completed_at="2026-12-01T00:00:00Z",
        )

    res = learner.post(f"/api/lessons/{lessons[198].pk}/complete", {}, format="json").json()
    assert (res["progressPct"], res["completed"]) == (99, False)
    enrollment = Enrollment.objects.get()
    assert enrollment.completed_at is None
    assert learner.get(f"/api/reports/certificates/{enrollment.pk}").status_code == 404

    res = learner.post(f"/api/lessons/{lessons[199].pk}/complete", {}, format="json").json()
    assert (res["progressPct"], res["completed"]) == (100, True)


def test_progress_still_rounds_like_the_apps(content):
    """1 of 3 places is 33%, 2 of 3 is 67% (Math.round), as before."""
    Lesson.objects.filter(pk=content.exam.pk).update(quiz=None, content_type="video")
    Lesson.objects.filter(pk=content.checked.pk).update(quiz=None)
    learner = as_("learner")
    first = learner.post(f"/api/lessons/{content.video.pk}/complete", {}, format="json").json()
    second = learner.post(f"/api/lessons/{content.checked.pk}/complete", {}, format="json").json()
    assert (first["progressPct"], second["progressPct"]) == (33, 67)


# --- a repeat completion never lowers the score on record --------------------------
def test_a_repeat_completion_keeps_the_best_score(content):
    learner = as_("learner")
    url = f"/api/lessons/{content.video.pk}/complete"
    assert learner.post(url, {"score": 90}, format="json").json()["firstCompletion"] is True
    learner.post(url, {"score": 40}, format="json")
    assert LessonProgress.objects.get(lesson=content.video).score == 90
    learner.post(url, {"score": 95}, format="json")
    assert LessonProgress.objects.get(lesson=content.video).score == 95


def test_a_lower_scoring_quiz_retake_keeps_the_best_pass(content):
    content.graded.pass_threshold = 50
    content.graded.max_attempts = None
    content.graded.questions = [
        *content.graded.questions,
        {**content.graded.questions[0], "id": "g2"},
    ]
    content.graded.save()
    learner = as_("learner")
    url = f"/api/lessons/{content.exam.pk}/attempts"
    perfect = [
        {"questionId": "g1", "selectedOptionIds": ["o1"]},
        {"questionId": "g2", "selectedOptionIds": ["o1"]},
    ]
    half = [perfect[0], {"questionId": "g2", "selectedOptionIds": ["o2"]}]
    assert learner.post(url, {"responses": perfect}, format="json").json()["scorePct"] == 100
    retake = learner.post(url, {"responses": half}, format="json").json()
    assert (retake["passed"], retake["scorePct"]) == (True, 50)
    assert LessonProgress.objects.get(lesson=content.exam).score == 100


# --- offline sync can't skip activity grading --------------------------------------
def test_offline_sync_cannot_complete_an_activity(content, lakewood):
    pytest.importorskip("forge_sync")
    game = Game.objects.create(
        tenant=lakewood,
        title="Sort",
        config={
            "kind": "sort_buckets",
            "passMark": 100,
            "cards": [{"id": "c1", "label": "Frayed chain"}],
            "buckets": [{"id": "tag", "label": "Tag out", "correctCardIds": ["c1"]}],
        },
    )
    activity = Lesson.objects.create(
        tenant=lakewood,
        module=content.module,
        title="Sort",
        order=9,
        content_type="game",
        asset_ref=str(game.pk),
    )
    item = {
        "id": str(uuid.uuid4()),
        "kind": "completion",
        "lessonId": str(activity.pk),
        "recordedAt": int(time.time() * 1000) - 60_000,
        "payload": {"score": 100},
    }
    res = as_("learner").post("/api/sync/batch", {"items": [item]}, format="json")
    assert res.status_code == 200
    (result,) = res.json()["results"]
    assert (result["status"], result["code"]) == ("reject", "notAllowed")
    assert not LessonProgress.objects.filter(lesson=activity, completed_at__isnull=False).exists()
    # Progress and bookmarks for an activity are still fine to queue.
    item = {**item, "id": str(uuid.uuid4()), "kind": "progress", "payload": {"percent": 50}}
    res = as_("learner").post("/api/sync/batch", {"items": [item]}, format="json")
    assert res.json()["results"][0]["status"] == "accept"


# --- email-code sign-in: picking a wrong company doesn't burn the code -------------
def test_a_wrong_company_pick_can_be_retried(lakewood, acme, settings):
    settings.AUTH_EMAIL_CODE_RESEND_SECONDS = 0
    make_member(lakewood, "marcus")
    make_member(acme, "marcus")
    client_for().post("/api/auth/email/start", {"email": "marcus@example.com"}, format="json")
    code = re.search(r"\b(\d{6})\b", mail.outbox[-1].subject).group(1)
    ticket = (
        client_for()
        .post("/api/auth/email/verify", {"email": "marcus@example.com", "code": code})
        .json()["ticket"]
    )
    wrong = client_for().post(
        "/api/auth/email/choose", {"ticket": ticket, "tenant": "nope"}, format="json"
    )
    assert wrong.status_code == 400
    right = client_for().post(
        "/api/auth/email/choose", {"ticket": ticket, "tenant": "acme"}, format="json"
    )
    assert right.status_code == 200 and "access" in right.json()
    # Still one use only.
    again = client_for().post(
        "/api/auth/email/choose", {"ticket": ticket, "tenant": "lakewood"}, format="json"
    )
    assert again.status_code == 401


# --- the app's known-device token survives a two-step sign-in ----------------------
def test_mfa_verify_adds_the_member_to_the_apps_device_token(lakewood):
    from apps.accounts import mfa, tokens
    from apps.accounts.models import MfaFactor

    learner = make_member(lakewood, "kiosk-learner")
    learner.set_password("kiosk learner passphrase")
    learner.save()
    admin = make_member(lakewood, "kiosk-admin", Role.TENANT_ADMIN)
    admin.set_password("kiosk admin passphrase")
    admin.save()
    secret = mfa.begin_setup(admin)
    mfa.confirm_setup(admin, mfa.code_at(secret, mfa.current_step()))
    MfaFactor.objects.filter(member=admin).update(last_step=mfa.current_step() - 2)

    def login(email, password, device=""):
        body = {"email": email, "password": password, "tenant": "lakewood", "client": "mobile"}
        return client_for().post("/api/auth/login", {**body, "device": device}, format="json")

    device = login("kiosk-learner@example.com", "kiosk learner passphrase").json()["device"]
    challenge = login("kiosk-admin@example.com", "kiosk admin passphrase", device).json()
    res = client_for().post(
        "/api/auth/mfa/verify",
        {
            "challenge": challenge["challenge"],
            "code": mfa.code_at(secret, mfa.current_step()),
            "client": "mobile",
            "device": device,
        },
        format="json",
    )
    assert res.status_code == 200, res.content
    assert tokens.read_device(res.json()["device"]) == {str(learner.pk), str(admin.pk)}
