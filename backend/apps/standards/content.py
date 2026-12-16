import logging
import mimetypes
import zlib
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET
from rest_framework.exceptions import APIException

from .access import from_content_token
from .origins import app_origins
from .packages import InvalidPackage, safe_path
from .storage import StorageUnavailable, key_for, open_stream

logger = logging.getLogger(__name__)


def headers(response, launch=None, cache=False):
    ancestors = " ".join(app_origins(launch.tenant_id if launch else None))
    response["Content-Security-Policy"] = (
        f"frame-ancestors 'self' {ancestors}; default-src 'self'; "
        "script-src 'self' 'unsafe-inline' 'unsafe-eval'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob:; media-src 'self' blob: data:; "
        "font-src 'self' data:; worker-src 'none'; object-src 'none'; "
        "base-uri 'self'; form-action 'self';"
    )
    # Package files never change under one package id, so the browser may keep them for the
    # launch's own lifetime (a reload or a resumed lesson then skips the download). The player
    # page and anything else stays no-store.
    response["Cache-Control"] = (
        f"private, max-age={settings.STANDARDS_LAUNCH_TTL}, immutable" if cache else "no-store"
    )
    response["Referrer-Policy"] = "no-referrer"
    response["X-Content-Type-Options"] = "nosniff"
    response["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    return response


def authorized(token):
    if not settings.STANDARDS_ENABLED:
        raise Http404()
    try:
        return from_content_token(token)
    except APIException as error:
        raise Http404("This content launch has expired or was revoked.") from error


@require_GET
def player(request, token):
    launch = authorized(token)
    runtime = Path(settings.SCORM_RUNTIME_PATH)
    if not runtime.is_file():
        logger.error("SCORM runtime dependency is missing; install backend/runtime dependencies.")
        return headers(HttpResponse("SCORM runtime is not installed.", status=503))
    payload = {
        "launchId": str(launch.pk),
        "version": launch.binding.package.scorm_version,
        "runtime": launch.runtime,
        "entry": f"files/{launch.binding.package.launch_path}",
        "origins": app_origins(launch.tenant_id),
        "learnerId": str(launch.enrollment.member_id),
    }
    return headers(render(request, "standards/player.html", {"config": payload}), launch)


@require_GET
def runtime_script(request):
    path = Path(settings.SCORM_RUNTIME_PATH)
    if not path.is_file():
        logger.error("SCORM runtime dependency is missing.")
        return headers(HttpResponse("Runtime unavailable.", status=503))
    return headers(FileResponse(path.open("rb"), content_type="application/javascript"))


@require_GET
def asset(request, token, name):
    launch = authorized(token)
    try:
        safe_path(name)
    except InvalidPackage as error:
        raise Http404() from error
    package = launch.binding.package
    if name not in package.files:
        raise Http404()
    size = package.files[name]
    etag = f'"{package.pk}-{size}-{zlib.crc32(name.encode())}"'
    mime = mimetypes.guess_type(name)[0] or "application/octet-stream"
    if request.headers.get("If-None-Match") == etag:
        response = headers(HttpResponse(status=304), launch, cache=True)
        response["ETag"] = etag
        return response
    try:
        stream = open_stream(key_for(package.tenant_id, package.pk, f"files/{name}"))
    except (APIException, StorageUnavailable):
        return headers(HttpResponse("Package storage is unavailable. Try again.", status=503))
    # Sent in chunks: a 50 MB game build is not held in server memory.
    response = FileResponse(stream, content_type=mime)
    response["ETag"] = etag
    return headers(response, launch, cache=True)
