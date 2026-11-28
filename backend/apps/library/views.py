"""The shared course library: superadmins author in the reserved "library" tenant and
copy courses into customer tenants as drafts.

Authoring uses the normal course APIs with `X-Forge-Tenant: library`; these two
endpoints work across tenants, so they read and write under `rls.bypass()`.
"""

from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import TENANT_STAFF, HasTenantRole, IsActiveMember
from apps.audit.models import record
from apps.learning.access import acting_tenant
from apps.learning.models import Course, Lesson
from apps.learning.serializers import CourseSerializer
from apps.tenants import rls
from apps.tenants.library import LIBRARY_TENANT_ID
from apps.tenants.models import Tenant

from .packs import import_pack
from .sharing import copy_course


class SuperadminView(APIView):
    permission_classes = [IsActiveMember]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if not request.user.is_superadmin:
            raise PermissionDenied("Superadmin only.")


class ShareSerializer(serializers.Serializer):
    tenantIds = serializers.ListField(
        child=serializers.CharField(max_length=63), min_length=1, max_length=200
    )


class CreatedCourseSerializer(serializers.Serializer):
    tenantId = serializers.CharField()
    courseId = serializers.UUIDField()


class ShareResultSerializer(serializers.Serializer):
    created = CreatedCourseSerializer(many=True)


class LibraryCourseListView(SuperadminView):
    @extend_schema(responses=CourseSerializer(many=True))
    def get(self, request):
        with rls.bypass():
            courses = list(Course.objects.filter(tenant_id=LIBRARY_TENANT_ID))
        return Response(CourseSerializer(courses, many=True).data)


class LibraryShareView(SuperadminView):
    @extend_schema(request=ShareSerializer, responses={201: ShareResultSerializer})
    def post(self, request, course_id):
        body = ShareSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        tenant_ids = list(dict.fromkeys(body.validated_data["tenantIds"]))
        if LIBRARY_TENANT_ID in tenant_ids:
            raise ValidationError({"tenantIds": ["Pick customer tenants, not the library."]})

        created = []
        with rls.bypass(), transaction.atomic():
            source = get_object_or_404(Course, tenant_id=LIBRARY_TENANT_ID, pk=course_id)
            tenants = {t.id: t for t in Tenant.objects.filter(pk__in=tenant_ids)}
            unknown = [t for t in tenant_ids if t not in tenants]
            if unknown:
                raise ValidationError({"tenantIds": [f"Unknown tenant: {', '.join(unknown)}."]})
            for tenant_id in tenant_ids:
                tenant = tenants[tenant_id]
                copy = copy_course(source, tenant, request.user)
                record(
                    action="library.course.shared",
                    actor=request.user,
                    tenant=tenant,
                    target=copy,
                    sourceCourseId=str(source.pk),
                )
                created.append({"tenantId": tenant_id, "courseId": copy.pk})
        return Response({"created": created}, status=201)


class PackImportSerializer(serializers.Serializer):
    pack = serializers.JSONField()
    auUrl = serializers.URLField(required=False, allow_blank=True)
    dryRun = serializers.BooleanField(default=False)
    publish = serializers.BooleanField(default=False)


class LibraryPackView(SuperadminView):
    """Compile a content pack and upsert it into the library (docs/content-packs.md).

    `dryRun` returns the diff without writing. The response lists every course, module
    and lesson as created, updated or unchanged, and lessons no longer in the pack.
    """

    @extend_schema(request=PackImportSerializer, responses={200: OpenApiTypes.OBJECT})
    def post(self, request):
        body = PackImportSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        with rls.bypass():
            library = get_object_or_404(Tenant, pk=LIBRARY_TENANT_ID)
            report = import_pack(
                data["pack"],
                tenant=library,
                au_url=data.get("auUrl") or getattr(settings, "FORGE_PLAYER_URL", ""),
                actor=request.user,
                publish=data["publish"],
                dry_run=data["dryRun"],
            ).as_json()
            if not data["dryRun"]:
                record(
                    action="library.pack.imported",
                    actor=request.user,
                    tenant=library,
                    target=library,
                    pack=report["pack"],
                    version=report["version"],
                    counts=report["counts"],
                )
        return Response(report)


class LibraryUpdatesView(APIView):
    """Courses in the acting tenant whose library source has moved on (tenant staff).

    Copies are never overwritten: this only says which ones differ, so staff can review
    the library version and share it again.
    """

    permission_classes = [IsActiveMember, HasTenantRole]
    tenant_roles = TENANT_STAFF

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        tenant = acting_tenant(request)
        mine = list(
            Course.objects.filter(tenant=tenant)
            .exclude(content_key="")
            .values("id", "title", "content_key", "content_version")
        )
        with rls.bypass():
            library = {
                c["content_key"]: c
                for c in Course.objects.filter(
                    tenant_id=LIBRARY_TENANT_ID,
                    content_key__in=[c["content_key"] for c in mine],
                ).values("id", "content_key", "content_version")
            }
            library_lessons: dict = {}
            for course_id, key, digest in Lesson.objects.filter(
                tenant_id=LIBRARY_TENANT_ID,
                module__course_id__in=[c["id"] for c in library.values()],
            ).values_list("module__course_id", "content_key", "content_hash"):
                library_lessons.setdefault(course_id, {})[key] = digest
        my_lessons: dict = {}
        for course_id, key, digest in Lesson.objects.filter(
            tenant=tenant, module__course_id__in=[c["id"] for c in mine]
        ).values_list("module__course_id", "content_key", "content_hash"):
            my_lessons.setdefault(course_id, {})[key] = digest
        out = []
        for course in mine:
            source = library.get(course["content_key"])
            if source is None:
                continue
            theirs = library_lessons.get(source["id"], {})
            ours = my_lessons.get(course["id"], {})
            changed = sorted(k for k in set(theirs) & set(ours) if theirs[k] != ours[k])
            added = sorted(set(theirs) - set(ours))
            if changed or added or source["content_version"] != course["content_version"]:
                out.append(
                    {
                        "courseId": str(course["id"]),
                        "title": course["title"],
                        "yourVersion": course["content_version"],
                        "libraryVersion": source["content_version"],
                        "libraryCourseId": str(source["id"]),
                        "changedLessons": changed,
                        "newLessons": added,
                    }
                )
        return Response(out)
