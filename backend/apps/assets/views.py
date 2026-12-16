"""File uploads for lessons: staff upload, any member of the tenant gets a signed read URL."""

from django.conf import settings
from django.core import signing
from django.http import FileResponse, Http404, StreamingHttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_serializer
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import TENANT_STAFF, HasTenantRole, IsActiveMember
from apps.learning.access import acting_tenant
from apps.standards import storage
from apps.tenants import rls

from . import media
from .models import Asset
from .service import MAX_UPLOAD_BYTES, asset_json, check_filename, check_size, register

URL_TTL_SECONDS = 900
LOCAL_URL_SALT = "assets.local-content"


def signed_url(request, asset: Asset, *, expires: int = URL_TTL_SECONDS, variant: str = "") -> str:
    """A short-lived URL to read `asset` (or its thumb/poster `variant`): Django-served in
    the DEBUG pilot, else S3."""
    key = getattr(asset, VARIANTS[variant]) if variant else asset.key
    if storage.local_root() is not None:  # DEBUG pilot: Django serves the file itself
        signed = f"{asset.pk}:{variant}" if variant else str(asset.pk)
        token = signing.dumps(signed, salt=LOCAL_URL_SALT)
        suffix = f"&variant={variant}" if variant else ""
        return request.build_absolute_uri(f"/api/assets/{asset.pk}/content?sig={token}{suffix}")
    return storage.presigned_get(
        key,
        expires=expires,
        filename=asset.filename if not variant else key.rsplit("/", 1)[-1],
        content_type=asset.content_type if not variant else media.preview_type(key),
    )


class AssetSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    assetRef = serializers.CharField()
    filename = serializers.CharField()
    contentType = serializers.CharField()
    size = serializers.IntegerField()
    mediaStatus = serializers.ChoiceField(
        choices=["", "pending", "processing", "ready", "failed"],
        help_text="Videos are converted for the web after upload: pending, processing, then "
        "ready (or failed, see mediaError). Pictures are ready at once. Empty: not processed.",
    )
    mediaError = serializers.CharField(allow_blank=True)
    width = serializers.IntegerField(allow_null=True)
    height = serializers.IntegerField(allow_null=True)
    durationMs = serializers.IntegerField(allow_null=True)
    hasThumb = serializers.BooleanField(help_text="GET .../url?variant=thumb works.")
    hasPoster = serializers.BooleanField(help_text="GET .../url?variant=poster works.")


@extend_schema_serializer(component_name="AssetUpload")
class UploadSerializer(serializers.Serializer):
    file = serializers.FileField()


class AssetUrlSerializer(serializers.Serializer):
    url = serializers.URLField()
    expiresIn = serializers.IntegerField()


class AssetListView(APIView):
    """Upload a file (POST multipart `file`) or list the tenant's uploads."""

    permission_classes = [IsActiveMember, HasTenantRole]
    tenant_roles = TENANT_STAFF
    parser_classes = [MultiPartParser]

    @extend_schema(responses=AssetSerializer(many=True))
    def get(self, request):
        assets = Asset.objects.filter(tenant=acting_tenant(request), purpose=Asset.Purpose.CONTENT)
        return Response([asset_json(a) for a in assets])

    @extend_schema(
        request={"multipart/form-data": UploadSerializer}, responses={201: AssetSerializer}
    )
    def post(self, request):
        tenant = acting_tenant(request)
        try:
            length = int(request.META.get("CONTENT_LENGTH") or 0)
        except ValueError:
            raise ValidationError({"file": ["Invalid Content-Length."]}) from None
        if length > MAX_UPLOAD_BYTES + 1024 * 1024:  # headroom for multipart framing
            raise ValidationError({"file": ["Files can be at most 100 MB."]})
        body = UploadSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        upload = body.validated_data["file"]
        check_size(upload.size, MAX_UPLOAD_BYTES)
        filename = check_filename(upload.name or "")
        content_type, family = media.check_upload(upload.file, upload.content_type, filename)
        stored = media.store_upload(
            tenant.id, upload.file, content_type, family, filename, upload.size
        )
        asset = register(
            tenant=tenant,
            member=request.user,
            action="assets.asset.uploaded",
            **stored,
        )
        return Response(asset_json(asset), status=201)


VARIANTS = {"thumb": "thumb_key", "poster": "poster_key"}


class AssetUrlView(APIView):
    """A short-lived signed URL to read one asset (any active member of the tenant).

    `?variant=thumb` (pictures and processed videos) or `?variant=poster` (processed
    videos) gives the preview picture instead; 404 when the asset has none.
    """

    @extend_schema(
        parameters=[
            OpenApiParameter("variant", str, enum=["thumb", "poster"], required=False),
        ],
        responses=AssetUrlSerializer,
    )
    def get(self, request, asset_id):
        asset = get_object_or_404(Asset, tenant=acting_tenant(request), pk=asset_id)
        variant = request.query_params.get("variant", "")
        if variant and (variant not in VARIANTS or not getattr(asset, VARIANTS[variant])):
            raise Http404
        url = signed_url(request, asset, variant=variant)
        return Response({"url": url, "expiresIn": URL_TTL_SECONDS})


DOWNLOAD_CHUNK = 256 * 1024


class AssetFileView(APIView):
    """The file itself, through the API, so the learner app can keep a copy on the device
    for offline lessons (signed storage URLs are on another host the app can't read from
    script). Any active member of the tenant, like `.../url`; lesson content only."""

    @extend_schema(responses={(200, "application/octet-stream"): bytes})
    def get(self, request, asset_id):
        asset = get_object_or_404(
            Asset, tenant=acting_tenant(request), pk=asset_id, purpose=Asset.Purpose.CONTENT
        )
        stream = storage.open_stream(asset.key)

        def chunks():
            try:
                while block := stream.read(DOWNLOAD_CHUNK):
                    yield block
            finally:
                stream.close()

        response = StreamingHttpResponse(chunks(), content_type=asset.content_type)
        response["Content-Length"] = str(asset.size)
        response["Content-Disposition"] = "attachment"
        response["X-Content-Type-Options"] = "nosniff"
        response["Cache-Control"] = "private, no-store"
        return response


class AssetContentView(APIView):
    """Serves a locally stored file for a signed URL (DEBUG pilot with a local storage dir)."""

    authentication_classes: list = []
    permission_classes = [AllowAny]

    @extend_schema(exclude=True)
    def get(self, request, asset_id):
        if not settings.DEBUG or storage.local_root() is None:
            raise Http404
        try:
            signed = signing.loads(
                request.query_params.get("sig", ""), salt=LOCAL_URL_SALT, max_age=URL_TTL_SECONDS
            )
        except signing.BadSignature as exc:
            raise Http404 from exc
        variant = request.query_params.get("variant", "")
        if variant not in ("", *VARIANTS):
            raise Http404
        if signed != (f"{asset_id}:{variant}" if variant else str(asset_id)):
            raise Http404
        with rls.bypass():
            asset = get_object_or_404(Asset, pk=asset_id)
        key = getattr(asset, VARIANTS[variant]) if variant else asset.key
        path = storage.local_path(key) if key else None
        if path is None or not path.is_file():
            raise Http404
        content_type = media.preview_type(key) if variant else asset.content_type
        response = FileResponse(path.open("rb"), content_type=content_type)
        response["Content-Disposition"] = "inline"
        response["X-Content-Type-Options"] = "nosniff"
        return response
