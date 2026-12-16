from django.urls import path

from .views import EmailLogView, EmailRetryView, EmailTestView, EmailUnsuppressView

urlpatterns = [
    path("platform/email", EmailLogView.as_view(), name="platform-email"),
    path("platform/email/test", EmailTestView.as_view(), name="platform-email-test"),
    path(
        "platform/email/unsuppress", EmailUnsuppressView.as_view(), name="platform-email-unsuppress"
    ),
    path(
        "platform/email/<uuid:email_id>/retry",
        EmailRetryView.as_view(),
        name="platform-email-retry",
    ),
]
