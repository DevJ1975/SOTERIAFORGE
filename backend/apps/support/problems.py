"""Report a problem: a support ticket that already knows where the learner was.

The learner taps the flag on any page, picks a picture ("the answer is wrong", "video
won't play"...) and optionally types a line. The app sends what it can see about the
spot: the page path, the course and lesson ids, the slide or question on screen, a
game or sim id and its version, the screen size and language. This module turns that
into something support can act on without a back-and-forth:

- it cleans the context (only known keys, short strings, ids that look like ids), so a
  page can't stuff anything it likes into the ticket;
- it looks the course and lesson up *in the reporter's own tenant* and stores their
  titles and the course's content version (docs/course-versioning.md) as they were at
  that moment, so "it was wrong in 1.2.0, fixed in 1.2.1" is answerable later;
- it writes the subject line, e.g. "Problem: The answer is wrong · Forklift · Lesson 3 ·
  slide 7", so the inbox reads like a to-do list;
- it builds the "go to the spot" link straight back to that page (and slide).

The context never holds a query string or a token: only the path. Sign-in links carry
secrets in the query, and a ticket is read by more people than the learner.
"""

import re
import uuid

from django.conf import settings

from apps.accounts.emails import _base_url
from apps.learning.models import Course, Lesson
from apps.tenants import rls

from .models import ProblemReason

# The apps that can file a report; each knows where its own pages live.
APPS = ("learner", "admin", "ios", "android")

# key -> longest string kept. Anything else the client sends is dropped.
TEXT_KEYS = {
    "pageTitle": 200,
    "slideId": 80,
    "slideTitle": 200,
    "questionId": 80,
    "questionText": 300,
    "gameId": 80,
    "gameTitle": 200,
    # A Unity sim or game build's own version (docs/versioning.md), e.g. "1.4.2".
    "buildVersion": 40,
    # The web app build, or the iOS or Android app version ("2.3 (41)", "0.5.0 (5)").
    "appVersion": 40,
    "screen": 20,
    "lang": 10,
}
INT_KEYS = ("slide", "slideCount", "question", "questionCount")
BOOL_KEYS = ("online",)

PATH = re.compile(r"^/[A-Za-z0-9/_\-.~%:@]*$")


def _uuid(value) -> str | None:
    try:
        return str(uuid.UUID(str(value)))
    except (TypeError, ValueError, AttributeError):
        return None


def clean_context(raw) -> dict:
    """Only the keys we know, each trimmed to size. Never raises: a bad value is dropped
    (a report with half its context is still worth more than a 400 on a broken page)."""
    raw = raw if isinstance(raw, dict) else {}
    out: dict = {}
    app = raw.get("app")
    out["app"] = app if app in APPS else "learner"

    path = str(raw.get("path") or "").split("?", 1)[0].split("#", 1)[0][:500]
    if PATH.match(path):
        out["path"] = path

    for key in ("courseId", "lessonId"):
        value = _uuid(raw.get(key))
        if value:
            out[key] = value

    for key, limit in TEXT_KEYS.items():
        value = raw.get(key)
        if isinstance(value, (str, int, float)) and not isinstance(value, bool):
            text = " ".join(str(value).split())[:limit]
            if text:
                out[key] = text

    for key in INT_KEYS:
        value = raw.get(key)
        if isinstance(value, int) and not isinstance(value, bool) and 0 < value < 100_000:
            out[key] = value

    for key in BOOL_KEYS:
        if isinstance(raw.get(key), bool):
            out[key] = raw[key]
    return out


def resolve_location(context: dict, tenant_id: str, member=None) -> dict:
    """Add the course and lesson titles and the course's content version, read from the
    reporter's own tenant. An id from another tenant (or a made-up one) is dropped
    rather than trusted: the ticket would otherwise point support at someone else's
    content."""
    # Read the rows directly with an explicit tenant filter: the learner's request scope
    # would allow it too, but this also runs for the iOS app and in tests.
    with rls.bypass():
        lesson = None
        if lesson_id := context.get("lessonId"):
            lesson = (
                Lesson.objects.select_related("module__course")
                .filter(pk=lesson_id, tenant_id=tenant_id)
                .first()
            )
            if lesson is None:
                context.pop("lessonId")
            else:
                context["lessonTitle"] = lesson.title
                context["lessonType"] = lesson.content_type
                # The lesson's own course wins over whatever course id the page sent.
                context["courseId"] = str(lesson.module.course_id)
        if course_id := context.get("courseId"):
            course = Course.objects.filter(pk=course_id, tenant_id=tenant_id).first()
            if course is None:
                context.pop("courseId")
            else:
                context["courseTitle"] = course.title
                if course.content_version:
                    context["contentVersion"] = course.content_version
        if lesson is not None and member is not None and lesson.content_type in SIM_TYPES:
            _add_sim_run(context, lesson, member)
    return context


# Lessons that run in the cmi5 player (Unity sims and packaged courses).
SIM_TYPES = ("unity", "cmi5")


