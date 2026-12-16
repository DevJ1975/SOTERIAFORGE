"""Read-only reporting: a tenant's enrollment progress, and cross-tenant platform totals."""

import uuid

from django.db.models import Count, Q, Sum
from django.db.models.functions import Coalesce
from django.http import Http404, HttpResponse
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from apps.accounts.models import Member, Role
from apps.accounts.permissions import TENANT_STAFF, HasTenantRole, IsActiveMember
from apps.audit.models import record
from apps.learning import certificates as issued_certificates
from apps.learning import expiry
from apps.learning.access import acting_tenant
from apps.learning.models import Enrollment
from apps.tenants import rls
from apps.tenants.library import LIBRARY_TENANT_ID
from apps.tenants.models import Tenant

from . import analytics, certificates, client_export, client_report, logo


class EnrollmentRowSerializer(serializers.Serializer):
    memberId = serializers.UUIDField()
    memberName = serializers.CharField()
    email = serializers.EmailField()
    courseId = serializers.UUIDField()
    courseTitle = serializers.CharField()
    progressPct = serializers.IntegerField()
    completedAt = serializers.DateTimeField(allow_null=True)
    dueAt = serializers.DateTimeField(allow_null=True)
    lastActivityAt = serializers.DateTimeField(allow_null=True)
    # Seat time across the course's lessons (heartbeats from the lesson player).
    minutesSpent = serializers.IntegerField()


class EnrollmentReportView(APIView):
    """Every enrollment in the acting tenant, one row per learner and course."""

    permission_classes = [IsActiveMember, HasTenantRole]
    tenant_roles = TENANT_STAFF

    @extend_schema(
        parameters=[OpenApiParameter("courseId", str, required=False)],
        responses=EnrollmentRowSerializer(many=True),
    )
    def get(self, request):
        rows = (
            Enrollment.objects.filter(tenant=acting_tenant(request))
            .select_related("member", "course")
            .annotate(seconds=Coalesce(Sum("lessons__seconds_spent"), 0))
        )
        course_id = request.query_params.get("courseId")
        if course_id:
            try:
                rows = rows.filter(course_id=uuid.UUID(course_id))
            except ValueError:
                rows = rows.none()
        return Response(
            [
                {
                    "memberId": e.member_id,
                    "memberName": e.member.label,
                    "email": e.member.email,
                    "courseId": e.course_id,
                    "courseTitle": e.course.title,
                    "progressPct": e.progress_pct,
                    "completedAt": e.completed_at,
                    "dueAt": e.due_at,
                    "lastActivityAt": e.last_activity_at,
                    "minutesSpent": e.seconds // 60,
                }
                for e in rows.order_by("course__title", "member__display_name", "member__email")
            ]
        )


class AnalyticsTotalsRowSerializer(serializers.Serializer):
    learners = serializers.IntegerField()
    activeLast7Days = serializers.IntegerField()
    enrollments = serializers.IntegerField()
    completions = serializers.IntegerField()
    completionRate = serializers.FloatField()
    averageProgressPct = serializers.IntegerField()
    firstTryPct = serializers.IntegerField(allow_null=True)


class AnalyticsCourseSerializer(serializers.Serializer):
    courseId = serializers.UUIDField()
    title = serializers.CharField()
    enrollments = serializers.IntegerField()
    completions = serializers.IntegerField()
    averageProgressPct = serializers.IntegerField()


class AnalyticsLessonSerializer(serializers.Serializer):
    lessonId = serializers.UUIDField()
    title = serializers.CharField()
    moduleTitle = serializers.CharField()
    completions = serializers.IntegerField()
    enrollments = serializers.IntegerField()
    firstTryPct = serializers.IntegerField(allow_null=True)


class AnalyticsWeekSerializer(serializers.Serializer):
    weekStart = serializers.DateField()
    activeLearners = serializers.IntegerField()
    lessonsCompleted = serializers.IntegerField()


class CohortAnalyticsSerializer(serializers.Serializer):
    generatedAt = serializers.DateTimeField()
    totals = AnalyticsTotalsRowSerializer()
    courses = AnalyticsCourseSerializer(many=True)
    lessons = AnalyticsLessonSerializer(many=True)
    weeks = AnalyticsWeekSerializer(many=True)


class AtRiskRulesSerializer(serializers.Serializer):
    inactiveDays = serializers.IntegerField()
    behindPoints = serializers.IntegerField()
    firstTryPct = serializers.IntegerField()
    missedSessions = serializers.IntegerField()


