from django.urls import path

from .views import (
    AtRiskView,
    ClientReportExportView,
    ClientReportView,
    CohortAnalyticsView,
    EnrollmentReportView,
    PlatformAnalyticsView,
)

urlpatterns = [
    path("reports/enrollments", EnrollmentReportView.as_view(), name="report-enrollments"),
    path("reports/analytics", CohortAnalyticsView.as_view(), name="report-analytics"),
    path("reports/at-risk", AtRiskView.as_view(), name="report-at-risk"),
    path("reports/client", ClientReportView.as_view(), name="report-client"),
    path("reports/client/export", ClientReportExportView.as_view(), name="report-client-export"),
    path("platform/analytics", PlatformAnalyticsView.as_view(), name="platform-analytics"),
]
