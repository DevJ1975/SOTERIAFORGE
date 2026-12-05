"""Reading the audit trail: tenant admins see their tenant's, superadmins any tenant's
or the platform's. CSV export for evidence requests (SOC 2 CC7.2) is itself audited."""

import csv
import json
from datetime import datetime

from django.http import StreamingHttpResponse
from django.utils.dateparse import parse_date, parse_datetime
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import exceptions, serializers
from rest_framework.pagination import CursorPagination
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.accounts.permissions import IsActiveMember

from .models import AuditEntry, as_dict, record

CSV_COLUMNS = [
    "at",
    "action",
    "tenant",
    "actor",
    "targetType",
    "targetId",
    "ip",
    "userAgent",
    "requestId",
    "details",
]
EXPORT_LIMIT = 50_000


class AuditEntrySerializer(serializers.Serializer):
    id = serializers.IntegerField()
    at = serializers.DateTimeField()
    action = serializers.CharField()
    tenant = serializers.CharField(allow_null=True)
    actor = serializers.CharField(allow_null=True)
    actorLabel = serializers.CharField(allow_null=True)  # noqa: N815
    targetType = serializers.CharField()  # noqa: N815
    targetId = serializers.CharField()  # noqa: N815
    details = serializers.DictField()
    ip = serializers.CharField(allow_null=True)
    userAgent = serializers.CharField()  # noqa: N815
    requestId = serializers.CharField()  # noqa: N815


class _Pages(CursorPagination):
    ordering = "-created_at"
    page_size = 50
    max_page_size = 200
    page_size_query_param = "pageSize"


def _when(value: str, *, end: bool = False) -> datetime | None:
    if not value:
        return None
    parsed = parse_datetime(value)
    if parsed is None and (day := parse_date(value)):
        parsed = datetime.combine(day, datetime.max.time() if end else datetime.min.time())
    if parsed is None:
        raise exceptions.ValidationError({"detail": f"Not a date: {value}"})
    return parsed


FILTERS = [
    OpenApiParameter("action", OpenApiTypes.STR, description="Action, or a prefix ending in '.'"),
    OpenApiParameter("actor", OpenApiTypes.UUID),
    OpenApiParameter("target", OpenApiTypes.STR, description="Target id"),
    OpenApiParameter("since", OpenApiTypes.STR, description="ISO date or datetime"),
    OpenApiParameter("until", OpenApiTypes.STR, description="ISO date or datetime"),
]


class _AuditBase(APIView):
    permission_classes = [IsActiveMember]

    def entries(self, request):
        member = request.user
        tenant = request.tenant
        if member.role == Role.SUPERADMIN:
            qs = AuditEntry.objects.all()
            if tenant is not None:
                qs = qs.filter(tenant=tenant)
            elif request.query_params.get("scope") == "platform":
                qs = qs.filter(tenant__isnull=True)
        elif member.role == Role.TENANT_ADMIN and tenant is not None:
            qs = AuditEntry.objects.filter(tenant=tenant)
        else:
            raise exceptions.PermissionDenied("Only admins can read the audit log.")

        params = request.query_params
        if action := params.get("action", "").strip():
            qs = (
                qs.filter(action__startswith=action)
                if action.endswith(".")
                else qs.filter(action=action)
            )
        if actor := params.get("actor", "").strip():
            qs = qs.filter(actor_id=actor)
        if target := params.get("target", "").strip():
            qs = qs.filter(target_id=target)
        if since := _when(params.get("since", "")):
            qs = qs.filter(created_at__gte=since)
        if until := _when(params.get("until", ""), end=True):
            qs = qs.filter(created_at__lte=until)
        return qs.select_related("actor")


# Inside a tenant, row-level security hides platform members (they have no tenant), so a
# superadmin's entries there come back without their member row.
PLATFORM_ACTOR_LABEL = "Platform admin"


def _row(entry: AuditEntry) -> dict:
    data = as_dict(entry)
    if not entry.actor_id:
        data["actorLabel"] = None
    else:
        data["actorLabel"] = entry.actor.label if entry.actor else PLATFORM_ACTOR_LABEL
    return data


class AuditListView(_AuditBase):
    """The audit trail, newest first, a page at a time."""

    @extend_schema(parameters=FILTERS, responses=AuditEntrySerializer(many=True))
    def get(self, request):
        pages = _Pages()
        page = pages.paginate_queryset(self.entries(request), request, view=self)
        return pages.get_paginated_response([_row(e) for e in page])


class _Echo:
    def write(self, value):
        return value


class AuditExportView(_AuditBase):
    """The filtered audit trail as CSV (at most 50,000 rows)."""

    @extend_schema(parameters=FILTERS, responses={(200, "text/csv"): OpenApiTypes.STR})
    def get(self, request):
        entries = list(self.entries(request).order_by("-created_at")[:EXPORT_LIMIT])
        record(
            action="audit.exported",
            actor=request.user,
            tenant=request.tenant,
            rows=len(entries),
            filters=dict(request.query_params.items()),
        )
        writer = csv.writer(_Echo())

        def rows():
            yield writer.writerow(CSV_COLUMNS)
            for entry in entries:
                data = _row(entry)
                data["details"] = json.dumps(entry.details, sort_keys=True, default=str)
                yield writer.writerow(
                    [_csv_safe("" if data[c] is None else str(data[c])) for c in CSV_COLUMNS]
                )

        response = StreamingHttpResponse(rows(), content_type="text/csv")
        scope = request.tenant.pk if request.tenant else "platform"
        response["Content-Disposition"] = f'attachment; filename="audit-{scope}.csv"'
        return response


def _csv_safe(value: str) -> str:
    """Stop spreadsheet apps from running a cell as a formula (CSV injection)."""
    return f"'{value}" if value[:1] in ("=", "+", "-", "@", "\t", "\r") else value
