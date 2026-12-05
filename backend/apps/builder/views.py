"""Course builder API: a tenant's staff edit and publish slide decks for their own lessons.

Every lookup goes through `get_lesson`, which is scoped to the acting tenant (and RLS
backs that up), so one tenant can never read or publish another tenant's deck: it gets
a 404, the same as a lesson that doesn't exist.
"""

from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import TENANT_STAFF, HasTenantRole, IsActiveMember
from apps.assets.models import Asset, parse_asset_ref
from apps.audit.models import record
from apps.games.models import Game
from apps.learning.access import Conflict, acting_tenant, get_lesson
from apps.learning.models import Lesson

from . import deck as rules
from .models import Deck, DeckVersion, SlideClip, SlideNarration
from .serializers import (
    DraftSerializer,
    DraftWriteSerializer,
    PublishedDeckSerializer,
    PublishSerializer,
    SlideClipsSerializer,
    SlideClipWriteSerializer,
    VersionSerializer,
    VoiceSerializer,
)


class StaffOnly:
    permission_classes = [IsActiveMember, HasTenantRole]
    tenant_roles = TENANT_STAFF


def slides_lesson(request, lesson_id) -> Lesson:
    lesson = get_lesson(request, lesson_id)
    if lesson.content_type != "slides":
        raise Conflict("Only slide lessons are built in the course builder.")
    return lesson


def answered(question: dict) -> bool:
    return any(o.get("isCorrect") for o in question.get("options") or []) or bool(
        question.get("answerKey")
    )


def check_context(lesson: Lesson) -> dict:
    """What the publish checklist checks a deck's links against."""
    questions = [q for q in (lesson.quiz.questions if lesson.quiz else []) if q.get("id")]
    games = Game.objects.filter(tenant=lesson.tenant).values_list("id", flat=True)
    return {
        "questionIds": [q["id"] for q in questions],
        "unansweredQuestionIds": [q["id"] for q in questions if not answered(q)],
        "gameIds": [str(g) for g in games],
    }


def draft_body(lesson: Lesson, deck: Deck | None) -> dict:
    doc = deck.draft if deck else rules.empty_deck()
    return {
        "lessonId": lesson.pk,
        "deck": doc,
        "revision": deck.revision if deck else 0,
        "publishedVersion": deck.published.number if deck and deck.published else None,
        "issues": rules.check(doc, check_context(lesson)),
        "stats": rules.stats(doc),
    }


class DraftView(StaffOnly, APIView):
    @extend_schema(responses=DraftSerializer)
    def get(self, request, lesson_id):
        lesson = slides_lesson(request, lesson_id)
        deck = Deck.objects.select_related("published").filter(lesson=lesson).first()
        return Response(draft_body(lesson, deck))

    @extend_schema(request=DraftWriteSerializer, responses=DraftSerializer)
    def put(self, request, lesson_id):
        body = DraftWriteSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        lesson = slides_lesson(request, lesson_id)
        doc = rules.normalize(body.validated_data["deck"])
        based_on = body.validated_data["revision"]
        with transaction.atomic():
            deck = Deck.objects.select_for_update().filter(lesson=lesson).first()
            current = deck.revision if deck else 0
            if based_on != current:
                raise Conflict(
                    "Someone else saved this deck since you opened it. Reload to see their changes."
                )
            if deck is None:
                deck = Deck(tenant=lesson.tenant, lesson=lesson, revision=1)
            else:
                deck.revision += 1
            deck.draft = doc
            deck.format_version = doc["format"]
            deck.updated_by = request.user
            deck.save()
        deck = Deck.objects.select_related("published").get(pk=deck.pk)
        return Response(draft_body(lesson, deck))


class PublishView(StaffOnly, APIView):
    @extend_schema(request=PublishSerializer, responses=VersionSerializer)
    def post(self, request, lesson_id):
        body = PublishSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        lesson = slides_lesson(request, lesson_id)
        with transaction.atomic():
            deck = Deck.objects.select_for_update().filter(lesson=lesson).first()
            if deck is None:
                raise ValidationError({"deck": ["Add a slide before publishing."]})
            if body.validated_data["revision"] != deck.revision:
                raise Conflict("This deck changed since you checked it. Check it again first.")
            issues = rules.check(deck.draft, check_context(lesson))
            blockers = [i for i in issues if i["severity"] == "blocker"]
            if blockers:
                raise ValidationError({"issues": blockers})
            last = deck.versions.order_by("-number").first()
            version = DeckVersion.objects.create(
                tenant=deck.tenant,
                deck=deck,
                number=(last.number + 1) if last else 1,
                doc=deck.draft,
                format_version=deck.format_version,
                sha256=rules.sha256(deck.draft),
                published_by=request.user,
            )
            deck.published = version
            deck.save(update_fields=["published", "updated_at"])
            record(
                action="builder.deck.publish",
                actor=request.user,
                tenant=deck.tenant,
                target=lesson,
                version=version.number,
                sha256=version.sha256,
            )
        return Response(version_body(version), status=201)


