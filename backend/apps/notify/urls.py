from django.urls import path

from .views import PushDeviceView

urlpatterns = [path("notify/devices", PushDeviceView.as_view(), name="push-devices")]
