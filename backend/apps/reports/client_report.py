"""The client compliance and competency report: one tenant's training standing.

Compliance is a snapshot taken now: who has finished their assigned training, who is
overdue, and whose practical evaluations are current. Competency and trends cover the
chosen period: quiz attempts, simulator runs and knowledge checks inside it.

Every row comes from the acting tenant only (the queries filter on it and RLS backs that
up). Sizes are a pilot's, so the work is done in Python like `analytics.py`.
"""

import datetime
from collections import defaultdict

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.assessments.models import QuizAttempt
from apps.learning.models import Lesson, LessonProgress
from apps.practical.models import OverallResult, PracticalEvaluation, SkillResult
from apps.practical.skills import SKILLS
from apps.standards.models import AuSession

from .analytics import Scope, _mean, _pct, _rate

DUE_SOON_DAYS = 30
EXPIRING_DAYS = 60
DEFAULT_PERIOD_DAYS = 365
MAX_PERIOD_DAYS = 3 * 366
WEAK_TOPIC_MIN_ANSWERS = 5
WEAK_TOPICS = 5
OVERDUE_LIST = 200


def _version_key(version: str) -> tuple:
    parts = version.split(".")
    return tuple(int(p) if p.isdigit() else -1 for p in parts) if version else (-2,)


def _version_counts(rows) -> list[dict]:
    counts: dict[str, int] = defaultdict(int)
    for row in rows:
        counts[row.app_version] += 1
    return [
        {"version": version, "runs": counts[version]}
        for version in sorted(counts, key=_version_key, reverse=True)
    ]


def _date(request, name: str) -> datetime.date | None:
    raw = request.query_params.get(name)
    if not raw:
        return None
    try:
        return datetime.date.fromisoformat(raw)
    except ValueError as error:
        raise ValidationError({name: "Use a YYYY-MM-DD date."}) from error


def period(request) -> tuple[datetime.date, datetime.date]:
    """The `from`/`to` query dates, defaulting to the last year up to today."""
    today = timezone.localdate()
    end = _date(request, "to") or today
    start = _date(request, "from") or end - datetime.timedelta(days=DEFAULT_PERIOD_DAYS)
    if start > end:
        raise ValidationError({"from": "Must be on or before 'to'."})
    if (end - start).days > MAX_PERIOD_DAYS:
        raise ValidationError({"from": "The period can be at most three years."})
    return start, end


def _months(start: datetime.date, end: datetime.date) -> list[datetime.date]:
    """First days of the months the period touches (the last twelve at most)."""
    months = []
    cursor = start.replace(day=1)
    while cursor <= end:
        months.append(cursor)
        cursor = (cursor + datetime.timedelta(days=32)).replace(day=1)
    return months[-12:]


def _standing(enrollment, now) -> str:
    """completed | overdue | due_soon | on_track for one enrollment."""
    if enrollment.completed_at:
        return "completed"
    if enrollment.due_at and enrollment.due_at < now:
        return "overdue"
    if enrollment.due_at and enrollment.due_at <= now + datetime.timedelta(days=DUE_SOON_DAYS):
        return "due_soon"
    return "on_track"


def _on_time(enrollment) -> bool:
    return bool(
        enrollment.completed_at
        and (enrollment.due_at is None or enrollment.completed_at <= enrollment.due_at)
    )


def _compliance_counts(rows, now) -> dict:
    standings = [_standing(e, now) for e in rows]
    completed = standings.count("completed")
    overdue = standings.count("overdue")
    return {
        "assigned": len(rows),
        "completed": completed,
        "completedOnTime": sum(1 for e in rows if _on_time(e)),
        "overdue": overdue,
        "dueSoon": standings.count("due_soon"),
        "completionRate": _rate(completed, len(rows)),
        # In good standing: finished, or not yet past the due date.
        "complianceRate": _rate(len(rows) - overdue, len(rows)),
    }


def _member_status(counts: dict) -> str:
    if counts["overdue"]:
        return "non_compliant"
    if counts["dueSoon"]:
        return "at_risk"
    return "compliant"


