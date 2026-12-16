"""Supervisor floor checks: the "signoff" lesson type.

Some training can't be finished on a screen. HazCom, for one, ends with a short check
on the floor: the learner shows their supervisor where the SDSs are, reads a real label,
finds the eyewash and so on. The lesson's key points are that checklist.

The learner can't complete a floor check themselves. A staff member (tenant admin or
instructor) watches, ticks every item, and signs it off here. That sign-off:

- is stored on the learner's LessonProgress.runtime["signoff"] (who, when, what was
  checked, any note), so the learner's lesson page can show it;
- completes the lesson through the normal progress path, so course progress, XP,
  certificates and the completion events all behave as for any other lesson;
- is written to the audit log with the supervisor as the actor.

A sign-off is final: there's no "undo" endpoint, on purpose. If one was made in error,
an admin fixes it the same way as any other wrong completion (and the audit log keeps
the record either way).
"""

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Member
from apps.accounts.permissions import TENANT_STAFF, HasTenantRole, IsActiveMember
from apps.audit.models import record

from .access import Conflict, acting_tenant
from .models import SIGNOFF, Enrollment, Lesson, LessonProgress
from .progress import complete_lesson, lock_enrollment


class StaffOnly:
    permission_classes = [IsActiveMember, HasTenantRole]
    tenant_roles = TENANT_STAFF


def checklist(lesson: Lesson) -> list[dict]:
    """The items to check, from the lesson's key points ({"title", "body"})."""
    items = []
    for point in lesson.key_points or []:
        if isinstance(point, dict) and point.get("title"):
            items.append({"title": str(point["title"]), "body": str(point.get("body", ""))})
    return items


def signer_name(member: Member) -> str:
    # The learner sees this name on their lesson page. Never show them a staff email
    # address: fall back to a role word when the supervisor has no display name.
    return member.display_name or "Your supervisor"


class FloorCheckRowSerializer(serializers.Serializer):
    lessonId = serializers.UUIDField()
    lessonTitle = serializers.CharField()
    courseId = serializers.UUIDField()
    courseTitle = serializers.CharField()
    memberId = serializers.UUIDField()
    memberName = serializers.CharField()
    checklist = serializers.ListField(child=serializers.DictField())
    signoff = serializers.DictField(allow_null=True)


class FloorCheckSignOffSerializer(serializers.Serializer):
    memberId = serializers.UUIDField()
    # One true per checklist item, in order. Every item must be seen to sign off.
    checks = serializers.ListField(child=serializers.BooleanField(), allow_empty=True)
    note = serializers.CharField(max_length=1000, allow_blank=True, required=False, default="")


class FloorCheckListView(StaffOnly, APIView):
    """Everyone enrolled in a course with a floor check, waiting or signed off.

    `?status=pending` (the default) lists the checks still to do; `done` lists the ones
    signed off, newest first; `all` lists both.
    """

    @extend_schema(
        parameters=[OpenApiParameter("status", str, enum=["pending", "done", "all"])],
        responses=FloorCheckRowSerializer(many=True),
    )
    def get(self, request):
        tenant = acting_tenant(request)
        status = request.query_params.get("status", "pending")
        if status not in {"pending", "done", "all"}:
            raise ValidationError({"status": ["Use pending, done or all."]})
        lessons = list(
            Lesson.objects.filter(tenant=tenant, content_type=SIGNOFF).select_related(
                "module__course"
            )
        )
        if not lessons:
            return Response([])
        courses = {lesson.module.course_id for lesson in lessons}
        enrollments = list(
            Enrollment.objects.filter(
                tenant=tenant, course_id__in=courses, member__status=Member.Status.ACTIVE
            ).select_related("member")
        )
        progress = {
            (p.enrollment_id, p.lesson_id): p
            for p in LessonProgress.objects.filter(
                tenant=tenant,
                lesson__in=lessons,
                enrollment__in=enrollments,
            )
        }
        rows = []
        for lesson in lessons:
            course = lesson.module.course
            items = checklist(lesson)
            for enrollment in enrollments:
                if enrollment.course_id != course.pk:
                    continue
                # Done means completed. The runtime record only describes the sign-off;
                # it never decides whether one happened.
                done = progress.get((enrollment.pk, lesson.pk))
                signoff = None
                if done is not None and done.completed_at is not None:
                    signoff = (done.runtime or {}).get("signoff") or {
                        # Completed some other way (an admin fix, an import).
                        "at": done.completed_at.isoformat(),
                        "byName": "",
                        "note": "",
                    }
                if (status == "pending" and signoff) or (status == "done" and not signoff):
                    continue
                rows.append(
                    {
                        "lessonId": lesson.pk,
                        "lessonTitle": lesson.title,
                        "courseId": course.pk,
                        "courseTitle": course.title,
                        "memberId": enrollment.member_id,
                        "memberName": enrollment.member.label,
                        "checklist": items,
                        "signoff": signoff,
                    }
                )
        if status == "done":
            rows.sort(key=lambda r: r["signoff"]["at"], reverse=True)
        else:
            rows.sort(key=lambda r: (r["courseTitle"], r["memberName"].lower()))
        return Response(FloorCheckRowSerializer(rows, many=True).data)


class FloorCheckSignOffView(StaffOnly, APIView):
    """A supervisor signs off one learner's floor check, which completes the lesson."""

    @extend_schema(request=FloorCheckSignOffSerializer, responses={201: None})
    def post(self, request, lesson_id):
        tenant = acting_tenant(request)
        lesson = get_object_or_404(
            Lesson.objects.select_related("module__course"),
            tenant=tenant,
            pk=lesson_id,
            content_type=SIGNOFF,
        )
        body = FloorCheckSignOffSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        member = get_object_or_404(
            Member, pk=data["memberId"], tenant=tenant, status=Member.Status.ACTIVE
        )
        if member.pk == request.user.pk:
            # The point of a floor check is a second pair of eyes.
            raise ValidationError({"memberId": ["Someone else must sign off your floor check."]})
        items = checklist(lesson)
        if not items:
            # Nothing to check means nothing was checked: don't let an empty list pass.
            raise Conflict("This floor check has no checklist yet. Add its key points first.")
        if len(data["checks"]) != len(items) or not all(data["checks"]):
            raise ValidationError({"checks": ["Check every item before signing off."]})
        enrollment = get_object_or_404(
            Enrollment, tenant=tenant, course=lesson.module.course, member=member
        )

        with transaction.atomic():
            enrollment = lock_enrollment(enrollment)
            progress, _ = LessonProgress.objects.get_or_create(
                enrollment=enrollment, lesson=lesson, defaults={"tenant_id": tenant.pk}
            )
            if progress.completed_at is not None:
                raise Conflict("This floor check is already signed off.")
            signoff = {
                "at": timezone.now().isoformat(),
                "byName": signer_name(request.user),
                "byId": str(request.user.pk),
                "checked": [item["title"] for item in items],
                "note": data["note"].strip(),
            }
            progress.runtime = {**(progress.runtime or {}), "signoff": signoff}
            progress.save(update_fields=["runtime", "updated_at"])
            record(
                action="learning.lesson.signed_off",
                actor=request.user,
                tenant=tenant,
                target=lesson,
                enrollment=str(enrollment.pk),
                member=str(member.pk),
                checked=signoff["checked"],
                note=signoff["note"],
            )
            result = complete_lesson(enrollment, lesson)
        # The XP award belongs to the learner's screen, not the supervisor's.
        return Response(
            {"signoff": signoff, "progressPct": result.progress_pct, "completed": result.completed},
            status=201,
        )
