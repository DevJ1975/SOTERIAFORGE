from django.urls import path

from .completion_views import (
    CardView,
    CompletionSettingsView,
    CompletionWebhookTestView,
    MyCertificatesView,
    PublicBadgeView,
)
from .views import (
    AtRiskView,
    CertificateBatchView,
    CertificateView,
    ClientReportExportView,
    ClientReportView,
    CohortAnalyticsView,
    EnrollmentReportView,
    ExpiringCertificatesView,
    PlatformAnalyticsView,
    PublicCertificateCheckView,
)

urlpatterns = [
    path("reports/enrollments", EnrollmentReportView.as_view(), name="report-enrollments"),
    path("reports/analytics", CohortAnalyticsView.as_view(), name="report-analytics"),
    path("reports/at-risk", AtRiskView.as_view(), name="report-at-risk"),
    path("reports/client", ClientReportView.as_view(), name="report-client"),
    path("reports/client/export", ClientReportExportView.as_view(), name="report-client-export"),
    path(
        "reports/certificates/expiring",
        ExpiringCertificatesView.as_view(),
        name="report-certificates-expiring",
    ),
    path("reports/my-certificates", MyCertificatesView.as_view(), name="report-my-certificates"),
    path("reports/cards/<uuid:enrollment_id>", CardView.as_view(), name="report-card"),
    path(
        "reports/completion-settings",
        CompletionSettingsView.as_view(),
        name="report-completion-settings",
    ),
    path(
        "reports/completion-settings/test",
        CompletionWebhookTestView.as_view(),
        name="report-completion-webhook-test",
    ),
    path(
        "public/certificates/<str:code>/badge.svg",
        PublicBadgeView.as_view(),
        name="public-certificate-badge",
    ),
    path(
        "public/certificates/<str:code>",
        PublicCertificateCheckView.as_view(),
        name="public-certificate-check",
    ),
    path("reports/certificates", CertificateBatchView.as_view(), name="report-certificates"),
    path(
        "reports/certificates/<uuid:enrollment_id>",
        CertificateView.as_view(),
        name="report-certificate",
    ),
    path("platform/analytics", PlatformAnalyticsView.as_view(), name="platform-analytics"),
]
