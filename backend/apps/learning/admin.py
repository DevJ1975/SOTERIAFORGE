from django.contrib import admin
from django.utils import timezone

from .models import (
    Course,
    CourseFolder,
    CourseFolderEntry,
    Enrollment,
    IssuedCertificate,
    Lesson,
    Module,
)


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ["title", "tenant", "status", "updated_at"]
    list_filter = ["status", "tenant"]
    search_fields = ["title"]


@admin.register(Module)
class ModuleAdmin(admin.ModelAdmin):
    list_display = ["title", "course", "label", "order"]
    list_filter = ["tenant"]


@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = ["title", "module", "content_type", "order"]
    list_filter = ["tenant", "content_type"]


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ["member", "course", "progress_pct", "completed_at", "last_activity_at"]
    list_filter = ["tenant"]
    readonly_fields = ["progress_pct", "completed_at"]


@admin.register(IssuedCertificate)
class IssuedCertificateAdmin(admin.ModelAdmin):
    """Superadmins can look a certificate up by code and withdraw one issued in error."""

    list_display = ["code", "recipient", "course_title", "completed_at", "expires_on", "revoked_at"]
    list_filter = ["tenant"]
    search_fields = ["code", "recipient", "course_title"]
    readonly_fields = [
        "tenant",
        "enrollment",
        "cycle",
        "code",
        "recipient",
        "course_title",
        "completed_at",
        "expires_on",
        "reminded_days",
        "issued_at",
        "revoked_at",
    ]
    actions = ["revoke"]

    @admin.action(description="Withdraw (revoke) the selected certificates")
    def revoke(self, request, queryset):
        count = queryset.filter(revoked_at__isnull=True).update(revoked_at=timezone.now())
        self.message_user(request, f"{count} certificate(s) withdrawn.")


class CourseFolderEntryInline(admin.TabularInline):
    model = CourseFolderEntry
    extra = 0
    fields = ["course", "order", "note"]


@admin.register(CourseFolder)
class CourseFolderAdmin(admin.ModelAdmin):
    """Folders are loaded by `seed_course_folders`; this is for small fixes by hand."""

    list_display = ["title", "tenant", "slug", "order"]
    list_filter = ["tenant"]
    inlines = [CourseFolderEntryInline]
