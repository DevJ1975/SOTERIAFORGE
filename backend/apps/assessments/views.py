import re

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import TENANT_STAFF, HasTenantRole, IsActiveMember
from apps.audit.models import record
from apps.gamification.awards import XP_PER_QUIZ_POINT
from apps.learning.access import Conflict, acting_tenant, get_lesson, require_enrollment
from apps.learning.models import Lesson, LessonProgress
from apps.learning.progress import Completion, complete_lesson, lock_enrollment, touch
from apps.standards import events

from .grading import (
    MalformedQuiz,
    draw,
    draw_seed,
    grade,
    is_correct,
    parse_questions,
    percent,
)
from .models import CheckAnswer, Quiz, QuizAttempt
from .serializers import (
    AttemptResultSerializer,
    AttemptSerializer,
    CheckAnswerSerializer,
    CheckResultSerializer,
    QuizSerializer,
)


class StaffOnly:
    """Quizzes carry their answer keys, so only tenant staff read or write them here."""

    permission_classes = [IsActiveMember, HasTenantRole]
    tenant_roles = TENANT_STAFF


class QuizListView(StaffOnly, APIView):
    @extend_schema(responses=QuizSerializer(many=True))
    def get(self, request):
        quizzes = Quiz.objects.filter(tenant=acting_tenant(request))
        return Response(QuizSerializer(quizzes, many=True).data)

    @extend_schema(request=QuizSerializer, responses={201: QuizSerializer})
    def post(self, request):
        body = QuizSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        quiz = body.save(tenant=acting_tenant(request), created_by=request.user)
        return Response(QuizSerializer(quiz).data, status=201)


class QuizDetailView(StaffOnly, APIView):
    def _quiz(self, request, quiz_id):
        return get_object_or_404(Quiz, tenant=acting_tenant(request), pk=quiz_id)

    @extend_schema(responses=QuizSerializer)
    def get(self, request, quiz_id):
        return Response(QuizSerializer(self._quiz(request, quiz_id)).data)

    @extend_schema(request=QuizSerializer, responses=QuizSerializer)
    def patch(self, request, quiz_id):
        body = QuizSerializer(self._quiz(request, quiz_id), data=request.data, partial=True)
        body.is_valid(raise_exception=True)
        return Response(QuizSerializer(body.save()).data)


def attempt_questions(quiz: Quiz, questions: list[dict], enrollment, number: int) -> list[dict]:
    """The questions attempt `number` (1-based, within the enrollment's current cycle)
    asks: all of them, or that attempt's draw from the bank. The lesson page shows the
    same draw (apps.learning.views.lesson_detail), so the server grades exactly what
    the learner saw."""
    return draw(questions, quiz.draw_count, draw_seed(enrollment.pk, enrollment.cycle, number))


def gradable_questions(quiz: Quiz) -> list[dict]:
    try:
        return parse_questions(quiz.questions)
    except MalformedQuiz:
        # Never grade a malformed or tampered quiz (anti-cheat).
        raise Conflict("This quiz can't be graded right now. Tell your instructor.") from None


