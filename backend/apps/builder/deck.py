"""The server's side of the deck rules: `forge_deck`, the Rust crate in `rust/forge-deck`.

The editor runs the same crate (as WebAssembly), so the server and the editor agree on
what a valid deck is and on the publish checklist. The module is optional until the
wheel is part of the API image: callers get `DeckRulesUnavailable` (503), never an
ImportError. See apps/games/sim.py for the same pattern.
"""

import hashlib
import json

from rest_framework.exceptions import APIException, ValidationError

try:
    import forge_deck
except ImportError:  # the wheel isn't built into this environment
    forge_deck = None


class DeckRulesUnavailable(APIException):
    status_code = 503
    default_detail = "The course builder isn't installed on this server yet."


def _module():
    if forge_deck is None:
        raise DeckRulesUnavailable()
    return forge_deck


def format_version() -> int:
    return _module().FORMAT_VERSION


def empty_deck() -> dict:
    return {"format": format_version(), "slides": []}


def normalize(deck) -> dict:
    """The canonical form of `deck`, or a 400 that says what is wrong with it."""
    rules = _module()
    try:
        return json.loads(rules.normalize(json.dumps(deck)))
    except rules.InvalidDeck as exc:
        raise ValidationError({"deck": [str(exc)]}) from exc


def check(deck: dict, context: dict) -> list[dict]:
    rules = _module()
    return json.loads(rules.check(json.dumps(deck), json.dumps(context)))


def stats(deck: dict) -> dict:
    rules = _module()
    return json.loads(rules.stats(json.dumps(deck)))


def learner(deck: dict) -> dict:
    """The deck as learners receive it: no right answers, notes or hidden slides."""
    rules = _module()
    if hasattr(rules, "learner"):
        return json.loads(rules.learner(json.dumps(deck)))
    return _learner_fallback(deck)


def _learner_fallback(deck: dict) -> dict:
    """The same as `forge_deck.learner`, for an API image still on wheels older than 0.2.0
    (they have no `learner`). Decks those wheels accepted hold no questions, but strip
    anyway so nothing private leaks if one does."""
    slides = []
    for slide in deck.get("slides", []):
        if slide.get("hidden"):
            continue
        slide = {k: v for k, v in slide.items() if k != "notes"}
        slide["blocks"] = [
            {k: v for k, v in b.items() if k not in ("correct", "explain")}
            if b.get("type") == "question"
            else b
            for b in slide.get("blocks", [])
        ]
        slides.append(slide)
    return {**deck, "slides": slides}


def grade(deck: dict, block_id: str, choice_ids: list[str]) -> dict:
    """`{correct, correctChoiceIds, explain, xp}`, or a 400 when the answer isn't one a
    learner could give to a question on this deck."""
    rules = _module()
    if not hasattr(rules, "grade"):  # wheels older than 0.2.0
        raise DeckRulesUnavailable()
    try:
        return json.loads(rules.grade(json.dumps(deck), block_id, json.dumps(choice_ids)))
    except rules.InvalidDeck:
        # A fixed message: the learner only needs to know the answer wasn't accepted.
        raise ValidationError(
            {"choiceIds": ["That isn't an answer to a question in this lesson."]}
        ) from None


def voices() -> list[dict]:
    return json.loads(_module().voices())


def sha256(deck: dict) -> str:
    canonical = json.dumps(deck, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()
