"""Course folders for the learner's Courses page (`GET /api/course-folders`).

A folder is a read-only grouping on top of courses (see `CourseFolder` in models.py).
The learner app already loads `/api/courses` and `/api/enrollments/me`; this endpoint
only adds which of those courses sit in which folder, in what order, plus each folder's
preview video. The app does the joining, so progress keeps coming from one place.

Visibility follows the courses themselves: a learner only sees the published courses
in a folder (authors also see drafts, as on `/api/courses`), and a folder with nothing
visible in it is left out rather than shown empty.
"""

from django.db.models import Prefetch, Sum
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.assets.models import Asset, parse_asset_ref

from .access import acting_tenant, visible_courses
from .models import CourseFolder, CourseFolderEntry, Lesson


class CourseFolderEntrySerializer(serializers.Serializer):
    courseId = serializers.UUIDField(source="course_id")
    note = serializers.CharField()
    # Sum of the course's lesson estimates, so a learner can see whether it fits in the
    # time they have before the shift ends (null when no lesson has an estimate).
    minutes = serializers.IntegerField(allow_null=True)


class CourseFolderSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    slug = serializers.CharField()
    title = serializers.CharField()
    summary = serializers.CharField()
    intro = serializers.CharField()
    trailerRef = serializers.CharField(source="trailer_ref")
    # "video" or "image" (an author may use a still instead of a clip), "" without one.
    trailerKind = serializers.SerializerMethodField()
    posterRef = serializers.CharField(source="poster_ref")
    # The folder's courses in teaching order, only those this member can open.
    courses = CourseFolderEntrySerializer(source="visible_entries", many=True)

    def get_trailerKind(self, folder: CourseFolder) -> str:
        content_type = self.context.get("content_types", {}).get(
            str(parse_asset_ref(folder.trailer_ref) or "")
        )
        kind = (content_type or "").split("/", 1)[0]
        return kind if kind in ("image", "video") else ""


def folders_for(request) -> list[CourseFolder]:
    """The acting tenant's folders with only the entries this member may open."""
    tenant = acting_tenant(request)
    visible = set(visible_courses(request).values_list("pk", flat=True))
    folders = list(
        CourseFolder.objects.filter(tenant=tenant).prefetch_related(
            Prefetch("entries", queryset=CourseFolderEntry.objects.order_by("order", "id"))
        )
    )
    # One query for every course's minutes, however many folders and courses there are.
    # Accessible alternatives (a text version of a sim) are an either/or, so not counted.
    minutes = dict(
        Lesson.objects.filter(
            tenant=tenant, module__course__in=visible, alternative_for__isnull=True
        )
        # The optional test-out isn't time the course takes either.
        .exclude(role="test_out")
        .values_list("module__course")
        .annotate(total=Sum("estimated_minutes"))
        .values_list("module__course", "total")
    )
    out = []
    for folder in folders:
        folder.visible_entries = [e for e in folder.entries.all() if e.course_id in visible]
        for entry in folder.visible_entries:
            entry.minutes = minutes.get(entry.course_id) or None
        if folder.visible_entries:
            out.append(folder)
    return out


def trailer_content_types(tenant, folders: list[CourseFolder]) -> dict[str, str]:
    """Content type of each folder's trailer asset, in one query for the whole list."""
    ids = [parse_asset_ref(f.trailer_ref) for f in folders]
    ids = [i for i in ids if i]
    if not ids:
        return {}
    rows = Asset.objects.filter(tenant=tenant, pk__in=ids).values_list("pk", "content_type")
    return {str(pk): content_type for pk, content_type in rows}


class CourseFolderListView(APIView):
    """Any active member of the tenant: the folders on their Courses page."""

    @extend_schema(responses=CourseFolderSerializer(many=True))
    def get(self, request):
        folders = folders_for(request)
        context = {"content_types": trailer_content_types(acting_tenant(request), folders)}
        return Response(CourseFolderSerializer(folders, many=True, context=context).data)
