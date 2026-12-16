"""Who can see which content. Every lookup is filtered by the acting tenant (RLS
enforces it again); learners see published courses only."""

from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import APIException, PermissionDenied

from apps.tenants import site_profile

from .models import Course, Enrollment, Lesson, PublishStatus


class Conflict(APIException):
    status_code = 409
    default_detail = "That can't be done in the lesson's current state."


def acting_tenant(request):
    if request.tenant is None:
        raise PermissionDenied("Select a tenant.")
    return request.tenant


def visible_courses(request):
    courses = Course.objects.filter(tenant=acting_tenant(request))
    if not request.user.can_author:
        courses = courses.filter(status=PublishStatus.PUBLISHED)
    return courses


# Courses written for one state's law carry a `region:<state>` tag (California's workplace
# violence course and HazCom add-on). Listed here rather than discovered from the tags so
# the catalog query stays a handful of simple JSON "contains" checks.
REGION_TAGS = ("region:CA",)


def listed_courses(request):
    """The courses to show a member in the catalog and course folders.

    Same as `visible_courses`, except that a learner at a site whose profile names its
    state doesn't see another state's courses (a Nevada plant has no use for California's
    workplace violence course). Authors still see everything, a tenant with no state set
    sees everything, and anyone already enrolled keeps seeing their course: an employer
    with a few California workers assigns it to them through the training matrix.
    """
    courses = visible_courses(request)
    if request.user.can_author:
        return courses
    state = site_profile.state(acting_tenant(request).site_profile)
    if not state:
        return courses
    hidden = [tag for tag in REGION_TAGS if tag != f"region:{state}"]
    if not hidden:
        return courses
    other_region = Q()
    for tag in hidden:
        other_region |= Q(tags__contains=[tag])
    mine = Enrollment.objects.filter(member=request.user).values("course_id")
    return courses.exclude(other_region & ~Q(pk__in=mine))


def get_course(request, course_id) -> Course:
    return get_object_or_404(visible_courses(request), pk=course_id)


def get_lesson(request, lesson_id) -> Lesson:
    lessons = Lesson.objects.select_related("module__course", "quiz").filter(
        tenant=acting_tenant(request)
    )
    if not request.user.can_author:
        lessons = lessons.filter(module__course__status=PublishStatus.PUBLISHED)
    return get_object_or_404(lessons, pk=lesson_id)


def my_enrollment(request, course: Course) -> Enrollment | None:
    enrollment = Enrollment.objects.filter(course=course, member=request.user).first()
    if enrollment is not None:
        # The signed-in member is the learner. Reading them again could fail for a
        # superadmin, whose member row belongs to no tenant and is hidden by row-level
        # security once the request is scoped to the tenant they are visiting.
        enrollment.member = request.user
    return enrollment


def require_enrollment(request, course: Course) -> Enrollment:
    enrollment = my_enrollment(request, course)
    if enrollment is None:
        raise PermissionDenied("Enroll in this course first.")
    return enrollment
