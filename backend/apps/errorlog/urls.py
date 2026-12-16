from django.urls import path

from .views import ErrorDetailView, ErrorListView, ReportView

urlpatterns = [
    path("errors/report", ReportView.as_view(), name="error-report"),
    path("errors", ErrorListView.as_view(), name="error-list"),
    path("errors/<uuid:pk>", ErrorDetailView.as_view(), name="error-detail"),
]
