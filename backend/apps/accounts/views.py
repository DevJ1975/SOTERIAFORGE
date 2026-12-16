from contextlib import nullcontext

from django.db import connection, transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.assets.models import Asset
from apps.assets.service import register, store
from apps.tenants import rls

from . import avatars, services
from .mfa_views import mfa_status
from .models import Member, Role
from .permissions import TENANT_STAFF, HasTenantRole, IsActiveMember
from .serializers import (
    AvatarPhotoSerializer,
    AvatarPresetSerializer,
    AvatarSerializer,
    MemberRowSerializer,
    MemberSerializer,
    MeSerializer,
    RoleChangeSerializer,
)


def healthz(_request):
    """Platform health check: the process is up and Postgres answers."""
    with connection.cursor() as cur:
        cur.execute("SELECT 1")
    return JsonResponse({"ok": True})


class MeView(APIView):
    """Who the API thinks you are: membership, role and acting tenant."""

    @extend_schema(responses=MeSerializer)
    def get(self, request):
        data = {
            "member": request.user,
            "tenant": request.tenant,
            "canAuthor": request.user.can_author,
            "mfa": mfa_status(request.user),
            "avatarUrl": avatars.photo_url(request, request.user),
        }
        return Response(MeSerializer(data).data)


def _avatar_response(request, member: Member) -> Response:
    return Response(
        {
            "avatar": avatars.public_value(member),
            "avatarUrl": avatars.photo_url(request, member),
        }
    )


def _own_row(request):
    """Room to read and write the signed-in member's own row.

    A superadmin's row belongs to no tenant, so row-level security hides it while they
    are visiting one. Only their own row is touched inside this.
    """
    return rls.bypass() if request.user.tenant_id is None else nullcontext()


class MyAvatarView(APIView):
    """Your profile picture: pick a preset avatar (PUT) or go back to initials (DELETE)."""

    @extend_schema(request=AvatarPresetSerializer, responses=AvatarSerializer)
    def put(self, request):
        body = AvatarPresetSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        value = avatars.check_preset(body.validated_data["preset"])
        with _own_row(request), transaction.atomic():
            member = Member.objects.select_for_update().get(pk=request.user.pk)
            avatars.set_avatar(member, value, actor=member, action="member.avatar.set")
        return _avatar_response(request, member)

    @extend_schema(responses=AvatarSerializer)
    def delete(self, request):
        with _own_row(request), transaction.atomic():
            member = Member.objects.select_for_update().get(pk=request.user.pk)
            avatars.set_avatar(member, "", actor=member, action="member.avatar.cleared")
        return _avatar_response(request, member)


class MyAvatarPhotoView(APIView):
    """Upload your own photo (multipart `file`). The app shrinks it to ~512 px first."""

    parser_classes = [MultiPartParser]

    @extend_schema(
        request={"multipart/form-data": AvatarPhotoSerializer}, responses=AvatarSerializer
    )
    def post(self, request):
        member = request.user
        if member.tenant_id is None:
            raise ValidationError({"file": ["Platform accounts can pick an avatar instead."]})
        try:
            length = int(request.META.get("CONTENT_LENGTH") or 0)
        except ValueError:
            raise ValidationError({"file": ["Invalid Content-Length."]}) from None
        if length > avatars.MAX_PHOTO_BYTES + 64 * 1024:  # headroom for multipart framing
            raise ValidationError({"file": ["Photos can be at most 512 KB."]})
        body = AvatarPhotoSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        upload = body.validated_data["file"]
        content_type = avatars.check_photo(upload)
        extension = content_type.split("/")[1].replace("jpeg", "jpg")
        # Stored under the member's own tenant: their photo never lands in another one.
        asset_id, key = store(member.tenant_id, upload.file, content_type)
        with transaction.atomic():
            member = Member.objects.select_for_update().get(pk=member.pk)
            asset = register(
                tenant=member.tenant,
                member=member,
                asset_id=asset_id,
                key=key,
                filename=f"profile-photo.{extension}",
                content_type=content_type,
                size=upload.size,
                action="assets.asset.uploaded",
                purpose=Asset.Purpose.AVATAR,
            )
            avatars.set_avatar(member, asset.ref, actor=member, action="member.avatar.photo")
        return _avatar_response(request, member)


class MemberListView(generics.ListAPIView):
    """Members of the acting tenant (staff only)."""

    serializer_class = MemberRowSerializer
    permission_classes = [IsActiveMember, HasTenantRole]
    tenant_roles = TENANT_STAFF

    def get_queryset(self):
        return Member.objects.filter(tenant=self.request.tenant)


class MemberRoleView(APIView):
    """Change a member's role in the acting tenant (port of the `setMemberRole` function)."""

    permission_classes = [IsActiveMember, HasTenantRole]
    tenant_roles = (Role.TENANT_ADMIN,)

    @extend_schema(request=RoleChangeSerializer, responses=MemberSerializer)
    def patch(self, request, member_id):
        body = RoleChangeSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        new_role = body.validated_data["role"]

        with transaction.atomic():
            target = get_object_or_404(
                Member.objects.select_for_update(), pk=member_id, tenant=request.tenant
            )
            services.set_role(request.user, request.tenant, target, new_role)
        return Response(MemberSerializer(target).data, status=status.HTTP_200_OK)
