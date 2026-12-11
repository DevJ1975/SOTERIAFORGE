"""xAPI statements queued for an external LRS (the `Statement` outbox).

Statements are queued for a tenant when the platform records for everyone
(`XAPI_RECORDING_ENABLED`) or when the tenant has connected its own LRS
(`LrsConnection`, set by a tenant admin). `forward_xapi` delivers them.

Each helper is called inside the transaction that records the event, and each event
has a key so it is queued once however often the request is retried. Actors are the
pseudonymous member account, never a name or email.
"""

import uuid

from django.conf import settings
from django.utils import timezone

from apps.accounts.models import Member
from apps.tenants.rls import bypass

from .models import LrsConnection, Statement

VERB = "http://adlnet.gov/expapi/verbs/"


def _namespace() -> str:
    return settings.XAPI_ACTIVITY_BASE.rstrip("/")


def _actor(member_id, identify_by: str = LrsConnection.IdentifyBy.ACCOUNT) -> dict:
    """Pseudonymous by default. A tenant that connected its own LRS may choose to send
    the work email instead, so its LMS can match learners; members without one are
    still sent by account."""
    if identify_by == LrsConnection.IdentifyBy.EMAIL:
        # A superadmin's own member row is hidden from tenant-scoped reads.
        with bypass():
            email = Member.objects.filter(pk=member_id).values_list("email", flat=True).first()
        if email:
            return {"objectType": "Agent", "mbox": f"mailto:{email}"}
    return {
        "objectType": "Agent",
        "account": {"homePage": _namespace(), "name": str(member_id)},
    }


def _score(pct: int) -> dict:
    return {"raw": pct, "min": 0, "max": 100, "scaled": pct / 100}


def destination(tenant_id) -> str | None:
    """How this tenant's statements identify learners, or None when nothing is queued
    for it (no LRS of its own and platform recording off)."""
    identify_by = (
        LrsConnection.objects.filter(tenant_id=tenant_id, enabled=True)
        .values_list("identify_by", flat=True)
        .first()
    )
    if identify_by:
        return identify_by
    return LrsConnection.IdentifyBy.ACCOUNT if settings.XAPI_RECORDING_ENABLED else None


def recording(tenant_id) -> bool:
    """Whether this tenant's events are queued at all."""
    return destination(tenant_id) is not None


def _cycle(enrollment) -> str:
    """Event-key suffix for a refresher pass, so a recertification is sent again.
    The first pass keeps the keys used before cycles existed."""
    return "" if enrollment.cycle <= 1 else f":c{enrollment.cycle}"


def _queue(tenant_id, event_key: str, payload: dict) -> None:
    """Callers check `recording` first, before building the payload."""
    Statement.objects.get_or_create(
        tenant_id=tenant_id,
        event_key=event_key,
        defaults={"id": payload["id"], "payload": payload, "next_attempt_at": timezone.now()},
    )


def _statement(
    enrollment, verb: str, object_: dict, result: dict, parents=(), identify_by="account"
) -> dict:
    namespace = _namespace()
    extensions = {f"{namespace}/extensions/tenant": str(enrollment.tenant_id)}
    if enrollment.cycle > 1:
        extensions[f"{namespace}/extensions/cycle"] = enrollment.cycle
    context = {"registration": str(enrollment.pk), "extensions": extensions}
    if parents:
        context["contextActivities"] = {
            "parent": [{"objectType": "Activity", "id": parent} for parent in parents]
        }
    statement = {
        "id": str(uuid.uuid4()),
        "actor": _actor(enrollment.member_id, identify_by),
        "verb": {"id": VERB + verb, "display": {"en-US": verb}},
        "object": {"objectType": "Activity", **object_},
        "context": context,
        "timestamp": timezone.now().isoformat(),
    }
    if result:
        statement["result"] = result
    return statement


def _activity(kind: str, pk, activity_type: str | None, title: str) -> dict:
    """An xAPI Activity; the title lets the customer's LRS show something readable."""
    definition: dict = {"name": {"en-US": title[:300]}}
    if activity_type:
        definition["type"] = f"http://adlnet.gov/expapi/activities/{activity_type}"
    return {"id": f"{_namespace()}/{kind}/{pk}", "definition": definition}


def _course(enrollment) -> dict:
    return _activity("courses", enrollment.course_id, "course", enrollment.course.title)