def _practical(scope: Scope, today: datetime.date) -> dict:
    """Each operator's current evaluation per truck type, and per-skill pass rates."""
    evaluations = (
        PracticalEvaluation.objects.filter(tenant=scope.tenant, superseded_by__isnull=True)
        .select_related("operator")
        .order_by("-evaluation_date", "-created_at")
    )
    if scope.course_id or scope.cohort_id:
        evaluations = evaluations.filter(operator_id__in=scope.member_ids)
    latest: dict = {}
    for evaluation in evaluations:
        latest.setdefault((evaluation.operator_id, evaluation.truck_type), evaluation)

    rows = []
    counts = {"current": 0, "expiring": 0, "expired": 0, "needsPractice": 0}
    skill_counts: dict = defaultdict(lambda: [0, 0])
    for evaluation in latest.values():
        if evaluation.result != OverallResult.PASS:
            status = "needs_practice"
            counts["needsPractice"] += 1
        elif evaluation.next_evaluation_due < today:
            status = "expired"
            counts["expired"] += 1
        elif evaluation.next_evaluation_due <= today + datetime.timedelta(days=EXPIRING_DAYS):
            status = "expiring"
            counts["expiring"] += 1
        else:
            status = "current"
            counts["current"] += 1
        for skill_id, _ in SKILLS:
            result = (evaluation.skills.get(skill_id) or {}).get("result")
            if result in (SkillResult.PASS, SkillResult.NEEDS_PRACTICE):
                skill_counts[skill_id][0] += result == SkillResult.PASS
                skill_counts[skill_id][1] += 1
        rows.append(
            {
                "memberId": evaluation.operator_id,
                "memberName": evaluation.operator.label,
                "truckType": evaluation.get_truck_type_display(),
                "site": evaluation.site,
                "evaluationDate": evaluation.evaluation_date,
                "nextEvaluationDue": evaluation.next_evaluation_due,
                "status": status,
            }
        )
    order = {"expired": 0, "needs_practice": 1, "expiring": 2, "current": 3}
    rows.sort(key=lambda r: (order[r["status"]], r["nextEvaluationDue"], r["memberName"].lower()))
    total = len(rows)
    return {
        "operators": len({r["memberId"] for r in rows}),
        **counts,
        "currentRate": _rate(counts["current"] + counts["expiring"], total),
        "certifications": rows,
        "skills": [
            {
                "skillId": skill_id,
                "name": name,
                "observed": skill_counts[skill_id][1],
                "passRate": _rate(*skill_counts[skill_id]) if skill_counts[skill_id][1] else None,
            }
            for skill_id, name in SKILLS
        ],
    }


def _matrix_counts(states: list) -> dict:
    """Training-matrix states (apps.workforce.services.State) rolled up for one group."""
    from apps.workforce.services import State

    required = len(states)
    completed = sum(1 for st in states if st in (State.COMPLETED, State.EXPIRING))
    overdue = states.count(State.OVERDUE)
    expired = states.count(State.EXPIRED)
    return {
        "required": required,
        "completed": completed,
        "overdue": overdue,
        "dueSoon": states.count(State.DUE_SOON),
        "expiring": states.count(State.EXPIRING),
        "expired": expired,
        "completionRate": _rate(completed, required) if required else None,
        "complianceRate": _rate(required - overdue - expired, required) if required else None,
    }


def _worst_first(row: dict) -> tuple:
    rate = row["complianceRate"]
    return (rate is None, rate if rate is not None else 0, row["name"].lower())


