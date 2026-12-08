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
