# ruff: noqa: F811 (fixtures imported from test_engage_immersive)
"""Forge Immersive phase 3: devices answer beats (graded on the server), the presenter's
live results and the reveal, and Hazard Board games."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.engage.models import BeatAnswer, BoardAnswer, BoardGame, HazardBoard, Session
from apps.gamification.models import XpEvent, XpSource
from tests.test_engage_immersive import (  # noqa: F401  (fixtures)
    API,
    as_,
    media_stub,
    move,
    pytestmark,
    start,
    start_lesson,
    world,
)

ALL_HAZARDS = [{"x": 200, "y": 875}, {"x": 250, "y": 495}, {"x": 450, "y": 730}]


def answer(sid, uid, **body):
    return as_(uid).post(f"{API}/sessions/{sid}/answers", body, format="json")


def at(sid, scene, beat):
    response = move(sid, sceneId=scene, beatIndex=beat)
    assert response.status_code == 200, response.content


# --- Answering beats ----------------------------------------------------------------
def test_a_hunt_is_graded_on_the_server_and_pays_xp_once(world):
    sid = start_lesson(world)["id"]
    at(sid, "preop", 3)
    response = answer(sid, "ann", beatId="preop-b4", taps=ALL_HAZARDS)
    assert response.status_code == 200, response.content
    body = response.json()
    assert body["revealed"] is False
    assert body["result"]["kind"] == "hunt" and body["result"]["passed"] is True
    assert body["result"]["xp"] == 20 and body["result"]["missedCount"] == 0
    assert "missed" not in body["result"]
    # A second answer in the same round doesn't change anything.
    again = answer(sid, "ann", beatId="preop-b4", taps=[])
    assert again.json()["result"]["passed"] is True
    assert BeatAnswer.objects.count() == 1
    xp = XpEvent.objects.filter(source=XpSource.LIVE_BEAT)
    assert [e.amount for e in xp] == [20]


def test_missed_hazards_stay_hidden_until_the_reveal(world):
    sid = start_lesson(world)["id"]
    at(sid, "preop", 3)
    first = answer(sid, "ann", beatId="preop-b4", taps=ALL_HAZARDS[:2]).json()["result"]
    assert first["passed"] is False and first["missedCount"] == 1 and "missed" not in first
    mine = as_("ann").get(f"{API}/sessions/{sid}/answers", {"beatId": "preop-b4"}).json()
    assert mine["revealed"] is False and "missed" not in mine["result"]
    at(sid, "preop", 4)  # preop-b5 reveals preop-b4
    mine = as_("ann").get(f"{API}/sessions/{sid}/answers", {"beatId": "preop-b4"}).json()
    assert mine["revealed"] is True and mine["result"]["missed"] == ["pedestrian"]


def test_only_the_current_beat_can_be_answered(world):
    sid = start_lesson(world)["id"]
    at(sid, "preop", 2)
    stale = answer(sid, "ann", beatId="preop-b4", taps=ALL_HAZARDS)
    assert stale.status_code == 409
    at(sid, "preop", 0)
    assert answer(sid, "ann", beatId="preop-b1", optionId="a").status_code == 409


def test_an_answer_after_the_time_limit_is_refused(world):
    sid = start_lesson(world)["id"]
    at(sid, "preop", 3)
    Session.objects.filter(pk=sid).update(
        beat_started_at=timezone.now() - timedelta(seconds=60)  # limit 45 s + 3 s grace
    )
    assert answer(sid, "ann", beatId="preop-b4", taps=ALL_HAZARDS).status_code == 409


@pytest.mark.parametrize(
    "body",
    [
        {"beatId": "preop-b4"},
        {"beatId": "preop-b4", "taps": [], "optionId": "a"},
        {"beatId": "preop-b4", "taps": [{"x": 2000, "y": 1}]},
        {"beatId": "preop-b4", "order": ["st-walk"]},
    ],
)
def test_malformed_answers_are_refused(world, body):
    sid = start_lesson(world)["id"]
    at(sid, "preop", 3)
    assert answer(sid, "ann", **body).status_code == 400
    assert not BeatAnswer.objects.exists()


def test_sequences_inspections_and_votes(world):
    sid = start_lesson(world)["id"]
    at(sid, "preop", 2)
    inspect = answer(sid, "ann", beatId="preop-b3", opened=["hs-forks", "hs-mast", "hs-tires"])
    assert inspect.json()["result"]["passed"] is True
    at(sid, "order", 0)
    right = ["st-walk", "st-seat", "st-horn", "st-brakes", "st-record"]
    seq = answer(sid, "bo", beatId="order-b1", order=right[::-1]).json()["result"]
    assert seq["passed"] is False and "correctOrder" not in seq
    at(sid, "decide", 0)
    vote = answer(sid, "ann", beatId="decide-b1", optionId="stop").json()["result"]
    assert vote["kind"] == "vote" and vote["passed"] is None and vote["optionId"] == "stop"
    assert answer(sid, "bo", beatId="decide-b1", optionId="fly").status_code == 400


def test_going_back_to_a_beat_starts_a_new_round(world):
    sid = start_lesson(world)["id"]
    at(sid, "decide", 0)
    answer(sid, "ann", beatId="decide-b1", optionId="go")
    at(sid, "wrap", 0)
    at(sid, "decide", 0)
    answer(sid, "ann", beatId="decide-b1", optionId="stop")
    assert BeatAnswer.objects.filter(beat_id="decide-b1").count() == 2
    results = as_("teacher").get(f"{API}/sessions/{sid}/results", {"beatId": "decide-b1"})
    counts = {o["id"]: o["count"] for o in results.json()["options"]}
    assert counts == {"go": 0, "stop": 1}  # the latest round only


def test_the_presenter_sees_counts_and_no_names(world):
    sid = start_lesson(world)["id"]
    at(sid, "preop", 3)
    answer(sid, "ann", beatId="preop-b4", taps=ALL_HAZARDS)
    answer(sid, "bo", beatId="preop-b4", taps=ALL_HAZARDS[2:])
    response = as_("teacher").get(f"{API}/sessions/{sid}/results", {"beatId": "preop-b4"})
    assert response.status_code == 200
    body = response.json()
    # ann passes (20 XP); bo finds 1 of 3 (20 * 1/3 = 6 XP).
    assert body["answered"] == 2 and body["passed"] == 1 and body["averageXp"] == 13.0
    found = {t["id"]: t["found"] for t in body["targets"]}
    assert found == {"leak": 1, "pallet": 1, "pedestrian": 2}
    assert "ann" not in response.content.decode()
    assert (
        as_("ann").get(f"{API}/sessions/{sid}/results", {"beatId": "preop-b4"}).status_code == 403
    )


# --- Hazard Board -------------------------------------------------------------------
BOARD = {
    "title": "Forklift basics",
    "categories": [
        {
            "title": "Pre-op",
            "clues": [
                {
                    "points": 100,
                    "prompt": "What do you do with a truck that fails the check?",
                    "options": ["Drive it carefully", "Tag it out and report it"],
                    "correctIndex": 1,
                    "explain": "A failed truck is not driven.",
                },
                {
                    "points": 200,
                    "prompt": "Where is the capacity shown?",
                    "options": ["The data plate", "The horn"],
                    "correctIndex": 0,
                },
            ],
        },
        {
            "title": "Aisles",
            "clues": [
                {
                    "points": 100,
                    "prompt": "A pedestrian is in the aisle. You...",
                    "options": ["Horn and stop", "Speed past"],
                    "correctIndex": 0,
                }
            ],
        },
    ],
}


def make_board(uid="teacher"):
    response = as_(uid).post(f"{API}/boards", BOARD, format="json")
    return response


def test_staff_build_boards_and_learners_cannot(world):
    created = make_board()
    assert created.status_code == 201, created.content
    body = created.json()
    assert body["categories"] == [
        {**c, "clues": [{"explain": "", **clue} for clue in c["clues"]]}
        for c in BOARD["categories"]
    ]
    stored = HazardBoard.objects.get()
    assert stored.categories[0]["clues"][0]["correct"] == "b"
    assert make_board("ann").status_code == 403
    assert as_("ann").get(f"{API}/boards").status_code == 403
    bad = {
        **BOARD,
        "categories": [
            {"title": "X", "clues": [{**BOARD["categories"][0]["clues"][0], "correctIndex": 5}]}
        ],
    }
    assert as_("teacher").post(f"{API}/boards", bad, format="json").status_code == 400


def play(world):
    sid = start(world)["id"]
    board_id = make_board().json()["id"]
    response = as_("teacher").post(
        f"{API}/sessions/{sid}/board", {"boardId": board_id}, format="json"
    )
    assert response.status_code == 200, response.content
    return sid


def open_clue(sid, category=0, index=0, seconds=30):
    return as_("teacher").post(
        f"{API}/sessions/{sid}/board/clue",
        {"category": category, "index": index, "seconds": seconds},
        format="json",
    )


def board_answer(sid, uid, option):
    return as_(uid).post(f"{API}/sessions/{sid}/board/answer", {"optionId": option}, format="json")


def test_a_clue_hides_its_answer_from_devices_until_the_reveal(world):
    sid = play(world)
    assert open_clue(sid).status_code == 200
    learner = as_("ann").get(f"{API}/sessions/{sid}/state").json()["board"]
    assert learner["clue"]["status"] == "open"
    assert learner["clue"]["correctOptionId"] is None and learner["clue"]["counts"] is None
    host = as_("teacher").get(f"{API}/sessions/{sid}/state").json()["board"]
    assert host["clue"]["correctOptionId"] == "b"

    mine = board_answer(sid, "ann", "b").json()["board"]["clue"]["myAnswer"]
    assert mine == {"optionId": "b", "correct": None, "points": None}
    board_answer(sid, "ann", "a")  # the first answer stands
    assert BoardAnswer.objects.get().option == "b"

    revealed = as_("teacher").post(f"{API}/sessions/{sid}/board/reveal").json()["board"]
    assert revealed["clue"]["status"] == "revealed"
    after = as_("ann").get(f"{API}/sessions/{sid}/state").json()["board"]
    assert after["clue"]["correctOptionId"] == "b"
    assert after["clue"]["myAnswer"] == {"optionId": "b", "correct": True, "points": 100}
    assert after["myPoints"] == 100
    assert board_answer(sid, "bo", "b").status_code == 409  # revealed: closed
    assert XpEvent.objects.filter(source=XpSource.HAZARD_BOARD).count() == 1


def test_crews_score_the_average_of_their_players(world):
    sid = play(world)
    open_clue(sid, 0, 1)
    board_answer(sid, "ann", "a")  # right: 200
    board_answer(sid, "bo", "b")  # wrong
    as_("teacher").post(f"{API}/sessions/{sid}/board/reveal")
    board = as_("teacher").get(f"{API}/sessions/{sid}/state").json()["board"]
    assert board["teams"] == [
        {"id": board["teams"][0]["id"], "name": "Alpha", "score": 100, "players": 2}
    ]
    used = [clue["used"] for c in board["categories"] for clue in c["clues"]]
    assert used == [False, True, False]


def test_clue_rules(world):
    sid = play(world)
    assert open_clue(sid, 5, 0).status_code == 400
    open_clue(sid)
    assert open_clue(sid, 1, 0).status_code == 409  # reveal the open one first
    as_("teacher").post(f"{API}/sessions/{sid}/board/reveal")
    assert open_clue(sid).status_code == 409  # played
    game = BoardGame.objects.get()
    game.clue = {
        **game.clue,
        "closesAt": (timezone.now() - timedelta(seconds=1)).isoformat(),
        "revealed": False,
    }
    game.save()
    assert board_answer(sid, "ann", "a").status_code == 409
    assert open_clue(sid, 1, 0).status_code == 200  # a closed clue doesn't block the next
    assert board_answer(sid, "ann", "z").status_code == 400
    assert as_("ann").post(f"{API}/sessions/{sid}/board/reveal").status_code == 403


def test_finishing_and_a_board_in_use_stays(world):
    sid = play(world)
    finished = as_("teacher").post(f"{API}/sessions/{sid}/board/finish").json()["board"]
    assert finished["status"] == "finished" and finished["clue"] is None
    assert board_answer(sid, "ann", "a").status_code == 409
    board_id = HazardBoard.objects.get().pk
    assert as_("teacher").delete(f"{API}/boards/{board_id}").status_code == 409
