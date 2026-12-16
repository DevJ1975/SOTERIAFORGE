"""The Phase 2 activity shapes (story, SDS Explorer, Label Bench, timed match) are checked
on the server the same way the authoring tools check them in libs/games."""

from apps.games.validation import card_game_errors


def _choices(right, ids=("s4", "s6", "s8")):
    return [{"id": i, "text": f"Section {i[1:]}", "isCorrect": i == right} for i in ids]


def _sds(**over):
    cfg = {
        "kind": "scenario_cards",
        "title": "SDS Explorer",
        "mode": "document",
        "document": {
            "title": "SAFETY DATA SHEET",
            "sections": [
                {"id": "s4", "number": 4, "title": "First-aid measures", "lines": ["Rinse."]},
                {"id": "s6", "number": 6, "title": "Accidental release", "lines": ["Dike."]},
                {"id": "s8", "number": 8, "title": "Exposure controls", "lines": ["Goggles."]},
            ],
        },
        "scenarios": [{"id": "q1", "prompt": "Eye splash?", "choices": _choices("s4")}],
    }
    cfg.update(over)
    return cfg


def test_document_mode_accepts_a_complete_sds():
    assert card_game_errors(_sds()) == []


def test_document_mode_needs_a_document():
    errors = card_game_errors(_sds(document=None))
    assert any("needs a document" in e for e in errors)


def test_every_document_choice_must_be_a_section():
    cfg = _sds(scenarios=[{"id": "q1", "prompt": "?", "choices": _choices("s4", ("s4", "s99"))}])
    assert any('"s99" is not a document section' in e for e in card_game_errors(cfg))


def test_section_ids_are_unique():
    cfg = _sds()
    cfg["document"]["sections"][1]["id"] = "s4"
    assert any("section ids must be unique" in e for e in card_game_errors(cfg))


def test_unknown_scenario_mode_is_refused():
    cfg = _sds(mode="video")
    assert any("mode must be" in e for e in card_game_errors(cfg))


def test_story_mode_carries_pictures_and_outcomes():
    cfg = {
        "kind": "scenario_cards",
        "title": "Marco's Shift",
        "mode": "story",
        "scenarios": [
            {
                "id": "b1",
                "prompt": "Unlabeled jug.",
                "imageUrl": "picture:story_b1",
                "choices": [
                    {"id": "a", "text": "Use it", "isCorrect": False, "outcome": "Wrong stuff."},
                    {"id": "b", "text": "Tag it out", "isCorrect": True, "outcome": "Labeled."},
                ],
            }
        ],
    }
    assert card_game_errors(cfg) == []


def _label(zones):
    return {
        "kind": "sort_buckets",
        "title": "Label Bench",
        "layout": "label",
        "cards": [{"id": f"c{i}", "label": f"C{i}"} for i in range(len(zones))],
        "buckets": [
            {"id": f"b{i}", "label": z or "?", "zone": z, "correctCardIds": [f"c{i}"]}
            for i, z in enumerate(zones)
        ],
    }


def test_label_layout_accepts_known_zones():
    assert card_game_errors(_label(["product", "signal", "pictograms", "off"])) == []


def test_label_layout_needs_a_known_zone_on_every_bucket():
    errors = card_game_errors(_label(["product", "barcode"]))
    assert any("every bucket needs a zone" in e for e in errors)
    errors = card_game_errors(_label(["product", None]))
    assert any("every bucket needs a zone" in e for e in errors)


def test_label_layout_uses_each_zone_once():
    assert any("used once" in e for e in card_game_errors(_label(["signal", "signal"])))


def test_timed_match_with_picture_faces():
    cfg = {
        "kind": "match_pairs",
        "title": "Pictogram Blitz",
        "timeLimitSeconds": 60,
        "pairs": [
            {
                "id": f"p{i}",
                "question": {"id": f"q{i}", "label": "Flame", "imageUrl": "picture:ghs_flame"},
                "answer": {"id": f"a{i}", "label": "Flammable"},
            }
            for i in range(2)
        ],
    }
    assert card_game_errors(cfg) == []
    cfg["timeLimitSeconds"] = -1
    assert any("timeLimitSeconds" in e for e in card_game_errors(cfg))
