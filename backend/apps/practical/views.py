"""Practical evaluation records, 29 CFR 1910.178(l) (see models.py).

Tenant staff (instructors and tenant admins) record what they watched on the real truck;
the request user is always the evaluator. Learners read only their own records. There is
no update or delete: a correction is a new record that `supersedes` the old one.
"""

import datetime
import uuid

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Member, Role
from apps.accounts.permissions import TENANT_STAFF, IsActiveMember
from apps.audit.models import record
from apps.learning.access import acting_tenant
from apps.learning.models import Course

from .models import RE_EVALUATION_YEARS, OverallResult, PracticalEvaluation, SkillResult, TruckType
from .serializers import ChecklistSerializer, EvaluationCreateSerializer, EvaluationSerializer
from .skills import SKILLS

LIST_LIMIT = 500


class PrivateView(APIView):
    permission_classes = [IsActiveMember]

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "no-store"
        return response


def _is_staff(member: Member) -> bool:
    return member.is_superadmin or member.role in TENANT_STAFF


def _visible(request):
    """Every evaluation in the tenant for staff; only the caller's own for anyone else."""
    evaluations = PracticalEvaluation.objects.filter(tenant=acting_tenant(request)).select_related(
        "operator", "evaluator", "course", "superseded_by"
    )
    if not _is_staff(request.user):
        evaluations = evaluations.filter(operator=request.user)
    return evaluations


def _parse_date(value: str, name: str) -> datetime.date:
    try:
        return datetime.date.fromisoformat(value)
    except ValueError:
        raise ValidationError({name: "Use a date like 2026-11-28."}) from None


class ChecklistView(PrivateView):
    """The nine skills, truck types and result choices the checklist offers."""

    @extend_schema(responses=ChecklistSerializer)
    def get(self, request):
        return Response(
            ChecklistSerializer(
                {
                    "skills": [{"id": i, "name": n} for i, n in SKILLS],
                    "truckTypes": [{"id": v, "label": label} for v, label in TruckType.choices],
                    "results": [{"id": v, "label": label} for v, label in SkillResult.choices],
                    "reEvaluationYears": RE_EVALUATION_YEARS,
                }
            ).data
        )


class EvaluationsView(PrivateView):
    @extend_schema(
        parameters=[
            OpenApiParameter("operator", OpenApiTypes.UUID, description="Staff only."),
            OpenApiParameter("result", OpenApiTypes.STR, enum=OverallResult.values),
            OpenApiParameter(
                "dueBefore",
                OpenApiTypes.DATE,
                description="Next evaluation due on or before this date.",
            ),
        ],
        responses=EvaluationSerializer(many=True),
    )
    def get(self, request):
        evaluations = _visible(request)
        params = request.query_params
        if params.get("operator") and _is_staff(request.user):
            try:
                operator_id = uuid.UUID(params["operator"])
            except ValueError:
                raise ValidationError({"operator": "Not a member id."}) from None
            evaluations = evaluations.filter(operator_id=operator_id)
        if params.get("result"):
            if params["result"] not in OverallResult.values:
                raise ValidationError({"result": "Use pass or needs_practice."})
            evaluations = evaluations.filter(result=params["result"])
        if params.get("dueBefore"):
            due = _parse_date(params["dueBefore"], "dueBefore")
            evaluations = evaluations.filter(next_evaluation_due__lte=due)
        return Response(EvaluationSerializer(evaluations[:LIST_LIMIT], many=True).data)

    @extend_schema(request=EvaluationCreateSerializer, responses={201: EvaluationSerializer})
    def post(self, request):
        member = request.user
        tenant = acting_tenant(request)
        # The evaluator is the request user, so it must be someone of this tenant who
        # trains or evaluates here (not a platform superadmin acting in the tenant).
        if member.role not in TENANT_STAFF or member.tenant_id != tenant.pk:
            raise PermissionDenied("Only the tenant's instructors and admins record evaluations.")
        body = EvaluationCreateSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data

        operator = Member.objects.filter(
            tenant=tenant, pk=data["operatorId"], status=Member.Status.ACTIVE
        ).first()
        if operator is None or operator.role == Role.SUPERADMIN:
            raise ValidationError({"operatorId": "Choose an active member of this tenant."})
        if operator.pk == member.pk:
            raise ValidationError({"operatorId": "You can't record your own evaluation."})

        # A phone in the evening can be a day ahead of the server's UTC date.
        if data["evaluationDate"] > timezone.localdate() + datetime.timedelta(days=1):
            raise ValidationError({"evaluationDate": "The evaluation can't be in the future."})

        course = None
        if data["courseId"]:
            course = Course.objects.filter(tenant=tenant, pk=data["courseId"]).first()
            if course is None:
                raise ValidationError({"courseId": "Choose a course of this tenant."})

        skills = {
            skill["id"]: {"result": skill["result"], "note": skill["note"].strip()}
            for skill in data["skills"]
        }

        with transaction.atomic():
            supersedes = None
            if data["supersedesId"]:
                supersedes = (
                    PracticalEvaluation.objects.select_for_update()
                    .filter(tenant=tenant, pk=data["supersedesId"])
                    .first()
                )
                if supersedes is None:
                    raise ValidationError({"supersedesId": "Not an evaluation of this tenant."})
                if supersedes.operator_id != operator.pk:
                    raise ValidationError(
                        {"supersedesId": "A correction must be for the same operator."}
                    )
                if PracticalEvaluation.objects.filter(supersedes=supersedes).exists():
                    raise ValidationError(
                        {"supersedesId": "That evaluation has already been corrected."}
                    )
            evaluation = PracticalEvaluation.objects.create(
                tenant=tenant,
                operator=operator,
                evaluator=member,
                course=course,
                truck_type=data["truckType"],
                truck_model=data["truckModel"].strip(),
                site=data["site"].strip(),
                training_date=data["trainingDate"],
                evaluation_date=data["evaluationDate"],
                skills=skills,
                notes=data["notes"].strip(),
                supersedes=supersedes,
            )
            record(
                action="practical.evaluation.recorded",
                actor=member,
                tenant=tenant,
                target=evaluation,
                operator=str(operator.pk),
                result=evaluation.result,
                evaluation_date=evaluation.evaluation_date.isoformat(),
                supersedes=str(supersedes.pk) if supersedes else None,
            )
        evaluation = _visible(request).get(pk=evaluation.pk)
        return Response(EvaluationSerializer(evaluation).data, status=201)


class EvaluationView(PrivateView):
    @extend_schema(responses=EvaluationSerializer)
    def get(self, request, evaluation_id):
        return Response(
            EvaluationSerializer(get_object_or_404(_visible(request), pk=evaluation_id)).data
        )