def version_body(version: DeckVersion) -> dict:
    return {
        "number": version.number,
        "sha256": version.sha256,
        "publishedAt": version.published_at,
        "publishedBy": version.published_by.email if version.published_by else None,
    }


class VersionsView(StaffOnly, APIView):
    @extend_schema(responses=VersionSerializer(many=True))
    def get(self, request, lesson_id):
        lesson = slides_lesson(request, lesson_id)
        versions = DeckVersion.objects.filter(
            tenant=acting_tenant(request), deck__lesson=lesson
        ).select_related("published_by")
        return Response([version_body(v) for v in versions])


class PublishedDeckView(APIView):
    """The published deck a learner plays. Any member of the tenant who can see the lesson."""

    permission_classes = [IsActiveMember]

    @extend_schema(responses=PublishedDeckSerializer)
    def get(self, request, lesson_id):
        lesson = slides_lesson(request, lesson_id)
        deck = get_object_or_404(
            Deck.objects.select_related("published"), lesson=lesson, published__isnull=False
        )
        doc = deck.published.doc
        slide_ids = {s.get("id") for s in doc.get("slides", [])}
        narration = {
            n.slide_id: f"asset:{n.asset_id}"
            for n in SlideNarration.objects.filter(tenant=lesson.tenant, lesson=lesson)
            if n.slide_id in slide_ids
        }
        clips = {
            c.slide_id: f"asset:{c.asset_id}"
            for c in SlideClip.objects.filter(tenant=lesson.tenant, lesson=lesson)
            if c.slide_id in slide_ids
        }
        return Response(
            {
                "lessonId": lesson.pk,
                "version": deck.published.number,
                "deck": doc,
                "narration": narration,
                "clips": clips,
            }
        )


def clips_body(lesson: Lesson) -> dict:
    rows = SlideClip.objects.filter(tenant=lesson.tenant, lesson=lesson)
    return {"clips": {c.slide_id: f"asset:{c.asset_id}" for c in rows}}


class SlideClipsView(StaffOnly, APIView):
    """Every uploaded video clip on a lesson's slides, for the editor."""

    @extend_schema(responses=SlideClipsSerializer)
    def get(self, request, lesson_id):
        return Response(clips_body(slides_lesson(request, lesson_id)))


class SlideClipView(StaffOnly, APIView):
    """Put an uploaded video on one slide, or take it off.

    The file itself goes through the assets upload first. Unlike the deck, a clip is
    not versioned: it shows on the published slide as soon as it is set.
    """

    @extend_schema(request=SlideClipWriteSerializer, responses=SlideClipsSerializer)
    def put(self, request, lesson_id, slide_id):
        body = SlideClipWriteSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        lesson = slides_lesson(request, lesson_id)
        deck = Deck.objects.filter(lesson=lesson).first()
        if deck is None or slide_id not in {s.get("id") for s in deck.draft.get("slides", [])}:
            raise ValidationError({"slideId": ["That slide isn't in this lesson."]})
        asset_id = parse_asset_ref(body.validated_data["assetRef"])
        asset = Asset.objects.filter(tenant=lesson.tenant, pk=asset_id).first()
        if asset is None:
            raise ValidationError({"assetRef": ["Upload the video first."]})
        if not asset.content_type.startswith("video/"):
            raise ValidationError({"assetRef": ["That file isn't a video."]})
        with transaction.atomic():
            SlideClip.objects.update_or_create(
                lesson=lesson,
                slide_id=slide_id,
                defaults={"tenant": lesson.tenant, "asset": asset},
            )
            record(
                action="builder.clip.set",
                actor=request.user,
                tenant=lesson.tenant,
                target=lesson,
                slide=slide_id,
                asset=str(asset.pk),
            )
        return Response(clips_body(lesson))

    @extend_schema(responses=SlideClipsSerializer)
    def delete(self, request, lesson_id, slide_id):
        lesson = slides_lesson(request, lesson_id)
        with transaction.atomic():
            deleted, _ = SlideClip.objects.filter(
                tenant=lesson.tenant, lesson=lesson, slide_id=slide_id
            ).delete()
            if deleted:
                record(
                    action="builder.clip.remove",
                    actor=request.user,
                    tenant=lesson.tenant,
                    target=lesson,
                    slide=slide_id,
                )
        return Response(clips_body(lesson))


class VoicesView(StaffOnly, APIView):
    """The narration voices the voice picker offers. The first is the default."""

    @extend_schema(responses=VoiceSerializer(many=True))
    def get(self, request):
        return Response(rules.voices())
