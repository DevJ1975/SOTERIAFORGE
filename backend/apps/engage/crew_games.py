"""Crew games in a live session (Forge Immersive phase 7): Hazard Bingo, Two Safe One
Not, and Safety Tug-of-War.

The rules live in forge_deck (rust/forge-deck/src/games.rs): validating content, the
round each device sees (answer key only for hosts or after the reveal), bingo cards
and lines, speed points and the rope. This module keeps the game state, the clock and
the scores, the way `board.py` does for Hazard Board.

What the big screen may show: counts, crew scores and the rope; never a learner's name.
Hosts see who has a bingo on the instructor view only.
"""

import hashlib
import json
import random
import uuid
from collections import defaultdict
from datetime import timedelta

from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.accounts.models import Member
from apps.builder import deck as rules
from apps.gamification.awards import award_xp
from apps.gamification.models import Crew, CrewMembership, XpSource

from .models import Attendance, CrewGame, CrewGameMove, GameSet, HazardBoard

BASE_POINTS = 100
XP_PER_RIGHT_ANSWER = 5
XP_PER_BINGO_LINE = 10
MAX_BINGO_LINES_XP = 3

KINDS = [k for k, _ in GameSet.Kind.choices]


def _module():
    module = rules._module()
    if module is None or not hasattr(module, "game_problem"):
        raise rules.DeckRulesUnavailable("Crew games aren't installed on this server yet.")
    return module


def normalize(kind: str, title: str, content: dict) -> dict:
    """The stored form of a game's content, or a 400 that says what to fix."""
    if kind not in KINDS:
        raise ValidationError({"kind": ["Pick Hazard Bingo, Two Safe One Not or Tug-of-War."]})
    spec = {**content, "kind": kind, "title": title}
    text = json.dumps(spec)
    module = _module()
    problem = module.game_problem(text)
    if problem:
        raise ValidationError({"spec": [problem]})
    return json.loads(module.game_normalize(text))


def content_of(spec: dict) -> dict:
    """The kind-specific part of a spec (what editors send back)."""
    return {k: v for k, v in spec.items() if k not in {"kind", "title"}}


def from_board(item: HazardBoard) -> dict:
    """Tug-of-War questions from a Hazard Board's clues, in board order."""
    questions = [
        {
            "prompt": clue["prompt"],
            "options": [o["text"] for o in clue["options"]],
            "correctIndex": next(
                i for i, o in enumerate(clue["options"]) if o["id"] == clue["correct"]
            ),
        }
        for category in item.categories
        for clue in category["clues"]
    ][:40]
    return normalize(GameSet.Kind.TUG_OF_WAR, item.title, {"questions": questions})


def rounds(game: CrewGame) -> int:
    return _module().game_rounds(json.dumps(game.spec))


def current_game(session) -> CrewGame | None:
    return session.crew_games.filter(status=CrewGame.Status.PLAYING).first()


# --- Crews ---------------------------------------------------------------------------


def session_crews(session) -> list[Crew]:
    """The crews in the class: the cohort's, or those of anyone present."""
    crews = Crew.objects.filter(tenant=session.tenant)
    if session.classroom.cohort_id:
        crews = crews.filter(cohort_id=session.classroom.cohort_id)
    else:
        present = Attendance.objects.filter(session=session, removed_at__isnull=True)
        crews = crews.filter(memberships__member_id__in=present.values("member_id")).distinct()
    return list(crews.order_by("name"))


def _crew_of(crews: list[Crew]) -> dict:
    return dict(CrewMembership.objects.filter(crew__in=crews).values_list("member_id", "crew_id"))


# --- Playing ---------------------------------------------------------------------------


def start(session, *, kind: str, spec: dict, game_set: GameSet | None) -> CrewGame:
    """Finish any game playing and start this one (call inside a transaction)."""
    calls: list = []
    teams: list = []
    if kind == GameSet.Kind.HAZARD_BINGO:
        calls = [item["id"] for item in spec["items"]]
        random.SystemRandom().shuffle(calls)
    if kind == GameSet.Kind.TUG_OF_WAR:
        crews = session_crews(session)
        if len(crews) < 2:
            raise ValidationError(
                {"kind": ["Tug-of-War needs two crews in the class. Set up crews first."]}
            )
        teams = [{"id": str(c.pk), "name": c.name} for c in crews[:2]]
    CrewGame.objects.filter(session=session, status=CrewGame.Status.PLAYING).update(
        status=CrewGame.Status.FINISHED
    )
    return CrewGame.objects.create(
        tenant=session.tenant,
        session=session,
        game_set=game_set,
        kind=kind,
        spec=spec,
        calls=calls,
        teams=teams,
    )


def is_open(game: CrewGame, now=None) -> bool:
    if game.round < 0 or game.revealed or game.kind == GameSet.Kind.HAZARD_BINGO:
        return False
    now = now or timezone.now()
    return game.round_closes_at is not None and now < game.round_closes_at


