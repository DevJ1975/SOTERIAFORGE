from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.throttles import TenantLookupThrottle
from apps.tenants import rls

from .models import Tenant, normalize_identity_number

TENANT_HEADER = "HTTP_X_FORGE_TENANT"


class BrandingSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tenant
        fields = ["id", "name", "branding"]
        read_only_fields = fields


class TenantBrandingView(APIView):
    """A tenant's name and branding, so the sign-in page can be themed before anyone signs in.

    Public by design (it is what the login screen shows) and limited to those three
    fields of an active tenant. The tenant is named by `X-Forge-Tenant`, resolved from
    the host.
    """

    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(responses=BrandingSerializer)
    def get(self, request):
        tenant_id = request.META.get(TENANT_HEADER, "").strip()
        with rls.bypass():
            tenant = Tenant.objects.filter(pk=tenant_id, status=Tenant.Status.ACTIVE).first()
        # One answer for "no such tenant" and "not active": don't reveal which tenants exist.
        if not tenant_id or tenant is None:
            raise NotFound("No such tenant.")
        response = Response(BrandingSerializer(tenant).data)
        response["Cache-Control"] = "public, max-age=300"
        return response


class TenantLookupSerializer(serializers.ModelSerializer):
    identityNumber = serializers.CharField(source="identity_number", read_only=True)  # noqa: N815

    class Meta:
        model = Tenant
        fields = ["id", "identityNumber", "name", "branding"]
        read_only_fields = fields


class TenantLookupView(APIView):
    """Find an organization by its 6-digit Tenant ID (`?number=482917`).

    The desktop course builder calls this when someone types their Tenant ID, to show
    the organization's name and logo before sending them to its sign-in page. Public,
    like the branding endpoint, and returns the same three fields plus the tenant's
    subdomain id. Rate-limited per address so the numbers can't be walked.
    """

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [TenantLookupThrottle]

    @extend_schema(
        parameters=[OpenApiParameter("number", str, required=True)],
        responses=TenantLookupSerializer,
    )
    def get(self, request):
        number = normalize_identity_number(request.query_params.get("number", ""))
        tenant = None
        if number is not None:
            with rls.bypass():
                tenant = Tenant.objects.filter(
                    identity_number=number, status=Tenant.Status.ACTIVE
                ).first()
        # One answer for a malformed number, an unknown one and an inactive tenant.
        if tenant is None:
            raise NotFound("No organization has that Tenant ID.")
        response = Response(TenantLookupSerializer(tenant).data)
        response["Cache-Control"] = "no-store"
        return response
