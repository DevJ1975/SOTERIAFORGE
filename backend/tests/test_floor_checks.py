"""Supervisor floor checks: the "signoff" lesson type (apps/learning/floor_checks.py)."""

import pytest

from apps.accounts.models import Role
from apps.audit.models import AuditEntry
from apps.learning.models import Course, Enrollment, Lesson, LessonProgress, Module
from conftest import client_for, make_member, sign_in

pytestmark = pytest.mark.django_db

CHECKLIST = [
    {"title": "Finds the SDS for a product they use", "body": "Within 2 minutes."},
    {"title": "Reads the signal word and pictograms on a real label", "body": ""},
    {"title": "Walks to the nearest eyewash", "body": ""},
]


@pytest.fixture
def floor(lakewood):
    teacher = make_member(lakewood, "teacher", Role.INSTRUCTOR)
    make_member(lakewood, "learner")
    course = Course.objects.create(
        tenant=lakewood, title="HazCom", status="published", created_by=teacher
    )
    module = Module.objects.create(tenant=lakewood, course=course, title="Floor", order=1)
    video = Lesson.objects.create(
        tenant=lakewood,
        module=module,
        title="Intro",
        content_type="video",
        external_url="https://videos.example.com/a.mp4",
        order=1,
    )
    check = Lesson.objects.create(
        tenant=lakewood,
        module=module,
        title="Supervisor floor check",
        content_type="signoff",
        key_points=CHECKLIST,
        order=2,
    )
    return course, video, check


def as_(uid):
    return client_for(sign_in(uid))


def test_learner_cannot_complete_a_floor_check_themselves(floor):
    course, _, check = floor
    learner = as_("learner")
    assert learner.post(f"/api/courses/{course.pk}/enroll").status_code in (200, 201)
    res = learner.post(f"/api/lessons/{check.pk}/complete", {}, format="json")
    assert res.status_code == 409
    assert "supervisor" in res.json()["detail"]
    # Nor can they see or use the supervisor's screens.
    assert learner.get("/api/floor-checks").status_code == 403
    assert learner.post(f"/api/floor-checks/{check.pk}", {}, format="json").status_code == 403


def test_supervisor_signs_off_and_the_course_completes(floor):
    course, video, check = floor
    learner = as_("learner")
    learner.post(f"/api/courses/{course.pk}/enroll")
    learner.post(f"/api/lessons/{video.pk}/complete", {}, format="json")

    teacher = as_("teacher")
    pending = teacher.get("/api/floor-checks").json()
    assert [(r["lessonTitle"], r["memberName"]) for r in pending] == [
        ("Supervisor floor check", pending[0]["memberName"])
    ]
    assert [c["title"] for c in pending[0]["checklist"]] == [c["title"] for c in CHECKLIST]
    member_id = pending[0]["memberId"]

    # Every item has to be ticked.
    partial = teacher.post(
        f"/api/floor-checks/{check.pk}",
        {"memberId": member_id, "checks": [True, False, True]},
        format="json",
    )
    assert partial.status_code == 400

    done = teacher.post(
        f"/api/floor-checks/{check.pk}",
        {"memberId": member_id, "checks": [True, True, True], "note": " Good job "},
        format="json",
    )
    assert done.status_code == 201, done.json()
    assert done.json()["completed"] is True
    assert done.json()["signoff"]["note"] == "Good job"

    enrollment = Enrollment.objects.get(course=course, member_id=member_id)
    assert enrollment.completed_at is not None
    progress = LessonProgress.objects.get(enrollment=enrollment, lesson=check)
    assert progress.runtime["signoff"]["checked"] == [c["title"] for c in CHECKLIST]
    entry = AuditEntry.objects.get(action="learning.lesson.signed_off")
    assert str(entry.actor_id) != member_id

    # The learner sees who signed it and when, on their lesson page.
    page = learner.get(f"/api/lessons/{check.pk}").json()
    assert page["progress"]["runtime"]["signoff"]["note"] == "Good job"

    # It moves from pending to done, and can't be signed twice.
    assert teacher.get("/api/floor-checks").json() == []
    assert len(teacher.get("/api/floor-checks?status=done").json()) == 1
    again = teacher.post(
        f"/api/floor-checks/{check.pk}",
        {"memberId": member_id, "checks": [True, True, True]},
        format="json",
    )
    assert again.status_code == 409


