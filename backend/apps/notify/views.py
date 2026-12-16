from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsActiveMember
from apps.tenants.rls import bypass

from .models import PushDevice
from .serializers import PushDeviceSerializer


class PushDeviceView(APIView):
    """The app registers its push token after sign-in, and drops it on sign-out."""

    permission_classes = [IsActiveMember]

    @extend_schema(request=PushDeviceSerializer, responses={204: None})
    def post(self, request):
        if request.tenant is None:
            raise PermissionDenied("Sign in to a company to get notifications.")
        body = PushDeviceSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        token = data["token"].lower()
        # One install, one member: a shared iPad moves to whoever signed in last,
        # even from another tenant, so the token is looked up across tenants.
        with bypass():
            PushDevice.objects.update_or_create(
                token=token,
                defaults={
                    "tenant": request.tenant,
                    "member": request.user,
                    "environment": data["environment"],
                    "bundle_id": data["bundleId"],
                    "disabled_at": None,
                },
            )
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(request=PushDeviceSerializer, responses={204: None})
    def delete(self, request):
        token = str(request.data.get("token", "")).lower()
        PushDevice.objects.filter(member=request.user, token=token).update(
            disabled_at=timezone.now()
        )
        return Response(status=status.HTTP_204_NO_CONTENT)
