from django.urls import path

from .views import LibraryCourseListView, LibraryPackView, LibraryShareView, LibraryUpdatesView

urlpatterns = [
    path("library/courses", LibraryCourseListView.as_view(), name="library-courses"),
    path(
        "library/courses/<uuid:course_id>/share",
        LibraryShareView.as_view(),
        name="library-share",
    ),
    path("library/packs", LibraryPackView.as_view(), name="library-packs"),
    path("library/updates", LibraryUpdatesView.as_view(), name="library-updates"),
]
