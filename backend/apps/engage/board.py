"""Hazard Board: a quiz-show board played live in a Forge Engage session.

The presenter opens a clue from the board on the big screen; everyone answers on their
device before the clock runs out; the presenter reveals the answer. A right answer
scores the clue's points for that member, and a crew's score is the average of its
members' points among those who played, so crew size doesn't decide the game.

The board is copied into the game when it starts, so editing a board never changes a
game in progress. Right answers stay on the server until the reveal (hosts see them).
"""

from collections import defaultdict
from datetime import datetime, timedelta

from django.db.models import Sum
from django.utils import timezone

from apps.gamification.models import Crew, CrewMembership

from .models import BoardAnswer, BoardGame

MAX_CATEGORIES = 6
MAX_CLUES = 5
XP_PER_RIGHT_ANSWER = 10


def normalize(categories: list[dict]) -> list[dict]:
    """The stored form of validated input (see HazardBoardSerializer): option ids a, b,
    c... and `correct` as an option id."""
    out = []
    for category in categories:
        clues = []
        for clue in category["clues"]:
            options = [
                {"id": chr(ord("a") + i), "text": text} for i, text in enumerate(clue["options"])
            ]
            clues.append(
                {
                    "points": clue["points"],
                    "prompt": clue["prompt"],
                    "options": options,
                    "correct": options[clue["correctIndex"]]["id"],
                    "explain": clue.get("explain", ""),
                }
            )
        out.append({"title": category["title"], "clues": clues})
    return out


def as_input(categories: list[dict]) -> list[dict]:
    """Stored form back to the editable form (what the board editor and MCP send)."""
    return [
        {
            "title": c["title"],
            "clues": [
                {
                    "points": clue["points"],
                    "prompt": clue["prompt"],
                    "options": [o["text"] for o in clue["options"]],
                    "correctIndex": next(
                        i for i, o in enumerate(clue["options"]) if o["id"] == clue["correct"]
                    ),
                    "explain": clue.get("explain", ""),
                }
                for clue in c["clues"]
            ],
        }
        for c in categories
    ]


def clue_key(category: int, index: int) -> str:
    return f"{category}:{index}"


def clue_at(game: BoardGame, category: int, index: int) -> dict | None:
    if 0 <= category < len(game.categories):
        clues = game.categories[category]["clues"]
        if 0 <= index < len(clues):
            return clues[index]
    return None


def is_open(game: BoardGame, now=None) -> bool:
    clue = game.clue
    if not clue or clue.get("revealed"):
        return False
    now = now or timezone.now()
    return now < datetime.fromisoformat(clue["closesAt"])


def open_clue(game: BoardGame, category: int, index: int, seconds: int) -> None:
    now = timezone.now()
    game.clue = {
        "category": category,
        "index": index,
        "opensAt": now.isoformat(),
        "closesAt": (now + timedelta(seconds=seconds)).isoformat(),
        "revealed": False,
    }
    key = clue_key(category, index)
    if key not in game.used:
        game.used = [*game.used, key]


def _teams(game: BoardGame) -> tuple[list[Crew], dict]:
    """The session's crews and member -> crew id."""
    session = game.session
    crews = Crew.objects.filter(tenant=game.tenant)
    if session.classroom.cohort_id:
        crews = crews.filter(cohort_id=session.classroom.cohort_id)
    else:
        played = game.answers.values("member_id")
        crews = crews.filter(memberships__member_id__in=played).distinct()
    crews = list(crews.order_by("name"))
    members = dict(
        CrewMembership.objects.filter(crew__in=crews).values_list("member_id", "crew_id")
    )
    return crews, members


def scores(game: BoardGame) -> tuple[list[dict], dict]:
    """Crew scores (average points of members who played) and points per member."""
    points = dict(
        game.answers.values("member_id")
        .annotate(total=Sum("points"))
        .values_list("member_id", "total")
    )
    crews, crew_of = _teams(game)
    totals: dict = defaultdict(int)
    players: dict = defaultdict(int)
    for member_id, total in points.items():
        crew_id = crew_of.get(member_id)
        if crew_id:
            totals[crew_id] += total or 0
            players[crew_id] += 1
    teams = [
        {
            "id": str(crew.pk),
            "name": crew.name,
            "score": round(totals[crew.pk] / players[crew.pk]) if players[crew.pk] else 0,
            "players": players[crew.pk],
        }
        for crew in crews
    ]
    teams.sort(key=lambda t: (-t["score"], t["name"]))
    return teams, points


def state(game: BoardGame | None, member, *, host: bool) -> dict | None:
    if game is None:
        return None
    now = timezone.now()
    teams, points = scores(game)
    _, crew_of = _teams(game)
    clue_state = None
    if game.clue:
        c = game.clue
        clue = clue_at(game, c["category"], c["index"])
        key = clue_key(c["category"], c["index"])
        answers = list(game.answers.filter(clue=key))
        mine = next((a for a in answers if a.member_id == member.pk), None)
        revealed = bool(c.get("revealed"))
        show_key = revealed or host
        counts = None
        if show_key:
            tally: dict = defaultdict(int)
            for a in answers:
                tally[a.option] += 1
            counts = [{"optionId": o["id"], "count": tally[o["id"]]} for o in clue["options"]]
        clue_state = {
            "category": c["category"],
            "index": c["index"],
            "categoryTitle": game.categories[c["category"]]["title"],
            "points": clue["points"],
            "prompt": clue["prompt"],
            "options": clue["options"],
            "opensAt": c["opensAt"],
            "closesAt": c["closesAt"],
            "status": "revealed" if revealed else ("open" if is_open(game, now) else "closed"),
            "answered": len(answers),
            "correctOptionId": clue["correct"] if show_key else None,
            "explain": clue.get("explain", "") if show_key else None,
            "counts": counts,
            "myAnswer": (
                {
                    "optionId": mine.option,
                    "correct": mine.correct if revealed else None,
                    "points": mine.points if revealed else None,
                }
                if mine
                else None
            ),
        }
    return {
        "id": str(game.pk),
        "boardId": str(game.board_id),
        "title": game.board.title,
        "status": game.status,
        "categories": [
            {
                "title": category["title"],
                "clues": [
                    {"points": clue["points"], "used": clue_key(ci, i) in game.used}
                    for i, clue in enumerate(category["clues"])
                ],
            }
            for ci, category in enumerate(game.categories)
        ],
        "clue": clue_state,
        "teams": teams,
        "myPoints": points.get(member.pk, 0),
        "myTeamId": str(crew_of[member.pk]) if member.pk in crew_of else None,
    }


def current_game(session) -> BoardGame | None:
    return (
        BoardGame.objects.filter(session=session)
        .select_related("board", "session__classroom")
        .order_by("-started_at")
        .first()
    )


def record_answer(game: BoardGame, member, tenant, option: str, now) -> BoardAnswer:
    c = game.clue
    clue = clue_at(game, c["category"], c["index"])
    correct = option == clue["correct"]
    return BoardAnswer.objects.create(
        tenant=tenant,
        game=game,
        member=member,
        clue=clue_key(c["category"], c["index"]),
        option=option,
        correct=correct,
        points=clue["points"] if correct else 0,
        answered_at=now,
    )
