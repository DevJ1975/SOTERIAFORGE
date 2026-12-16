from django.urls import path

from .admin_views import (
    ModuleCatalogView,
    TenantBrandingUpdateView,
    TenantDetailView,
    TenantListView,
    TenantSiteProfileView,
)
from .invite_views import (
    DemoResetView,
    TenantInviteDetailView,
    TenantInviteLinkView,
    TenantInvitesView,
)
from .views import TenantBrandingView, TenantLookupView

urlpatterns = [
    path("tenant/branding", TenantBrandingView.as_view(), name="tenant-branding"),
    path("tenant/lookup", TenantLookupView.as_view(), name="tenant-lookup"),
    path("tenant-modules", ModuleCatalogView.as_view(), name="tenant-modules"),
    path("tenants", TenantListView.as_view(), name="tenants"),
    path("tenants/<str:tenant_id>", TenantDetailView.as_view(), name="tenant"),
    path(
        "tenants/<str:tenant_id>/branding",
        TenantBrandingUpdateView.as_view(),
        name="tenant-branding-update",
    ),
    path("tenants/<str:tenant_id>/invites", TenantInvitesView.as_view(), name="tenant-invites"),
    path(
        "tenants/<str:tenant_id>/invites/<uuid:member_id>",
        TenantInviteDetailView.as_view(),
        name="tenant-invite",
    ),
    path(
        "tenants/<str:tenant_id>/invites/<uuid:member_id>/link",
        TenantInviteLinkView.as_view(),
        name="tenant-invite-link",
    ),
    path("tenants/<str:tenant_id>/demo-reset", DemoResetView.as_view(), name="tenant-demo-reset"),
    path(
        "tenants/<str:tenant_id>/site-profile",
        TenantSiteProfileView.as_view(),
        name="tenant-site-profile",
    ),
]
