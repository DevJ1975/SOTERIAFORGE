import uuid
from datetime import datetime, time

from django.db import IntegrityError, transaction
from django.db.models import Prefetch
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Member
from apps.accounts.permissions import TENANT_STAFF, HasTenantRole, IsActiveMember
from apps.assessments.grading import (
    MalformedQuiz,
    draw,
    draw_seed,
    parse_questions,
    public_question,
)
from apps.assessments.models import CheckAnswer, Quiz, QuizAttempt
from apps.audit.models import record
from apps.games import activity
from apps.games.models import Game
from apps.notify import push

from . import versioning
from .access import (
    Conflict,
    acting_tenant,
    get_course,
    get_lesson,
    listed_courses,
    my_enrollment,
    require_enrollment,
    visible_courses,
)
from .models import (
    AU_CONTENT_TYPES,
    SIGNOFF,
    Enrollment,
    Lesson,
    LessonProgress,
    Module,
    PublishStatus,
)
from .offline import course_offline
from .progress import add_seat_time, complete_lesson, start_new_cycle, touch
from .serializers import (
    ActivityResultSerializer,
    ActivitySubmitSerializer,
    AssignResultSerializer,
    AssignSerializer,
    CompleteSerializer,
    CompletionSerializer,
    CourseOfflineSerializer,
    CourseOfflineSummarySerializer,
    CourseOutlineSerializer,
    CourseSerializer,
    CourseVersionsSerializer,
    EnrollmentSerializer,
    LessonDetailSerializer,
    LessonWriteSerializer,
    ModuleSerializer,
    MyEnrollmentSerializer,
    RetrainResultSerializer,
    RetrainSerializer,
    RuntimeSerializer,
    SeatTimeResultSerializer,
    SeatTimeSerializer,
    lesson_summary,
)


class AuthorWrites:
    """Reads for any active member; writes for tenant staff (and superadmins)."""

    permission_classes = [IsActiveMember, HasTenantRole]
    tenant_roles = TENANT_STAFF

    def get_permissions(self):
        if self.request.method == "GET":
            return [IsActiveMember()]
        return super().get_permissions()


def completed_lesson_ids(enrollment: Enrollment | None) -> set:
    if enrollment is None:
        return set()
    return set(
        LessonProgress.objects.filter(
            enrollment=enrollment, completed_at__isnull=False
        ).values_list("lesson_id", flat=True)
    )


def outline(course, enrollment: Enrollment | None) -> dict:
    done = completed_lesson_ids(enrollment)
    modules = course.modules.prefetch_related(
        Prefetch("lessons", queryset=Lesson.objects.order_by("order", "created_at"))
    )
    return {
        **CourseSerializer(course).data,
        "changelog": course.changelog,
        "modules": [
            {
                **ModuleSerializer(m).data,
                "lessons": [lesson_summary(lesson, done) for lesson in m.lessons.all()],
            }
            for m in modules
        ],
        "enrollment": EnrollmentSerializer(enrollment).data if enrollment else None,
    }


class CourseListView(AuthorWrites, APIView):
    @extend_schema(responses=CourseSerializer(many=True))
    def get(self, request):
        return Response(CourseSerializer(listed_courses(request), many=True).data)

    @extend_schema(request=CourseSerializer, responses={201: CourseSerializer})
    def post(self, request):
        body = CourseSerializer(data=request.data, context={"request": request})
        body.is_valid(raise_exception=True)
        with transaction.atomic():
            course = body.save(tenant=acting_tenant(request), created_by=request.user)
            record(
                action="learning.course.created",
                actor=request.user,
                tenant=request.tenant,
                target=course,
            )
        return Response(CourseSerializer(course).data, status=201)


class CourseDetailView(AuthorWrites, APIView):
    @extend_schema(responses=CourseOutlineSerializer)
    def get(self, request, course_id):
        course = get_course(request, course_id)
        return Response(outline(course, my_enrollment(request, course)))

    @extend_schema(request=CourseSerializer, responses=CourseSerializer)
    def patch(self, request, course_id):
        course = get_course(request, course_id)
        old_status = course.status
        body = CourseSerializer(
            course, data=request.data, partial=True, context={"request": request}
        )
        body.is_valid(raise_exception=True)
        with transaction.atomic():
            course = body.save()
            if course.status != old_status:
                record(
                    action="learning.course.status",
                    actor=request.user,
                    tenant=request.tenant,
                    target=course,
                    old=old_status,
                    new=course.status,
                )
        return Response(CourseSerializer(course).data)


