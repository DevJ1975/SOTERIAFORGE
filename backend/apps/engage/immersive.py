"""Forge Immersive in a live session: the lesson the class follows and the pointer.

The pointer is the one small piece of shared state every device renders from:
which published lesson version, which scene, which beat, when that beat started (the
server's clock), what learner devices should do (`followMode`), and `seq`, which goes
up on every move. Devices hold the whole lesson from join time, so a move is just this
pointer: they never download a scene mid-class.

The lesson rules are `forge_deck` (rust/forge-deck, `immersive`). Hosts get the full
lesson, answers included. Everyone else gets the learner copy, which has no hunt
targets, answers or presenter notes.
"""

import json
import logging
from datetime import timedelta
from functools import cache
from pathlib import Path

from django.conf import settings
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.builder import deck as rules
from apps.builder.models import Deck, DeckVersion

from .models import Session

logger = logging.getLogger(__name__)


def published_version(tenant, lesson_id) -> DeckVersion:
    """The published version of a lesson's deck in this tenant, or a 400."""
    deck = (
        Deck.objects.select_related("published")
        .filter(tenant=tenant, lesson_id=lesson_id, published__isnull=False)
        .first()
    )
    if deck is None:
        raise ValidationError({"lessonId": ["That lesson has no published deck."]})
    return deck.published


def _call(name: str, doc: dict) -> dict:
    module = rules._module()
    if not hasattr(module, name):
        raise rules.DeckRulesUnavailable("Forge Immersive isn't installed on this server yet.")
    try:
        return json.loads(getattr(module, name)(json.dumps(doc)))
    except module.InvalidDeck as exc:
        # A published deck passed these rules when it was published; if it no longer
        # does, say so without echoing the rule text, and log the detail.
        logger.warning("Published deck can't be played live: %s", exc)
        raise ValidationError(
            {"lesson": ["This lesson can't be played live. Republish it and try again."]}
        ) from None


def full_lesson(version: DeckVersion) -> dict:
    """The lesson in immersive form (format 1 decks are upgraded), answers included."""
    return _call("lesson_normalize", version.doc)


def learner_lesson(version: DeckVersion) -> dict:
    """The lesson as learner devices receive it: no hunt targets, answers or notes."""
    return _call("lesson_learner", version.doc)


def beat_counts(lesson: dict) -> dict[str, int]:
    return {scene["id"]: len(scene.get("beats") or []) for scene in lesson.get("scenes", [])}


def first_scene(lesson: dict) -> str:
    scenes = lesson.get("scenes") or []
    return scenes[0]["id"] if scenes else ""


def check_target(lesson: dict, scene_id: str, beat_index: int) -> None:
    counts = beat_counts(lesson)
    if scene_id not in counts:
        raise ValidationError({"sceneId": ["That scene isn't in this lesson."]})
    # A scene with no beats still has its opening state, beat 0.
    if beat_index >= max(counts[scene_id], 1):
        raise ValidationError({"beatIndex": ["That scene has no beat with this number."]})


def pointer(session: Session) -> dict | None:
    if session.deck_version_id is None:
        return None
    return {
        "lessonId": str(session.deck_version.deck.lesson_id),
        "deckVersionId": str(session.deck_version_id),
        "deckVersion": session.deck_version.number,
        "sceneId": session.scene_id,
        "beatIndex": session.beat_index,
        "beatStartedAt": (session.beat_started_at.isoformat() if session.beat_started_at else None),
        "followMode": session.follow_mode,
        "seq": session.pointer_seq,
    }


def lesson_for(session: Session, *, host: bool) -> dict:
    version = session.deck_version
    return full_lesson(version) if host else learner_lesson(version)


# --- Scene kits --------------------------------------------------------------------
# Kits the server knows, for grading hunts. Phase 2-3 ship the demo kit; the kit library
# (phase 6) adds tenant and stock kits.
KITS_DIR = Path(settings.BASE_DIR) / "data" / "immersive_demo"


@cache
def kits_json() -> str:
    kits = [json.loads(p.read_text()) for p in sorted(KITS_DIR.glob("*.kit.json"))]
    return json.dumps(kits)


def kits_for(lesson: dict) -> list[dict]:
    """The kits a lesson's scenes use (anchors and cameras), for players that don't
    bundle the kit library: the web player."""
    used = {(scene.get("stage") or {}).get("kitRef") for scene in lesson.get("scenes") or []}
    used = {ref.removeprefix("kit:") for ref in used if ref}
    return [kit for kit in json.loads(kits_json()) if kit.get("slug") in used]