def _workforce(scope: Scope, today: datetime.date) -> dict | None:
    """Required training by position and by supervisor, from the training matrix.

    Uses the matrix's own states (`services.state_of`), so these rows agree with the
    matrix screen: a requirement still scheduled for a future start, or no longer
    required, is left out. Only the learners and courses in the report's scope count.
    """
    if not scope.tenant.has_module("training_matrix"):
        return None
    from django.db.models import Q

    from apps.workforce.models import EmployeeProfile, TrainingAssignment
    from apps.workforce.services import State, state_of

    trainings = TrainingAssignment.objects.filter(
        tenant=scope.tenant, member_id__in=scope.member_ids
    ).select_related("enrollment", "position_assignment__position", "member")
    if scope.course_id:
        trainings = trainings.filter(course_id=scope.course_id)
    live = Q(position_assignment__ends_on__isnull=True) | Q(position_assignment__ends_on__gt=today)
    trainings = trainings.filter(live)

    by_position: dict = defaultdict(lambda: {"states": [], "members": set()})
    by_member: dict = defaultdict(list)
    for training in trainings:
        state = state_of(training, today)
        if state in (State.NOT_REQUIRED, State.SCHEDULED):
            continue
        position = training.position_assignment.position
        group = by_position[position.pk]
        group["name"] = position.name
        group["states"].append(state)
        group["members"].add(training.member_id)
        by_member[training.member_id].append(state)

    positions = sorted(
        (
            {
                "positionId": position_id,
                "name": group["name"],
                "learners": len(group["members"]),
                **_matrix_counts(group["states"]),
            }
            for position_id, group in by_position.items()
        ),
        key=_worst_first,
    )

    reports: dict = defaultdict(list)
    profiles = EmployeeProfile.objects.filter(
        tenant=scope.tenant, member_id__in=scope.member_ids, supervisor__isnull=False
    ).select_related("supervisor")
    supervisors = {}
    for profile in profiles:
        supervisors[profile.supervisor_id] = profile.supervisor
        reports[profile.supervisor_id].append(profile.member_id)
    by_supervisor = sorted(
        (
            {
                "supervisorId": supervisor_id,
                "name": supervisors[supervisor_id].label,
                "reports": len(members),
                **_matrix_counts([st for m in members for st in by_member.get(m, [])]),
            }
            for supervisor_id, members in reports.items()
        ),
        key=_worst_first,
    )
    return {"positions": positions, "supervisors": by_supervisor}


def _regulations(scope: Scope, lessons: list, completed_pairs: set) -> list:
    """Per regulation cited on lessons: how many learners finished every cited lesson."""
    by_tag: dict = defaultdict(list)
    for lesson in lessons:
        for tag in lesson.framework_tags or []:
            if isinstance(tag, str) and tag.strip():
                by_tag[tag.strip()].append(lesson)
    enrolled: dict = defaultdict(set)
    for enrollment in scope.enrollments:
        enrolled[enrollment.member_id].add(enrollment.course_id)
    rows = []
    for tag, tagged in by_tag.items():
        courses = {lesson.module.course_id for lesson in tagged}
        learners = {m for m, ids in enrolled.items() if ids & courses}
        covered = 0
        for member_id in learners:
            needed = [lesson for lesson in tagged if lesson.module.course_id in enrolled[member_id]]
            if needed and all((member_id, lesson.pk) in completed_pairs for lesson in needed):
                covered += 1
        rows.append(
            {
                "citation": tag,
                "lessons": len(tagged),
                "learners": len(learners),
                "covered": covered,
                "coverageRate": _rate(covered, len(learners)),
            }
        )
    rows.sort(key=lambda r: (r["coverageRate"], r["citation"]))
    return rows