def retraining_due(course) -> list[Enrollment]:
    """Finished passes on an older major version than the course's current one: the
    learners trained before a safety or assessment change (versioning.retraining_due).
    Oldest completion first, so the longest-out-of-date are at the top."""
    finished = (
        Enrollment.objects.filter(course=course, completed_at__isnull=False)
        .exclude(completed_version="")
        .select_related("member")
        .order_by("completed_at")
    )
    return [
        e
        for e in finished
        if versioning.retraining_due(e.completed_version, course.content_version)
    ]


class CourseVersionsView(APIView):
    """A course's version, its changelog, how many learners finished each version, and
    who should retrain after a major (safety or assessment) change. Staff only: it
    names learners."""

    permission_classes = [IsActiveMember, HasTenantRole]
    tenant_roles = TENANT_STAFF

    @extend_schema(responses=CourseVersionsSerializer)
    def get(self, request, course_id):
        course = get_course(request, course_id)
        counts: dict[str, int] = {}
        for version in Enrollment.objects.filter(
            course=course, completed_at__isnull=False
        ).values_list("completed_version", flat=True):
            counts[version] = counts.get(version, 0) + 1

        def newest_first(version: str):
            # Unknown ("" or odd) versions sort last.
            try:
                return (0, tuple(-n for n in versioning.parse_version(version)))
            except versioning.VersionError:
                return (1, ())

        return Response(
            {
                "version": course.content_version,
                "changelog": course.changelog,
                "completions": [
                    {"version": v, "learners": counts[v]} for v in sorted(counts, key=newest_first)
                ],
                "retrainingDue": [
                    {
                        "enrollmentId": e.pk,
                        "memberId": e.member_id,
                        "name": e.member.label,
                        "completedAt": e.completed_at,
                        "completedVersion": e.completed_version,
                    }
                    for e in retraining_due(course)
                ],
            }
        )


class CourseRetrainView(APIView):
    """Reopen chosen learners' finished passes so they retake the course's current
    version, due on `dueOn`. The finished pass is archived first (its certificate and
    CompletionRecord keep the old version), exactly as a refresher does. Only passes
    that are really due for retraining are reopened; anything else is counted as
    skipped, so a stale list in the browser can't reopen a current pass."""

    permission_classes = [IsActiveMember, HasTenantRole]
    tenant_roles = TENANT_STAFF

    @extend_schema(request=RetrainSerializer, responses=RetrainResultSerializer)
    def post(self, request, course_id):
        course = get_course(request, course_id)
        body = RetrainSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        wanted = set(body.validated_data["enrollmentIds"])
        due = {e.pk: e for e in retraining_due(course) if e.pk in wanted}
        # Due at the end of the chosen day in the server's time zone, like matrix due dates.
        due_at = timezone.make_aware(
            datetime.combine(body.validated_data["dueOn"], time(23, 59, 59))
        )
        reopened = 0
        with transaction.atomic():
            for enrollment in due.values():
                if start_new_cycle(
                    enrollment, due_at=due_at, reason="content-update", actor=request.user
                ):
                    reopened += 1
            record(
                action="learning.course.retrain",
                actor=request.user,
                tenant=request.tenant,
                target=course,
                version=course.content_version,
                reopened=reopened,
                skipped=len(wanted) - reopened,
            )
        return Response({"reopened": reopened, "skipped": len(wanted) - reopened})


class CourseOfflineView(APIView):
    """What of a course plays with no connection, and the files the app keeps for it."""

    permission_classes = [IsActiveMember]

    @extend_schema(responses=CourseOfflineSerializer)
    def get(self, request, course_id):
        return Response(course_offline(get_course(request, course_id)))


