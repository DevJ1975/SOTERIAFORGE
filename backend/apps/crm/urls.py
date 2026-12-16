from django.urls import path

from apps.coach.site_guide import PublicOtisView

from . import views

urlpatterns = [
    path("public/leads", views.PublicLeadView.as_view(), name="public-lead"),
    path("public/otis", PublicOtisView.as_view(), name="public-otis"),
    path(
        "integrations/ghl/payment",
        views.GhlPaymentWebhookView.as_view(),
        name="ghl-payment",
    ),
]
