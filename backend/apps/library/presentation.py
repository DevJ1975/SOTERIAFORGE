"""What the data-driven Unity player shows for a scenario: labels, prompts, feedback.

A forge-sim scenario holds only ids, points and order (the rules never read text).
The presentation sits beside it on `standards.Scenario.presentation` and reaches the
player in the cmi5 launch data, so a new module is data, not a new build.

Every piece of learner-facing text is a locale map, `{"en": "...", "es": "..."}`.
The default locale must always be present; the player falls back to it.

    {
      "player": 1,                      # lowest player contract version that can show it
      "kind": "procedure" | "quiz",
      "defaultLocale": "en",
      "title": L, "briefing": L,
      "steps":      {"<step id>": {"label": L, "hint": L?, "why": L?, "fault": "<id>"?}},
      "deductions": {"<id>": {"label": L, "feedback": L?, "question": "<step id>"?}},
      "faults":     {"<id>": {"briefing": L}},
      "questions":  [{"step": "<step id>", "prompt": L, "why": L?}]      # quiz only
    }
"""

from rest_framework.exceptions import ValidationError

PLAYER_CONTRACT = 1
KINDS = ("procedure", "quiz")
MAX_TEXT = 2000
MAX_LOCALES = 20


def text(value, locale: str) -> dict:
    """An authored string or locale map, as a locale map."""
    if isinstance(value, str):
        return {locale: value}
    return value


def _check_text(where: str, value, default: str, *, required: bool = True) -> None:
    if value is None and not required:
        return
    if not isinstance(value, dict) or not value:
        raise ValidationError({"presentation": [f"{where}: needs text."]})
    if len(value) > MAX_LOCALES:
        raise ValidationError({"presentation": [f"{where}: too many locales."]})
    if not isinstance(value.get(default), str) or not value[default].strip():
        raise ValidationError({"presentation": [f"{where}: missing the {default!r} text."]})
    for locale, string in value.items():
        if not isinstance(locale, str) or not 2 <= len(locale) <= 10:
            raise ValidationError({"presentation": [f"{where}: bad locale {locale!r}."]})
        if not isinstance(string, str) or len(string) > MAX_TEXT:
            raise ValidationError(
                {"presentation": [f"{where}: {locale} text must be at most {MAX_TEXT} chars."]}
            )


def validate(presentation: dict, scenario: dict) -> None:
    """400 unless `presentation` labels every step and deduction of `scenario`."""
    if not isinstance(presentation, dict):
        raise ValidationError({"presentation": ["Send the presentation as a JSON object."]})
    player = presentation.get("player")
    if not isinstance(player, int) or not 1 <= player <= PLAYER_CONTRACT:
        raise ValidationError(
            {"presentation": [f"player must be 1 to {PLAYER_CONTRACT} (this server's player)."]}
        )
    if presentation.get("kind") not in KINDS:
        raise ValidationError({"presentation": [f"kind must be one of {', '.join(KINDS)}."]})
    default = presentation.get("defaultLocale")
    if not isinstance(default, str) or not default:
        raise ValidationError({"presentation": ["defaultLocale is required."]})
    _check_text("title", presentation.get("title"), default)
    _check_text("briefing", presentation.get("briefing"), default, required=False)

    step_ids = {s["id"] for s in scenario.get("steps", [])}
    deduction_ids = {d["id"] for d in scenario.get("deductions", [])}
    fault_ids = {f["id"] for f in scenario.get("faults", [])}

    for name, ids in (("steps", step_ids), ("deductions", deduction_ids)):
        shown = presentation.get(name, {})
        if not isinstance(shown, dict):
            raise ValidationError({"presentation": [f"{name} must be an object."]})
        if set(shown) != ids:
            missing, extra = sorted(ids - set(shown)), sorted(set(shown) - ids)
            raise ValidationError(
                {
                    "presentation": [
                        f"{name} must label exactly the scenario's {name}: "
                        f"missing {missing}, unknown {extra}."
                    ]
                }
            )
        for item_id, item in shown.items():
            if not isinstance(item, dict):
                raise ValidationError({"presentation": [f"{name}.{item_id} must be an object."]})
            _check_text(f"{name}.{item_id}.label", item.get("label"), default)
            for optional in ("hint", "why", "feedback"):
                _check_text(
                    f"{name}.{item_id}.{optional}", item.get(optional), default, required=False
                )
            if item.get("fault") is not None and item["fault"] not in fault_ids:
                raise ValidationError(
                    {"presentation": [f"{name}.{item_id}: unknown fault {item['fault']!r}."]}
                )
            if item.get("question") is not None and item["question"] not in step_ids:
                raise ValidationError(
                    {"presentation": [f"{name}.{item_id}: unknown question {item['question']!r}."]}
                )

    faults = presentation.get("faults", {})
    if not isinstance(faults, dict) or set(faults) != fault_ids:
        raise ValidationError(
            {"presentation": ["faults must brief exactly the scenario's faults."]}
        )
    for fault_id, fault in faults.items():
        _check_text(f"faults.{fault_id}.briefing", (fault or {}).get("briefing"), default)

    if presentation["kind"] == "quiz":
        questions = presentation.get("questions")
        if not isinstance(questions, list) or not questions:
            raise ValidationError({"presentation": ["A quiz needs questions."]})
        if {q.get("step") for q in questions} != step_ids or len(questions) != len(step_ids):
            raise ValidationError(
                {"presentation": ["Each quiz question must be exactly one scenario step."]}
            )
        for q in questions:
            _check_text(f"questions.{q['step']}.prompt", q.get("prompt"), default)