class LessonCheckView(APIView):
    """Answer one knowledge-check question. The first answer per question is
    recorded as given; later answers can still solve it and finish the lesson."""

    @extend_schema(request=CheckAnswerSerializer, responses=CheckResultSerializer)
    def post(self, request, lesson_id):
        lesson = get_lesson(request, lesson_id)
        if lesson.quiz is None or lesson.content_type == "quiz":
            raise Conflict("This lesson has no knowledge check.")
        enrollment = require_enrollment(request, lesson.module.course)
        body = CheckAnswerSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        response = dict(body.validated_data)

        questions = gradable_questions(lesson.quiz)
        question = next((q for q in questions if q["id"] == response["questionId"]), None)
        if question is None:
            raise ValidationError({"questionId": ["Not a question in this check."]})
        correct = is_correct(question, response)

        completion = None
        with transaction.atomic():
            enrollment = lock_enrollment(enrollment)
            now = timezone.now()
            answer = (
                CheckAnswer.objects.select_for_update()
                .filter(
                    enrollment=enrollment,
                    lesson=lesson,
                    question_id=question["id"],
                    cycle=enrollment.cycle,
                )
                .first()
            )
            first_try = answer is None
            if first_try:
                answer = CheckAnswer.objects.create(
                    tenant=enrollment.tenant,
                    enrollment=enrollment,
                    lesson=lesson,
                    quiz=lesson.quiz,
                    question_id=question["id"],
                    first_response=response,
                    first_correct=correct,
                    first_answered_at=now,
                    solved_at=now if correct else None,
                    cycle=enrollment.cycle,
                )
            else:
                answer.attempts += 1
                if correct and answer.solved_at is None:
                    answer.solved_at = now
                answer.save()

            answers = CheckAnswer.objects.filter(
                enrollment=enrollment, lesson=lesson, cycle=enrollment.cycle
            )
            solved = set(
                answers.filter(solved_at__isnull=False).values_list("question_id", flat=True)
            )
            if all(q["id"] in solved for q in questions):
                first_right = set(
                    answers.filter(first_correct=True).values_list("question_id", flat=True)
                )
                total = sum(q["points"] for q in questions)
                earned = sum(q["points"] for q in questions if q["id"] in first_right)
                score = percent(earned, total) if total else 100
                completion = complete_lesson(
                    enrollment, lesson, score=score, extra_xp=earned * XP_PER_QUIZ_POINT
                )
            else:
                touch(enrollment)

        feedback = question.get("feedback") or {}
        return Response(
            {
                "questionId": question["id"],
                "correct": correct,
                "firstTry": first_try,
                "solved": answer.solved_at is not None,
                "feedback": feedback.get("correct" if correct else "incorrect"),
                "completion": completion.as_json() if completion else None,
            }
        )


IDEMPOTENCY_KEY = re.compile(r"^[A-Za-z0-9._:-]{8,100}$")


def idempotency_key(request) -> str | None:
    key = request.headers.get("Idempotency-Key")
    if key is None:
        return None
    if not IDEMPOTENCY_KEY.match(key):
        raise ValidationError(
            {"Idempotency-Key": "Use 8-100 letters, digits, '.', '_', ':' or '-'."}
        )
    return key


def attempt_json(attempt: QuizAttempt, max_attempts: int | None, completion, used: int) -> dict:
    """`used`: attempts spent in the attempt's cycle, this one included."""
    return {
        "earnedPoints": attempt.earned_points,
        "totalPoints": attempt.total_points,
        "scorePct": attempt.score_pct,
        "passed": attempt.passed,
        "perQuestion": attempt.per_question,
        "attemptsUsed": used,
        "attemptsRemaining": max(0, max_attempts - used) if max_attempts is not None else None,
        "completion": completion.as_json() if completion else None,
    }


def credit_course(enrollment, test_out: Lesson, score: int):
    """A passed test-out: mark every other lesson in the course done, as tested out.

    Accessible alternatives are skipped (crediting the lesson they stand in for fills
    that place) and so is anything already finished, which keeps its real record.
    Returns the last completion, which carries the course's new progress.
    """
    completion = None
    rest = (
        Lesson.objects.filter(
            module__course_id=test_out.module.course_id, alternative_for__isnull=True
        )
        .exclude(role="test_out")
        .exclude(
            pk__in=LessonProgress.objects.filter(
                enrollment=enrollment, completed_at__isnull=False
            ).values("lesson_id")
        )
        .order_by("module__order", "order", "created_at")
    )
    for other in rest:
        completion = complete_lesson(enrollment, other, score=score, credited_by="test_out")
    return completion