def test_staff_cannot_sign_off_their_own_floor_check(floor):
    course, _, check = floor
    teacher = as_("teacher")
    teacher.post(f"/api/courses/{course.pk}/enroll")
    me = teacher.get("/api/floor-checks").json()[0]["memberId"]
    res = teacher.post(
        f"/api/floor-checks/{check.pk}",
        {"memberId": me, "checks": [True, True, True]},
        format="json",
    )
    assert res.status_code == 400


def test_offline_queue_cannot_complete_a_floor_check(floor):
    pytest.importorskip("forge_sync")
    import time
    import uuid

    course, _, check = floor
    learner = as_("learner")
    learner.post(f"/api/courses/{course.pk}/enroll")
    item = {
        "id": str(uuid.uuid4()),
        "kind": "completion",
        "lessonId": str(check.pk),
        "recordedAt": int(time.time() * 1000) - 60_000,
        "payload": {},
    }
    res = learner.post("/api/sync/batch", {"items": [item]}, format="json")
    assert res.status_code == 200
    (result,) = res.json()["results"]
    assert (result["status"], result["code"]) == ("reject", "notAllowed")
    assert not LessonProgress.objects.filter(lesson=check, completed_at__isnull=False).exists()


def test_learner_cannot_write_a_fake_signoff_into_runtime(floor):
    course, _, check = floor
    learner = as_("learner")
    learner.post(f"/api/courses/{course.pk}/enroll")
    fake = {"cmi": {"signoff": {"at": "2026-12-16T00:00:00Z", "byName": "Boss", "note": ""}}}
    assert learner.put(f"/api/lessons/{check.pk}/runtime", fake, format="json").status_code == 409
    # Still waiting on the supervisor's list.
    assert len(as_("teacher").get("/api/floor-checks").json()) == 1


def test_a_floor_check_with_no_checklist_cannot_be_signed(floor):
    course, _, check = floor
    check.key_points = []
    check.save()
    as_("learner").post(f"/api/courses/{course.pk}/enroll")
    teacher = as_("teacher")
    row = teacher.get("/api/floor-checks").json()[0]
    res = teacher.post(
        f"/api/floor-checks/{check.pk}", {"memberId": row["memberId"], "checks": []}, format="json"
    )
    assert res.status_code == 409
    assert not LessonProgress.objects.filter(lesson=check, completed_at__isnull=False).exists()


def test_a_refresher_puts_the_floor_check_back_on_the_list(floor):
    from apps.learning.progress import start_new_cycle

    course, video, check = floor
    learner = as_("learner")
    learner.post(f"/api/courses/{course.pk}/enroll")
    learner.post(f"/api/lessons/{video.pk}/complete", {}, format="json")
    teacher = as_("teacher")
    member_id = teacher.get("/api/floor-checks").json()[0]["memberId"]
    teacher.post(
        f"/api/floor-checks/{check.pk}",
        {"memberId": member_id, "checks": [True, True, True]},
        format="json",
    )
    assert teacher.get("/api/floor-checks").json() == []
    start_new_cycle(Enrollment.objects.get(course=course, member_id=member_id))
    assert [r["memberId"] for r in teacher.get("/api/floor-checks").json()] == [member_id]


def test_only_enrolled_members_and_signoff_lessons(floor, lakewood):
    course, video, check = floor
    teacher = as_("teacher")
    stranger = make_member(lakewood, "stranger")
    # Not enrolled: nothing to sign off.
    res = teacher.post(
        f"/api/floor-checks/{check.pk}",
        {"memberId": str(stranger.pk), "checks": [True, True, True]},
        format="json",
    )
    assert res.status_code == 404
    # A video lesson isn't a floor check.
    as_("learner").post(f"/api/courses/{course.pk}/enroll")
    member_id = teacher.get("/api/floor-checks").json()[0]["memberId"]
    res = teacher.post(
        f"/api/floor-checks/{video.pk}",
        {"memberId": member_id, "checks": [True, True, True]},
        format="json",
    )
    assert res.status_code == 404


def test_other_tenants_cannot_see_or_sign(floor, acme):
    course, _, check = floor
    as_("learner").post(f"/api/courses/{course.pk}/enroll")
    make_member(acme, "boss", Role.TENANT_ADMIN)
    boss = as_("boss")
    assert boss.get("/api/floor-checks").json() == []
    res = boss.post(
        f"/api/floor-checks/{check.pk}",
        {"memberId": str(Enrollment.objects.get(course=course).member_id), "checks": [True] * 3},
        format="json",
    )
    assert res.status_code == 404
