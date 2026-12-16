"""Error log API.

- `POST /errors/report`: the web apps report a crash (uncaught error) here.
- `GET /errors`: a tenant admin reads their own tenant's log; a Soteria Forge
  superadmin reads every tenant's (`?tenant=<id>` for one, `?tenant=none` for entries
  with no tenant).
- `GET /errors/<id>`: one entry. The traceback is shown to superadmins only, because it
  names internal code.
"""

from contextlib import nullcontext
from datetime import timedelta

from django.db.models import Count, Q
from django.http import Http404
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.accounts.permissions import IsActiveMember
from apps.tenants import rls
from apps.tenants.models import Tenant

from .capture import record
from .models import ErrorEvent, Source

APPS = {"learner", "admin", "superadmin", "storefront"}
PAGE = 100


class ReportUserThrottle(UserRateThrottle):
    scope = "error_report"
    rate = "60/hour"


class ReportAnonThrottle(AnonRateThrottle):
    scope = "error_report_anon"
    rate = "20/hour"


class ReportSerializer(serializers.Serializer):
    app = serializers.CharField(max_length=20)
    errorType = serializers.CharField(max_length=120, required=False, allow_blank=True)
    message = serializers.CharField(max_length=2000, required=False, allow_blank=True)
    stack = serializers.CharField(max_length=20000, required=False, allow_blank=True)
    path = serializers.CharField(max_length=2000, required=False, allow_blank=True)
    release = serializers.CharField(max_length=60, required=False, allow_blank=True)


def _member(request):
    user = getattr(request, "user", None)
    return user if getattr(user, "is_authenticated", False) and hasattr(user, "role") else None


class ReportView(APIView):
    """A web app reports an uncaught error. Signed-out pages may report too."""

    permission_classes = [AllowAny]
    throttle_classes = [ReportUserThrottle, ReportAnonThrottle]

    @extend_schema(request=ReportSerializer, responses={204: None})
    def post(self, request):
        data = ReportSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        body = data.validated_data
        member = _member(request)
        tenant = getattr(request, "tenant", None) if member else None
        record(
            tenant_id=getattr(tenant, "pk", None),
            source=Source.APP,
            app=body["app"] if body["app"] in APPS else "other",
            path=body.get("path", ""),
            error_type=body.get("errorType") or "Error",
            message=body.get("message", ""),
            detail=body.get("stack", ""),
            member=member,
            request_id=getattr(request, "request_id", ""),
            user_agent=request.META.get("HTTP_USER_AGENT", "")[:256],
            release=body.get("release", ""),
        )
        return Response(status=204)


def _reader(request):
    """Tenant admins and superadmins read the log; nobody else."""
    member = request.user
    if member.is_superadmin:
        return member
    if member.role != Role.TENANT_ADMIN or member.tenant_id is None:
        raise PermissionDenied("Only your organization's admins can read the error log.")
    return member


def _scoped(member, tenant_param: str):
    if member.is_superadmin:
        rows = ErrorEvent.objects.all()
        if tenant_param == "none":
            rows = rows.filter(tenant__isnull=True)
        elif tenant_param:
            rows = rows.filter(tenant_id=tenant_param)
        return rows
    return ErrorEvent.objects.filter(tenant_id=member.tenant_id)


def event_json(event: ErrorEvent, *, with_detail: bool, tenant_names: dict | None = None) -> dict:
    out = {
        "id": str(event.id),
        "occurredAt": event.occurred_at.isoformat(),
        "source": event.source,
        "sourceLabel": Source(event.source).label,
        "app": event.app,
        "statusCode": event.status_code,
        "method": event.method,
        "path": event.path,
        "errorType": event.error_type,
        "message": event.message,
        "member": (
            {"id": str(event.member_id), "name": event.member.label}
            if event.member_id and event.member
            else None
        ),
        "requestId": event.request_id,
        "userAgent": event.user_agent,
        "release": event.release,
        "tenantId": event.tenant_id,
    }
    if tenant_names is not None:
        name, number = tenant_names.get(event.tenant_id, ("", "")) if event.tenant_id else ("", "")
        out["tenantName"] = name
        out["tenantNumber"] = number or ""
    if with_detail:
        out["detail"] = event.detail
    return out


def _tenant_names(member, ids) -> dict | None:
    if not member.is_superadmin:
        return None
    rows = Tenant.objects.filter(pk__in=[i for i in ids if i])
    return {
        pk: (name, number) for pk, name, number in rows.values_list("pk", "name", "identity_number")
    }


class ErrorListView(APIView):
    permission_classes = [IsActiveMember]

    @extend_schema(operation_id="errors_list", responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        member = _reader(request)
        try:
            days = min(max(int(request.query_params.get("days", "7")), 1), 90)
            offset = max(int(request.query_params.get("offset", "0")), 0)
        except ValueError:
            days, offset = 7, 0
        since = timezone.now() - timedelta(days=days)
        source = request.query_params.get("source", "")
        search = request.query_params.get("q", "").strip()[:100]

        # The console always sends a tenant header; the superadmin log is platform-wide.
        with rls.bypass() if member.is_superadmin else nullcontext():
            rows = _scoped(member, request.query_params.get("tenant", "")).filter(
                occurred_at__gte=since
            )
            day_ago = timezone.now() - timedelta(days=1)
            summary = rows.aggregate(
                total=Count("id"),
                server=Count("id", filter=Q(source=Source.SERVER)),
                app=Count("id", filter=Q(source=Source.APP)),
                lastDay=Count("id", filter=Q(occurred_at__gte=day_ago)),
            )
            if source in Source.values:
                rows = rows.filter(source=source)
            if search:
                rows = rows.filter(
                    Q(message__icontains=search)
                    | Q(error_type__icontains=search)
                    | Q(path__icontains=search)
                    | Q(request_id=search)
                )
            count = rows.count()
            page = list(rows.select_related("member")[offset : offset + PAGE])
            names = _tenant_names(member, {e.tenant_id for e in page})
            tenants = (
                [
                    {"id": t.pk, "name": t.name, "number": t.identity_number or ""}
                    for t in Tenant.objects.filter(
                        pk__in=ErrorEvent.objects.filter(occurred_at__gte=since)
                        .exclude(tenant__isnull=True)
                        .values("tenant_id")
                    ).order_by("name")
                ]
                if member.is_superadmin
                else None
            )
        return Response(
            {
                "count": count,
                "days": days,
                "summary": summary,
                "results": [event_json(e, with_detail=False, tenant_names=names) for e in page],
                "tenants": tenants,
                "canSeeDetail": member.is_superadmin,
            }
        )


class ErrorDetailView(APIView):
    permission_classes = [IsActiveMember]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request, pk):
        member = _reader(request)
        with rls.bypass() if member.is_superadmin else nullcontext():
            event = _scoped(member, "").select_related("member").filter(pk=pk).first()
            if event is None:
                raise Http404
            names = _tenant_names(member, {event.tenant_id})
        return Response(event_json(event, with_detail=member.is_superadmin, tenant_names=names))
