"""Activity grading on the server: `forge_deck`, the Rust crate in `rust/forge-deck`.

The learner's browser sends what the learner did (where each card went, each OK/Defect
verdict, the final decision), never a score. The score recorded is the one
`forge_deck.grade_activity` computes here from the stored config, so a learner can't
complete an activity by posting `score: 100`. The editor's preview grades with the same
rules (as WebAssembly, and a TypeScript copy held to the same shared test cases).

Learners get the config through `learner_config`, without the answer key of the kinds
the server marks (sort boards, inspections).

When the API image's `forge_deck` wheel predates activity grading (rust-wheels-v0.1.0
has no `grade_activity`), the same rules run in Python below, held to the same shared
cases (rust/forge-deck/tests/fixtures/activity-grading.json) as the Rust and TypeScript
graders. Without it every inspection and sort board answered 503 and could not be passed.
"""

import json
import math

from rest_framework.exceptions import APIException, ValidationError

try:
    import forge_deck
except ImportError:  # the wheel isn't built into this environment
    forge_deck = None


class ActivityRulesUnavailable(APIException):
    status_code = 503
    default_detail = "Activity grading isn't installed on this server yet."


def _module():
    """`forge_deck` when its wheel has the activity rules, else None (the Python copy)."""
    if forge_deck is not None and hasattr(forge_deck, "grade_activity"):
        return forge_deck
    return None


def learner_config(config: dict) -> dict:
    """The config as learners receive it. A config the rules can't read (no kind, an old
    game) is sent as `{}` rather than with its answers."""
    rules = _module()
    if rules is None:
        try:
            return _learner_py(config)
        except _Invalid:
            return {}
    try:
        return json.loads(rules.learner_activity(json.dumps(config)))
    except rules.InvalidDeck:
        return {}


def grade(config: dict, responses: dict) -> dict:
    """The server's grade of a finished run: `kind`, `totalItems`, `correctCount`,
    `score`, `passMark`, `passed`, `unsafe` and per-item `items`. A 400 when the
    responses aren't a run a learner could finish."""
    rules = _module()
    invalid = (_Invalid,) if rules is None else (_Invalid, rules.InvalidDeck)
    try:
        if rules is None:
            return _grade_py(config, responses)
        return json.loads(rules.grade_activity(json.dumps(config), json.dumps(responses)))
    except invalid:
        # A fixed message: the player only sends finished runs, so this is a broken or
        # tampered client, and the learner just needs to know it wasn't accepted.
        raise ValidationError(
            {"responses": ["Those answers aren't a finished run of this activity."]}
        ) from None


# --- The Python copy of rust/forge-deck/src/activity.rs, for wheels without it. ---------

KINDS = ("flip_reveal", "match_pairs", "sort_buckets", "scenario_cards", "inspect_hotspots")
MAX_ACTIVITY_BYTES = 100_000
MAX_RESPONSE_BYTES = 64 * 1024
MAX_MATCH_ATTEMPTS = 10_000
RESPONSE_FIELDS = ("placements", "verdicts", "decision", "choices", "attempts", "revealed")


class _Invalid(Exception):
    pass


def percent(correct: int, total: int) -> int:
    """`Math.round(correct / total * 100)` with JavaScript's doubles (23/40 -> 57)."""
    if total == 0:
        return 0
    x = correct / total * 100.0
    return int(min(100.0, max(0.0, math.floor(x + 0.5))))


def _pass_mark(config: dict) -> int | None:
    raw = config.get("passMark")
    if raw is None:
        return None
    if isinstance(raw, bool) or not isinstance(raw, int) or not 0 <= raw <= 100:
        raise _Invalid("passMark must be a whole number from 0 to 100")
    return raw


def _list(config: dict, key: str) -> list[dict]:
    value = config.get(key) or []
    if not isinstance(value, list) or not all(isinstance(v, dict) for v in value):
        raise _Invalid(f"{key} must be a list")
    for v in value:
        if key != "pairs" and not isinstance(v.get("id"), str):
            raise _Invalid("every item needs an id")
    return value


def _check_config(config) -> dict:
    if not isinstance(config, dict):
        raise _Invalid("not an activity")
    if len(json.dumps(config)) > MAX_ACTIVITY_BYTES:
        raise _Invalid("too large")
    if config.get("kind") not in KINDS:
        raise _Invalid("unknown kind")
    return config


def _learner_py(config: dict) -> dict:
    config = json.loads(json.dumps(_check_config(config)))
    _pass_mark(config)
    if config["kind"] == "sort_buckets":
        for b in _list(config, "buckets"):
            b["correctCardIds"] = []
    elif config["kind"] == "inspect_hotspots":
        for s in _list(config, "spots"):
            s.pop("defect", None)
    return config


def _str_map(r: dict, key: str) -> dict:
    value = r.get(key) or {}
    if not isinstance(value, dict) or not all(isinstance(v, str) for v in value.values()):
        raise _Invalid(f"{key} must map ids to ids")
    return value