def build(scope: Scope, start: datetime.date, end: datetime.date) -> dict:
    now = timezone.now()
    today = timezone.localdate()
    enrollments = scope.enrollments
    enrollment_ids = [e.pk for e in enrollments]
    owner = {e.pk: e.member_id for e in enrollments}
    members = {e.member_id: e.member for e in enrollments}
    in_period = {"created_at__date__gte": start, "created_at__date__lte": end}

    # --- compliance ----------------------------------------------------------------
    by_course: dict = defaultdict(list)
    by_member: dict = defaultdict(list)
    for enrollment in enrollments:
        by_course[enrollment.course_id].append(enrollment)
        by_member[enrollment.member_id].append(enrollment)
    totals = _compliance_counts(enrollments, now)

    courses = sorted(
        (
            {"courseId": cid, "title": rows[0].course.title, **_compliance_counts(rows, now)}
            for cid, rows in by_course.items()
        ),
        key=lambda r: r["title"].lower(),
    )

    groups = []
    seen_cohorts: dict = {}
    for member_id, memberships in scope.memberships.items():
        for membership in memberships:
            seen_cohorts.setdefault(membership.cohort_id, (membership.cohort.name, set()))
            seen_cohorts[membership.cohort_id][1].add(member_id)
    for cohort_id, (name, member_ids) in seen_cohorts.items():
        rows = [e for m in member_ids for e in by_member[m]]
        groups.append(
            {"cohortId": cohort_id, "name": name, "learners": len(member_ids)}
            | _compliance_counts(rows, now)
        )
    groups.sort(key=lambda r: r["name"].lower())

    overdue = sorted(
        (
            {
                "memberId": e.member_id,
                "memberName": e.member.label,
                "courseTitle": e.course.title,
                "dueAt": e.due_at,
                "daysOverdue": (now - e.due_at).days,
                "progressPct": e.progress_pct,
            }
            for e in enrollments
            if _standing(e, now) == "overdue"
        ),
        key=lambda r: (-r["daysOverdue"], r["memberName"].lower()),
    )

    lessons = list(
        Lesson.objects.filter(
            tenant=scope.tenant, module__course_id__in=list(by_course)
        ).select_related("module")
    )
    completed_pairs = {
        (owner[enrollment_id], lesson_id)
        for enrollment_id, lesson_id in LessonProgress.objects.filter(
            enrollment__in=enrollment_ids, completed_at__isnull=False
        ).values_list("enrollment_id", "lesson_id")
    }
    practical = _practical(scope, today) if scope.tenant.has_module("practical") else None

    # --- competency ----------------------------------------------------------------
    attempts = list(
        QuizAttempt.objects.filter(enrollment__in=enrollment_ids, **in_period)
        .select_related("quiz")
        .order_by("created_at")
    )
    per_quiz: dict = defaultdict(lambda: defaultdict(list))
    for attempt in attempts:
        per_quiz[attempt.quiz_id][owner[attempt.enrollment_id]].append(attempt)
    quizzes = []
    member_best: dict = defaultdict(list)
    member_passed: dict = defaultdict(int)
    first_pass = [0, 0]
    for by_learner in per_quiz.values():
        title = next(iter(by_learner.values()))[0].quiz.title
        best, passed, first, to_pass = [], 0, 0, []
        for member_id, rows in by_learner.items():
            score = max(a.score_pct for a in rows)
            best.append(score)
            member_best[member_id].append(score)
            first += rows[0].passed
            winning = next((a for a in rows if a.passed), None)
            if winning:
                passed += 1
                member_passed[member_id] += 1
                to_pass.append(rows.index(winning) + 1)
        first_pass[0] += first
        first_pass[1] += len(by_learner)
        quizzes.append(
            {
                "quizTitle": title,
                "learners": len(by_learner),
                "attempts": sum(len(rows) for rows in by_learner.values()),
                "averageBestScore": _mean(best),
                "passRate": _rate(passed, len(by_learner)),
                "firstAttemptPassRate": _rate(first, len(by_learner)),
                "averageAttemptsToPass": round(sum(to_pass) / len(to_pass), 1) if to_pass else None,
            }
        )
    quizzes.sort(key=lambda r: (r["passRate"], r["quizTitle"].lower()))

    first_try = scope.first_try()
    lesson_titles = {lesson.pk: lesson.title for lesson in lessons}
    per_lesson: dict = defaultdict(lambda: [0, 0])
    member_checks: dict = defaultdict(lambda: [0, 0])
    for (enrollment_id, lesson_id), (correct, total) in first_try.items():
        per_lesson[lesson_id][0] += correct
        per_lesson[lesson_id][1] += total
        member_checks[owner[enrollment_id]][0] += correct
        member_checks[owner[enrollment_id]][1] += total
    weak = sorted(
        (
            {
                "lessonTitle": lesson_titles.get(lesson_id, ""),
                "answers": total,
                "firstTryPct": _pct(correct, total),
            }
            for lesson_id, (correct, total) in per_lesson.items()
            if total >= WEAK_TOPIC_MIN_ANSWERS
        ),
        key=lambda r: (r["firstTryPct"], r["lessonTitle"].lower()),
    )[:WEAK_TOPICS]

    runs = list(
        AuSession.objects.filter(
            enrollment__in=enrollment_ids, scenario__isnull=False, challenge="", **in_period
        )
        .exclude(score__isnull=True, success__isnull=True)
        .select_related("lesson")
    )
    per_sim: dict = defaultdict(list)
    member_sim: dict = defaultdict(list)
    for run in runs:
        per_sim[run.lesson_id].append(run)
        if run.score is not None:
            member_sim[owner[run.enrollment_id]].append(run.score)
    simulations = sorted(
        (
            {
                "lessonTitle": rows[0].lesson.title,
                "runs": len(rows),
                "learners": len({r.enrollment_id for r in rows}),
                "averageScore": _mean(r.score for r in rows if r.score is not None),
                "passRate": _rate(
                    sum(1 for r in rows if r.success), sum(1 for r in rows if r.success is not None)
                ),
                # Runs per game version, newest first ("" = a build that sent no version).
                "appVersions": _version_counts(rows),
            }
            for rows in per_sim.values()
        ),
        key=lambda r: r["lessonTitle"].lower(),
    )

    learners = []
    for member_id, rows in by_member.items():
        counts = _compliance_counts(rows, now)
        checks = member_checks[member_id]
        learners.append(
            {
                "memberId": member_id,
                "memberName": members[member_id].label,
                "email": members[member_id].email,
                "assigned": counts["assigned"],
                "completed": counts["completed"],
                "overdue": counts["overdue"],
                "dueSoon": counts["dueSoon"],
                "status": _member_status(counts),
                "averageQuizScore": _mean(member_best[member_id])
                if member_best[member_id]
                else None,
                "quizzesPassed": member_passed[member_id],
                "quizzesTaken": len(member_best[member_id]),
                "firstTryPct": _pct(*checks),
                "simulatorAverage": _mean(member_sim[member_id]) if member_sim[member_id] else None,
            }
        )
    order = {"non_compliant": 0, "at_risk": 1, "compliant": 2}
    learners.sort(key=lambda r: (order[r["status"]], r["memberName"].lower()))

    all_best = [score for scores in member_best.values() for score in scores]
    checks_total = [sum(c for c, _ in first_try.values()), sum(t for _, t in first_try.values())]
    sim_scores = [r.score for r in runs if r.score is not None]

    # --- trends --------------------------------------------------------------------
    months = _months(start, end)
    month_of = lambda moment: timezone.localtime(moment).date().replace(day=1)  # noqa: E731
    completions: dict = defaultdict(int)
    for enrollment in enrollments:
        if enrollment.completed_at:
            completions[month_of(enrollment.completed_at)] += 1
    month_scores: dict = defaultdict(list)
    month_first: dict = defaultdict(lambda: [0, 0])
    for attempt in attempts:
        month = month_of(attempt.created_at)
        month_scores[month].append(attempt.score_pct)
        if attempt.number == 1:
            month_first[month][0] += attempt.passed
            month_first[month][1] += 1

    return {
        "generatedAt": now,
        "tenant": {"id": scope.tenant.id, "name": scope.tenant.name},
        "period": {"from": start, "to": end},
        "filters": {"courseId": scope.course_id, "cohortId": scope.cohort_id},
        "rules": {"dueSoonDays": DUE_SOON_DAYS, "expiringDays": EXPIRING_DAYS},
        "summary": {
            "learners": len(by_member),
            **totals,
            "compliantLearners": sum(1 for r in learners if r["status"] == "compliant"),
            "averageQuizScore": _mean(all_best) if all_best else None,
            "firstAttemptPassRate": _rate(*first_pass) if first_pass[1] else None,
            "knowledgeCheckFirstTryPct": _pct(*checks_total),
            "simulatorAverageScore": _mean(sim_scores) if sim_scores else None,
            "practicalCurrentRate": practical["currentRate"]
            if practical and practical["certifications"]
            else None,
        },
        "compliance": {
            "courses": courses,
            "cohorts": groups,
            "overdue": overdue[:OVERDUE_LIST],
            "overdueTotal": len(overdue),
            "regulations": _regulations(scope, lessons, completed_pairs),
            "practical": practical,
            "workforce": _workforce(scope, today),
        },
        "competency": {
            "quizzes": quizzes,
            "simulations": simulations,
            "weakTopics": weak,
            "learners": learners,
        },
        "trends": [
            {
                "month": month,
                "completions": completions[month],
                "quizAttempts": len(month_scores[month]),
                "averageQuizScore": _mean(month_scores[month]) if month_scores[month] else None,
                "firstAttemptPassRate": _rate(*month_first[month])
                if month_first[month][1]
                else None,
            }
            for month in months
        ],
    }
