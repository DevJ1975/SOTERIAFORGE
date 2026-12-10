from django.urls import path

from . import scim, sign_in, views

urlpatterns = [
    # Public sign-in flow (before anyone is signed in).
    path("auth/sso/providers", sign_in.ProvidersView.as_view(), name="sso-providers"),
    path("auth/sso/<uuid:provider_id>/start", sign_in.StartView.as_view(), name="sso-start"),
    path("auth/sso/oidc/callback", sign_in.OidcCallbackView.as_view(), name="sso-oidc-callback"),
    path("auth/sso/saml/acs", sign_in.SamlAcsView.as_view(), name="sso-saml-acs"),
    path(
        "auth/sso/saml/<uuid:provider_id>/metadata",
        sign_in.SamlMetadataView.as_view(),
        name="sso-saml-metadata",
    ),
    path("auth/sso/exchange", sign_in.ExchangeView.as_view(), name="sso-exchange"),
    # Tenant admin settings.
    path("identity/settings", views.DirectorySettingsView.as_view(), name="identity-settings"),
    path("identity/providers", views.ProviderListView.as_view(), name="identity-providers"),
    path(
        "identity/providers/<uuid:provider_id>",
        views.ProviderDetailView.as_view(),
        name="identity-provider",
    ),
    path("identity/scim-tokens", views.ScimTokenListView.as_view(), name="identity-scim-tokens"),
    path(
        "identity/scim-tokens/<uuid:token_id>",
        views.ScimTokenDetailView.as_view(),
        name="identity-scim-token",
    ),
    path("identity/import", views.ImportView.as_view(), name="identity-import"),
    path("identity/import/template", views.ImportTemplateView.as_view(), name="identity-template"),
    # SCIM 2.0 for Entra ID / Okta (bearer token per tenant).
    path("scim/v2/Users", scim.UsersView.as_view(), name="scim-users"),
    path("scim/v2/Users/<uuid:user_id>", scim.UserView.as_view(), name="scim-user"),
    path("scim/v2/Groups", scim.GroupsView.as_view(), name="scim-groups"),
    path(
        "scim/v2/ServiceProviderConfig",
        scim.ServiceProviderConfigView.as_view(),
        name="scim-config",
    ),
    path("scim/v2/ResourceTypes", scim.ResourceTypesView.as_view(), name="scim-resource-types"),
    path("scim/v2/Schemas", scim.SchemasView.as_view(), name="scim-schemas"),
]
