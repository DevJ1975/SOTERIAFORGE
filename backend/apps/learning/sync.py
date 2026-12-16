"""`POST /api/sync/batch`: the learner app's offline queue reaching the server.

While offline, the app (web or the iPhone / iPad app) queues what the learner does as
items with ids made on the device. When the connection returns it sends them here in
batches. The rules come from `forge_sync`, the Rust crate in `rust/forge-sync`, which
the app runs too (as WebAssembly), so the two agree on what is valid, what is a
duplicate and how records combine:

1. `forge_sync.plan_batch` decides each item: accept, duplicate (already received, or
   repeated in the batch) or reject (malformed, clock far ahead...).
2. Each accepted item is checked against what the learner may do here (the lesson is
   in their tenant and course, a completion isn't for a quiz, an activity or a
   player-graded lesson),
   then applied and recorded as a `SyncReceipt`, all in one savepoint per item.
3. `forge_sync.merge` folds it into `LessonProgress.sync_state`; a first completion
   goes through `complete_lesson`, exactly like "Mark as complete" online, so XP and
   badges are awarded once.

Like `forge_deck`, the module is optional until its wheel is in the API image: without
it this endpoint answers 503 and the app keeps its queue.
"""

import json
from datetime import UTC, datetime

from django.db import IntegrityError, transaction
from django.http import Http404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.exceptions import APIException, NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.models import record

from .access import Conflict, get_lesson, require_enrollment
from .models import AU_CONTENT_TYPES, SIGNOFF, LessonProgress, SyncReceipt
from .progress import complete_lesson

try:
    import forge_sync
except ImportError:  # the wheel isn't built into this environment
    forge_sync = None


class SyncUnavailable(APIException):
    status_code = 503
    default_detail = (
        "Offline sync isn't installed on this server yet. Your work stays on the device."
    )


def _module():
    if forge_sync is None:
        raise SyncUnavailable()
    return forge_sync


class _NotAllowed(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class SyncItemSerializer(serializers.Serializer):
    id = serializers.CharField()
    kind = serializers.CharField()
    lessonId = serializers.CharField()  # noqa: N815
    recordedAt = serializers.IntegerField()  # noqa: N815
    payload = serializers.JSONField(required=False)


class SyncBatchSerializer(serializers.Serializer):
    items = serializers.ListField(child=serializers.DictField(), allow_empty=True)


class OfflineSyncResultSerializer(serializers.Serializer):
    id = serializers.CharField()
    status = serializers.ChoiceField(choices=["accept", "duplicate", "reject"])
    code = serializers.CharField(required=False)
    message = serializers.CharField(required=False)
    flags = serializers.ListField(child=serializers.CharField(), required=False)


class SyncBatchResponseSerializer(serializers.Serializer):
    protocol = serializers.IntegerField()
    results = OfflineSyncResultSerializer(many=True)


def _apply(request, item: dict, flags: list[str]) -> None:
    """Apply one accepted item for the signed-in learner. Raises _NotAllowed."""
    try:
        lesson = get_lesson(request, item["lessonId"])
    except (Http404, NotFound, ValidationError) as exc:
        raise _NotAllowed("That lesson isn't available.") from exc
    try:
        enrollment = require_enrollment(request, lesson.module.course)
    except PermissionDenied as exc:
        raise _NotAllowed("You aren't enrolled in that course.") from exc

    kind = item["kind"]
    if kind == "completion":
        if hasattr(lesson, "binding") or lesson.content_type in AU_CONTENT_TYPES:
            raise _NotAllowed("This lesson completes inside its player.")
        if lesson.quiz_id is not None:
            raise _NotAllowed("This lesson completes when its quiz is graded.")
        if lesson.content_type == "game":
            # Activities are graded on the server from the learner's answers
            # (LessonActivityView); a queued "complete" would skip the grading.
            raise _NotAllowed("This activity completes when its answers are graded.")
        if lesson.content_type == SIGNOFF:
            # A floor check completes only when a supervisor signs it off (floor_checks.py).
            raise _NotAllowed("Your supervisor signs this lesson off after the floor check.")

    recorded_at = datetime.fromtimestamp(item["recordedAt"] / 1000, tz=UTC)
    SyncReceipt.objects.create(
        tenant_id=enrollment.tenant_id,
        member=request.user,
        item_id=item["id"],
        kind=kind,
        lesson=lesson,
        recorded_at=recorded_at,
        flags=flags,
    )
    if kind == "completion":
        try:
            complete_lesson(enrollment, lesson, score=(item.get("payload") or {}).get("score"))
        except Conflict as exc:
            raise _NotAllowed(str(exc.detail)) from exc

    progress, _ = LessonProgress.objects.select_for_update().get_or_create(
        enrollment=enrollment, lesson=lesson, defaults={"tenant_id": enrollment.tenant_id}
    )
    progress.sync_state = json.loads(
        forge_sync.merge(json.dumps(progress.sync_state or None), json.dumps(item))
    )
    progress.save(update_fields=["sync_state", "updated_at"])


class SyncBatchView(APIView):
    """Apply a batch of the learner's offline work and say what happened to each item."""

    @extend_schema(request=SyncBatchSerializer, responses=SyncBatchResponseSerializer)
    def post(self, request):
        sync = _module()
        body = SyncBatchSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        items = body.validated_data["items"]

        ids = {str(i.get("id", "")).lower() for i in items}
        valid_ids = [i for i in ids if len(i) == 36]
        seen = [
            str(r)
            for r in SyncReceipt.objects.filter(
                member=request.user, item_id__in=valid_ids
            ).values_list("item_id", flat=True)
        ]
        now_ms = int(timezone.now().timestamp() * 1000)
        plan = json.loads(
            sync.plan_batch(json.dumps({"items": items, "seen": seen, "nowMs": now_ms}))
        )

        results, applied, flagged = [], 0, 0
        for item, outcome in zip(items, plan, strict=True):
            if outcome["status"] != "accept":
                results.append(outcome)
                continue
            flags = outcome.get("flags", [])
            try:
                with transaction.atomic():
                    _apply(request, item, flags)
            except IntegrityError:
                # The same item arrived in a parallel batch a moment ago.
                results.append({"id": outcome["id"], "status": "duplicate"})
                continue
            except _NotAllowed as exc:
                results.append(
                    {
                        "id": outcome["id"],
                        "status": "reject",
                        "code": "notAllowed",
                        "message": exc.message,
                    }
                )
                continue
            applied += 1
            flagged += bool(flags)
            results.append(outcome)

        if applied:
            record(
                action="learning.sync.applied",
                actor=request.user,
                tenant=request.tenant,
                target=request.user,
                items=applied,
                flagged=flagged,
            )
        return Response({"protocol": sync.PROTOCOL_VERSION, "results": results})