def next_round(game: CrewGame, seconds: int) -> None:
    """Open the next round (bingo: call the next hazard)."""
    if game.round >= 0 and game.kind != GameSet.Kind.HAZARD_BINGO and not game.revealed:
        raise ValidationError({"round": ["Reveal this round first."]})
    if game.round + 1 >= rounds(game):
        raise ValidationError({"round": ["That was the last round. Finish the game."]})
    now = timezone.now()
    game.round += 1
    game.revealed = False
    game.round_opens_at = now
    game.round_closes_at = (
        None if game.kind == GameSet.Kind.HAZARD_BINGO else now + timedelta(seconds=seconds)
    )


def reveal(game: CrewGame, tenant) -> None:
    if game.round < 0 or game.kind == GameSet.Kind.HAZARD_BINGO:
        raise ValidationError({"round": ["There is no round to reveal."]})
    game.revealed = True
    for move in game.moves.filter(slot=game.round, correct=True).select_related("member"):
        award_xp(
            tenant=tenant,
            member=move.member,
            amount=XP_PER_RIGHT_ANSWER,
            source=XpSource.CREW_GAME,
            source_id=f"{game.pk.hex}:{move.slot}",
            active_day=False,
        )


def finish(game: CrewGame, tenant) -> None:
    game.status = CrewGame.Status.FINISHED
    game.revealed = True
    if game.kind == GameSet.Kind.HAZARD_BINGO:
        marks = defaultdict(set)
        members = {}
        for move in game.moves.select_related("member"):
            marks[move.member_id].add(move.slot)
            members[move.member_id] = move.member
        for member_id, cells in marks.items():
            lines = bingo_lines(game, cells)
            if lines:
                award_xp(
                    tenant=tenant,
                    member=members[member_id],
                    amount=XP_PER_BINGO_LINE * min(lines, MAX_BINGO_LINES_XP),
                    source=XpSource.CREW_GAME,
                    source_id=f"{game.pk.hex}:bingo",
                    active_day=False,
                )


def card_for(game: CrewGame, member) -> list[str]:
    """This member's bingo card (hazard ids, row by row): the same every time."""
    seed = int.from_bytes(hashlib.sha256(game.pk.bytes + member.pk.bytes).digest()[:8], "big")
    return _module().game_bingo_card(json.dumps(game.spec), seed)


def bingo_lines(game: CrewGame, cells: set) -> int:
    size = game.spec.get("size", 4)
    return _module().game_bingo_lines(size, [i in cells for i in range(size * size)])


def called(game: CrewGame) -> list[str]:
    return game.calls[: game.round + 1] if game.round >= 0 else []


def move(game: CrewGame, member, tenant, *, option: str | None, cell: int | None, now) -> None:
    """Record a move (call inside a transaction; a repeat in the same slot is ignored)."""
    if game.kind == GameSet.Kind.HAZARD_BINGO:
        size = game.spec.get("size", 4)
        if cell is None or not 0 <= cell < size * size:
            raise ValidationError({"cell": ["Pick a square on your card."]})
        item = card_for(game, member)[cell]
        if item not in called(game):
            raise ValidationError({"cell": ["That hazard hasn't been called yet."]})
        _, created = CrewGameMove.objects.get_or_create(
            game=game,
            member=member,
            slot=cell,
            defaults={"tenant": tenant, "option": item, "correct": True, "answered_at": now},
        )
        if created and str(member.pk) not in game.winners:
            cells = set(game.moves.filter(member=member).values_list("slot", flat=True))
            if bingo_lines(game, cells):
                game.winners = [*game.winners, str(member.pk)]
                game.save(update_fields=["winners"])
        return
    if not option:
        raise ValidationError({"optionId": ["Pick an answer."]})
    if not is_open(game, now):
        raise ValidationError({"optionId": ["Time's up for this round."]})
    spec = json.dumps(game.spec)
    view = json.loads(_module().game_round(spec, game.round, False))
    if option not in {o["id"] for o in view["options"]}:
        raise ValidationError({"optionId": ["That is not one of the answers."]})
    correct = _module().game_is_correct(spec, game.round, option)
    window = int((game.round_closes_at - game.round_opens_at).total_seconds() * 1000)
    elapsed = max(0, int((now - game.round_opens_at).total_seconds() * 1000))
    points = _module().game_speed_points(BASE_POINTS, window, elapsed) if correct else 0
    CrewGameMove.objects.get_or_create(
        game=game,
        member=member,
        slot=game.round,
        defaults={
            "tenant": tenant,
            "option": option,
            "correct": correct,
            "points": points,
            "answered_at": now,
        },
    )


# --- What devices see ------------------------------------------------------------------