# --- Answering beats --------------------------------------------------------------
# A device's clock and the network add a little: answers this late still count.
GRACE_SECONDS = 3


def current_beat(lesson: dict, session: Session) -> tuple[dict, dict] | None:
    """The scene and beat the pointer is on, or None."""
    for scene in lesson.get("scenes", []):
        if scene["id"] == session.scene_id:
            beats = scene.get("beats") or []
            if session.beat_index < len(beats):
                return scene, beats[session.beat_index]
    return None


def find_beat(lesson: dict, beat_id: str) -> tuple[dict, dict] | None:
    for scene in lesson.get("scenes", []):
        for beat in scene.get("beats") or []:
            if beat["id"] == beat_id:
                return scene, beat
    return None


def deadline(session: Session, interaction: dict):
    limit = interaction.get("timeLimitS")
    if not limit or session.beat_started_at is None:
        return None
    return session.beat_started_at + timedelta(seconds=limit)


def is_open(session: Session, interaction: dict, now=None) -> bool:
    ends = deadline(session, interaction)
    now = now or timezone.now()
    return ends is None or now <= ends + timedelta(seconds=GRACE_SECONDS)


def grade(version, beat_id: str, answer: dict) -> dict:
    """The grade of one answer (`forge_deck.lesson_grade`), or a 400 that says why."""
    module = rules._module()
    if not hasattr(module, "lesson_grade"):
        raise rules.DeckRulesUnavailable("Forge Immersive isn't installed on this server yet.")
    try:
        return json.loads(
            module.lesson_grade(json.dumps(version.doc), kits_json(), beat_id, json.dumps(answer))
        )
    except module.InvalidDeck as exc:
        logger.info("Live answer refused for beat %s: %s", beat_id, exc)
        raise ValidationError(
            {"answer": ["That answer doesn't fit this activity. Update the app and try again."]}
        ) from None


def private_result(result: dict, *, revealed: bool) -> dict:
    """What a learner sees of their grade. Hunt targets missed are answers: until the
    reveal, only how many."""
    shown = dict(result)
    if not revealed and shown.get("kind") == "hunt":
        shown["missedCount"] = len(shown.pop("missed", []) or [])
    if not revealed and shown.get("kind") == "sequence":
        shown.pop("correctOrder", None)
    return shown


def results(session: Session, lesson: dict, beat_id: str) -> dict:
    """The class's answers to one beat, for the presenter and the big-screen reveal.
    Counts only: no names. The latest round of the beat."""
    from .models import Attendance, BeatAnswer

    found = find_beat(lesson, beat_id)
    if found is None:
        raise ValidationError({"beatId": ["That beat isn't in this lesson."]})
    _, beat = found
    interaction = beat.get("interaction") or {}
    answers = BeatAnswer.objects.filter(session=session, beat_id=beat_id)
    latest = answers.order_by("-round_started_at").values_list("round_started_at", flat=True)
    round_at = latest.first()
    rows = list(answers.filter(round_started_at=round_at)) if round_at else []
    kind = interaction.get("type")
    out = {
        "beatId": beat_id,
        "kind": kind,
        "prompt": interaction.get("prompt", ""),
        "answered": len(rows),
        "present": Attendance.objects.filter(session=session, removed_at__isnull=True).count(),
        "passed": sum(1 for r in rows if r.passed),
        "averageXp": round(sum(r.xp for r in rows) / len(rows), 1) if rows else 0,
    }
    if kind == "vote":
        counts = {o["id"]: 0 for o in interaction.get("options", [])}
        for r in rows:
            option = r.result.get("optionId")
            if option in counts:
                counts[option] += 1
        out["options"] = [
            {"id": o["id"], "text": o["text"], "count": counts[o["id"]]}
            for o in interaction.get("options", [])
        ]
    elif kind == "hunt":
        scene, _ = found
        labels = {e["id"]: e.get("text") or e.get("label") or e["id"] for e in scene["elements"]}
        out["targets"] = [
            {
                "id": target,
                "text": labels.get(target, target),
                "found": sum(1 for r in rows if target in (r.result.get("found") or [])),
            }
            for target in interaction.get("targets", [])
        ]
    elif kind == "sequence":
        out["steps"] = interaction.get("steps", [])
        out["averageInPlace"] = (
            round(sum(r.result.get("inPlace", 0) for r in rows) / len(rows), 1) if rows else 0
        )
    return out
