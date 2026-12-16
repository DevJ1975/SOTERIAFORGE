"""Course builder API: a tenant's staff edit and publish slide decks for their own lessons.

Every lookup goes through `get_lesson`, which is scoped to the acting tenant (and RLS
backs that up), so one tenant can never read or publish another tenant's deck: it gets
a 404, the same as a lesson that doesn't exist.
"""

import json

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import TENANT_STAFF, HasTenantRole, IsActiveMember
from apps.assets.models import Asset, parse_asset_ref
from apps.audit.models import record
from apps.engage import immersive as live_lessons
from apps.engage.serializers import BeatAnswerSerializer
from apps.games.models import Game
from apps.gamification.awards import award_xp
from apps.gamification.models import XpSource
from apps.learning.access import Conflict, acting_tenant, get_lesson, require_enrollment
from apps.learning.models import Lesson
from apps.learning.progress import lock_enrollment, touch
from apps.tenants import site_profile

from . import deck as rules
from . import immersive
from .models import BeatAttempt, Deck, DeckVersion, SlideAnswer, SlideClip, SlideNarration
from .serializers import (
    AnswerResultSerializer,
    AnswerSerializer,
    BeatAttemptSerializer,
    DraftSerializer,
    DraftWriteSerializer,
    ImmersiveDraftSerializer,
    OpsResultSerializer,
    OpsWriteSerializer,
    PublishedDeckSerializer,
    PublishSerializer,
    SceneKitSerializer,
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


def deck_issues(lesson: Lesson, doc: dict) -> list[dict]:
    if immersive.is_lesson(doc):
        return immersive.issues(doc)
    return rules.check(doc, check_context(lesson))


def draft_body(lesson: Lesson, deck: Deck | None) -> dict:
    doc = deck.draft if deck else rules.empty_deck()
    lesson_format = immersive.is_lesson(doc)
    return {
        "lessonId": lesson.pk,
        "deck": doc,
        "revision": deck.revision if deck else 0,
        "publishedVersion": deck.published.number if deck and deck.published else None,
        "issues": deck_issues(lesson, doc),
        "stats": immersive.stats(doc) if lesson_format else rules.stats(doc),
    }


class DraftView(StaffOnly, APIView):
    @extend_schema(
        parameters=[
            OpenApiParameter(
                "since",
                int,
                required=False,
                description="A revision you have: 204 while the draft is still at it "
                "(cheap polling for live reload).",
            )
        ],
        responses={200: DraftSerializer, 204: None},
    )
    def get(self, request, lesson_id):
        lesson = slides_lesson(request, lesson_id)
        deck = Deck.objects.select_related("published").filter(lesson=lesson).first()
        since = request.query_params.get("since")
        if since is not None and since.isdigit() and int(since) == (deck.revision if deck else 0):
            return Response(status=204)
        return Response(draft_body(lesson, deck))

    @extend_schema(request=DraftWriteSerializer, responses=DraftSerializer)
    def put(self, request, lesson_id):
        body = DraftWriteSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        lesson = slides_lesson(request, lesson_id)
        raw = body.validated_data["deck"]
        doc = immersive.normalize(raw) if immersive.is_lesson(raw) else rules.normalize(raw)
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
            immersive.replaced(deck)
            deck.save()
        deck = Deck.objects.select_related("published").get(pk=deck.pk)
        return Response(draft_body(lesson, deck))


class ImmersiveDraftsView(StaffOnly, APIView):
    """Lessons with a Forge Immersive draft, newest edit first (the Mac's draft preview)."""

    @extend_schema(responses=ImmersiveDraftSerializer(many=True))
    def get(self, request):
        decks = (
            Deck.objects.filter(tenant=acting_tenant(request), format_version=2)
            .select_related("published", "lesson__module__course")
            .order_by("-updated_at")[:200]
        )
        return Response(
            [
                {
                    "lessonId": str(deck.lesson_id),
                    "title": deck.lesson.title,
                    "courseTitle": deck.lesson.module.course.title,
                    "revision": deck.revision,
                    "publishedVersion": deck.published.number if deck.published else None,
                    "updatedAt": deck.updated_at,
                }
                for deck in decks
            ]
        )


class OpsView(StaffOnly, APIView):
    """Edit a Forge Immersive draft (format 2) with a list of ops, all or nothing.

    Ops based on an older revision still apply when they touch none of the scenes changed
    since; otherwise 409 and the client re-reads. The Mac studio and Claude both edit here.
    """

    @extend_schema(request=OpsWriteSerializer, responses=OpsResultSerializer)
    def post(self, request, lesson_id):
        body = OpsWriteSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        lesson = slides_lesson(request, lesson_id)
        with transaction.atomic():
            deck = Deck.objects.select_for_update().filter(lesson=lesson).first()
            if deck is None:
                raise Conflict("This lesson has no draft yet. Create one first.")
            changed = immersive.apply_ops(
                deck, body.validated_data["baseRevision"], body.validated_data["ops"], request.user
            )
        deck = Deck.objects.select_related("published").get(pk=deck.pk)
        return Response({**draft_body(lesson, deck), "changedSceneIds": changed})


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
            issues = deck_issues(lesson, deck.draft)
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
        if immersive.is_lesson(deck.published.doc):
            # Forge Immersive: the learner copy (no hunt targets, order, answers or notes).
            learner = live_lessons.learner_lesson(deck.published)
            return Response(
                {
                    "lessonId": lesson.pk,
                    "version": deck.published.number,
                    "deck": learner,
                    "narration": {},
                    "clips": {},
                    "kits": live_lessons.kits_for(learner),
                }
            )
        doc = rules.learner(deck.published.doc)  # no answers, notes or hidden slides
        # Generic courses name plant facts as {{site.<slot>}}: fill in this tenant's.
        doc = site_profile.fill(doc, lesson.tenant.site_profile)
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


def answer_body(answer: SlideAnswer, deck: dict) -> dict:
    """What the player shows for a question: the right answers only once it's solved."""
    try:
        graded = rules.grade(deck, answer.block_id, answer.first_choice_ids)
    except ValidationError:  # the question changed or left the deck since
        graded = {"correctChoiceIds": [], "explain": ""}
    solved = answer.solved_at is not None
    return {
        "blockId": answer.block_id,
        "firstCorrect": answer.first_correct,
        "solved": solved,
        "attempts": answer.attempts,
        "xpAwarded": answer.xp_awarded,
        "correctChoiceIds": graded["correctChoiceIds"] if solved else [],
        "explain": graded["explain"],
    }


class AnswersView(APIView):
    """A learner answers the questions on a slide lesson's published deck.

    The server grades: learners' copy of the deck has no right answers. The first answer
    to each question is kept as given and earns the question's XP if it is right; the
    learner can try again until it is right, for no XP.
    """

    permission_classes = [IsActiveMember]

    def _published(self, request, lesson_id):
        lesson = slides_lesson(request, lesson_id)
        deck = get_object_or_404(
            Deck.objects.select_related("published"), lesson=lesson, published__isnull=False
        )
        return lesson, deck.published

    @extend_schema(responses=AnswerResultSerializer(many=True))
    def get(self, request, lesson_id):
        lesson, version = self._published(request, lesson_id)
        enrollment = require_enrollment(request, lesson.module.course)
        answers = SlideAnswer.objects.filter(
            enrollment=enrollment, lesson=lesson, cycle=enrollment.cycle
        ).order_by("first_answered_at")
        return Response([answer_body(a, version.doc) for a in answers])

    @extend_schema(request=AnswerSerializer, responses=AnswerResultSerializer)
    def post(self, request, lesson_id):
        lesson, version = self._published(request, lesson_id)
        enrollment = require_enrollment(request, lesson.module.course)
        body = AnswerSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        block_id = body.validated_data["blockId"]
        choice_ids = body.validated_data["choiceIds"]
        graded = rules.grade(version.doc, block_id, choice_ids)
        correct = graded["correct"]

        with transaction.atomic():
            enrollment = lock_enrollment(enrollment)
            now = timezone.now()
            answer = (
                SlideAnswer.objects.select_for_update()
                .filter(
                    enrollment=enrollment,
                    lesson=lesson,
                    block_id=block_id,
                    cycle=enrollment.cycle,
                )
                .first()
            )
            award = None
            if answer is None:
                answer = SlideAnswer.objects.create(
                    tenant=enrollment.tenant,
                    enrollment=enrollment,
                    lesson=lesson,
                    block_id=block_id,
                    version=version.number,
                    first_choice_ids=choice_ids,
                    first_correct=correct,
                    first_answered_at=now,
                    solved_at=now if correct else None,
                    cycle=enrollment.cycle,
                )
                if correct and graded["xp"] > 0:
                    award = award_xp(
                        tenant=enrollment.tenant,
                        member=enrollment.member,
                        amount=graded["xp"],
                        source=XpSource.SLIDE_QUESTION,
                        source_id=f"{lesson.pk.hex}:{block_id}",
                        now=now,
                        active_day=False,
                    )
                    answer.xp_awarded = award.awarded
                    answer.save(update_fields=["xp_awarded"])
            else:
                answer.attempts += 1
                if correct and answer.solved_at is None:
                    answer.solved_at = now
                answer.save(update_fields=["attempts", "solved_at"])
            touch(enrollment)

        result = answer_body(answer, version.doc)
        result["correct"] = correct
        result["award"] = award.as_json() if award else None
        return Response(result)


def attempt_body(attempt: BeatAttempt, lesson_doc: dict) -> dict:
    """A learner's own activity result. The XP was settled by the first answer, so the
    answer key (what a hunt missed, the right order) is shown from then on, along with
    the hidden elements a hunt's targets point at, so the player can reveal them."""
    reveal = []
    found = live_lessons.find_beat(lesson_doc, attempt.beat_id)
    if found:
        scene, beat = found
        targets = set((beat.get("interaction") or {}).get("targets") or [])
        reveal = [e for e in scene.get("elements") or [] if e.get("id") in targets]
        reveal_scene = scene["id"]
    else:
        reveal_scene = None
    return {
        "beatId": attempt.beat_id,
        "kind": attempt.kind,
        "firstPassed": attempt.first_passed,
        "passed": attempt.passed_at is not None,
        "attempts": attempt.attempts,
        "xpAwarded": attempt.xp_awarded,
        "result": attempt.last_result,
        "sceneId": reveal_scene,
        "reveal": reveal,
    }


class LessonBeatsView(APIView):
    """A learner does the activities of a Forge Immersive lesson on their own.

    The server grades with the published lesson's answer keys. The first answer to each
    activity is kept and earns its XP if it passes; the learner can try again for no XP.
    """

    permission_classes = [IsActiveMember]

    def _published(self, request, lesson_id):
        lesson = slides_lesson(request, lesson_id)
        deck = get_object_or_404(
            Deck.objects.select_related("published"), lesson=lesson, published__isnull=False
        )
        if not immersive.is_lesson(deck.published.doc):
            raise Conflict("This lesson is a slide deck; answer its questions instead.")
        return lesson, deck.published

    @extend_schema(responses=BeatAttemptSerializer(many=True))
    def get(self, request, lesson_id):
        lesson, version = self._published(request, lesson_id)
        enrollment = require_enrollment(request, lesson.module.course)
        doc = live_lessons.full_lesson(version)
        attempts = BeatAttempt.objects.filter(enrollment=enrollment, lesson=lesson).order_by(
            "first_answered_at"
        )
        return Response([attempt_body(a, doc) for a in attempts])

    @extend_schema(request=BeatAnswerSerializer, responses=BeatAttemptSerializer)
    def post(self, request, lesson_id):
        lesson, version = self._published(request, lesson_id)
        enrollment = require_enrollment(request, lesson.module.course)
        body = BeatAnswerSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        beat_id = body.validated_data["beatId"]
        answer = {k: v for k, v in body.validated_data.items() if k != "beatId"}
        doc = live_lessons.full_lesson(version)
        found = live_lessons.find_beat(doc, beat_id)
        if found is None or not found[1].get("interaction"):
            raise ValidationError({"beatId": ["No activity with that id in this lesson."]})
        graded = live_lessons.grade(version, beat_id, answer)
        passed = graded.get("passed")

        with transaction.atomic():
            enrollment = lock_enrollment(enrollment)
            now = timezone.now()
            attempt = (
                BeatAttempt.objects.select_for_update()
                .filter(enrollment=enrollment, lesson=lesson, beat_id=beat_id)
                .first()
            )
            award = None
            if attempt is None:
                attempt = BeatAttempt.objects.create(
                    tenant=enrollment.tenant,
                    enrollment=enrollment,
                    lesson=lesson,
                    beat_id=beat_id,
                    kind=graded.get("kind", ""),
                    version=version.number,
                    first_answer=answer,
                    first_result=graded,
                    first_passed=passed,
                    first_answered_at=now,
                    last_result=graded,
                    passed_at=now if passed is not False else None,
                )
                if passed is not False and graded.get("xp", 0) > 0:
                    award = award_xp(
                        tenant=enrollment.tenant,
                        member=enrollment.member,
                        amount=graded["xp"],
                        source=XpSource.LESSON_BEAT,
                        source_id=f"{lesson.pk.hex}:{beat_id}",
                        now=now,
                        active_day=False,
                    )
                    attempt.xp_awarded = award.awarded
                    attempt.save(update_fields=["xp_awarded"])
            else:
                attempt.attempts += 1
                attempt.last_result = graded
                if passed is not False and attempt.passed_at is None:
                    attempt.passed_at = now
                attempt.save(update_fields=["attempts", "last_result", "passed_at"])
            touch(enrollment)

        result = attempt_body(attempt, doc)
        result["award"] = award.as_json() if award else None
        return Response(result)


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


class SceneKitsView(StaffOnly, APIView):
    """Every scene kit, whole (anchors with regions, cameras), for the Mac studio's
    stage and anchor pickers."""

    @extend_schema(responses=SceneKitSerializer(many=True))
    def get(self, request):
        response = Response(json.loads(live_lessons.kits_json()))
        response["Cache-Control"] = "private, max-age=300"
        return response


class VoicesView(StaffOnly, APIView):
    """The narration voices the voice picker offers. The first is the default."""

    @extend_schema(responses=VoiceSerializer(many=True))
    def get(self, request):
        return Response(rules.voices())