class AtRiskLearnerSerializer(serializers.Serializer):
    memberId = serializers.UUIDField()
    memberName = serializers.CharField()
    email = serializers.EmailField()
    cohortName = serializers.CharField(allow_null=True)
    crewName = serializers.CharField(allow_null=True)
    progressPct = serializers.IntegerField()
    lastActivityAt = serializers.DateTimeField(allow_null=True)
    firstTryPct = serializers.IntegerField(allow_null=True)
    sessionsMissed = serializers.IntegerField()
    reasons = serializers.ListField(
        child=serializers.ChoiceField(
            choices=["inactive", "overdue", "behind", "low_scores", "missed_sessions"]
        )
    )


class AtRiskSerializer(serializers.Serializer):
    generatedAt = serializers.DateTimeField()
    rules = AtRiskRulesSerializer()
    learners = AtRiskLearnerSerializer(many=True)


SCOPE_PARAMETERS = [
    OpenApiParameter("courseId", str, required=False),
    OpenApiParameter("cohortId", str, required=False),
]


class CohortAnalyticsView(APIView):
    """Progress, first-try accuracy and weekly activity for the learners staff teach."""

    permission_classes = [IsActiveMember, HasTenantRole]
    tenant_roles = TENANT_STAFF

    @extend_schema(parameters=SCOPE_PARAMETERS, responses=CohortAnalyticsSerializer)
    def get(self, request):
        data = analytics.analytics(analytics.Scope(request, acting_tenant(request)))
        return Response(CohortAnalyticsSerializer(data).data)


class AtRiskView(APIView):
    """Learners who match a plain at-risk rule, with the rules that matched."""

    permission_classes = [IsActiveMember, HasTenantRole]
    tenant_roles = TENANT_STAFF

    @extend_schema(parameters=SCOPE_PARAMETERS, responses=AtRiskSerializer)
    def get(self, request):
        data = analytics.at_risk(analytics.Scope(request, acting_tenant(request)))
        response = Response(AtRiskSerializer(data).data)
        response["Cache-Control"] = "no-store"
        return response


class TenantAnalyticsRowSerializer(serializers.Serializer):
    tenantId = serializers.CharField()
    name = serializers.CharField()
    status = serializers.CharField()
    plan = serializers.CharField()
    members = serializers.IntegerField()
    learners = serializers.IntegerField()
    enrollments = serializers.IntegerField()
    completions = serializers.IntegerField()
    completionRate = serializers.FloatField()


class AnalyticsTotalsSerializer(serializers.Serializer):
    tenants = serializers.IntegerField()
    members = serializers.IntegerField()
    learners = serializers.IntegerField()
    enrollments = serializers.IntegerField()
    completions = serializers.IntegerField()
    completionRate = serializers.FloatField()


class PlatformAnalyticsSerializer(serializers.Serializer):
    totals = AnalyticsTotalsSerializer()
    tenants = TenantAnalyticsRowSerializer(many=True)
    generatedAt = serializers.DateTimeField()


def _rate(completions: int, enrollments: int) -> float:
    """Completion rate as a percentage with one decimal; 0 with no enrollments."""
    return round(100 * completions / enrollments, 1) if enrollments else 0.0


class PlatformAnalyticsView(APIView):
    """Per-tenant member and enrollment counts plus platform totals (superadmin)."""

    permission_classes = [IsActiveMember]

    @extend_schema(responses=PlatformAnalyticsSerializer)
    def get(self, request):
        if not request.user.is_superadmin:
            raise PermissionDenied("Superadmin only.")
        # Counts span every tenant even if the superadmin is acting inside one.
        with rls.bypass():
            members = {
                r["tenant_id"]: r
                for r in Member.objects.filter(tenant__isnull=False)
                .values("tenant_id")
                .annotate(
                    total=Count("id"),
                    learners=Count("id", filter=Q(role=Role.LEARNER)),
                )
            }
            enrollments = {
                r["tenant_id"]: r
                for r in Enrollment.objects.values("tenant_id").annotate(
                    total=Count("id"),
                    completed=Count("id", filter=Q(completed_at__isnull=False)),
                )
            }
            tenants = list(Tenant.objects.exclude(pk=LIBRARY_TENANT_ID))

        rows = []
        for t in tenants:
            m = members.get(t.id, {})
            e = enrollments.get(t.id, {})
            rows.append(
                {
                    "tenantId": t.id,
                    "name": t.name,
                    "status": t.status,
                    "plan": t.plan,
                    "members": m.get("total", 0),
                    "learners": m.get("learners", 0),
                    "enrollments": e.get("total", 0),
                    "completions": e.get("completed", 0),
                    "completionRate": _rate(e.get("completed", 0), e.get("total", 0)),
                }
            )
        # Sales demo tenants (manage.py seed_showcase) are listed but not counted.
        counted = [r for r in rows if r["plan"] != "demo"]
        totals = {
            key: sum(r[key] for r in counted)
            for key in ("members", "learners", "enrollments", "completions")
        }
        return Response(
            {
                "totals": {
                    "tenants": len(counted),
                    **totals,
                    "completionRate": _rate(totals["completions"], totals["enrollments"]),
                },
                "tenants": rows,
                "generatedAt": timezone.now(),
            }
        )


