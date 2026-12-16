from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView
from rest_framework.permissions import BasePermission

from apps.accounts.permissions import IsActiveMember
from apps.accounts.views import healthz
from apps.gamification.verify_page import credential_page


class _IsSuperadmin(BasePermission):
    def has_permission(self, request, view) -> bool:
        return bool(getattr(request.user, "is_superadmin", False))


# The OpenAPI schema maps every endpoint and field in the API. Nothing in the apps
# fetches it (CI and the zod contract test build it with `manage.py spectacular`), so
# on a live server only a signed-in superadmin may read it. Building it also takes a
# couple of seconds of CPU, which we'd rather not hand to anyone who asks.
schema_view = SpectacularAPIView.as_view(permission_classes=[IsActiveMember, _IsSuperadmin])

urlpatterns = [
    path("healthz", healthz),
    # Public, human-readable check for a badge credential (docs/open-badges.md).
    path("credentials/<uuid:award_id>", credential_page, name="credential-page"),
    path("api/schema", schema_view, name="schema"),
    path("api/", include("apps.accounts.urls")),
    path("api/", include("apps.tenants.urls")),
    path("api/engage/", include("apps.engage.urls")),
    path("api/", include("apps.learning.urls")),
    path("api/", include("apps.assessments.urls")),
    path("api/", include("apps.gamification.urls")),
    path("api/", include("apps.games.urls")),
    path("api/", include("apps.builder.urls")),
    path("api/", include("apps.reports.urls")),
    path("api/", include("apps.library.urls")),
    path("api/", include("apps.assets.urls")),
    path("api/", include("apps.arcade.urls")),
    path("api/coach/", include("apps.coach.urls")),
    path("api/standards/", include("apps.standards.urls")),
    path("api/practical/", include("apps.practical.urls")),
    path("api/", include("apps.programs.urls")),
    path("api/", include("apps.workforce.urls")),
    path("api/", include("apps.crm.urls")),
    path("api/", include("apps.notify.urls")),
    path("api/", include("apps.support.urls")),
    path("api/", include("apps.suggestions.urls")),
    path("api/", include("apps.errorlog.urls")),
    path("api/", include("apps.audit.urls")),
    path("api/", include("apps.mailer.urls")),
    # OAuth 2.1 for the MCP endpoint; /mcp itself is routed in forge/asgi.py.
    path("", include("apps.mcp.urls")),
]

# Django admin is break-glass only: off in production unless FORGE_DJANGO_ADMIN_ENABLED
# is set, because it signs staff in with a password alone (SOC 2 CC6.1, CC6.6).
if settings.DJANGO_ADMIN_ENABLED:
    urlpatterns.insert(1, path("admin/", admin.site.urls))