class CoursesOfflineView(APIView):
    """Admin: which of the tenant's courses are fully offline-ready, and what isn't."""

    permission_classes = [IsActiveMember, HasTenantRole]
    tenant_roles = TENANT_STAFF

    @extend_schema(responses=CourseOfflineSummarySerializer(many=True))
    def get(self, request):
        courses = visible_courses(request).order_by("title")
        return Response([course_offline(c, with_assets=False) for c in courses])


class ModuleCreateView(AuthorWrites, APIView):
    @extend_schema(request=ModuleSerializer, responses={201: ModuleSerializer})
    def post(self, request, course_id):
        course = get_course(request, course_id)
        body = ModuleSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        module = body.save(tenant=course.tenant, course=course)
        return Response(ModuleSerializer(module).data, status=201)


class ModuleDetailView(AuthorWrites, APIView):
    @extend_schema(request=ModuleSerializer, responses=ModuleSerializer)
    def patch(self, request, module_id):
        module = get_object_or_404(Module, tenant=acting_tenant(request), pk=module_id)
        body = ModuleSerializer(module, data=request.data, partial=True)
        body.is_valid(raise_exception=True)
        return Response(ModuleSerializer(body.save()).data)

    @extend_schema(responses={204: None})
    def delete(self, request, module_id):
        module = get_object_or_404(Module, tenant=acting_tenant(request), pk=module_id)
        delete_authored(request, module, "learning.module.deleted")
        return Response(status=204)


def delete_authored(request, obj, action: str) -> None:
    """Delete a module or lesson, unless learners already have progress on it."""
    try:
        with transaction.atomic():
            record(action=action, actor=request.user, tenant=request.tenant, target=obj)
            obj.delete()
    except ProtectedError as exc:
        raise Conflict(
            "Learners have progress here, so it can't be deleted. Unpublish the course instead."
        ) from exc


def resolve_quiz(request, data: dict) -> dict:
    """Swap `quizId` for the acting tenant's quiz (404-like 400 if it isn't theirs)."""
    if "quizId" not in data:
        return data
    quiz_id = data.pop("quizId")
    if quiz_id is None:
        data["quiz"] = None
        return data
    quiz = Quiz.objects.filter(tenant=acting_tenant(request), pk=quiz_id).first()
    if quiz is None:
        raise ValidationError({"quizId": ["No such quiz."]})
    data["quiz"] = quiz
    return data


def lesson_detail(lesson: Lesson, enrollment: Enrollment | None) -> dict:
    progress = (
        LessonProgress.objects.filter(enrollment=enrollment, lesson=lesson).first()
        if enrollment
        else None
    )
    quiz = None
    if lesson.quiz is not None:
        answers = (
            CheckAnswer.objects.filter(enrollment=enrollment, lesson=lesson, cycle=enrollment.cycle)
            if enrollment
            else []
        )
        try:
            bank = parse_questions(lesson.quiz.questions)
        except MalformedQuiz:
            bank = []  # grading refuses it too; authors see the problem on save
        if lesson.quiz.draw_count and lesson.content_type == "quiz" and enrollment:
            # A question bank: show this learner's next attempt's draw, the same one
            # the attempt is graded on (apps.assessments.views.attempt_questions).
            used = QuizAttempt.objects.filter(
                enrollment=enrollment, quiz=lesson.quiz, cycle=enrollment.cycle
            ).count()
            bank = draw(
                bank, lesson.quiz.draw_count, draw_seed(enrollment.pk, enrollment.cycle, used + 1)
            )
        questions = [public_question(q) for q in bank]
        quiz = {
            "id": str(lesson.quiz.pk),
            "title": lesson.quiz.title,
            "mode": "graded" if lesson.content_type == "quiz" else "check",
            "passThreshold": lesson.quiz.pass_threshold,
            "maxAttempts": lesson.quiz.max_attempts,
            "questions": questions,
            "drawn": bool(lesson.quiz.draw_count and lesson.content_type == "quiz" and enrollment),
            "answered": {
                a.question_id: {"firstCorrect": a.first_correct, "solved": a.solved_at is not None}
                for a in answers
            },
        }
    return {
        "id": str(lesson.pk),
        "courseId": str(lesson.module.course_id),
        "moduleId": str(lesson.module_id),
        "moduleTitle": lesson.module.title,
        "moduleLabel": lesson.module.label,
        "title": lesson.title,
        "order": lesson.order,
        "contentType": lesson.content_type,
        "assetRef": lesson.asset_ref,
        "externalUrl": lesson.external_url,
        "scormVersion": lesson.scorm_version,
        "standardsManaged": hasattr(lesson, "binding"),
        "estimatedMinutes": lesson.estimated_minutes,
        "xpReward": lesson.xp_reward,
        "frameworkTags": lesson.framework_tags,
        "keyPoints": lesson.key_points,
        "transcript": lesson.transcript,
        # Accessible alternatives: a learner who can't use this simulator does one of
        # these instead, and the course counts it for this lesson.
        "alternatives": [
            {"id": str(alt.pk), "title": alt.title} for alt in lesson.alternatives.all()
        ],
        "alternativeFor": str(lesson.alternative_for_id) if lesson.alternative_for_id else None,
        "quiz": quiz,
        "progress": {
            "completedAt": progress.completed_at.isoformat() if progress.completed_at else None,
            "score": progress.score,
            "runtime": progress.runtime,
        }
        if progress
        else None,
    }


