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