def _add_sim_run(context: dict, lesson, member) -> None:
    """For a sim, the learner's latest launch: its id, and the sim build's own version
    when the sim reports one (the app-version xAPI extension, docs/versioning.md). The
    Unity build runs inside its own frame, so the page can't see its version; the
    server can, from the session the sim reported into."""
    from apps.standards.models import AuSession

    run = (
        AuSession.objects.filter(lesson=lesson, enrollment__member=member)
        .order_by("-created_at")
        .first()
    )
    if run is None:
        return
    context["simSession"] = str(run.pk)
    # Present once the sim versioning work (app_id/app_version on AuSession) is merged;
    # read defensively so this works before and after.
    for field, key in (("app_id", "simApp"), ("app_version", "buildVersion")):
        value = getattr(run, field, "")
        if value and key not in context:
            context[key] = str(value)[:40]


def reason_label(reason: str) -> str:
    return ProblemReason(reason).label if reason in ProblemReason.values else ""


def where_bits(context: dict) -> list[str]:
    """The spot, biggest first: course, lesson, slide/question, game."""
    bits = []
    if context.get("courseTitle"):
        bits.append(context["courseTitle"])
    if context.get("lessonTitle"):
        bits.append(context["lessonTitle"])
    if context.get("slide"):
        of = f" of {context['slideCount']}" if context.get("slideCount") else ""
        bits.append(f"slide {context['slide']}{of}")
    if context.get("question"):
        of = f" of {context['questionCount']}" if context.get("questionCount") else ""
        bits.append(f"question {context['question']}{of}")
    if context.get("gameTitle"):
        bits.append(context["gameTitle"])
    if not bits and context.get("pageTitle"):
        bits.append(context["pageTitle"])
    if not bits and context.get("path"):
        bits.append(context["path"])
    return bits


def subject_for(reason: str, context: dict) -> str:
    """ "Problem: The answer is wrong · Forklift · Lesson 3 · slide 7" (fits 200)."""
    head = f"Problem: {reason_label(reason) or 'Something else'}"
    where = " · ".join(where_bits(context))
    return (f"{head} · {where}" if where else head)[:200]


def details(context: dict) -> list[str]:
    """One line per fact, for the email and the console. English only: this is read
    by support staff, not by the learner."""
    lines = []
    if context.get("courseTitle"):
        version = f" (content version {context['contentVersion']})"
        lines.append(
            f"Course: {context['courseTitle']}{version if context.get('contentVersion') else ''}"
        )
    if context.get("lessonTitle"):
        kind = f" [{context['lessonType']}]" if context.get("lessonType") else ""
        lines.append(f"Lesson: {context['lessonTitle']}{kind}")
    if context.get("slide"):
        title = f": {context['slideTitle']}" if context.get("slideTitle") else ""
        lines.append(f"Slide: {context['slide']}{title}")
    if context.get("question"):
        text = f": {context['questionText']}" if context.get("questionText") else ""
        lines.append(f"Question: {context['question']}{text}")
    if context.get("simApp") or context.get("simSession"):
        name = context.get("simApp") or "run"
        build = f" {context['buildVersion']}" if context.get("buildVersion") else ""
        session = context.get("simSession", "?")
        lines.append(f"Sim: {name}{build} (session {session})")
    if context.get("gameTitle") or context.get("gameId"):
        build = f" (build {context['buildVersion']})" if context.get("buildVersion") else ""
        lines.append(f"Game or sim: {context.get('gameTitle') or context['gameId']}{build}")
    if context.get("path"):
        lines.append(f"Page: {context['path']}")
    facts = []
    if context.get("app"):
        version = context.get("appVersion")
        facts.append(f"app {context['app']} {version}" if version else f"app {context['app']}")
    if context.get("screen"):
        facts.append(f"screen {context['screen']}")
    if context.get("lang"):
        facts.append(f"language {context['lang']}")
    if context.get("online") is False:
        facts.append("offline")
    if facts:
        lines.append("Device: " + ", ".join(facts))
    return lines


def spot_url(context: dict, member) -> str:
    """A link straight back to the page, and slide, the learner reported from. Empty
    when we don't know the page (the phone apps report the lesson, not a web path)."""
    path = context.get("path")
    app = context.get("app")
    from_app = app in ("ios", "android")
    if not path and from_app and context.get("courseId") and context.get("lessonId"):
        # The same lesson in the web portal: support can open it from any desk.
        path = f"/courses/{context['courseId']}/lessons/{context['lessonId']}"
        app = "learner"
    if not path:
        return ""
    if app == "admin" and member.tenant_id:
        base = f"https://{member.tenant_id}.{settings.ADMIN_ROOT_DOMAIN}"
    else:
        base = _base_url(member)
    # The lesson page opens on this slide (`?slide=` is read by the learner's lesson
    # page), so support sees exactly what the learner saw.
    slide = f"?slide={context['slide']}" if context.get("slide") and app != "admin" else ""
    return f"{base}{path}{slide}"