class LessonCreateView(AuthorWrites, APIView):
    @extend_schema(request=LessonWriteSerializer, responses={201: LessonDetailSerializer})
    def post(self, request, module_id):
        module = get_object_or_404(Module, tenant=acting_tenant(request), pk=module_id)
        body = LessonWriteSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = resolve_quiz(request, dict(body.validated_data))
        lesson = Lesson.objects.create(tenant=module.tenant, module=module, **data)
        return Response(lesson_detail(lesson, None), status=201)


class LessonDetailView(AuthorWrites, APIView):
    @extend_schema(responses=LessonDetailSerializer)
    def get(self, request, lesson_id):
        lesson = get_lesson(request, lesson_id)
        return Response(lesson_detail(lesson, my_enrollment(request, lesson.module.course)))

    @extend_schema(request=LessonWriteSerializer, responses=LessonDetailSerializer)
    def patch(self, request, lesson_id):
        lesson = get_lesson(request, lesson_id)
        body = LessonWriteSerializer(lesson, data=request.data, partial=True)
        body.is_valid(raise_exception=True)
        if hasattr(lesson, "binding") and any(
            field in body.validated_data
            for field in {"content_type", "scorm_version", "quizId", "asset_ref", "external_url"}
        ):
            raise Conflict("Package lessons have immutable content. Attach a new package version.")
        for field, value in resolve_quiz(request, dict(body.validated_data)).items():
            setattr(lesson, field, value)
        lesson.save()
        return Response(lesson_detail(lesson, None))

    @extend_schema(responses={204: None})
    def delete(self, request, lesson_id):
        lesson = get_lesson(request, lesson_id)
        if hasattr(lesson, "binding"):
            raise Conflict("Detach the package from this lesson before deleting it.")
        delete_authored(request, lesson, "learning.lesson.deleted")
        return Response(status=204)


class EnrollView(APIView):
    """Self-enrollment in a published course. Idempotent: never resets progress."""

    @extend_schema(request=None, responses={200: EnrollmentSerializer, 201: EnrollmentSerializer})
    def post(self, request, course_id):
        course = get_course(request, course_id)
        if course.status != PublishStatus.PUBLISHED:
            raise Conflict("Only published courses take enrollments.")
        enrollment, created = Enrollment.objects.get_or_create(
            course=course, member=request.user, defaults={"tenant": course.tenant}
        )
        return Response(EnrollmentSerializer(enrollment).data, status=201 if created else 200)