# --- client compliance & competency report -------------------------------------------


class _Counts(serializers.Serializer):
    assigned = serializers.IntegerField()
    completed = serializers.IntegerField()
    completedOnTime = serializers.IntegerField()
    overdue = serializers.IntegerField()
    dueSoon = serializers.IntegerField()
    completionRate = serializers.FloatField()
    complianceRate = serializers.FloatField()


class ClientSummarySerializer(_Counts):
    learners = serializers.IntegerField()
    compliantLearners = serializers.IntegerField()
    averageQuizScore = serializers.IntegerField(allow_null=True)
    firstAttemptPassRate = serializers.FloatField(allow_null=True)
    knowledgeCheckFirstTryPct = serializers.IntegerField(allow_null=True)
    simulatorAverageScore = serializers.IntegerField(allow_null=True)
    practicalCurrentRate = serializers.FloatField(allow_null=True)


class ClientCourseSerializer(_Counts):
    courseId = serializers.UUIDField()
    title = serializers.CharField()


class ClientCohortSerializer(_Counts):
    cohortId = serializers.UUIDField()
    name = serializers.CharField()
    learners = serializers.IntegerField()


class ClientOverdueSerializer(serializers.Serializer):
    memberId = serializers.UUIDField()
    memberName = serializers.CharField()
    courseTitle = serializers.CharField()
    dueAt = serializers.DateTimeField()
    daysOverdue = serializers.IntegerField()
    progressPct = serializers.IntegerField()


class ClientRegulationSerializer(serializers.Serializer):
    citation = serializers.CharField()
    lessons = serializers.IntegerField()
    learners = serializers.IntegerField()
    covered = serializers.IntegerField()
    coverageRate = serializers.FloatField()


class ClientCertificationSerializer(serializers.Serializer):
    memberId = serializers.UUIDField()
    memberName = serializers.CharField()
    truckType = serializers.CharField()
    site = serializers.CharField(allow_blank=True)
    evaluationDate = serializers.DateField()
    nextEvaluationDue = serializers.DateField()
    status = serializers.ChoiceField(choices=["current", "expiring", "expired", "needs_practice"])


class ClientSkillSerializer(serializers.Serializer):
    skillId = serializers.CharField()
    name = serializers.CharField()
    observed = serializers.IntegerField()
    passRate = serializers.FloatField(allow_null=True)


class ClientPracticalSerializer(serializers.Serializer):
    operators = serializers.IntegerField()
    current = serializers.IntegerField()
    expiring = serializers.IntegerField()
    expired = serializers.IntegerField()
    needsPractice = serializers.IntegerField()
    currentRate = serializers.FloatField()
    certifications = ClientCertificationSerializer(many=True)
    skills = ClientSkillSerializer(many=True)


class _MatrixCounts(serializers.Serializer):
    required = serializers.IntegerField()
    completed = serializers.IntegerField()
    overdue = serializers.IntegerField()
    dueSoon = serializers.IntegerField()
    expiring = serializers.IntegerField()
    expired = serializers.IntegerField()
    completionRate = serializers.FloatField(allow_null=True)
    complianceRate = serializers.FloatField(allow_null=True)


class ClientPositionSerializer(_MatrixCounts):
    positionId = serializers.UUIDField()
    name = serializers.CharField()
    learners = serializers.IntegerField()


