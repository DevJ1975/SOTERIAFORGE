"""Announcements: news pushed to the apps, from an organization's admins or from Soteria
Forge to everyone, and the Updates feed the apps read them from."""

from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import PermissionDenied, Throttled
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.accounts.permissions import HasTenantRole, IsActiveMember
from apps.audit.models import record as audit
from apps.tenants.rls import bypass

from . import push
from .models import Announcement
from .serializers import (
    AnnouncementInSerializer,
    AnnouncementSerializer,
    SentAnnouncementSerializer,
)

# A push to a whole organization (or everyone) is loud: a mistake can be sent again,
# a runaway script can't send hundreds.
PER_DAY = 20
FEED_SIZE = 50


def _create(request, tenant) -> Announcement:
    body = AnnouncementInSerializer(data=request.data)
    body.is_valid(raise_exception=True)
    since = timezone.now() - timedelta(days=1)
    with bypass():
        recent = Announcement.objects.filter(created_at__gte=since, tenant=tenant).count()
    if recent >= PER_DAY:
        raise Throttled(detail=f"That's {PER_DAY} announcements in a day. Try again tomorrow.")
    with transaction.atomic(), bypass():
        announcement = Announcement.objects.create(
            tenant=tenant, created_by=request.user, **body.validated_data
        )
        push.announce(announcement)
        audit(
            action="notify.announcement.sent",
            actor=request.user,
            tenant=tenant,
            target=announcement,
            title=announcement.title,
            audience=announcement.audience,
            pushed=announcement.pushed,
            scope="tenant" if tenant else "platform",
        )
    return announcement


class TenantAnnouncementsView(APIView):
    """An organization's admins send news to all their members (push + Updates)."""

    permission_classes = [IsActiveMember, HasTenantRole]
    tenant_roles = (Role.TENANT_ADMIN,)

    @extend_schema(responses=SentAnnouncementSerializer(many=True))
    def get(self, request):
        rows = Announcement.objects.filter(tenant=request.tenant).select_related(
            "tenant", "created_by"
        )[:100]
        return Response(SentAnnouncementSerializer(rows, many=True).data)

    @extend_schema(request=AnnouncementInSerializer, responses={201: SentAnnouncementSerializer})
    def post(self, request):
        announcement = _create(request, request.tenant)
        return Response(
            SentAnnouncementSerializer(announcement).data, status=status.HTTP_201_CREATED
        )


class PlatformAnnouncementsView(APIView):
    """Soteria Forge (superadmins) sends news to every member of every organization."""

    permission_classes = [IsActiveMember]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if not request.user.is_superadmin:
            raise PermissionDenied("Superadmin only.")

    @extend_schema(responses=SentAnnouncementSerializer(many=True))
    def get(self, request):
        with bypass():
            rows = list(
                Announcement.objects.filter(tenant__isnull=True).select_related("created_by")[:100]
            )
        return Response(SentAnnouncementSerializer(rows, many=True).data)

    @extend_schema(request=AnnouncementInSerializer, responses={201: SentAnnouncementSerializer})
    def post(self, request):
        announcement = _create(request, None)
        return Response(
            SentAnnouncementSerializer(announcement).data, status=status.HTTP_201_CREATED
        )


class UpdatesView(APIView):
    """What the apps show under Updates: Soteria Forge's news and the member's own
    organization's, newest first."""

    permission_classes = [IsActiveMember]

    @extend_schema(responses=AnnouncementSerializer(many=True))
    def get(self, request):
        tenant = getattr(request, "tenant", None)
        rows = Announcement.objects.filter(tenant__isnull=True)
        if tenant is not None:
            rows = rows | Announcement.objects.filter(tenant=tenant)
        rows = rows.select_related("tenant").order_by("-created_at")[:FEED_SIZE]
        return Response(AnnouncementSerializer(rows, many=True).data)
