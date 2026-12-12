"""Training matrix API (module `training_matrix`), under /api/workforce/.

Tenant staff can read; tenant admins change positions, requirements, employees
and reminder settings. Every query is scoped to the acting tenant (and RLS backs it).
"""

from datetime import date, timedelta

from django.db import transaction
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Member, Role
from apps.accounts.permissions import TENANT_STAFF, HasTenantRole, IsActiveMember
from apps.audit.models import record
from apps.learning.access import Conflict
from apps.learning.models import Course, PublishStatus

from . import services, templates
from .models import (
    EmployeeProfile,
    MatrixSettings,
    NoticeRoute,
    NotifyPolicy,
    PendingRequirement,
    Position,
    PositionAssignment,
    PositionRequirement,
    TrainingAssignment,
)


class StaffView(APIView):
    """Reads for tenant staff; writes for tenant admins."""

    permission_classes = [IsActiveMember, HasTenantRole]

    @property
    def tenant_roles(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return TENANT_STAFF
        return (Role.TENANT_ADMIN,)


# ---------------------------------------------------------------- serializers


class PositionSerializer(serializers.ModelSerializer):
    holders = serializers.IntegerField(source="holder_count", read_only=True, default=0)
    templateModule = serializers.CharField(source="template_module", read_only=True)
    templateKey = serializers.CharField(source="template_key", read_only=True)
    templateVersion = serializers.CharField(source="template_version", read_only=True)

    class Meta:
        model = Position
        fields = [
            "id",
            "name",
            "code",
            "description",
            "active",
            "kind",
            "holders",
            "templateModule",
            "templateKey",
            "templateVersion",
        ]
        read_only_fields = ["id"]


class RequirementSerializer(serializers.ModelSerializer):
    positionId = serializers.UUIDField(source="position_id", read_only=True)
    courseId = serializers.UUIDField(source="course_id", read_only=True)
    startOffsetDays = serializers.IntegerField(
        source="start_offset_days", min_value=0, max_value=3650, default=0
    )
    dueWithinDays = serializers.IntegerField(
        source="due_within_days", min_value=0, max_value=3650, allow_null=True, default=None
    )
    refresherMonths = serializers.IntegerField(
        source="refresher_months", min_value=1, max_value=120, allow_null=True, default=None
    )

    class Meta:
        model = PositionRequirement
        fields = [
            "positionId",
            "courseId",
            "onboarding",
            "startOffsetDays",
            "dueWithinDays",
            "refresherMonths",
            "cite",
        ]
        extra_kwargs = {"cite": {"required": False, "max_length": 300}}


class MatrixCourseSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    title = serializers.CharField()
    # `draft` only for a course a position requires before it is published.
    status = serializers.CharField(required=False)


class PendingSerializer(serializers.ModelSerializer):
    positionId = serializers.UUIDField(source="position_id", read_only=True)
    courseKey = serializers.CharField(source="course_key", read_only=True)
    dueWithinDays = serializers.IntegerField(source="due_within_days", read_only=True)
    refresherMonths = serializers.IntegerField(source="refresher_months", read_only=True)

    class Meta:
        model = PendingRequirement
        fields = [
            "id",
            "positionId",
            "courseKey",
            "title",
            "reason",
            "cite",
            "note",
            "onboarding",
            "dueWithinDays",
            "refresherMonths",
        ]


class MatrixSerializer(serializers.Serializer):
    positions = PositionSerializer(many=True)
    courses = MatrixCourseSerializer(many=True)
    requirements = RequirementSerializer(many=True)
    pending = PendingSerializer(many=True)


class PositionHoldingSerializer(serializers.Serializer):
    positionId = serializers.UUIDField()
    startsOn = serializers.DateField()


class EmployeeSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()
    email = serializers.CharField(allow_blank=True)
    role = serializers.CharField()
    status = serializers.CharField()
    supervisorId = serializers.UUIDField(allow_null=True)
    hireDate = serializers.DateField(allow_null=True)
    notifyRoute = serializers.ChoiceField(choices=NoticeRoute)
    positions = PositionHoldingSerializer(many=True)


class EmployeeUpdateSerializer(serializers.Serializer):
    supervisorId = serializers.UUIDField(allow_null=True, required=False)
    hireDate = serializers.DateField(allow_null=True, required=False)
    # Where training notices go; `supervisor` for staff without a company email.
    notifyRoute = serializers.ChoiceField(choices=NoticeRoute, required=False)
    # The full set of positions the employee holds; omitted means unchanged.
    positions = PositionHoldingSerializer(many=True, required=False)


class TrainingSerializer(serializers.Serializer):
    courseId = serializers.UUIDField()
    courseTitle = serializers.CharField()
    positionId = serializers.UUIDField()
    positionName = serializers.CharField()
    onboarding = serializers.BooleanField()
    availableOn = serializers.DateField()
    dueOn = serializers.DateField(allow_null=True)
    expiresOn = serializers.DateField(allow_null=True)
    progressPct = serializers.IntegerField()
    state = serializers.CharField()
    # Which pass through the course (2+ = a refresher retake).
    cycle = serializers.IntegerField()


class SyncResultSerializer(serializers.Serializer):
    enrolled = serializers.IntegerField()
    scheduled = serializers.IntegerField()
    withdrawn = serializers.IntegerField()
    reopened = serializers.IntegerField()


class EmployeeDetailSerializer(serializers.Serializer):
    employee = EmployeeSerializer()
    training = TrainingSerializer(many=True)
    sync = SyncResultSerializer(required=False)


class ComplianceCellSerializer(serializers.Serializer):
    courseId = serializers.UUIDField()
    state = serializers.CharField()
    dueOn = serializers.DateField(allow_null=True)


class ComplianceRowSerializer(serializers.Serializer):
    memberId = serializers.UUIDField()
    name = serializers.CharField()
    positions = serializers.ListField(child=serializers.CharField())
    cells = ComplianceCellSerializer(many=True)


class ComplianceSerializer(serializers.Serializer):
    courses = MatrixCourseSerializer(many=True)
    rows = ComplianceRowSerializer(many=True)
    totals = serializers.DictField(child=serializers.IntegerField())


class TeamItemSerializer(serializers.Serializer):
    courseTitle = serializers.CharField()
    onboarding = serializers.BooleanField()
    state = serializers.CharField()
    availableOn = serializers.DateField()
    dueOn = serializers.DateField(allow_null=True)
    expiresOn = serializers.DateField(allow_null=True)
    progressPct = serializers.IntegerField()


class TeamMemberSerializer(serializers.Serializer):
    memberId = serializers.UUIDField()
    name = serializers.CharField()
    username = serializers.CharField(allow_blank=True)
    positions = serializers.ListField(child=serializers.CharField())
    items = TeamItemSerializer(many=True)


class TeamReportSerializer(serializers.Serializer):
    supervisorId = serializers.UUIDField()
    supervisorName = serializers.CharField()
    organization = serializers.CharField()
    generatedOn = serializers.DateField()
    members = TeamMemberSerializer(many=True)


class MatrixSettingsSerializer(serializers.Serializer):
    notifyEmployee = serializers.BooleanField(source="notify_employee")
    notifySupervisor = serializers.ChoiceField(source="notify_supervisor", choices=NotifyPolicy)
    adminDigest = serializers.BooleanField(source="admin_digest")
    remindDaysBefore = serializers.ListField(
        source="remind_days_before",
        child=serializers.IntegerField(min_value=1, max_value=90),
        max_length=5,
    )


# ---------------------------------------------------------------- helpers


def _position(request, position_id) -> Position:
    return get_object_or_404(Position, pk=position_id, tenant=request.tenant)


def _employee(request, member_id) -> Member:
    return get_object_or_404(
        Member.objects.exclude(role=Role.SUPERADMIN), pk=member_id, tenant=request.tenant
    )


def _employee_json(member: Member, today: date) -> dict:
    profile = EmployeeProfile.objects.filter(member=member).first()
    holdings = PositionAssignment.objects.filter(member=member).exclude(ends_on__lte=today)
    return {
        "id": member.pk,
        "name": member.label,
        "email": member.email,
        "role": member.role,
        "status": member.status,
        "supervisorId": profile.supervisor_id if profile else None,
        "hireDate": profile.hire_date if profile else None,
        "notifyRoute": profile.notify_route if profile else NoticeRoute.AUTO,
        "positions": [{"positionId": h.position_id, "startsOn": h.starts_on} for h in holdings],
    }


def _training_json(member: Member, today: date) -> list[dict]:
    rows = (
        TrainingAssignment.objects.filter(member=member)
        .select_related("course", "enrollment", "position_assignment__position")
        .order_by("-onboarding", "available_on", "course__title")
    )
    return [
        {
            "courseId": t.course_id,
            "courseTitle": t.course.title,
            "positionId": t.position_assignment.position_id,
            "positionName": t.position_assignment.position.name,
            "onboarding": t.onboarding,
            "availableOn": t.available_on,
            "dueOn": t.effective_due_on,
            "expiresOn": services.expires_on(t),
            "progressPct": t.enrollment.progress_pct if t.enrollment else 0,
            "state": services.state_of(t, today),
            "cycle": t.enrollment.cycle if t.enrollment else 1,
        }
        for t in rows
    ]


# ---------------------------------------------------------------- views


def _positions_with_holders(tenant):
    """The tenant's positions, each with how many people hold it today."""
    return Position.objects.filter(tenant=tenant).annotate(
        holder_count=Count(
            "holders__member",
            filter=Q(holders__ends_on__isnull=True) | Q(holders__ends_on__gt=timezone.localdate()),
            distinct=True,
        )
    )


class PositionListView(StaffView):
    @extend_schema(responses=PositionSerializer(many=True))
    def get(self, request):
        return Response(PositionSerializer(_positions_with_holders(request.tenant), many=True).data)

    @extend_schema(request=PositionSerializer, responses={201: PositionSerializer})
    def post(self, request):
        body = PositionSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        name = body.validated_data["name"].strip()
        if Position.objects.filter(tenant=request.tenant, name__iexact=name).exists():
            raise ValidationError({"name": ["A position with this name already exists."]})
        with transaction.atomic():
            position = body.save(tenant=request.tenant, name=name)
            record(
                action="workforce.position.created",
                actor=request.user,
                tenant=request.tenant,
                target=position,
            )
        return Response(PositionSerializer(position).data, status=status.HTTP_201_CREATED)


class PositionDetailView(StaffView):
    @extend_schema(request=PositionSerializer, responses=PositionSerializer)
    def patch(self, request, position_id):
        position = _position(request, position_id)
        body = PositionSerializer(position, data=request.data, partial=True)
        body.is_valid(raise_exception=True)
        name = body.validated_data.get("name", position.name).strip()
        clash = Position.objects.filter(tenant=request.tenant, name__iexact=name).exclude(
            pk=position.pk
        )
        if clash.exists():
            raise ValidationError({"name": ["A position with this name already exists."]})
        was_active = position.active
        with transaction.atomic():
            position = body.save(name=name)
            record(
                action="workforce.position.updated",
                actor=request.user,
                tenant=request.tenant,
                target=position,
            )
            if position.active != was_active:
                services.sync_position(position, actor=request.user)
        return Response(PositionSerializer(position).data)

    @extend_schema(responses={204: None})
    def delete(self, request, position_id):
        position = _position(request, position_id)
        if PositionAssignment.objects.filter(position=position).exists():
            raise Conflict(
                "People hold (or held) this position. Mark it inactive instead of deleting it."
            )
        with transaction.atomic():
            record(
                action="workforce.position.deleted",
                actor=request.user,
                tenant=request.tenant,
                target=position,
                name=position.name,
            )
            position.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MatrixView(StaffView):
    """Positions x published courses, and which cells are required."""

    @extend_schema(responses=MatrixSerializer)
    def get(self, request):
        # Holder counts too: the grid shows "N people" under each position.
        positions = _positions_with_holders(request.tenant)
        reqs = PositionRequirement.objects.filter(tenant=request.tenant)
        # Published courses, plus drafts a position already requires (from a template);
        # their holders are enrolled once the course is published.
        required_ids = reqs.values_list("course_id", flat=True)
        courses = Course.objects.filter(
            Q(status=PublishStatus.PUBLISHED) | Q(pk__in=required_ids), tenant=request.tenant
        ).order_by("title")
        pending = PendingRequirement.objects.filter(tenant=request.tenant).order_by(
            "position__name", "title"
        )
        return Response(
            {
                "positions": PositionSerializer(positions, many=True).data,
                "courses": [{"id": c.pk, "title": c.title, "status": c.status} for c in courses],
                "requirements": RequirementSerializer(reqs, many=True).data,
                "pending": PendingSerializer(pending, many=True).data,
            }
        )


class RequirementView(StaffView):
    """Tick (PUT) or untick (DELETE) one matrix cell. Holders are updated right away."""

    @extend_schema(request=RequirementSerializer, responses=RequirementSerializer)
    def put(self, request, position_id, course_id):
        position = _position(request, position_id)
        course = get_object_or_404(Course, pk=course_id, tenant=request.tenant)
        body = RequirementSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        with transaction.atomic():
            req, created = PositionRequirement.objects.update_or_create(
                position=position,
                course=course,
                defaults={"tenant": request.tenant, **body.validated_data},
            )
            record(
                action="workforce.requirement.set",
                actor=request.user,
                tenant=request.tenant,
                target=position,
                course=str(course.pk),
                created=created,
            )
            services.sync_position(position, actor=request.user)
        return Response(RequirementSerializer(req).data)

    @extend_schema(responses={204: None})
    def delete(self, request, position_id, course_id):
        position = _position(request, position_id)
        with transaction.atomic():
            deleted, _ = PositionRequirement.objects.filter(
                position=position, course_id=course_id
            ).delete()
            if deleted:
                record(
                    action="workforce.requirement.removed",
                    actor=request.user,
                    tenant=request.tenant,
                    target=position,
                    course=str(course_id),
                )
                services.sync_position(position, actor=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class EmployeeListView(StaffView):
    @extend_schema(responses=EmployeeSerializer(many=True))
    def get(self, request):
        today = timezone.localdate()
        members = Member.objects.filter(tenant=request.tenant).exclude(role=Role.SUPERADMIN)
        profiles = {p.member_id: p for p in EmployeeProfile.objects.filter(tenant=request.tenant)}
        holdings: dict = {}
        for h in PositionAssignment.objects.filter(tenant=request.tenant).exclude(
            ends_on__lte=today
        ):
            holdings.setdefault(h.member_id, []).append(
                {"positionId": h.position_id, "startsOn": h.starts_on}
            )
        data = []
        for m in members:
            p = profiles.get(m.pk)
            data.append(
                {
                    "id": m.pk,
                    "name": m.label,
                    "email": m.email,
                    "role": m.role,
                    "status": m.status,
                    "supervisorId": p.supervisor_id if p else None,
                    "hireDate": p.hire_date if p else None,
                    "notifyRoute": p.notify_route if p else NoticeRoute.AUTO,
                    "positions": holdings.get(m.pk, []),
                }
            )
        return Response(EmployeeSerializer(data, many=True).data)


class EmployeeDetailView(StaffView):
    @extend_schema(responses=EmployeeDetailSerializer)
    def get(self, request, member_id):
        member = _employee(request, member_id)
        today = timezone.localdate()
        return Response(
            EmployeeDetailSerializer(
                {
                    "employee": _employee_json(member, today),
                    "training": _training_json(member, today),
                }
            ).data
        )

    @extend_schema(request=EmployeeUpdateSerializer, responses=EmployeeDetailSerializer)
    def put(self, request, member_id):
        """Set supervisor, hire date and positions; training is queued right away."""
        member = _employee(request, member_id)
        body = EmployeeUpdateSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        today = timezone.localdate()

        with transaction.atomic():
            profile, _ = EmployeeProfile.objects.get_or_create(
                member=member, defaults={"tenant": request.tenant}
            )
            if "supervisorId" in data:
                sup_id = data["supervisorId"]
                if sup_id is not None:
                    if str(sup_id) == str(member.pk):
                        raise ValidationError({"supervisorId": ["Pick someone else."]})
                    if not Member.objects.filter(pk=sup_id, tenant=request.tenant).exists():
                        raise ValidationError({"supervisorId": ["Not in this organization."]})
                profile.supervisor_id = sup_id
            if "hireDate" in data:
                profile.hire_date = data["hireDate"]
            if "notifyRoute" in data:
                profile.notify_route = data["notifyRoute"]
            profile.save()

            if "positions" in data:
                self._set_positions(request, member, data["positions"], today)
            record(
                action="workforce.employee.updated",
                actor=request.user,
                tenant=request.tenant,
                target=member,
            )
            result = services.sync_member(member, today=today, actor=request.user)
        return Response(
            EmployeeDetailSerializer(
                {
                    "employee": _employee_json(member, today),
                    "training": _training_json(member, today),
                    "sync": {
                        "enrolled": result.enrolled,
                        "scheduled": result.scheduled,
                        "withdrawn": result.withdrawn,
                        "reopened": result.reopened,
                    },
                }
            ).data
        )

    @staticmethod
    def _set_positions(request, member, holdings, today) -> None:
        wanted = {}
        for h in holdings:
            if h["positionId"] in wanted:
                raise ValidationError({"positions": ["A position is listed twice."]})
            wanted[h["positionId"]] = h["startsOn"]
        found = set(
            Position.objects.filter(tenant=request.tenant, pk__in=wanted).values_list(
                "pk", flat=True
            )
        )
        if found != set(wanted):
            raise ValidationError({"positions": ["Some positions aren't in this organization."]})
        current = {
            pa.position_id: pa
            for pa in PositionAssignment.objects.filter(member=member).exclude(ends_on__lte=today)
        }
        for position_id, pa in current.items():
            if position_id not in wanted:
                # Ended today: history stays, and a future start is simply dropped
                # (after withdrawing anything it already unlocked, the same way).
                if pa.starts_on > today:
                    services.withdraw_all(pa)
                    if pa.training.exists():  # started training stays as history
                        pa.ends_on = today
                        pa.save(update_fields=["ends_on"])
                    else:
                        pa.delete()
                else:
                    pa.ends_on = today
                    pa.save(update_fields=["ends_on"])
            elif pa.starts_on != wanted[position_id]:
                pa.starts_on = wanted[position_id]
                pa.save(update_fields=["starts_on"])
        for position_id, starts_on in wanted.items():
            if position_id not in current:
                PositionAssignment.objects.create(
                    tenant=request.tenant,
                    member=member,
                    position_id=position_id,
                    starts_on=starts_on,
                    assigned_by=request.user,
                )


class ComplianceView(StaffView):
    """Employees x the courses their positions require, with each cell's state."""

    @extend_schema(responses=ComplianceSerializer)
    def get(self, request):
        today = timezone.localdate()
        trainings = (
            TrainingAssignment.objects.filter(tenant=request.tenant)
            .exclude(status=TrainingAssignment.Status.NOT_REQUIRED)
            .filter(member__status=Member.Status.ACTIVE)
            .select_related("course", "enrollment", "member", "position_assignment__position")
        )
        position_id = request.query_params.get("position")
        if position_id:
            trainings = trainings.filter(position_assignment__position_id=position_id)
        supervisor_id = request.query_params.get("supervisor")
        if supervisor_id:
            reports = EmployeeProfile.objects.filter(
                tenant=request.tenant, supervisor_id=supervisor_id
            ).values_list("member_id", flat=True)
            trainings = trainings.filter(member_id__in=reports)

        courses: dict = {}
        rows: dict = {}
        totals: dict[str, int] = {}
        for t in trainings:
            courses[t.course_id] = t.course.title
            row = rows.setdefault(
                t.member_id,
                {"memberId": t.member_id, "name": t.member.label, "positions": set(), "cells": {}},
            )
            row["positions"].add(t.position_assignment.position.name)
            row["cells"].setdefault(t.course_id, []).append(
                (services.state_of(t, today), t.effective_due_on)
            )
        out_rows = []
        for row in sorted(rows.values(), key=lambda r: r["name"].lower()):
            cells = []
            for course_id, entries in row["cells"].items():
                state = services.worst([s for s, _ in entries])
                dues = [d for s, d in entries if d is not None]
                cells.append(
                    {"courseId": course_id, "state": state, "dueOn": min(dues) if dues else None}
                )
                totals[state] = totals.get(state, 0) + 1
            out_rows.append(
                {
                    "memberId": row["memberId"],
                    "name": row["name"],
                    "positions": sorted(row["positions"]),
                    "cells": cells,
                }
            )
        ordered = sorted(courses.items(), key=lambda c: c[1].lower())
        return Response(
            ComplianceSerializer(
                {
                    "courses": [{"id": cid, "title": title} for cid, title in ordered],
                    "rows": out_rows,
                    "totals": totals,
                }
            ).data
        )


class SettingsView(StaffView):
    @extend_schema(responses=MatrixSettingsSerializer)
    def get(self, request):
        found = MatrixSettings.objects.filter(tenant=request.tenant).first()
        rules = found or MatrixSettings(tenant=request.tenant)
        data = MatrixSettingsSerializer(rules).data
        data["remindDaysBefore"] = rules.remind_days()
        return Response(data)

    @extend_schema(request=MatrixSettingsSerializer, responses=MatrixSettingsSerializer)
    def put(self, request):
        body = MatrixSettingsSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        with transaction.atomic():
            rules, _ = MatrixSettings.objects.update_or_create(
                tenant=request.tenant, defaults=body.validated_data
            )
            record(
                action="workforce.settings.updated",
                actor=request.user,
                tenant=request.tenant,
                target=request.tenant,
            )
        data = MatrixSettingsSerializer(rules).data
        data["remindDaysBefore"] = rules.remind_days()
        return Response(data)


# States a supervisor needs to act on (the printable list leaves out finished training).
OPEN_STATES = {
    services.State.OVERDUE,
    services.State.EXPIRED,
    services.State.DUE_SOON,
    services.State.EXPIRING,
    services.State.NOT_STARTED,
    services.State.IN_PROGRESS,
    services.State.SCHEDULED,
}


def team_report(tenant, supervisor: Member, *, include_done: bool = False) -> dict:
    """A supervisor's direct reports and the training each still has to do (printable)."""
    today = timezone.localdate()
    report_ids = EmployeeProfile.objects.filter(tenant=tenant, supervisor=supervisor).values_list(
        "member_id", flat=True
    )
    members = Member.objects.filter(
        pk__in=report_ids, tenant=tenant, status=Member.Status.ACTIVE
    ).order_by("display_name", "email", "username")
    out = []
    for member in members:
        trainings = (
            TrainingAssignment.objects.filter(member=member)
            .exclude(status=TrainingAssignment.Status.NOT_REQUIRED)
            .select_related("course", "enrollment", "position_assignment__position")
        )
        positions: set[str] = set()
        by_course: dict = {}
        for t in trainings:
            positions.add(t.position_assignment.position.name)
            state = services.state_of(t, today)
            prev = by_course.get(t.course_id)
            if prev is None or services.SEVERITY.index(state) < services.SEVERITY.index(
                prev["state"]
            ):
                by_course[t.course_id] = {
                    "courseTitle": t.course.title,
                    "onboarding": t.onboarding,
                    "state": state,
                    "availableOn": t.available_on,
                    "dueOn": t.effective_due_on,
                    "expiresOn": services.expires_on(t),
                    "progressPct": t.enrollment.progress_pct if t.enrollment else 0,
                }
        items = [i for i in by_course.values() if include_done or i["state"] in OPEN_STATES]
        items.sort(key=lambda i: (services.SEVERITY.index(i["state"]), i["dueOn"] or date.max))
        if items or include_done:
            out.append(
                {
                    "memberId": member.pk,
                    "name": member.label,
                    "username": member.username,
                    "positions": sorted(positions),
                    "items": items,
                }
            )
    return {
        "supervisorId": supervisor.pk,
        "supervisorName": supervisor.label,
        "organization": tenant.name,
        "generatedOn": today,
        "members": out,
    }


class TeamReportView(StaffView):
    """Admins print any supervisor's list: `?supervisor=<member id>`."""

    @extend_schema(responses=TeamReportSerializer)
    def get(self, request):
        supervisor_id = request.query_params.get("supervisor")
        if not supervisor_id:
            raise ValidationError({"supervisor": ["Pick a supervisor."]})
        supervisor = _employee(request, supervisor_id)
        include_done = request.query_params.get("all") == "1"
        report = team_report(request.tenant, supervisor, include_done=include_done)
        return Response(TeamReportSerializer(report).data)


class MyTeamView(APIView):
    """A supervisor's own printable list of their team's training (any role)."""

    @extend_schema(responses=TeamReportSerializer)
    def get(self, request):
        if request.user.is_superadmin or request.tenant is None:
            raise ValidationError("Open your organization's portal to see your team.")
        include_done = request.query_params.get("all") == "1"
        report = team_report(request.tenant, request.user, include_done=include_done)
        return Response(TeamReportSerializer(report).data)


class RetakeSerializer(serializers.Serializer):
    # Days the employee gets to finish the retake.
    dueWithinDays = serializers.IntegerField(min_value=1, max_value=365, default=30)


class RetakeView(StaffView):
    """Reopen a finished required course now (early refresher, or after an incident).
    The finished pass is kept in the employee's completion history."""

    @extend_schema(request=RetakeSerializer, responses=EmployeeDetailSerializer)
    def post(self, request, member_id, course_id):
        member = _employee(request, member_id)
        body = RetakeSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        training = (
            TrainingAssignment.objects.filter(
                member=member, course_id=course_id, status=TrainingAssignment.Status.ACTIVE
            )
            .select_related("enrollment")
            .first()
        )
        if training is None or training.enrollment is None:
            raise ValidationError({"courseId": ["This isn't required training for them."]})
        today = timezone.localdate()
        due = today + timedelta(days=body.validated_data["dueWithinDays"])
        with transaction.atomic():
            if not services.reopen_for_refresher(
                training, due_on=due, actor=request.user, reason="manual"
            ):
                raise Conflict("They haven't finished this course yet.")
            record(
                action="workforce.training.retake",
                actor=request.user,
                tenant=request.tenant,
                target=member,
                course=str(course_id),
            )
        return Response(
            EmployeeDetailSerializer(
                {
                    "employee": _employee_json(member, today),
                    "training": _training_json(member, today),
                }
            ).data
        )


# ---------------------------------------------------------------- position templates


class TemplateApplySerializer(serializers.Serializer):
    class Choice(serializers.Serializer):
        key = serializers.CharField(max_length=80)
        # Course keys to add; omitted means the template's default courses.
        courses = serializers.ListField(
            child=serializers.CharField(max_length=200), required=False, max_length=200
        )

    positions = Choice(many=True, allow_empty=False, max_length=100)


class PendingLinkSerializer(serializers.Serializer):
    courseId = serializers.UUIDField()


def _module(key: str) -> templates.TrainingModule:
    module = templates.get_module(key)
    if module is None:
        raise Http404("No such training module.")
    return module


class TemplateModuleListView(StaffView):
    """Training modules with position templates (Forge Manufacturing, ...)."""

    @extend_schema(operation_id="workforce_templates_list", responses=OpenApiTypes.OBJECT)
    def get(self, request):
        return Response(
            [templates.summary(request.tenant, m) for m in templates.modules().values()]
        )


class TemplateModuleView(StaffView):
    """One module's templates as they would apply in this tenant (read only)."""

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request, module_key):
        return Response(templates.preview(request.tenant, _module(module_key)))


def _check_choices(module, choices: dict) -> None:
    """Reject unknown position or course keys with a message built from the request."""
    unknown = [k for k in choices if module.position(k) is None]
    if unknown:
        raise ValidationError({"positions": [f"Unknown role blueprint: {', '.join(unknown)}."]})
    for key, course_keys in choices.items():
        spec = module.position(key)
        bad = [k for k in course_keys or [] if spec.requirement(k) is None]
        if bad:
            raise ValidationError(
                {"positions": [f"{spec.name}: not in the blueprint: {', '.join(bad)}."]}
            )


class TemplateApplyView(StaffView):
    """Create (or add to) positions from templates. Never removes anything."""

    @extend_schema(request=TemplateApplySerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request, module_key):
        module = _module(module_key)
        body = TemplateApplySerializer(data=request.data)
        body.is_valid(raise_exception=True)
        choices: dict = {}
        for c in body.validated_data["positions"]:
            if c["key"] in choices:
                raise ValidationError({"positions": ["A template is listed twice."]})
            choices[c["key"]] = c.get("courses")
        _check_choices(module, choices)
        try:
            result = templates.apply(request.tenant, module, choices, actor=request.user)
        except templates.TemplateError as exc:
            # The checks above cover what apply() rejects; don't echo exception text.
            raise ValidationError({"positions": ["These choices can't be applied."]}) from exc
        return Response(
            {
                "result": result.as_json(),
                "module": templates.preview(request.tenant, module),
            }
        )


class PendingView(StaffView):
    """Point a pending template requirement at one of the tenant's courses (POST), or
    drop it (DELETE)."""

    def _pending(self, request, pending_id) -> PendingRequirement:
        return get_object_or_404(PendingRequirement, pk=pending_id, tenant=request.tenant)

    @extend_schema(request=PendingLinkSerializer, responses=RequirementSerializer)
    def post(self, request, pending_id):
        pending = self._pending(request, pending_id)
        body = PendingLinkSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        course = get_object_or_404(
            Course, pk=body.validated_data["courseId"], tenant=request.tenant
        )
        req = templates.link_pending(pending, course, actor=request.user)
        return Response(RequirementSerializer(req).data)

    @extend_schema(responses={204: None})
    def delete(self, request, pending_id):
        pending = self._pending(request, pending_id)
        with transaction.atomic():
            record(
                action="workforce.pending.removed",
                actor=request.user,
                tenant=request.tenant,
                target=pending.position,
                courseKey=pending.course_key,
            )
            pending.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