class ClientSupervisorSerializer(_MatrixCounts):
    supervisorId = serializers.UUIDField()
    name = serializers.CharField()
    reports = serializers.IntegerField()


class ClientWorkforceSerializer(serializers.Serializer):
    positions = ClientPositionSerializer(many=True)
    supervisors = ClientSupervisorSerializer(many=True)


class ClientComplianceSerializer(serializers.Serializer):
    courses = ClientCourseSerializer(many=True)
    cohorts = ClientCohortSerializer(many=True)
    overdue = ClientOverdueSerializer(many=True)
    overdueTotal = serializers.IntegerField()
    regulations = ClientRegulationSerializer(many=True)
    practical = ClientPracticalSerializer(allow_null=True)
    workforce = ClientWorkforceSerializer(allow_null=True)


class ClientQuizSerializer(serializers.Serializer):
    quizTitle = serializers.CharField()
    learners = serializers.IntegerField()
    attempts = serializers.IntegerField()
    averageBestScore = serializers.IntegerField()
    passRate = serializers.FloatField()
    firstAttemptPassRate = serializers.FloatField()
    averageAttemptsToPass = serializers.FloatField(allow_null=True)


class ClientSimulationSerializer(serializers.Serializer):
    lessonTitle = serializers.CharField()
    runs = serializers.IntegerField()
    learners = serializers.IntegerField()
    averageScore = serializers.IntegerField()
    passRate = serializers.FloatField()


class ClientWeakTopicSerializer(serializers.Serializer):
    lessonTitle = serializers.CharField()
    answers = serializers.IntegerField()
    firstTryPct = serializers.IntegerField()


class ClientLearnerSerializer(serializers.Serializer):
    memberId = serializers.UUIDField()
    memberName = serializers.CharField()
    email = serializers.CharField(allow_blank=True)
    assigned = serializers.IntegerField()
    completed = serializers.IntegerField()
    overdue = serializers.IntegerField()
    dueSoon = serializers.IntegerField()
    status = serializers.ChoiceField(choices=["compliant", "at_risk", "non_compliant"])
    averageQuizScore = serializers.IntegerField(allow_null=True)
    quizzesPassed = serializers.IntegerField()
    quizzesTaken = serializers.IntegerField()
    firstTryPct = serializers.IntegerField(allow_null=True)
    simulatorAverage = serializers.IntegerField(allow_null=True)


class ClientCompetencySerializer(serializers.Serializer):
    quizzes = ClientQuizSerializer(many=True)
    simulations = ClientSimulationSerializer(many=True)
    weakTopics = ClientWeakTopicSerializer(many=True)
    learners = ClientLearnerSerializer(many=True)


class ClientTrendSerializer(serializers.Serializer):
    month = serializers.DateField()
    completions = serializers.IntegerField()
    quizAttempts = serializers.IntegerField()
    averageQuizScore = serializers.IntegerField(allow_null=True)
    firstAttemptPassRate = serializers.FloatField(allow_null=True)


class ClientTenantSerializer(serializers.Serializer):
    id = serializers.CharField()
    name = serializers.CharField()


# `from` is a Python keyword, so this serializer is built with type().
ClientPeriodSerializer = type(
    "ClientPeriodSerializer",
    (serializers.Serializer,),
    {"from": serializers.DateField(), "to": serializers.DateField()},
)


class ClientFiltersSerializer(serializers.Serializer):
    courseId = serializers.UUIDField(allow_null=True)
    cohortId = serializers.UUIDField(allow_null=True)


class ClientRulesSerializer(serializers.Serializer):
    dueSoonDays = serializers.IntegerField()
    expiringDays = serializers.IntegerField()


class ClientReportSerializer(serializers.Serializer):
    generatedAt = serializers.DateTimeField()
    tenant = ClientTenantSerializer()
    period = ClientPeriodSerializer()
    filters = ClientFiltersSerializer()
    rules = ClientRulesSerializer()
    summary = ClientSummarySerializer()
    compliance = ClientComplianceSerializer()
    competency = ClientCompetencySerializer()
    trends = ClientTrendSerializer(many=True)


CLIENT_REPORT_PARAMETERS = [
    *SCOPE_PARAMETERS,
    OpenApiParameter("from", OpenApiTypes.DATE, required=False),
    OpenApiParameter("to", OpenApiTypes.DATE, required=False),
]

