"""Card-game config rules: a port of `validateCardGameConfig`
(libs/games/src/lib/card-game.model.ts). Keep the two aligned; the messages match
so authors see the same text from the admin editor, the API and the MCP tools.
"""

import re

from .models import CARD_GAME_KINDS

# A game's read-aloud clip: an uploaded file or an https link (same rule as quiz media,
# apps/assessments/grading.py MEDIA_REF).
MEDIA_REF = re.compile(r"^(asset:[0-9a-fA-F-]{36}|https://\S+)$")


def _text(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _items(value) -> list:
    """List entries that are objects; anything else is reported as a missing field."""
    return [v if isinstance(v, dict) else {} for v in value] if isinstance(value, list) else []


def _number(value) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def _unique(ids: list) -> bool:
    return len({str(i) for i in ids}) == len(ids)


def _flip_reveal(cfg: dict) -> list[str]:
    errors = []
    cards = _items(cfg.get("cards"))
    if not cards:
        errors.append("flip_reveal: at least one card is required")
    for i, card in enumerate(cards):
        if not _text(card.get("id")):
            errors.append(f"flip_reveal.cards[{i}]: id is required")
        if not _text(card.get("label")) and not card.get("imageUrl"):
            errors.append(f"flip_reveal.cards[{i}]: label or imageUrl is required")
        if not _text(card.get("revealText")):
            errors.append(f"flip_reveal.cards[{i}]: revealText is required")
    if cards and not _unique([c.get("id") for c in cards]):
        errors.append("flip_reveal: card ids must be unique")
    visible = cfg.get("visibleCount")
    if visible is not None and (not _number(visible) or visible < 1):
        errors.append("flip_reveal: visibleCount must be >= 1")
    return errors


def _match_pairs(cfg: dict) -> list[str]:
    errors = []
    pairs = _items(cfg.get("pairs"))
    if len(pairs) < 2:
        errors.append("match_pairs: at least 2 pairs are required")
    else:
        for i, pair in enumerate(pairs):
            if not _text(pair.get("id")):
                errors.append(f"match_pairs.pairs[{i}]: id is required")
            for side in ("question", "answer"):
                card = pair.get(side)
                if not isinstance(card, dict) or not _text(card.get("id")):
                    errors.append(f"match_pairs.pairs[{i}].{side}: id is required")
        if not _unique([p.get("id") for p in pairs]):
            errors.append("match_pairs: pair ids must be unique")
    limit = cfg.get("timeLimitSeconds")
    if limit is not None and (not _number(limit) or limit < 0):
        errors.append("match_pairs: timeLimitSeconds must be >= 0")
    return errors


LABEL_ZONES = ("product", "signal", "pictograms", "hazards", "precautions", "supplier", "off")


def _sort_buckets(cfg: dict) -> list[str]:
    errors = []
    cards = _items(cfg.get("cards"))
    buckets = _items(cfg.get("buckets"))
    if not cards:
        errors.append("sort_buckets: at least one card is required")
    if len(buckets) < 2:
        errors.append("sort_buckets: at least 2 buckets are required")
    card_ids = [c.get("id") for c in cards]
    for i, bucket in enumerate(buckets):
        if not _text(bucket.get("id")):
            errors.append(f"sort_buckets.buckets[{i}]: id is required")
        if not _text(bucket.get("label")):
            errors.append(f"sort_buckets.buckets[{i}]: label is required")
        if bucket.get("imageUrl") and not _text(bucket.get("imageAlt")):
            errors.append(f"sort_buckets.buckets[{i}]: a bucket picture needs imageAlt")
        correct = bucket.get("correctCardIds")
        for card_id in correct if isinstance(correct, list) else []:
            if card_id not in card_ids:
                errors.append(
                    f'sort_buckets.buckets[{i}]: correctCardId "{card_id}" not found in cards'
                )
    if not _unique(card_ids):
        errors.append("sort_buckets: card ids must be unique")
    for i, card in enumerate(cards):
        # A picture-only card hides its word for learners who don't read; it still
        # needs the picture, and the label stays as its spoken / screen-reader name.
        if card.get("pictureOnly") and not _text(card.get("imageUrl")):
            errors.append(f"sort_buckets.cards[{i}]: pictureOnly needs imageUrl")
    if cfg.get("layout") == "label":
        # Label Bench: each bucket is a part of the drawn label (LABEL_ZONES in
        # libs/games/src/lib/card-game.model.ts), used once.
        zones = [b.get("zone") for b in buckets]
        if any(z not in LABEL_ZONES for z in zones):
            errors.append(
                "sort_buckets: in label layout every bucket needs a zone "
                f"({', '.join(LABEL_ZONES)})"
            )
        elif len(set(zones)) != len(zones):
            errors.append("sort_buckets: in label layout each zone is used once")
    return errors


def _scenario_cards(cfg: dict) -> list[str]:
    errors = []
    scenarios = _items(cfg.get("scenarios"))
    if not scenarios:
        errors.append("scenario_cards: at least one scenario is required")
    for i, scenario in enumerate(scenarios):
        where = f"scenario_cards.scenarios[{i}]"
        if not _text(scenario.get("id")):
            errors.append(f"{where}: id is required")
        if not _text(scenario.get("prompt")):
            errors.append(f"{where}: prompt is required")
        choices = _items(scenario.get("choices"))
        if len(choices) < 2:
            errors.append(f"{where}: at least 2 choices are required")
            continue
        if not any(c.get("isCorrect") is True for c in choices):
            errors.append(f"{where}: at least one choice must be correct")
        for j, choice in enumerate(choices):
            if not _text(choice.get("id")):
                errors.append(f"{where}.choices[{j}]: id is required")
            if not _text(choice.get("text")):
                errors.append(f"{where}.choices[{j}]: text is required")
    if cfg.get("mode") not in (None, "cards", "story", "document"):
        errors.append("scenario_cards: mode must be cards, story or document")
    if cfg.get("mode") == "document":
        errors.extend(_document(cfg, scenarios))
    return errors


def _document(cfg: dict, scenarios: list) -> list[str]:
    """SDS Explorer: the learner taps a section of the document, so every choice must
    be one of its sections."""
    doc = cfg.get("document")
    sections = _items(doc.get("sections")) if isinstance(doc, dict) else []
    if not isinstance(doc, dict) or not _text(doc.get("title")) or not sections:
        return ["scenario_cards: document mode needs a document with a title and sections"]
    errors = []
    for i, section in enumerate(sections):
        lines = section.get("lines")
        if not _text(section.get("id")) or not _text(section.get("title")):
            errors.append(f"scenario_cards.document.sections[{i}]: id and title are required")
        if not isinstance(lines, list) or not all(isinstance(x, str) for x in lines):
            errors.append(f"scenario_cards.document.sections[{i}]: lines must be text")
    ids = [s.get("id") for s in sections]
    if not _unique(ids):
        errors.append("scenario_cards.document: section ids must be unique")
    for i, scenario in enumerate(scenarios):
        for choice in _items(scenario.get("choices")):
            if choice.get("id") not in ids:
                errors.append(
                    f'scenario_cards.scenarios[{i}]: choice "{choice.get("id")}" '
                    "is not a document section"
                )
    return errors


def _inspect_hotspots(cfg: dict) -> list[str]:
    errors = []
    if not _text(cfg.get("imageUrl")):
        errors.append("inspect_hotspots: imageUrl is required")
    if not _text(cfg.get("imageAlt")):
        errors.append("inspect_hotspots: imageAlt is required")
    spots = _items(cfg.get("spots"))
    if len(spots) < 2:
        errors.append("inspect_hotspots: at least 2 spots are required")
        return errors
    for i, spot in enumerate(spots):
        where = f"inspect_hotspots.spots[{i}]"
        for field in ("id", "label", "finding"):
            if not _text(spot.get(field)):
                errors.append(f"{where}: {field} is required")
        if not isinstance(spot.get("defect"), bool):
            errors.append(f"{where}: defect must be true or false")
        for axis in ("x", "y"):
            value = spot.get(axis)
            if not _number(value) or not 0 <= value <= 100:
                errors.append(f"{where}: {axis} must be between 0 and 100")
    if not _unique([s.get("id") for s in spots]):
        errors.append("inspect_hotspots: spot ids must be unique")
    return errors


_RULES = {
    "flip_reveal": _flip_reveal,
    "match_pairs": _match_pairs,
    "sort_buckets": _sort_buckets,
    "scenario_cards": _scenario_cards,
    "inspect_hotspots": _inspect_hotspots,
}
assert set(_RULES) == set(CARD_GAME_KINDS)


def card_game_errors(config: dict) -> list[str]:
    """Problems with a card-game config; empty when it is valid."""
    kind = config.get("kind")
    if kind not in _RULES:
        return [f"Unknown card game kind {kind!r}."]
    errors = [] if _text(config.get("title")) else [f"{kind}: title is required"]
    mark = config.get("passMark")
    if mark is not None and (
        not isinstance(mark, int) or isinstance(mark, bool) or not 0 <= mark <= 100
    ):
        errors.append(f"{kind}: passMark must be a whole number from 0 to 100")
    audio = config.get("audioUrl")
    if audio is not None and not (isinstance(audio, str) and MEDIA_REF.match(audio)):
        errors.append(f"{kind}: audioUrl must be an uploaded file (asset:<id>) or an https link")
    return errors + _RULES[kind](config)
