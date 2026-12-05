from django.urls import path

from . import views

urlpatterns = [
    path("public/leads", views.PublicLeadView.as_view(), name="public-lead"),
]
