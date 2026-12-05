"""Activity grading on the server: `forge_deck`, the Rust crate in `rust/forge-deck`.

The learner's browser sends what the learner did (where each card went, each OK/Defect
verdict, the final decision), never a score. The score recorded is the one
`forge_deck.grade_activity` computes here from the stored config, so a learner can't
complete an activity by posting `score: 100`. The editor's preview grades with the same
rules (as WebAssembly, and a TypeScript copy held to the same shared test cases).

Learners get the config through `learner_config`, without the answer key of the kinds
the server marks (sort boards, inspections).

Like apps/builder/deck.py, the module is optional until the wheel is in the API image:
callers get `ActivityRulesUnavailable` (503), never an ImportError.
"""

import json

from rest_framework.exceptions import APIException, ValidationError

try:
    import forge_deck
except ImportError:  # the wheel isn't built into this environment
    forge_deck = None


class ActivityRulesUnavailable(APIException):
    status_code = 503
    default_detail = "Activity grading isn't installed on this server yet."


def _module():
    if forge_deck is None or not hasattr(forge_deck, "grade_activity"):
        raise ActivityRulesUnavailable()
    return forge_deck


def learner_config(config: dict) -> dict:
    """The config as learners receive it. A config the rules can't read (no kind, an old
    game) is sent as `{}` rather than with its answers."""
    rules = _module()
    try:
        return json.loads(rules.learner_activity(json.dumps(config)))
    except rules.InvalidDeck:
        return {}


def grade(config: dict, responses: dict) -> dict:
    """The server's grade of a finished run: `kind`, `totalItems`, `correctCount`,
    `score`, `passMark`, `passed`, `unsafe` and per-item `items`. A 400 when the
    responses aren't a run a learner could finish."""
    rules = _module()
    try:
        return json.loads(rules.grade_activity(json.dumps(config), json.dumps(responses)))
    except rules.InvalidDeck:
        # A fixed message: the player only sends finished runs, so this is a broken or
        # tampered client, and the learner just needs to know it wasn't accepted.
        raise ValidationError(
            {"responses": ["Those answers aren't a finished run of this activity."]}
        ) from None
