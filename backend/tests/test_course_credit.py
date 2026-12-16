"""Course.also_completes: finishing one course completes the courses it covers."""

import pytest

from apps.audit.models import AuditEntry
from apps.learning.models import Course, Enrollment, IssuedCertificate, Lesson, Module
from conftest import client_for, make_member, sign_in

pytestmark = pytest.mark.django_db


def course_with_one_video(tenant, title, **extra):
    course = Course.objects.create(tenant=tenant, title=title, status="published", **extra)
    module = Module.objects.create(tenant=tenant, course=course, title="M", order=1)
    lesson = Lesson.objects.create(
        tenant=tenant,
        module=module,
        title="Watch",
        content_type="video",
        external_url="https://videos.example.com/a.mp4",
    )
    return course, lesson


def test_finishing_the_full_course_completes_the_short_one(lakewood):
    make_member(lakewood, "learner")
    short, short_lesson = course_with_one_video(lakewood, "Lesson 6: HazCom")
    full, full_lesson = course_with_one_video(
        lakewood, "HazCom: Your Right to Know", also_completes=["Lesson 6: HazCom", "Missing"]
    )
    learner = client_for(sign_in("learner"))
    learner.post(f"/api/courses/{full.pk}/enroll")
    done = learner.post(f"/api/lessons/{full_lesson.pk}/complete", {}, format="json").json()
    assert done["completed"] is True

    credited = Enrollment.objects.get(course=short)
    assert credited.completed_at is not None and credited.progress_pct == 100
    assert IssuedCertificate.objects.filter(enrollment=credited).exists()
    assert AuditEntry.objects.filter(action="learning.course.credited").count() == 1
    # The covered course's lessons weren't done, so no lesson XP or completions for them.
    assert not credited.lessons.filter(completed_at__isnull=False).exists()


def test_an_already_finished_course_is_left_alone(lakewood):
    make_member(lakewood, "learner")
    short, short_lesson = course_with_one_video(lakewood, "Short")
    full, full_lesson = course_with_one_video(lakewood, "Full", also_completes=["Short"])
    learner = client_for(sign_in("learner"))
    learner.post(f"/api/courses/{short.pk}/enroll")
    learner.post(f"/api/lessons/{short_lesson.pk}/complete", {}, format="json")
    first = Enrollment.objects.get(course=short).completed_at
    learner.post(f"/api/courses/{full.pk}/enroll")
    learner.post(f"/api/lessons/{full_lesson.pk}/complete", {}, format="json")
    assert Enrollment.objects.get(course=short).completed_at == first
    assert not AuditEntry.objects.filter(action="learning.course.credited").exists()


def test_other_tenants_courses_are_never_credited(lakewood, acme):
    make_member(lakewood, "learner")
    course_with_one_video(acme, "Short")
    full, full_lesson = course_with_one_video(lakewood, "Full", also_completes=["Short"])
    learner = client_for(sign_in("learner"))
    learner.post(f"/api/courses/{full.pk}/enroll")
    learner.post(f"/api/lessons/{full_lesson.pk}/complete", {}, format="json")
    assert Enrollment.objects.filter(course__title="Short").count() == 0


@pytest.mark.parametrize(("state", "enrolled"), [("CA", True), ("", False), ("NV", False)])
def test_a_california_site_gets_the_california_add_on(lakewood, state, enrolled):
    lakewood.site_profile = {"site_state": state} if state else {}
    lakewood.save()
    make_member(lakewood, "learner")
    course_with_one_video(lakewood, "HazCom: California")
    full, full_lesson = course_with_one_video(
        lakewood,
        "HazCom: Your Right to Know",
        follow_ups=[{"course": "HazCom: California", "whenState": "CA"}],
    )
    learner = client_for(sign_in("learner"))
    learner.post(f"/api/courses/{full.pk}/enroll")
    learner.post(f"/api/lessons/{full_lesson.pk}/complete", {}, format="json")
    add_on = Enrollment.objects.filter(course__title="HazCom: California").first()
    assert (add_on is not None) is enrolled
    if add_on:
        # Enrolled with a due date, not completed.
        assert add_on.completed_at is None and add_on.due_at is not None