EXPORT_FORMATS = {
    "pdf": ("application/pdf", "pdf", client_export.to_pdf),
    "pptx": (
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "pptx",
        client_export.to_pptx,
    ),
    "both": ("application/zip", "zip", client_export.to_zip),
}


def _client_report(request):
    tenant = acting_tenant(request)
    start, end = client_report.period(request)
    return tenant, client_report.build(analytics.Scope(request, tenant), start, end)


class ClientReportView(APIView):
    """A tenant's compliance and competency standing (tenant admins and superadmins)."""

    permission_classes = [IsActiveMember, HasTenantRole]
    tenant_roles = (Role.TENANT_ADMIN,)

    @extend_schema(parameters=CLIENT_REPORT_PARAMETERS, responses=ClientReportSerializer)
    def get(self, request):
        _, data = _client_report(request)
        response = Response(ClientReportSerializer(data).data)
        response["Cache-Control"] = "no-store"
        return response


class ClientReportExportView(APIView):
    """The client report as a PDF, a PowerPoint deck, or both in a zip."""

    permission_classes = [IsActiveMember, HasTenantRole]
    tenant_roles = (Role.TENANT_ADMIN,)

    @extend_schema(
        parameters=[
            *CLIENT_REPORT_PARAMETERS,
            OpenApiParameter("kind", str, enum=list(EXPORT_FORMATS), required=True),
        ],
        responses={(200, "application/octet-stream"): OpenApiTypes.BINARY},
    )
    def get(self, request):
        # Not `format`: DRF reads that as a renderer override.
        kind = request.query_params.get("kind", "")
        if kind not in EXPORT_FORMATS:
            raise ValidationError({"kind": f"Use one of: {', '.join(EXPORT_FORMATS)}."})
        content_type, extension, render = EXPORT_FORMATS[kind]
        tenant, data = _client_report(request)
        body = render(data, tenant, logo.for_tenant(tenant))
        record(
            action="report.client.export",
            actor=request.user,
            tenant=tenant,
            format=kind,
            period={"from": str(data["period"]["from"]), "to": str(data["period"]["to"])},
            courseId=str(data["filters"]["courseId"] or ""),
            cohortId=str(data["filters"]["cohortId"] or ""),
        )
        response = HttpResponse(body, content_type=content_type)
        name = client_export.filename(data, extension)
        response["Content-Disposition"] = f'attachment; filename="{name}"'
        response["Cache-Control"] = "no-store"
        return response


def _pdf(body: bytes, name: str) -> HttpResponse:
    response = HttpResponse(body, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{name}"'
    response["Cache-Control"] = "no-store"
    return response


class CertificateView(APIView):
    """The Certificate of Completion for one finished enrollment, as a PDF.

    Learners get their own; tenant staff and superadmins can get anyone's in the tenant.
    Anything else, including an unfinished course, is a 404.
    """

    permission_classes = [IsActiveMember]

    @extend_schema(
        operation_id="reports_certificate_retrieve",
        responses={(200, "application/pdf"): OpenApiTypes.BINARY},
    )
    def get(self, request, enrollment_id):
        tenant = acting_tenant(request)
        enrollment = (
            Enrollment.objects.select_related("member", "course")
            .filter(tenant=tenant, pk=enrollment_id, completed_at__isnull=False)
            .first()
        )
        member = request.user
        staff = member.is_superadmin or member.role in TENANT_STAFF
        if enrollment is None or (enrollment.member_id != member.pk and not staff):
            raise Http404
        body = certificates.render(tenant, [enrollment], logo.for_tenant(tenant))
        record(action="certificate.download", actor=member, tenant=tenant, target=enrollment)
        return _pdf(body, certificates.filename(tenant, [enrollment]))


class CertificateBatchView(APIView):
    """Every certificate earned in a period (optionally one course), one page each."""

    permission_classes = [IsActiveMember, HasTenantRole]
    tenant_roles = TENANT_STAFF

    @extend_schema(
        operation_id="reports_certificates_batch",
        parameters=[
            OpenApiParameter("courseId", OpenApiTypes.UUID, required=False),
            OpenApiParameter("from", OpenApiTypes.DATE, required=False),
            OpenApiParameter("to", OpenApiTypes.DATE, required=False),
        ],
        responses={(200, "application/pdf"): OpenApiTypes.BINARY},
    )
    def get(self, request):
        tenant = acting_tenant(request)
        start, end = client_report.period(request)
        rows = Enrollment.objects.filter(
            tenant=tenant,
            completed_at__date__gte=start,
            completed_at__date__lte=end,
        ).select_related("member", "course")
        course_id = request.query_params.get("courseId")
        if course_id:
            try:
                rows = rows.filter(course_id=uuid.UUID(course_id))
            except ValueError:
                raise ValidationError({"courseId": "Not a valid id."}) from None
        rows = list(
            rows.order_by("course__title", "member__display_name", "member__email")[
                : certificates.MAX_BATCH + 1
            ]
        )
        if not rows:
            raise ValidationError({"detail": "No completed courses in this period."})
        if len(rows) > certificates.MAX_BATCH:
            raise ValidationError(
                {"detail": f"More than {certificates.MAX_BATCH} certificates; narrow the dates."}
            )
        body = certificates.render(tenant, rows, logo.for_tenant(tenant))
        record(
            action="certificate.export",
            actor=request.user,
            tenant=tenant,
            count=len(rows),
            period={"from": str(start), "to": str(end)},
            courseId=course_id or "",
        )
        return _pdf(body, certificates.filename(tenant, rows))


# --- certificate checks and expiry ------------------------------------------------
class PublicVerifyThrottle(AnonRateThrottle):
    scope = "public_verify"


class CertificateCheckSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["current", "expired", "revoked", "renewed"])
    code = serializers.CharField()
    recipient = serializers.CharField()
    course = serializers.CharField()
    # The course version the learner finished ("" for courses without one).
    courseVersion = serializers.CharField(allow_blank=True)
    issuer = serializers.CharField()
    completedOn = serializers.DateField()
    expiresOn = serializers.DateField(allow_null=True)
    renewedUntil = serializers.DateField(allow_null=True)


