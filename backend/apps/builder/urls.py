from django.urls import path

from .views import (
    AnswersView,
    DraftView,
    ImmersiveDraftsView,
    LessonBeatsView,
    OpsView,
    PublishedDeckView,
    PublishView,
    SceneKitsView,
    SlideClipsView,
    SlideClipView,
    VersionsView,
    VoicesView,
)

urlpatterns = [
    path("builder/immersive", ImmersiveDraftsView.as_view(), name="builder-immersive"),
    path("builder/kits", SceneKitsView.as_view(), name="builder-kits"),
    path("builder/voices", VoicesView.as_view(), name="builder-voices"),
    path("builder/lessons/<uuid:lesson_id>/deck", DraftView.as_view(), name="builder-draft"),
    path("builder/lessons/<uuid:lesson_id>/beats", LessonBeatsView.as_view(), name="builder-beats"),
    path("builder/lessons/<uuid:lesson_id>/ops", OpsView.as_view(), name="builder-ops"),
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
    path("builder/lessons/<uuid:lesson_id>/clips", SlideClipsView.as_view(), name="builder-clips"),
    path(
        "builder/lessons/<uuid:lesson_id>/clips/<str:slide_id>",
        SlideClipView.as_view(),
        name="builder-clip",
    ),
]
