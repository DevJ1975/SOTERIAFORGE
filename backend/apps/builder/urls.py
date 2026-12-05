from django.urls import path

from .views import AnswersView, DraftView, PublishedDeckView, PublishView, VersionsView, VoicesView

urlpatterns = [
    path("builder/voices", VoicesView.as_view(), name="builder-voices"),
    path("builder/lessons/<uuid:lesson_id>/deck", DraftView.as_view(), name="builder-draft"),
    path("builder/lessons/<uuid:lesson_id>/publish", PublishView.as_view(), name="builder-publish"),
    path(
        "builder/lessons/<uuid:lesson_id>/versions", VersionsView.as_view(), name="builder-versions"
    ),
    path(
        "builder/lessons/<uuid:lesson_id>/published",
        PublishedDeckView.as_view(),
        name="builder-published",
    ),
    path("builder/lessons/<uuid:lesson_id>/answers", AnswersView.as_view(), name="builder-answers"),
]
