from django.urls import path

from .views import PushDeviceView
from .views_announce import PlatformAnnouncementsView, TenantAnnouncementsView, UpdatesView

urlpatterns = [
    path("notify/devices", PushDeviceView.as_view(), name="push-devices"),
    path("notify/announcements", TenantAnnouncementsView.as_view(), name="announcements"),
    path(
        "notify/platform-announcements",
        PlatformAnnouncementsView.as_view(),
        name="platform-announcements",
    ),
    path("notify/updates", UpdatesView.as_view(), name="updates"),
]
