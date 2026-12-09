"""Forge Immersive lessons (deck format 2) in the course builder.

A slide lesson's draft is either a format 1 deck (slides) or a format 2 lesson (scenes).
The Mac studio and Claude (through the Forge MCP) edit format 2 drafts the same way:
lists of edit ops based on a revision. The server keeps which revision last changed each
scene, so ops based on an older revision still go on top when they touch none of the
scenes changed since; otherwise the answer is 409 and the client re-reads.

Publishing stays with a person (the builder's publish endpoint).
"""

import json

from rest_framework.exceptions import ValidationError

from apps.engage.immersive import kits_json
from apps.learning.access import Conflict

from . import deck as rules
from .models import Deck

WHOLE = "*"  # scene_revisions key for a write that replaced the whole lesson
DARK = "#14181F"


def is_lesson(doc: dict | None) -> bool:
    return isinstance(doc, dict) and doc.get("format") == 2


def _module():
    module = rules._module()
    if not hasattr(module, "lesson_try_apply_ops"):
        raise rules.DeckRulesUnavailable("Forge Immersive isn't installed on this server yet.")
    return module


def normalize(doc) -> dict:
    """The canonical form of a format 2 lesson, or a 400 that says what is wrong."""
    module = _module()
    text = json.dumps(doc)
    problem = module.lesson_problem(text)  # an author-facing message, returned as data
    if problem is not None:
        raise ValidationError({"deck": [problem]})
    return json.loads(module.lesson_normalize(text))


def starter(title: str) -> dict:
    """A new lesson: one title scene with one beat."""
    return normalize(
        {
            "format": 2,
            "scenes": [
                {
                    "id": "intro",
                    "title": title,
                    "stage": {"kind": "flat", "background": {"kind": "color", "color": DARK}},
                    "panel": {"layout": "title", "dock": "full", "blocks": []},
                    "beats": [{"id": "intro-b1"}],
                }
            ],
        }
    )


def kit_problems(doc: dict) -> list[str]:
    module = _module()
    try:
        return json.loads(module.lesson_check_kits(json.dumps(doc), kits_json()))
    except module.InvalidDeck as exc:
        return [str(exc)]


def issues(doc: dict) -> list[dict]:
    """Publish checklist for a format 2 lesson, in the builder's issue shape."""
    return [
        {
            "severity": "blocker",
            "code": "kit_reference",
            "message": message,
            "slideId": None,
            "blockId": None,
        }
        for message in kit_problems(doc)
    ]


def stats(doc: dict) -> dict:
    """The builder's stats, counted over scenes (a scene stands in for a slide)."""
    scenes = doc.get("scenes") or []
    beats = [b for s in scenes for b in s.get("beats") or []]
    scripts = [(b.get("narration") or {}).get("script") or "" for b in beats]
    words = sum(
        len(str(block.get("text") or "").split())
        for s in scenes
        for block in (s.get("panel") or {}).get("blocks") or []
    )
    narration_chars = sum(len(t) for t in scripts)
    return {
        "slides": len(scenes),
        "visibleSlides": sum(1 for s in scenes if not s.get("hidden")),
        "words": words,
        "narrationChars": narration_chars,
        "narratedSlides": sum(
            1
            for s in scenes
            if any((b.get("narration") or {}).get("script") for b in s.get("beats") or [])
        ),
        "questions": sum(1 for b in beats if b.get("interaction")),
        "videos": sum(1 for s in scenes if (s.get("stage") or {}).get("kind") == "video"),
        "pictures": 0,
        # About 150 spoken words a minute, and a minute for each interaction.
        "estimatedMinutes": max(
            1, round(narration_chars / 5 / 150) + sum(1 for b in beats if b.get("interaction"))
        ),
    }


def outline(doc: dict) -> dict:
    """A compact map of a lesson: what Claude reads before editing."""
    scenes = []
    for scene in doc.get("scenes") or []:
        stage = scene.get("stage") or {}
        beats = []
        for beat in scene.get("beats") or []:
            interaction = beat.get("interaction")
            beats.append(
                {
                    "id": beat["id"],
                    "camera": beat.get("camera"),
                    "narration": ((beat.get("narration") or {}).get("script") or "")[:160],
                    "interaction": (
                        {"type": interaction.get("type"), "prompt": interaction.get("prompt", "")}
                        if interaction
                        else None
                    ),
                }
            )
        scenes.append(
            {
                "id": scene["id"],
                "title": scene.get("title", ""),
                "stage": stage.get("kind"),
                "kitRef": stage.get("kitRef"),
                "hidden": bool(scene.get("hidden")),
                "elements": [
                    {"id": e["id"], "type": e.get("type"), "anchor": e.get("anchor")}
                    for e in scene.get("elements") or []
                ],
                "beats": beats,
                "next": scene.get("next") or [],
            }
        )
    return {"scenes": scenes}


def plan(doc: dict, scene_id: str, beat_index: int) -> dict:
    """What is on screen at one beat (the renderers draw exactly this)."""
    scene = next((s for s in doc.get("scenes") or [] if s.get("id") == scene_id), None)
    if scene is None:
        raise ValidationError({"scene": [f'No scene "{scene_id}" in this lesson.']})
    if beat_index >= max(len(scene.get("beats") or []), 1):
        raise ValidationError({"beat": [f"Scene {scene_id} has no beat {beat_index + 1}."]})
    return json.loads(_module().lesson_plan(json.dumps(doc), scene_id, beat_index))


def replaced(deck: Deck) -> None:
    """Record a write that replaced the whole lesson (call after bumping the revision)."""
    deck.scene_revisions = {WHOLE: deck.revision}


def apply_ops(deck: Deck, base_revision: int, ops: list[dict], member) -> list[str]:
    """Apply `ops` to a locked format 2 draft based on `base_revision`; returns the scene
    ids changed. 409 when the draft changed since in a way these ops touch."""
    if not is_lesson(deck.draft):
        raise Conflict("This lesson is a slide deck; only Forge Immersive lessons take edits.")
    if base_revision > deck.revision:
        raise Conflict("That revision doesn't exist yet. Re-read the lesson and try again.")
    stale = base_revision < deck.revision
    touched = deck.scene_revisions or {}
    if stale and touched.get(WHOLE, 0) > base_revision:
        raise Conflict("The whole lesson was replaced since that revision. Re-read it first.")
    # The failure message comes back as data (author-facing), not as an exception.
    applied, problem = _module().lesson_try_apply_ops(json.dumps(deck.draft), json.dumps(ops))
    if problem is not None:
        if stale:  # most likely about something changed since; re-reading tells
            raise Conflict(
                f"The lesson changed since revision {base_revision} and these edits no longer "
                f"apply ({problem}). Re-read it and try again."
            )
        raise ValidationError({"ops": [problem]})
    result = json.loads(applied)
    changed = result["changedSceneIds"]
    if stale:
        clash = [s for s in changed if touched.get(s, 0) > base_revision]
        if clash:
            raise Conflict(
                "Someone changed "
                + ", ".join(f"scene {s}" for s in clash)
                + f" since revision {base_revision}. Re-read the lesson and try again."
            )
    if not changed:
        return []
    deck.revision += 1
    deck.draft = result["lesson"]
    deck.format_version = 2
    deck.updated_by = member
    deck.scene_revisions = {**touched, **{s: deck.revision for s in changed}}
    deck.save()
    return changed