class AssignView(APIView):
    """Staff assign a course to members (port of `assignCourse`). Existing
    enrollments keep their progress; only new ones are created."""

    permission_classes = [IsActiveMember, HasTenantRole]
    tenant_roles = TENANT_STAFF

    @extend_schema(request=AssignSerializer, responses=AssignResultSerializer)
    def post(self, request, course_id):
        course = get_course(request, course_id)
        if course.status != PublishStatus.PUBLISHED:
            raise Conflict("Publish the course before assigning it.")
        body = AssignSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        ids = set(body.validated_data["memberIds"])
        members = list(Member.objects.filter(tenant=course.tenant, pk__in=ids))
        if len(members) != len(ids):
            raise ValidationError({"memberIds": ["Some members aren't in this tenant."]})

        assigned = skipped = 0
        with transaction.atomic():
            for member in members:
                try:
                    with transaction.atomic():
                        enrollment = Enrollment.objects.create(
                            tenant=course.tenant,
                            course=course,
                            member=member,
                            assigned_by=request.user,
                            due_at=body.validated_data.get("dueAt"),
                        )
                        push.training_assigned(enrollment)
                    assigned += 1
                except IntegrityError:
                    skipped += 1
            record(
                action="learning.course.assigned",
                actor=request.user,
                tenant=request.tenant,
                target=course,
                assigned=assigned,
                skipped=skipped,
            )
        return Response({"assigned": assigned, "skipped": skipped})


class MyEnrollmentsView(APIView):
    """The signed-in learner's courses with progress and the next lesson (Home)."""

    @extend_schema(responses=MyEnrollmentSerializer(many=True))
    def get(self, request):
        tenant = acting_tenant(request)
        enrollments = list(
            Enrollment.objects.filter(
                tenant=tenant, member=request.user, course__status=PublishStatus.PUBLISHED
            ).select_related("course")
        )
        # Three queries however many enrollments: enrollments, completed lessons, lessons.
        done: set = set(
            LessonProgress.objects.filter(
                enrollment__in=enrollments, completed_at__isnull=False
            ).values_list("enrollment_id", "lesson_id")
        )
        lessons_by_course: dict = {}
        for lsn in (
            Lesson.objects.filter(module__course__in=[e.course_id for e in enrollments])
            .select_related("module")
            .order_by("module__order", "module__created_at", "order", "created_at")
        ):
            lessons_by_course.setdefault(lsn.module.course_id, []).append(lsn)
        # An accessible alternative is never "next", and doing it counts for its lesson.
        alternatives: dict = {}
        for course_lessons in lessons_by_course.values():
            for lsn in course_lessons:
                if lsn.alternative_for_id:
                    alternatives.setdefault(lsn.alternative_for_id, []).append(lsn.pk)

        def finished(enrollment, lsn) -> bool:
            return (enrollment.pk, lsn.pk) in done or any(
                (enrollment.pk, alt) in done for alt in alternatives.get(lsn.pk, [])
            )

        result = []
        for enrollment in enrollments:
            next_lesson = next(
                (
                    lsn
                    for lsn in lessons_by_course.get(enrollment.course_id, [])
                    if not lsn.alternative_for_id and not finished(enrollment, lsn)
                ),
                None,
            )
            result.append(
                {
                    **EnrollmentSerializer(enrollment).data,
                    "course": {"id": str(enrollment.course.pk), "title": enrollment.course.title},
                    "nextLesson": {
                        "id": str(next_lesson.pk),
                        "title": next_lesson.title,
                        "moduleTitle": next_lesson.module.title,
                        "moduleLabel": next_lesson.module.label,
                        "estimatedMinutes": next_lesson.estimated_minutes,
                    }
                    if next_lesson
                    else None,
                }
            )
        return Response(result)


class LessonCompleteView(APIView):
    """Completion for content without a quiz (video, SCORM, cmi5, game, Unity).

    Lessons with a quiz complete only through grading, so a client can't skip it.
    """

    @extend_schema(request=CompleteSerializer, responses=CompletionSerializer)
    def post(self, request, lesson_id):
        lesson = get_lesson(request, lesson_id)
        if hasattr(lesson, "binding"):
            raise Conflict("Complete this SCORM lesson inside its player.")
        if lesson.content_type in AU_CONTENT_TYPES:
            # Only the statements the content sends can complete it (apps/standards/cmi5.py).
            raise Conflict("Complete this lesson inside its player.")
        if lesson.quiz_id is not None:
            raise Conflict("Finish this lesson's quiz to complete it.")
        if lesson.content_type == SIGNOFF:
            # A floor check is done when a supervisor signs it off (floor_checks.py).
            raise Conflict("Your supervisor signs this lesson off after the floor check.")
        if lesson.content_type == "game":
            # The server grades activities from the learner's answers (LessonActivityView).
            raise Conflict("Send this activity's answers to complete it.")
        enrollment = require_enrollment(request, lesson.module.course)
        body = CompleteSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        result = complete_lesson(enrollment, lesson, score=body.validated_data.get("score"))
        return Response(result.as_json())


