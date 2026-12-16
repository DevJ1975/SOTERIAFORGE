"""What of a course can play with no connection, and which files the app must keep for it.

The learner app downloads the files listed here (through `GET /api/assets/<id>/file`) when a
course is opened or assigned, so videos, pictures, narration and slide clips stored on Forge
play on a shop floor with no signal. Content that streams from somewhere else can't be kept
on the device: Vimeo and YouTube videos, links to other sites, SCORM packages and the
simulator. Those lessons are marked as needing a connection, here and in the admin app.

Answers are graded by the server (the answer key never goes to the device), so knowledge
checks, quizzes, slide questions and games always need a connection; they are reported
separately and do not stop a course being offline-ready.
"""

from urllib.parse import urlsplit

from apps.assets.models import Asset, parse_asset_ref

from .models import AU_CONTENT_TYPES, Course, Lesson

# Lesson availability with no connection.
FULL = "full"  # everything in the lesson plays offline
PARTIAL = "partial"  # plays offline, but some slides stream a video or hold a game
NONE = "none"  # needs a connection to open at all

VIMEO_HOSTS = ("vimeo.com",)
YOUTUBE_HOSTS = ("youtube.com", "youtu.be", "youtube-nocookie.com")


def _host_is(host: str, domains: tuple[str, ...]) -> bool:
    host = host.lower()
    return any(host == d or host.endswith(f".{d}") for d in domains)


def link_reason(url: str) -> str:
    """Why a video link can't be kept on the device: vimeo, youtube or link."""
    host = urlsplit(url).hostname or ""
    if _host_is(host, VIMEO_HOSTS):
        return "vimeo"
    if _host_is(host, YOUTUBE_HOSTS):
        return "youtube"
    return "link"


def _deck_media(lesson: Lesson) -> tuple[list, list[str], bool, bool] | None:
    """Asset ids, streaming reasons, has questions, has games for a published deck.

    None when the lesson has no published deck yet.
    """
    from apps.builder import deck as rules
    from apps.builder.models import Deck, SlideClip, SlideNarration

    deck = Deck.objects.select_related("published").filter(lesson=lesson).first()
    if deck is None or deck.published is None:
        return None
    doc = rules.learner(deck.published.doc)
    slides = doc.get("slides", []) or []
    slide_ids = {s.get("id") for s in slides}
    clips = {
        c.slide_id: c.asset_id
        for c in SlideClip.objects.filter(lesson=lesson)
        if c.slide_id in slide_ids
    }
    narration = [
        n.asset_id for n in SlideNarration.objects.filter(lesson=lesson) if n.slide_id in slide_ids
    ]
    ids: list = []
    reasons: list[str] = []
    questions = games = False
    for slide in slides:
        background = slide.get("background") or {}
        if background.get("kind") == "picture":
            ids.append(parse_asset_ref(background.get("assetRef") or ""))
        for block in slide.get("blocks", []) or []:
            kind = block.get("type")
            if kind == "picture":
                ids.append(parse_asset_ref(block.get("assetRef") or ""))
            elif kind == "video" and slide.get("id") not in clips:
                # A clip uploaded for the slide plays in place of its linked video.
                reasons.append(link_reason(block.get("url") or ""))
            elif kind == "game":
                games = True
            elif kind in ("check", "question"):
                questions = True
    ids.extend(clips.values())
    ids.extend(narration)
    return [i for i in ids if i is not None], reasons, questions, games


def lesson_offline(lesson: Lesson) -> dict:
    """One lesson's availability with no connection and the files it needs."""
    ids: list = []
    reasons: list[str] = []
    availability = FULL
    answers_online = lesson.quiz_id is not None
    kind = lesson.content_type
    if hasattr(lesson, "binding") or kind == "scorm":
        availability, reasons = NONE, ["package"]
    elif kind in AU_CONTENT_TYPES:
        availability, reasons = NONE, ["simulation"]
    elif kind == "quiz":
        availability, reasons = NONE, ["quiz"]
    elif kind == "game":
        availability, reasons = NONE, ["game"]
    elif kind == "video":
        asset_id = parse_asset_ref(lesson.asset_ref)
        if lesson.external_url:
            availability, reasons = NONE, [link_reason(lesson.external_url)]
        elif asset_id is not None:
            ids.append(asset_id)
        elif lesson.asset_ref:
            availability, reasons = NONE, [link_reason(lesson.asset_ref)]
    elif kind == "slides":
        media = _deck_media(lesson)
        if media is None:
            availability, reasons = NONE, ["not_published"]
        else:
            ids, stream_reasons, questions, games = media
            answers_online = answers_online or questions or games
            reasons = stream_reasons + (["game"] if games else [])
            if reasons:
                availability = PARTIAL
    return {
        "lessonId": str(lesson.pk),
        "title": lesson.title,
        "contentType": kind,
        "availability": availability,
        # Unique, in order of first use.
        "reasons": list(dict.fromkeys(reasons)),
        "answersNeedConnection": answers_online,
        "assetIds": list(dict.fromkeys(ids)),
    }


def course_offline(course: Course, *, with_assets: bool = True) -> dict:
    """A course's offline report: per lesson, plus the files to download and their size."""
    lessons = (
        Lesson.objects.filter(module__course=course)
        .select_related("binding")
        .order_by("module__order", "module__created_at", "order", "created_at")
    )
    rows = [lesson_offline(lesson) for lesson in lessons]
    wanted = list(dict.fromkeys(i for row in rows for i in row["assetIds"]))
    found = {
        a.pk: a
        for a in Asset.objects.filter(tenant_id=course.tenant_id, pk__in=wanted).only(
            "id", "size", "content_type"
        )
    }
    assets = [found[i] for i in wanted if i in found]
    for row in rows:
        row["assetRefs"] = [f"asset:{i}" for i in row.pop("assetIds") if i in found]
    counts = {FULL: 0, PARTIAL: 0, NONE: 0}
    for row in rows:
        counts[row["availability"]] += 1
    body = {
        "courseId": str(course.pk),
        "title": course.title,
        "status": course.status,
        "offlineReady": bool(rows) and counts[FULL] == len(rows),
        "lessonCount": len(rows),
        "fullLessons": counts[FULL],
        "partialLessons": counts[PARTIAL],
        "onlineLessons": counts[NONE],
        "answersNeedConnection": any(r["answersNeedConnection"] for r in rows),
        "fileCount": len(assets),
        "totalBytes": sum(a.size for a in assets),
        "lessons": rows,
    }
    if with_assets:
        body["assets"] = [
            {"ref": a.ref, "size": a.size, "contentType": a.content_type} for a in assets
        ]
    return body
