from django.urls import path

from . import floor_checks, folders, sync, views

urlpatterns = [
    path("sync/batch", sync.SyncBatchView.as_view(), name="sync-batch"),
    path("courses", views.CourseListView.as_view(), name="courses"),
    path("floor-checks", floor_checks.FloorCheckListView.as_view(), name="floor-checks"),
    path(
        "floor-checks/<uuid:lesson_id>",
        floor_checks.FloorCheckSignOffView.as_view(),
        name="floor-check-signoff",
    ),
    path("course-folders", folders.CourseFolderListView.as_view(), name="course-folders"),
    path("courses/offline", views.CoursesOfflineView.as_view(), name="courses-offline"),
    path("courses/<uuid:course_id>", views.CourseDetailView.as_view(), name="course"),
    path(
        "courses/<uuid:course_id>/offline",
        views.CourseOfflineView.as_view(),
        name="course-offline",
    ),
    path(
        "courses/<uuid:course_id>/versions",
        views.CourseVersionsView.as_view(),
        name="course-versions",
    ),
    path(
        "courses/<uuid:course_id>/retrain", views.CourseRetrainView.as_view(), name="course-retrain"
    ),
    path("courses/<uuid:course_id>/modules", views.ModuleCreateView.as_view(), name="modules"),
    path("courses/<uuid:course_id>/enroll", views.EnrollView.as_view(), name="course-enroll"),
    path("courses/<uuid:course_id>/assign", views.AssignView.as_view(), name="course-assign"),
    path("modules/<uuid:module_id>", views.ModuleDetailView.as_view(), name="module"),
    path("modules/<uuid:module_id>/lessons", views.LessonCreateView.as_view(), name="lessons"),
    path("lessons/<uuid:lesson_id>", views.LessonDetailView.as_view(), name="lesson"),
    path(
        "lessons/<uuid:lesson_id>/complete",
        views.LessonCompleteView.as_view(),
        name="lesson-complete",
    ),
    path(
        "lessons/<uuid:lesson_id>/activity",
        views.LessonActivityView.as_view(),
        name="lesson-activity",
    ),
    path("lessons/<uuid:lesson_id>/time", views.LessonSeatTimeView.as_view(), name="lesson-time"),
    path(
        "lessons/<uuid:lesson_id>/runtime", views.LessonRuntimeView.as_view(), name="lesson-runtime"
    ),
    path("enrollments/me", views.MyEnrollmentsView.as_view(), name="my-enrollments"),
]
