from django.urls import path

from .views import (
    AnnouncementsView,
    AnnouncementView,
    AppVersionView,
    PlatformAnnouncementsView,
    PushDeviceView,
)

urlpatterns = [
    path("notify/devices", PushDeviceView.as_view(), name="push-devices"),
    path("announcements", AnnouncementsView.as_view(), name="announcements"),
    path("announcements/<uuid:pk>", AnnouncementView.as_view(), name="announcement"),
    path(
        "platform/announcements",
        PlatformAnnouncementsView.as_view(),
        name="platform-announcements",
    ),
    path("app/ios", AppVersionView.as_view(), name="app-version-ios"),
]
