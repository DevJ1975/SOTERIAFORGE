"""Picture questions, picture answers, matching photos and read-aloud clips.

Many Forge learners read little or not at all, so a quiz can show photos and carry a
recorded Coach Ray clip. These tests hold the rules that keep that safe: only uploaded
files or https links, alt text on every picture, nothing that gives the answer away in
the learner's copy, and no option a learner can't see.
"""

import pytest

from apps.assessments.authoring import answerable_errors
from apps.assessments.grading import MalformedQuiz, grade, parse_questions, public_question

ASSET = "asset:0b0c6c1e-2f6e-4d5f-9a55-1b2c3d4e5f60"
GLOVE = {"src": ASSET, "alt": "A thick green rubber glove"}

PICTURE_MCQ = {
    "id": "gloves",
    "type": "mcq",
    "prompt": "Which glove do you wear to pour this acid?",
    "points": 1,
    "image": {"src": "https://cdn.example.com/acid-drum.jpg", "alt": "A blue drum of acid"},
    "audio": ASSET,
    "options": [
        {"id": "a", "text": "", "isCorrect": True, "image": GLOVE},
        {"id": "b", "text": "", "image": {"src": ASSET, "alt": "A thin cotton glove"}},
    ],
    "answerKey": [],
}

PICTURE_MATCH = {
    "id": "signs",
    "type": "matching",
    "prompt": "Drag each word onto its picture.",
    "points": 1,
    "options": [],
    "answerKey": ["Flame:Flammable", "Skull:Toxic"],
    "matchingImages": {
        "Flame": {"src": ASSET, "alt": "Pictogram: a flame"},
        "Skull": {"src": ASSET, "alt": "Pictogram: skull and crossbones"},
    },
}


def test_pictures_and_audio_are_accepted_and_kept():
    (q, m) = parse_questions([PICTURE_MCQ, PICTURE_MATCH])
    assert q["image"]["alt"] == "A blue drum of acid"
    assert q["audio"] == ASSET
    assert q["options"][0]["image"] == GLOVE
    assert m["matchingImages"]["Flame"]["alt"] == "Pictogram: a flame"
    assert answerable_errors([q, m]) == []


def test_learners_see_pictures_but_not_which_is_right():
    shown = public_question(parse_questions([PICTURE_MCQ])[0])
    assert shown["image"]["src"].startswith("https://")
    assert shown["audio"] == ASSET
    assert shown["options"][0] == {"id": "a", "text": "", "image": GLOVE}
    assert all("isCorrect" not in o for o in shown["options"])


def test_matching_photos_reach_learners_only_for_items_on_screen():
    stale = {**PICTURE_MATCH, "matchingImages": {**PICTURE_MATCH["matchingImages"]}}
    stale["matchingImages"]["Old"] = {"src": ASSET, "alt": "Removed item"}
    shown = public_question(parse_questions([stale])[0])
    assert set(shown["matching"]["images"]) == {"Flame", "Skull"}


def test_picture_answers_grade_like_any_other():
    questions = parse_questions([PICTURE_MCQ, PICTURE_MATCH])
    result = grade(
        questions,
        [
            {"questionId": "gloves", "selectedOptionIds": ["a"]},
            {"questionId": "signs", "selectedOptionIds": ["Flame:Flammable", "Skull:Toxic"]},
        ],
        100,
    )
    assert result.passed and result.score_pct == 100


@pytest.mark.parametrize(
    "bad",
    [
        {"image": {"src": "javascript:alert(1)", "alt": "x"}},
        {"image": {"src": "http://plain.example.com/a.jpg", "alt": "x"}},
        {"image": {"src": ASSET, "alt": ""}},
        {"image": {"src": ASSET}},
        {"audio": "data:audio/mp3;base64,AAAA"},
        {"audio": "asset:not-a-uuid"},
    ],
)
def test_unsafe_or_undescribed_media_is_refused(bad):
    with pytest.raises(MalformedQuiz):
        parse_questions([{**PICTURE_MCQ, **bad}])


def test_a_blank_option_needs_a_picture():
    q = {**PICTURE_MCQ, "options": [{**PICTURE_MCQ["options"][0]}, {"id": "b", "text": ""}]}
    (error,) = answerable_errors(parse_questions([q]))
    assert "text or a picture" in error


def test_matching_pictures_must_name_real_items():
    q = {**PICTURE_MATCH, "matchingImages": {"Flames": GLOVE}}
    (error,) = answerable_errors(parse_questions([q]))
    assert "Flames" in error


# --- Games: picture-only cards, pictured bins, read-aloud clips ---------------

from apps.games.validation import card_game_errors  # noqa: E402

BINS = {
    "kind": "sort_buckets",
    "title": "Put each item in its bin",
    "cards": [
        {"id": "rag", "label": "Oily rag", "imageUrl": "https://cdn/rag.jpg", "pictureOnly": True},
        {"id": "can", "label": "Empty can"},
    ],
    "buckets": [
        {
            "id": "red",
            "label": "Oily waste can",
            "imageUrl": "https://cdn/red.jpg",
            "imageAlt": "Red metal can",
            "correctCardIds": ["rag"],
        },
        {"id": "blue", "label": "Recycling", "correctCardIds": ["can"]},
    ],
    "audioUrl": ASSET,
}


def test_picture_games_are_valid_and_match_the_typescript_messages():
    assert card_game_errors(BINS) == []
    bad = {
        **BINS,
        "cards": [{"id": "rag", "label": "Oily rag", "pictureOnly": True}, BINS["cards"][1]],
        "buckets": [{**BINS["buckets"][0], "imageAlt": ""}, BINS["buckets"][1]],
        "audioUrl": "javascript:alert(1)",
    }
    assert card_game_errors(bad) == [
        "sort_buckets: audioUrl must be an uploaded file (asset:<id>) or an https link",
        "sort_buckets.buckets[0]: a bucket picture needs imageAlt",
        "sort_buckets.cards[0]: pictureOnly needs imageUrl",
    ]
