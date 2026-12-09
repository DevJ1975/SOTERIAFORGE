from django.urls import path

from .views import (
    AtRiskView,
    CertificateBatchView,
    CertificateView,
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
    path("reports/certificates", CertificateBatchView.as_view(), name="report-certificates"),
    path(
        "reports/certificates/<uuid:enrollment_id>",
        CertificateView.as_view(),
        name="report-certificate",
    ),
    path("platform/analytics", PlatformAnalyticsView.as_view(), name="platform-analytics"),
]
