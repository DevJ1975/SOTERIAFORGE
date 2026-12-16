# ruff: noqa: F811 (fixtures imported from test_engage_immersive)
"""Forge Immersive phase 7: crew games in a live class (Hazard Bingo, Two Safe One Not,
Safety Tug-of-War). Rules from forge_deck; clock, keys and scores on the server."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.builder import deck as rules
from apps.engage.models import CrewGame, CrewGameMove, GameSet
from apps.gamification.models import Crew, CrewMembership, XpEvent, XpSource
from conftest import make_member
from tests.test_engage_immersive import (  # noqa: F401  (fixtures)
    API,
    as_,
    media_stub,
    start,
    world,
)

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.skipif(
        rules.forge_deck is None or not hasattr(rules.forge_deck, "game_problem"),
        reason="forge_deck wheel with crew games not installed",
    ),
]

BINGO = {
    "kind": "hazard_bingo",
    "title": "Dock bingo",
    "spec": {"size": 3, "items": [{"id": f"h{n}", "text": f"Hazard {n}"} for n in range(1, 10)]},
}
ODD = {
    "kind": "two_safe_one_not",
    "title": "Loading dock",
    "spec": {
        "rounds": [
            {
                "statements": ["Chock the wheels", "Walk under the load", "Sound the horn"],
                "unsafeIndex": 1,
                "explain": "Never walk under a raised load.",
            },
            {
                "statements": ["Wear a vest", "Check the plate", "Ride on the forks"],
                "unsafeIndex": 2,
            },
        ]
    },
}
TUG = {
    "kind": "tug_of_war",
    "title": "Quick fire",
    "spec": {
        "pullToWin": 1,
        "questions": [
            {"prompt": "Max speed indoors?", "options": ["5 mph", "15 mph"], "correctIndex": 0},
            {"prompt": "Forks when parked?", "options": ["Raised", "Lowered"], "correctIndex": 1},
        ],
    },
}


def make_set(body, uid="teacher"):
    return as_(uid).post(f"{API}/games/sets", body, format="json")


def play(world, body):
    sid = start(world)["id"]
    set_id = make_set(body).json()["id"]
    response = as_("teacher").post(
        f"{API}/sessions/{sid}/game", {"gameSetId": set_id}, format="json"
    )
    assert response.status_code == 200, response.content
    return sid


def host(sid, action, **body):
    return as_("teacher").post(f"{API}/sessions/{sid}/game/{action}", body, format="json")


def move(sid, uid, **body):
    return as_(uid).post(f"{API}/sessions/{sid}/game/move", body, format="json")


def game_of(sid, uid):
    return as_(uid).get(f"{API}/sessions/{sid}/state").json()["game"]


def test_staff_keep_game_sets_and_bad_ones_say_why(world):
    created = make_set(ODD)
    assert created.status_code == 201, created.content
    assert created.json()["rounds"] == 2
    assert created.json()["spec"]["rounds"][0]["unsafeIndex"] == 1
    assert make_set(ODD, "ann").status_code == 403
    bad = {**ODD, "spec": {"rounds": [{"statements": ["a", "b"], "unsafeIndex": 0}]}}
    response = make_set(bad)
    assert response.status_code == 400
    assert "three statements" in response.json()["spec"][0]
    set_id = created.json()["id"]
    changed = as_("teacher").put(
        f"{API}/games/sets/{set_id}", {**ODD, "title": "Docks 2"}, format="json"
    )
    assert changed.json()["title"] == "Docks 2"
    other = as_("teacher").put(f"{API}/games/sets/{set_id}", TUG, format="json")
    assert other.status_code == 409
    assert as_("teacher").delete(f"{API}/games/sets/{set_id}").status_code == 204


def test_two_safe_one_not_hides_the_key_and_scores_speed(world):
    sid = play(world, ODD)
    assert game_of(sid, "ann")["roundState"] is None
    host(sid, "next", seconds=20)
    learner = game_of(sid, "ann")["roundState"]
    assert learner["status"] == "open" and "correct" not in learner and learner["counts"] is None
    assert game_of(sid, "teacher")["roundState"]["correct"] == "b"
    assert host(sid, "next").status_code == 400  # reveal first

    assert move(sid, "ann", optionId="b").status_code == 200
    move(sid, "ann", optionId="a")  # the first answer stands
    move(sid, "bo", optionId="a")
    assert move(sid, "bo", optionId="z").status_code == 400
    assert sorted(CrewGameMove.objects.values_list("option", flat=True)) == ["a", "b"]

    revealed = host(sid, "reveal").json()["game"]["roundState"]
    assert revealed["status"] == "revealed"
    mine = game_of(sid, "ann")
    assert mine["roundState"]["explain"] == "Never walk under a raised load."
    assert mine["roundState"]["myAnswer"]["correct"] is True
    assert 90 <= mine["roundState"]["myAnswer"]["points"] <= 100
    assert mine["teams"][0]["name"] == "Alpha" and mine["teams"][0]["players"] == 2
    assert XpEvent.objects.filter(source=XpSource.CREW_GAME).count() == 1
    assert move(sid, "bo", optionId="b").status_code == 400  # closed


def test_answers_after_the_clock_are_refused(world):
    sid = play(world, ODD)
    host(sid, "next", seconds=5)
    CrewGame.objects.update(round_closes_at=timezone.now() - timedelta(seconds=1))
    assert move(sid, "ann", optionId="b").status_code == 400
    assert game_of(sid, "ann")["roundState"]["status"] == "closed"


def test_bingo_marks_only_count_for_called_hazards(world):
    sid = play(world, BINGO)
    card = game_of(sid, "ann")["bingo"]["card"]
    assert len(card) == 9 and game_of(sid, "teacher")["bingo"]["card"] is None
    assert card == game_of(sid, "ann")["bingo"]["card"]  # the same card every time
    assert move(sid, "ann", cell=0).status_code == 400  # nothing called yet

    for _ in range(9):
        host(sid, "next")
    game = game_of(sid, "ann")["bingo"]
    assert len(game["called"]) == 9
    for cell in (0, 1, 2):
        assert move(sid, "ann", cell=cell).status_code == 200
    mine = game_of(sid, "ann")["bingo"]
    assert mine["myLines"] == 1 and mine["myPlace"] == 1
    assert [c["marked"] for c in mine["card"]][:3] == [True, True, True]
    teacher = game_of(sid, "teacher")["bingo"]
    assert teacher["winnerCount"] == 1 and len(teacher["winnerNames"]) == 1
    assert game_of(sid, "bo")["bingo"]["winnerNames"] is None  # names stay with the host
    assert host(sid, "next").status_code == 400  # every hazard called

    host(sid, "finish")
    xp = XpEvent.objects.get(source=XpSource.CREW_GAME)
    assert xp.amount == 10


def test_tug_of_war_needs_two_crews_and_pulls_per_player(world, lakewood):
    sid = start(world)["id"]
    board = make_set(TUG).json()["id"]
    lonely = as_("teacher").post(f"{API}/sessions/{sid}/game", {"gameSetId": board}, format="json")
    assert lonely.status_code == 400  # one crew only

    alpha = Crew.objects.get(name="Alpha")
    bravo = Crew.objects.create(
        tenant=lakewood, cohort=alpha.cohort, section=alpha.section, name="Bravo"
    )
    CrewMembership.objects.create(
        tenant=lakewood, cohort=alpha.cohort, crew=bravo, member=make_member(lakewood, "cy")
    )
    started = as_("teacher").post(f"{API}/sessions/{sid}/game", {"gameSetId": board}, format="json")
    assert started.status_code == 200, started.content
    host(sid, "next")
    move(sid, "ann", optionId="a")  # right
    move(sid, "bo", optionId="b")  # wrong
    move(sid, "cy", optionId="b")  # wrong
    tug = host(sid, "reveal").json()["game"]["tug"]
    alpha_side, bravo_side = tug["teams"]
    assert alpha_side["name"] == "Alpha" and alpha_side["right"] == 1 and alpha_side["players"] == 2
    assert bravo_side["right"] == 0
    assert tug["position"] == 50  # half a right answer per player, pull 1 to win


def test_a_hazard_board_plays_as_tug_of_war(world, lakewood):
    from tests.test_engage_live_answers import make_board

    alpha = Crew.objects.get(name="Alpha")
    bravo = Crew.objects.create(
        tenant=lakewood, cohort=alpha.cohort, section=alpha.section, name="Bravo"
    )
    CrewMembership.objects.create(
        tenant=lakewood, cohort=alpha.cohort, crew=bravo, member=make_member(lakewood, "cy")
    )
    sid = start(world)["id"]
    board_id = make_board().json()["id"]
    response = as_("teacher").post(
        f"{API}/sessions/{sid}/game", {"boardId": board_id}, format="json"
    )
    assert response.status_code == 200, response.content
    game = response.json()["game"]
    assert game["kind"] == "tug_of_war" and game["rounds"] == 3
    assert GameSet.objects.count() == 0