def completed_event(enrollment, lesson, score: int | None) -> None:
    identify_by = destination(enrollment.tenant_id)
    if identify_by is None:
        return
    result: dict = {"completion": True}
    if score is not None:
        result["score"] = _score(score)
    _queue(
        enrollment.tenant_id,
        f"lesson-completed:{enrollment.pk}:{lesson.pk}{_cycle(enrollment)}",
        _statement(
            enrollment,
            "completed",
            _activity("lessons", lesson.pk, "lesson", lesson.title),
            result,
            parents=[f"{_namespace()}/courses/{enrollment.course_id}"],
            identify_by=identify_by,
        ),
    )


def course_completed_event(enrollment, certificate=None) -> None:
    """`completed` on the course; carries the certificate's check code, check page and
    expiry so the customer's LMS can show and verify the credential."""
    identify_by = destination(enrollment.tenant_id)
    if identify_by is None:
        return
    statement = _statement(
        enrollment,
        "completed",
        _course(enrollment),
        {"completion": True},
        identify_by=identify_by,
    )
    if certificate is not None:
        from apps.learning import certificates

        namespace = _namespace()
        extensions = {
            f"{namespace}/extensions/certificate-code": certificates.display_code(certificate.code),
            f"{namespace}/extensions/certificate-url": certificates.verify_url(certificate.code),
        }
        if certificate.expires_on:
            extensions[f"{namespace}/extensions/certificate-expires"] = (
                certificate.expires_on.isoformat()
            )
        statement["result"]["extensions"] = extensions
    _queue(enrollment.tenant_id, f"course-completed:{enrollment.pk}{_cycle(enrollment)}", statement)


def course_started_event(enrollment) -> None:
    """`attempted` on the course, once per pass: the learner's first activity in it."""
    identify_by = destination(enrollment.tenant_id)
    if identify_by is None:
        return
    _queue(
        enrollment.tenant_id,
        f"course-attempted:{enrollment.pk}{_cycle(enrollment)}",
        _statement(enrollment, "attempted", _course(enrollment), {}, identify_by=identify_by),
    )


def quiz_event(attempt) -> None:
    """One `passed` or `failed` per graded attempt, with the score."""
    identify_by = destination(attempt.tenant_id)
    if identify_by is None:
        return
    namespace = _namespace()
    _queue(
        attempt.tenant_id,
        f"quiz-attempt:{attempt.pk}",
        _statement(
            attempt.enrollment,
            "passed" if attempt.passed else "failed",
            _activity("quizzes", attempt.quiz_id, "assessment", attempt.quiz.title),
            {
                "success": attempt.passed,
                "score": _score(attempt.score_pct),
                "extensions": {f"{namespace}/extensions/attempt": attempt.number},
            },
            parents=[f"{namespace}/lessons/{attempt.lesson_id}"],
            identify_by=identify_by,
        ),
    )


def _au_actor(actor: dict, identify_by: str) -> dict:
    """The AU was launched with the pseudonymous account actor (cmi5.actor_for); restate
    it the way this tenant's LRS identifies learners."""
    member_id = (actor.get("account") or {}).get("name")
    return _actor(member_id, identify_by) if member_id else actor


def au_statement_event(tenant_id, stored: dict) -> None:
    """Forward a statement an Assignable Unit sent, as the server stamped it.

    Its `completed` is left out: completing the lesson queues the server's own.
    """
    au_statement_events(tenant_id, [stored])


def au_statement_events(tenant_id, stored: list[dict]) -> None:
    """`au_statement_event` for a whole batch, in one insert. A statement already queued
    (a retried batch) is skipped by the unique `(tenant, event_key)` constraint."""
    identify_by = destination(tenant_id)
    if identify_by is None:
        return
    now = timezone.now()
    rows = []
    for statement in stored:
        if statement["verb"]["id"] == VERB + "completed":
            continue
        payload = {k: v for k, v in statement.items() if k not in {"stored", "authority"}}
        if identify_by != LrsConnection.IdentifyBy.ACCOUNT:
            payload["actor"] = _au_actor(payload["actor"], identify_by)
        rows.append(
            Statement(
                id=payload["id"],
                tenant_id=tenant_id,
                event_key=f"au:{payload['id']}",
                payload=payload,
                next_attempt_at=now,
            )
        )
    Statement.objects.bulk_create(rows, ignore_conflicts=True)
