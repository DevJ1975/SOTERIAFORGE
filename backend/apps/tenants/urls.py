from django.urls import path

from .admin_views import (
    ModuleCatalogView,
    TenantBrandingUpdateView,
    TenantDetailView,
    TenantListView,
)
from .views import TenantBrandingView

urlpatterns = [
    path("tenant/branding", TenantBrandingView.as_view(), name="tenant-branding"),
    path("tenant-modules", ModuleCatalogView.as_view(), name="tenant-modules"),
    path("tenants", TenantListView.as_view(), name="tenants"),
    path("tenants/<str:tenant_id>", TenantDetailView.as_view(), name="tenant"),
    path(
        "tenants/<str:tenant_id>/branding",
        TenantBrandingUpdateView.as_view(),
        name="tenant-branding-update",
    ),
]