def _round_state(game: CrewGame, member, *, host: bool, now) -> dict | None:
    if game.round < 0:
        return None
    show_key = host or game.revealed
    view = json.loads(_module().game_round(json.dumps(game.spec), game.round, show_key))
    moves = list(game.moves.filter(slot=game.round))
    mine = next((m for m in moves if m.member_id == member.pk), None)
    counts = None
    if show_key:
        tally: dict = defaultdict(int)
        for m in moves:
            tally[m.option] += 1
        counts = [{"optionId": o["id"], "count": tally[o["id"]]} for o in view["options"]]
    return {
        **view,
        "opensAt": game.round_opens_at.isoformat() if game.round_opens_at else None,
        "closesAt": game.round_closes_at.isoformat() if game.round_closes_at else None,
        "status": "revealed" if game.revealed else ("open" if is_open(game, now) else "closed"),
        "answered": len(moves),
        "counts": counts,
        "myAnswer": (
            {
                "optionId": mine.option,
                "correct": mine.correct if game.revealed else None,
                "points": mine.points if game.revealed else None,
            }
            if mine
            else None
        ),
    }


def _crew_scores(game: CrewGame) -> list[dict]:
    """Two Safe One Not: each crew's average points among members who played."""
    crews = session_crews(game.session)
    crew_of = _crew_of(crews)
    totals: dict = defaultdict(int)
    players: dict = defaultdict(int)
    for member_id, total in (
        game.moves.values("member_id")
        .annotate(total=Sum("points"))
        .values_list("member_id", "total")
    ):
        crew_id = crew_of.get(member_id)
        if crew_id:
            totals[crew_id] += total or 0
            players[crew_id] += 1
    teams = [
        {
            "id": str(c.pk),
            "name": c.name,
            "score": round(totals[c.pk] / players[c.pk]) if players[c.pk] else 0,
            "players": players[c.pk],
        }
        for c in crews
    ]
    teams.sort(key=lambda t: (-t["score"], t["name"]))
    return teams


def _tug(game: CrewGame) -> dict:
    """The rope: -100 (second crew wins) to 100 (first crew wins)."""
    ids = [t["id"] for t in game.teams]
    members = defaultdict(set)
    for member_id, crew_id in CrewMembership.objects.filter(crew_id__in=ids).values_list(
        "member_id", "crew_id"
    ):
        members[str(crew_id)].add(member_id)
    sides = []
    for team in game.teams:
        rows = game.moves.filter(member_id__in=members[team["id"]]).aggregate(
            right=Count("id", filter=Q(correct=True)), players=Count("member_id", distinct=True)
        )
        sides.append({**team, "right": rows["right"], "players": max(rows["players"], 0)})
    pull = game.spec.get("pullToWin", 3)
    a, b = sides
    position = _module().game_tug_position(a["right"], a["players"], b["right"], b["players"], pull)
    return {"teams": sides, "position": position, "pullToWin": pull}


def state(game: CrewGame | None, member, *, host: bool) -> dict | None:
    if game is None:
        return None
    now = timezone.now()
    out = {
        "id": str(game.pk),
        "kind": game.kind,
        "title": game.spec["title"],
        "status": game.status,
        "round": game.round,
        "rounds": rounds(game),
        "revealed": game.revealed,
        "roundState": None,
        "bingo": None,
        "teams": None,
        "tug": None,
    }
    if game.kind == GameSet.Kind.HAZARD_BINGO:
        text = {i["id"]: i["text"] for i in game.spec["items"]}
        calls = called(game)
        marked = set(game.moves.filter(member=member).values_list("slot", flat=True))
        card = None if host else card_for(game, member)
        bingo = {
            "size": game.spec.get("size", 4),
            "called": [{"id": i, "text": text[i]} for i in calls],
            "card": (
                [{"id": i, "text": text[i], "marked": n in marked} for n, i in enumerate(card)]
                if card
                else None
            ),
            "myLines": bingo_lines(game, marked) if card else 0,
            "winnerCount": len(game.winners),
            "myPlace": (game.winners.index(str(member.pk)) + 1)
            if str(member.pk) in game.winners
            else None,
            "winnerNames": None,
        }
        if host and game.winners:
            names = dict(
                Member.objects.filter(pk__in=game.winners).values_list("pk", "display_name")
            )
            bingo["winnerNames"] = [
                names.get(uuid.UUID(w)) or "Class participant" for w in game.winners
            ]
        out["bingo"] = bingo
    else:
        out["roundState"] = _round_state(game, member, host=host, now=now)
        if game.kind == GameSet.Kind.TUG_OF_WAR:
            out["tug"] = _tug(game)
        else:
            out["teams"] = _crew_scores(game)
        out["myPoints"] = (
            game.moves.filter(member=member).aggregate(total=Sum("points"))["total"] or 0
        )
    return out


def set_out(item: GameSet) -> dict:
    return {
        "id": str(item.pk),
        "kind": item.kind,
        "title": item.title,
        "spec": content_of(item.spec),
        "rounds": len(
            item.spec.get("items") or item.spec.get("rounds") or item.spec.get("questions") or []
        ),
        "updatedAt": item.updated_at.isoformat(),
    }
