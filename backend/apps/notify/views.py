from django.conf import settings
from django.db import transaction
from django.http import Http404
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.accounts.permissions import IsActiveMember
from apps.audit.models import record as audit
from apps.tenants.models import Tenant
from apps.tenants.rls import bypass

from . import announcements
from .models import Announcement, PushDevice
from .serializers import (
    AnnouncementSerializer,
    PlatformAnnouncementSerializer,
    PushDeviceSerializer,
)


class PushDeviceView(APIView):
    """The app registers its push token after sign-in, and drops it on sign-out."""

    permission_classes = [IsActiveMember]

    @extend_schema(request=PushDeviceSerializer, responses={204: None})
    def post(self, request):
        if request.tenant is None:
            raise PermissionDenied("Sign in to a company to get notifications.")
        body = PushDeviceSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        token = data["token"]
        # One install, one member: a shared iPad or tablet moves to whoever signed in last,
        # even from another tenant, so the token is looked up across tenants.
        with bypass():
            PushDevice.objects.update_or_create(
                token=token,
                defaults={
                    "tenant": request.tenant,
                    "member": request.user,
                    "platform": data["platform"],
                    "environment": data["environment"],
                    "bundle_id": data["bundleId"],
                    "disabled_at": None,
                },
            )
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(request=PushDeviceSerializer, responses={204: None})
    def delete(self, request):
        # Apple tokens were stored lower-cased; Android ones exactly as sent.
        token = str(request.data.get("token", ""))
        PushDevice.objects.filter(member=request.user, token__in={token, token.lower()}).update(
            disabled_at=timezone.now()
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


# --- Announcements -------------------------------------------------------------------


def _is_tenant_admin(member) -> bool:
    return member.is_superadmin or member.role == Role.TENANT_ADMIN


class AnnouncementsView(APIView):
    """GET: the signed-in person's messages (their company's and Forge's).
    POST (company admins): send one to people in the company, optionally as a push."""

    permission_classes = [IsActiveMember]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        if request.tenant is None:
            return Response({"announcements": [], "canSend": False})
        member = request.user
        # Admins see every row (to manage them), people see what's meant for them.
        if _is_tenant_admin(member) and request.query_params.get("manage") == "1":
            rows = Announcement.objects.filter(tenant=request.tenant)[:100]
            data = [announcements.json(a, staff=True) for a in rows]
        else:
            data = [
                announcements.json(a) for a in announcements.visible_to(member, request.tenant.pk)
            ]
        return Response({"announcements": data, "canSend": _is_tenant_admin(member)})

    @extend_schema(request=AnnouncementSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        if request.tenant is None or not _is_tenant_admin(request.user):
            raise PermissionDenied("Only your company's admins can send announcements.")
        body = AnnouncementSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        if announcements.sent_today(request.tenant.pk) >= announcements.DAILY_LIMIT:
            limit = announcements.DAILY_LIMIT
            raise ValidationError(
                {
                    "detail": f"Your company has sent {limit} announcements in the last "
                    "day. Try again tomorrow."
                }
            )
        with transaction.atomic():
            row = announcements.send(
                request.tenant,
                title=data["title"],
                body=data["body"],
                link=data["link"],
                audience=data["audience"],
                notify=data["push"],
                sender=request.user,
            )
            audit(
                action="notify.announcement.sent",
                actor=request.user,
                tenant=request.tenant,
                target=row,
                audience=row.audience,
                push=row.sent_push,
                pushed_to=row.pushed_to,
            )
        return Response(announcements.json(row, staff=True), status=status.HTTP_201_CREATED)


class AnnouncementView(APIView):
    """DELETE (company admins): take an announcement down. Pushes already delivered
    stay on phones; the message leaves everyone's Messages."""

    permission_classes = [IsActiveMember]

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        if request.tenant is None or not _is_tenant_admin(request.user):
            raise PermissionDenied("Only your company's admins can remove announcements.")
        row = Announcement.objects.filter(tenant=request.tenant, pk=pk).first()
        if row is None:
            raise Http404
        if row.removed_at is None:
            row.removed_at = timezone.now()
            row.save(update_fields=["removed_at"])
            audit(
                action="notify.announcement.removed",
                actor=request.user,
                tenant=request.tenant,
                target=row,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class PlatformAnnouncementsView(APIView):
    """Soteria Forge to companies (console only).

    GET: recent Forge sends, one line per send. POST: send to every active company,
    or to the ones listed in `tenants`."""

    permission_classes = [IsActiveMember]

    def _check(self, request):
        if not request.user.is_superadmin:
            raise PermissionDenied("Only Soteria Forge staff can message every company.")

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        self._check(request)
        with bypass():
            rows = list(
                Announcement.objects.filter(from_platform=True).order_by("-created_at")[:500]
            )
        sends: dict = {}
        for row in rows:
            entry = sends.setdefault(
                row.batch,
                {
                    **announcements.json(row, staff=True),
                    "batch": str(row.batch),
                    "companies": 0,
                    "pushedTo": 0,
                },
            )
            entry["companies"] += 1
            entry["pushedTo"] += row.pushed_to
        return Response({"sends": list(sends.values())[:50]})

    @extend_schema(request=PlatformAnnouncementSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        self._check(request)
        body = PlatformAnnouncementSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        with bypass():
            tenants = Tenant.objects.filter(status=Tenant.Status.ACTIVE)
            if data["tenants"]:
                tenants = tenants.filter(pk__in=data["tenants"])
            tenants = list(tenants)
        if not tenants:
            raise ValidationError({"tenants": ["No active company matches."]})
        batch, companies, pushes = announcements.send_from_platform(
            tenants,
            sender=request.user,
            title=data["title"],
            body=data["body"],
            link=data["link"],
            audience=data["audience"],
            notify=data["push"],
        )
        audit(
            action="notify.announcement.platform_sent",
            actor=request.user,
            batch=str(batch),
            companies=companies,
            pushed_to=pushes,
            everyone=not data["tenants"],
        )
        return Response(
            {"batch": str(batch), "companies": companies, "pushedTo": pushes},
            status=status.HTTP_201_CREATED,
        )


class AppVersionView(APIView):
    """GET app/ios: what the iPhone/iPad app should tell people about updates.
    Public: the app asks before anyone signs in (an old build may not sign in at all)."""

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        return Response(
            {
                "latestVersion": settings.FORGE_IOS_LATEST_VERSION or None,
                "minimumVersion": settings.FORGE_IOS_MINIMUM_VERSION or None,
                "storeUrl": settings.FORGE_IOS_STORE_URL or None,
                "note": settings.FORGE_IOS_UPDATE_NOTE or None,
            }
        )


class AndroidAppVersionView(APIView):
    """GET app/android: the Android twin of app/ios (same answer shape, so both apps
    share one "update available / update required" screen design)."""

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        return Response(
            {
                "latestVersion": settings.FORGE_ANDROID_LATEST_VERSION or None,
                "minimumVersion": settings.FORGE_ANDROID_MINIMUM_VERSION or None,
                "storeUrl": settings.FORGE_ANDROID_STORE_URL or None,
                "note": settings.FORGE_ANDROID_UPDATE_NOTE or None,
            }
        )