class LessonAttemptView(APIView):
    """Submit a whole graded quiz (port of `submitQuiz`). The server grades,
    enforces `maxAttempts` under a row lock, and completes the lesson on a pass.

    An `Idempotency-Key` header makes the submission safe to replay (the offline
    outbox): the same key returns the original attempt and spends nothing.
    """

    @extend_schema(
        request=AttemptSerializer,
        responses=AttemptResultSerializer,
        parameters=[
            OpenApiParameter(
                "Idempotency-Key",
                str,
                OpenApiParameter.HEADER,
                description="Client-generated id for this submission (8-100 characters). "
                "A replay with the same key returns the original result.",
            )
        ],
    )
    def post(self, request, lesson_id):
        lesson = get_lesson(request, lesson_id)
        if lesson.quiz is None or lesson.content_type != "quiz":
            raise Conflict("This lesson isn't a graded quiz.")
        enrollment = require_enrollment(request, lesson.module.course)
        key = idempotency_key(request)
        body = AttemptSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        responses = [dict(r) for r in body.validated_data["responses"]]
        quiz = lesson.quiz
        bank = gradable_questions(quiz)

        with transaction.atomic():
            enrollment = lock_enrollment(enrollment)
            if key is not None:
                earlier = QuizAttempt.objects.filter(
                    enrollment=enrollment, quiz=quiz, idempotency_key=key
                ).first()
                if earlier is not None:
                    if earlier.responses != responses:
                        raise Conflict("This Idempotency-Key was used for different answers.")
                    replayed = Completion(
                        enrollment.progress_pct, enrollment.completed_at is not None, False
                    )
                    spent = QuizAttempt.objects.filter(
                        enrollment=enrollment,
                        quiz=quiz,
                        cycle=earlier.cycle,
                        number__lte=earlier.number,
                    ).count()
                    return Response(
                        attempt_json(
                            earlier,
                            quiz.max_attempts,
                            replayed if earlier.passed else None,
                            spent,
                        )
                    )
            attempts = QuizAttempt.objects.filter(enrollment=enrollment, quiz=quiz)
            used = attempts.filter(cycle=enrollment.cycle).count()
            if quiz.max_attempts is not None and used >= quiz.max_attempts:
                raise Conflict("No quiz attempts remaining.")
            # Graded here, under the lock, because a drawn quiz's questions depend on
            # which attempt this is.
            questions = attempt_questions(quiz, bank, enrollment, used + 1)
            asked = {q["id"] for q in questions}
            in_bank = {q["id"] for q in bank}
            if any(r["questionId"] in in_bank - asked for r in responses):
                # Answers to bank questions this attempt didn't ask: the page was open
                # across attempts (another device, an old tab). Reloading shows the right
                # ones. Ids that are not in the bank at all are ignored, as before.
                raise Conflict("The questions for this attempt changed. Reload the quiz.")
            result = grade(questions, responses, quiz.pass_threshold)
            last = attempts.order_by("-number").values_list("number", flat=True).first() or 0
            attempt = QuizAttempt.objects.create(
                tenant=enrollment.tenant,
                enrollment=enrollment,
                lesson=lesson,
                quiz=quiz,
                number=last + 1,
                cycle=enrollment.cycle,
                responses=responses,
                earned_points=result.earned_points,
                total_points=result.total_points,
                score_pct=result.score_pct,
                passed=result.passed,
                per_question=result.per_question_json(),
                idempotency_key=key or "",
            )
            record(
                action="assessments.quiz.graded",
                actor=enrollment.member,
                tenant=enrollment.tenant,
                target=attempt,
                lesson=str(lesson.pk),
                score=result.score_pct,
                passed=result.passed,
                number=attempt.number,
            )
            events.quiz_event(attempt)
            if result.passed:
                completion = complete_lesson(
                    enrollment,
                    lesson,
                    score=result.score_pct,
                    extra_xp=result.earned_points * XP_PER_QUIZ_POINT,
                )
                if lesson.role == "test_out":
                    completion = credit_course(enrollment, lesson, result.score_pct) or completion
            else:
                completion = None
                touch(enrollment)

        return Response(attempt_json(attempt, quiz.max_attempts, completion, used + 1))