def _only(r: dict, allowed: tuple[str, ...]) -> None:
    if any(k not in RESPONSE_FIELDS for k in r):
        raise _Invalid("unknown field")
    used = {
        "placements": bool(r.get("placements")),
        "verdicts": bool(r.get("verdicts")),
        "decision": r.get("decision") is not None,
        "choices": bool(r.get("choices")),
        "attempts": r.get("attempts") is not None,
        "revealed": bool(r.get("revealed")),
    }
    if any(on and name not in allowed for name, on in used.items()):
        raise _Invalid("answers for a different kind of activity")


def _covers(answers: dict, ids: list[str]) -> None:
    if set(answers) != set(ids):
        raise _Invalid("answer every item, and only those")


def _mark(item_id: str, correct: bool, expected: list[str], feedback=None) -> dict:
    mark = {"id": item_id, "correct": correct, "expected": expected}
    if feedback is not None:
        mark["feedback"] = feedback
    return mark


def _grade_py(config: dict, responses: dict) -> dict:
    config = _check_config(config)
    pass_mark = _pass_mark(config)
    if not isinstance(responses, dict) or len(json.dumps(responses)) > MAX_RESPONSE_BYTES:
        raise _Invalid("not answers")
    kind = config["kind"]
    items: list[dict] = []
    unsafe = False
    score: int | None
    if kind == "flip_reveal":
        _only(responses, ("revealed",))
        ids = [c["id"] for c in _list(config, "cards")]
        revealed = responses.get("revealed") or []
        if not isinstance(revealed, list) or not all(isinstance(i, str) for i in revealed):
            raise _Invalid("revealed")
        if set(revealed) != set(ids) or len(set(revealed)) != len(revealed):
            raise _Invalid("turn over every card")
        total = correct = len(ids)
        score = None
    elif kind == "match_pairs":
        _only(responses, ("attempts",))
        n = len(_list(config, "pairs"))
        attempts = responses.get("attempts") or 0
        if isinstance(attempts, bool) or not isinstance(attempts, int):
            raise _Invalid("attempts")
        if n == 0 or attempts < n or attempts > MAX_MATCH_ATTEMPTS:
            raise _Invalid("not a finished run")
        total = correct = n
        score = percent(n, attempts)
    elif kind == "sort_buckets":
        _only(responses, ("placements",))
        cards, buckets = _list(config, "cards"), _list(config, "buckets")
        placements = _str_map(responses, "placements")
        _covers(placements, [c["id"] for c in cards])
        bucket_ids = {b["id"] for b in buckets}
        for card in cards:
            placed = placements[card["id"]]
            if placed not in bucket_ids:
                raise _Invalid("unknown box")
            expected = [b["id"] for b in buckets if card["id"] in (b.get("correctCardIds") or [])]
            items.append(_mark(card["id"], placed in expected, expected))
    elif kind == "scenario_cards":
        _only(responses, ("choices",))
        scenarios = _list(config, "scenarios")
        choices = _str_map(responses, "choices")
        _covers(choices, [s["id"] for s in scenarios])
        for s in scenarios:
            options = s.get("choices") or []
            choice = next((c for c in options if c.get("id") == choices[s["id"]]), None)
            if choice is None:
                raise _Invalid("unknown choice")
            expected = [c["id"] for c in options if c.get("isCorrect") is True]
            items.append(
                _mark(s["id"], choice.get("isCorrect") is True, expected, choice.get("feedback"))
            )
    else:  # inspect_hotspots
        _only(responses, ("verdicts", "decision"))
        spots = _list(config, "spots")
        verdicts = _str_map(responses, "verdicts")
        _covers(verdicts, [s["id"] for s in spots])
        for spot in spots:
            verdict = verdicts[spot["id"]]
            if verdict not in ("ok", "defect"):
                raise _Invalid("mark each spot OK or Defect")
            defect = spot.get("defect") is True
            items.append(
                _mark(spot["id"], (verdict == "defect") == defect, ["defect" if defect else "ok"])
            )
        decision = responses.get("decision")
        if decision not in ("remove", "proceed"):
            raise _Invalid("decide")
        has_defect = any(s.get("defect") is True for s in spots)
        remove = decision == "remove"
        items.append(
            _mark("decision", remove == has_defect, ["remove" if has_defect else "proceed"])
        )
        unsafe = not remove and has_defect
    if items:
        total = len(items)
        correct = sum(1 for i in items if i["correct"])
        score = 0 if unsafe else percent(correct, total)
    if total == 0:
        raise _Invalid("nothing to grade")
    passed = score is None or pass_mark is None or score >= pass_mark
    return {
        "kind": kind,
        "totalItems": total,
        "correctCount": correct,
        "score": score,
        "passMark": pass_mark,
        "passed": passed,
        "unsafe": unsafe,
        "items": items,
    }
