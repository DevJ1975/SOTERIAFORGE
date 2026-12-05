"""User access review (SOC 2 CC6.2, CC6.3): who holds staff or admin rights, whether
they still sign in, and whether they use two-step sign-in. Reviewers record a
sign-off in the audit trail, which is the evidence an auditor samples quarterly."""

import csv
import io

from django.db.models import Exists, OuterRef, Subquery
from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import exceptions, serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.models import AuditEntry, record
from apps.tenants import rls

from .models import Member, MfaFactor, Role
from .permissions import IsActiveMember

REVIEWED_ROLES = (Role.SUPERADMIN, Role.TENANT_ADMIN, Role.INSTRUCTOR)
COLUMNS = ["tenant", "email", "username", "name", "role", "status", "mfa", "lastSignIn", "created"]


def review_rows(tenant=None) -> list[dict]:
    """Staff and admin memberships with last sign-in and MFA state.

    `tenant` None means the whole platform (every tenant plus superadmins).
    """
    with rls.bypass():
        members = Member.objects.filter(role__in=REVIEWED_ROLES)
        if tenant is not None:
            members = members.filter(tenant=tenant)
        members = members.annotate(
            last_sign_in=_last_login(),
            mfa_on=Exists(
                MfaFactor.objects.filter(member=OuterRef("pk"), confirmed_at__isnull=False)
            ),
        ).order_by("tenant_id", "role", "email")
        return [
            {
                "id": str(m.pk),
                "tenant": m.tenant_id,
                "email": m.email,
                "username": m.username,
                "name": m.display_name,
                "role": m.role,
                "status": m.status,
                "mfa": m.mfa_on,
                "lastSignIn": m.last_sign_in.isoformat() if m.last_sign_in else None,
                "created": m.created_at.isoformat(),
            }
            for m in members
        ]


def _last_login() -> Subquery:
    return Subquery(
        AuditEntry.objects.filter(action="auth.login", actor=OuterRef("pk"))
        .order_by("-created_at")
        .values("created_at")[:1]
    )


def as_csv(rows: list[dict]) -> str:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(COLUMNS)
    for row in rows:
        writer.writerow(["" if row[c] is None else row[c] for c in COLUMNS])
    return out.getvalue()


class AccessReviewRowSerializer(serializers.Serializer):
    id = serializers.CharField()
    tenant = serializers.CharField(allow_null=True)
    email = serializers.CharField()
    username = serializers.CharField()
    name = serializers.CharField()
    role = serializers.CharField()
    status = serializers.CharField()
    mfa = serializers.BooleanField()
    lastSignIn = serializers.DateTimeField(allow_null=True)  # noqa: N815
    created = serializers.DateTimeField()


class AccessReviewSerializer(serializers.Serializer):
    members = AccessReviewRowSerializer(many=True)
    lastReview = serializers.DictField(allow_null=True)  # noqa: N815


class SignOffSerializer(serializers.Serializer):
    notes = serializers.CharField(required=False, allow_blank=True, max_length=4000)


def _scope(request):
    member = request.user
    if member.role == Role.SUPERADMIN:
        return request.tenant  # None: the whole platform
    if member.role == Role.TENANT_ADMIN and request.tenant is not None:
        return request.tenant
    raise exceptions.PermissionDenied("Only admins can review access.")


def _last_review(tenant) -> dict | None:
    query = AuditEntry.objects.filter(action="access_review.completed")
    query = query.filter(tenant=tenant) if tenant is not None else query.filter(tenant__isnull=True)
    with rls.bypass():
        last = query.select_related("actor").order_by("-created_at").first()
    if last is None:
        return None
    return {
        "at": last.created_at.isoformat(),
        "by": last.actor.label if last.actor_id else None,
        "notes": last.details.get("notes", ""),
        "members": last.details.get("members", 0),
    }


class AccessReviewView(APIView):
    """The access list for the acting tenant (or the platform, for superadmins)."""

    permission_classes = [IsActiveMember]

    @extend_schema(responses=AccessReviewSerializer)
    def get(self, request):
        tenant = _scope(request)
        return Response({"members": review_rows(tenant), "lastReview": _last_review(tenant)})


class AccessReviewExportView(APIView):
    permission_classes = [IsActiveMember]

    @extend_schema(responses={(200, "text/csv"): OpenApiTypes.STR})
    def get(self, request):
        tenant = _scope(request)
        response = HttpResponse(as_csv(review_rows(tenant)), content_type="text/csv")
        scope = tenant.pk if tenant else "platform"
        response["Content-Disposition"] = f'attachment; filename="access-review-{scope}.csv"'
        return response


class AccessReviewSignOffView(APIView):
    """Record that the reviewer checked the list and removed what shouldn't be there."""

    permission_classes = [IsActiveMember]

    @extend_schema(request=SignOffSerializer, responses=AccessReviewSerializer)
    def post(self, request):
        tenant = _scope(request)
        body = SignOffSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        rows = review_rows(tenant)
        with rls.bypass():
            record(
                action="access_review.completed",
                actor=request.user,
                tenant=tenant,
                members=len(rows),
                without_mfa=sum(1 for r in rows if not r["mfa"]),
                notes=body.validated_data.get("notes", ""),
                snapshot=[
                    {k: r[k] for k in ("id", "tenant", "email", "role", "status", "mfa")}
                    for r in rows
                ],
            )
        return Response({"members": rows, "lastReview": _last_review(tenant)})