class PublicCertificateCheckView(APIView):
    """Anyone with a certificate's code (from its QR code) can see whether it is real and
    current: the learner's name, the course, the issuer and the dates. Nothing else."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [PublicVerifyThrottle]

    @extend_schema(operation_id="public_certificate_check", responses=CertificateCheckSerializer)
    def get(self, request, code):
        found = issued_certificates.check(code)
        if found is None:
            raise Http404
        cert = found.certificate
        response = Response(
            {
                "status": found.status,
                "code": issued_certificates.display_code(cert.code),
                "recipient": cert.recipient,
                "course": cert.course_title,
                "courseVersion": cert.course_version,
                "issuer": found.issuer,
                "completedOn": timezone.localtime(cert.completed_at).date(),
                "expiresOn": cert.expires_on,
                "renewedUntil": found.renewed_until,
            }
        )
        response["Cache-Control"] = "no-store"
        response["X-Robots-Tag"] = "noindex"
        return response


class ExpiringCertificateSerializer(serializers.Serializer):
    code = serializers.CharField()
    enrollmentId = serializers.UUIDField()
    memberId = serializers.UUIDField()
    recipient = serializers.CharField()
    course = serializers.CharField()
    completedOn = serializers.DateField()
    expiresOn = serializers.DateField()
    daysLeft = serializers.IntegerField()
    verifyUrl = serializers.CharField()


class ExpiringCertificatesView(APIView):
    """Certificates expiring within `days` (default 90, max 730) or already expired."""

    permission_classes = [IsActiveMember, HasTenantRole]
    tenant_roles = TENANT_STAFF

    @extend_schema(
        operation_id="reports_certificates_expiring",
        parameters=[OpenApiParameter("days", OpenApiTypes.INT, required=False)],
        responses=ExpiringCertificateSerializer(many=True),
    )
    def get(self, request):
        tenant = acting_tenant(request)
        try:
            days = int(request.query_params.get("days", 90))
        except ValueError:
            raise ValidationError({"days": "A whole number of days."}) from None
        days = max(0, min(days, 730))
        today = timezone.localdate()
        rows = expiry.expiring(tenant, today, days)
        return Response(
            [
                {
                    "code": issued_certificates.display_code(c.code),
                    "enrollmentId": c.enrollment_id,
                    "memberId": c.enrollment.member_id,
                    "recipient": c.recipient,
                    "course": c.course_title,
                    "completedOn": timezone.localtime(c.completed_at).date(),
                    "expiresOn": c.expires_on,
                    "daysLeft": (c.expires_on - today).days,
                    "verifyUrl": issued_certificates.verify_url(c.code),
                }
                for c in rows
            ]
        )