class LessonSeatTimeView(APIView):
    """Seat time: the lesson player reports the seconds a lesson was open and in view.

    Sent every 30 seconds or so while the page is visible. The server caps each beat by
    the wall clock (apps/learning/progress.py `add_seat_time`), so the total can be
    trusted for contact-hour records.
    """

    @extend_schema(request=SeatTimeSerializer, responses=SeatTimeResultSerializer)
    def post(self, request, lesson_id):
        lesson = get_lesson(request, lesson_id)
        enrollment = require_enrollment(request, lesson.module.course)
        body = SeatTimeSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        total = add_seat_time(enrollment, lesson, body.validated_data["seconds"])
        return Response({"secondsSpent": total})


def lesson_game_id(lesson: Lesson) -> uuid.UUID | None:
    """The game an activity lesson points at; None for an empty or legacy reference."""
    try:
        return uuid.UUID(lesson.asset_ref)
    except ValueError:
        return None


class LessonActivityView(APIView):
    """Grades a finished run of an activity lesson (`game`) and completes the lesson.

    The learner's answers come in; the score is computed here by `forge_deck` from the
    stored config (apps/games/activity.py). The first run that passes completes the
    lesson with its score. Later runs are graded as practice and change nothing.
    Each item's right answer is returned only once the lesson is complete, so a failed
    run below the pass mark can't be turned into a perfect one by copying the key.
    """

    @extend_schema(request=ActivitySubmitSerializer, responses=ActivityResultSerializer)
    def post(self, request, lesson_id):
        lesson = get_lesson(request, lesson_id)
        if lesson.content_type != "game":
            raise Conflict("This lesson isn't an activity.")
        if lesson.quiz_id is not None:
            raise Conflict("Finish this lesson's quiz to complete it.")
        enrollment = require_enrollment(request, lesson.module.course)
        body = ActivitySubmitSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        game_id = lesson_game_id(lesson)
        game = Game.objects.filter(tenant=lesson.tenant, pk=game_id).first() if game_id else None
        if game is None:
            raise Conflict("This lesson has no activity yet.")
        result = activity.grade(game.config, body.validated_data["responses"])
        done_before = LessonProgress.objects.filter(
            enrollment=enrollment, lesson=lesson, completed_at__isnull=False
        ).exists()
        completion = None
        if result["passed"] and not done_before:
            completion = complete_lesson(enrollment, lesson, score=result["score"]).as_json()
        else:
            touch(enrollment)
        if not (done_before or completion):
            for item in result["items"]:
                item["expected"] = []
        return Response({"result": result, "completion": completion})


class LessonRuntimeView(APIView):
    """Saves SCORM/cmi5 runtime state so the player resumes where the learner left off."""

    @extend_schema(request=RuntimeSerializer, responses={204: None})
    def put(self, request, lesson_id):
        lesson = get_lesson(request, lesson_id)
        if hasattr(lesson, "binding"):
            raise Conflict("Save this SCORM lesson through its active launch.")
        if lesson.content_type == SIGNOFF:
            # The runtime of a floor check holds the supervisor's sign-off record; the
            # learner must not be able to write (or wipe) it.
            raise Conflict("Your supervisor signs this lesson off after the floor check.")
        enrollment = require_enrollment(request, lesson.module.course)
        body = RuntimeSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        LessonProgress.objects.update_or_create(
            enrollment=enrollment,
            lesson=lesson,
            defaults={"runtime": body.validated_data["cmi"]},
            create_defaults={"tenant": enrollment.tenant, "runtime": body.validated_data["cmi"]},
        )
        touch(enrollment)
        return Response(status=204)
