"""Forge Immersive authoring tools (instructors and tenant admins).

Claude edits the same server draft the Mac studio edits, with the same ops, based on a
revision. Nothing here publishes: a person publishes the lesson in the Mac app or Forge
admin, so learners never see Claude's work before someone has looked at it.
"""

import json
from typing import Annotated, Any

from django.core.exceptions import ValidationError
from mcp.server.mcpserver import MCPServer
from pydantic import BaseModel, Field

from apps.audit.models import record
from apps.builder import immersive
from apps.builder.models import Deck
from apps.engage import board, crew_games
from apps.engage.immersive import KITS_DIR, kits_json
from apps.engage.models import GameSet, HazardBoard
from apps.engage.serializers import HazardBoardSerializer
from apps.learning.models import Lesson

from ..principal import Principal, run
from .common import READ, UNTRUSTED, WRITE, Id, Title, author, checked, one

NOT_LIVE = (
    " Edits change the draft only; learners see them after a person publishes the lesson "
    "in the Mac app or Forge admin."
)

FORMAT = """\
Lesson { format: 2, scenes: [Scene] }
Scene  { id, title, stage, panel?, elements[], beats[], next[], notes, hidden, transition }
Stage  = {kind: flat, background?} | {kind: layered|panorama|video, kitRef: "kit:<slug>",
         ambience?, mood?}
Panel  { layout: title|content, dock: full|leading|trailing, blocks[] } (format 1 blocks:
         text, bullets, picture, video, callout, check, game, acknowledge, question)
Element = {type: hotspot, id, anchor, label, detail} | {type: label, id, anchor, text}
        | {type: callout, id, anchor, tone: info|rule|hazard, text}
Beat   { id, camera?, show[], hide[], emphasis?: pulse|glow, narration?: {script},
         interaction?, reveal?: <beat id>, autoAdvanceS? }
Interaction = {type: hunt, prompt, targets[element ids], decoys[], timeLimitS?, xp}
            | {type: sequence, prompt, steps[{id, text}] in the right order, timeLimitS?, xp}
            | {type: inspect, prompt, hotspots[element ids], xp}
            | {type: vote, prompt, options[{id, text}], timeLimitS?}
NextRule { when: {beat, result: passed|missed|<vote option id>}, goto: <scene id> }

Rules: ids are unique across the whole lesson. Elements name a kit anchor and beats name
a kit camera (`wide` always exists); never place things by coordinates. Shows and hides
accumulate through a scene; cameras carry over. Hunt targets are the answer key: learners'
devices never receive them or their elements, and a later beat with `reveal` shows them.
Keep narration short and spoken; one idea per beat.
"""

OPS = """\
Ops (a list is all or nothing; the error names the failing one):
{op: add_scene, scene, after?}          {op: update_scene, id, title?, stage?, panel?,
{op: remove_scene, id}                    notes?, hidden?, transition?, next?}
{op: move_scene, id, after?}            {op: add_element, scene, element}
{op: update_element, element}           {op: remove_element, id}
{op: add_beat, scene, beat, after?}     {op: update_beat, beat}
{op: remove_beat, id}                   {op: move_beat, id, after?}
`after` omitted = end (add) or start (move). update_element/update_beat replace the whole
element/beat with the same id. Removing something also removes what pointed at it.
"""


class BoardClue(BaseModel):
    points: Annotated[int, Field(ge=50, le=2000)]
    prompt: Annotated[str, Field(min_length=1, max_length=300)]
    options: Annotated[
        list[Annotated[str, Field(max_length=120)]], Field(min_length=2, max_length=6)
    ]
    correctIndex: Annotated[int, Field(ge=0, description="Index into options.")]  # noqa: N815
    explain: Annotated[str, Field(max_length=300, description="Shown after reveal.")] = ""


class BoardCategory(BaseModel):
    title: Annotated[str, Field(min_length=1, max_length=60)]
    clues: Annotated[list[BoardClue], Field(min_length=1, max_length=5)]


Categories = Annotated[
    list[BoardCategory],
    Field(
        min_length=1,
        max_length=6,
        description="Up to 6 topics across, up to 5 clues each, points rising down a column.",
    ),
]
Ops = Annotated[
    list[dict[str, Any]],
    Field(min_length=1, max_length=200, description="Edit ops; see forge_immersive_format."),
]
Revision = Annotated[
    int, Field(ge=1, description="The revision you read (forge_immersive_outline).")
]


def _audit(p: Principal, action: str, target, **details) -> None:
    record(action=action, actor=p.member, tenant=p.tenant, target=target, via="mcp", **details)


def _lesson(tenant, lesson_id) -> Lesson:
    lesson = one(Lesson.objects.filter(tenant=tenant), "lesson", pk=lesson_id)
    if lesson.content_type != "slides":
        raise ValidationError(
            "Forge Immersive lessons are slide lessons: add one with content_type slides."
        )
    return lesson


def _deck(lesson: Lesson, *, lock: bool = False) -> Deck:
    decks = Deck.objects.select_related("published").filter(lesson=lesson)
    if lock:
        decks = decks.select_for_update(of=("self",))
    deck = decks.first()
    if deck is None or not immersive.is_lesson(deck.draft):
        raise ValidationError(
            "This lesson has no Forge Immersive draft. Start one with forge_immersive_create."
        )
    return deck


def _state(lesson: Lesson, deck: Deck) -> dict:
    return {
        "lessonId": str(lesson.pk),
        "revision": deck.revision,
        "publishedVersion": deck.published.number if deck.published else None,
        "issues": [i["message"] for i in immersive.issues(deck.draft)],
    }


def _kits(query: str | None) -> list[dict]:
    words = (query or "").lower().split()
    out = []
    for kit in json.loads(kits_json()):
        text = " ".join(
            [kit["title"], kit.get("description", "")]
            + [f"{a['name']} {a.get('description', '')}" for a in kit.get("anchors", [])]
        ).lower()
        if all(w in text for w in words):
            out.append(
                {
                    "kitRef": f"kit:{kit['slug']}",
                    "title": kit["title"],
                    "kind": kit["kind"],
                    "description": kit.get("description", ""),
                    "anchors": [
                        {"name": a["name"], "description": a.get("description", "")}
                        for a in kit.get("anchors", [])
                    ],
                    "cameras": [{"name": "wide", "description": "The whole scene"}]
                    + [
                        {"name": c["name"], "description": c.get("description", "")}
                        for c in kit.get("cameras", [])
                        if c["name"] != "wide"
                    ],
                }
            )
    return out


def _board(item: HazardBoard) -> dict:
    return {
        "id": str(item.pk),
        "title": item.title,
        "categories": board.as_input(item.categories),
        "updatedAt": item.updated_at.isoformat(),
    }


def _board_data(title: str, categories: list[BoardCategory]) -> dict:
    return checked(
        HazardBoardSerializer(
            data={"title": title, "categories": [c.model_dump() for c in categories]}
        )
    )


def register(server: MCPServer) -> None:
    @server.tool(
        annotations=READ,
        description="How Forge Immersive lessons are built: the lesson format, the edit ops, "
        "and a finished example lesson. Read this before your first edit.",
    )
    async def forge_immersive_format() -> dict:
        def go(p: Principal):
            author(p)
            example = json.loads((KITS_DIR / "forklift-preop.lesson.json").read_text())
            return {"format": FORMAT, "ops": OPS, "example": example}

        return await run(go)

    @server.tool(
        annotations=READ,
        description="Scene kits you can stage a scene on: each has named anchors (where "
        "elements go) and cameras (framings a beat can move to), each with a plain "
        "description. `query` filters by words in the title, description or anchors.",
    )
    async def forge_scene_kits(
        query: Annotated[str, Field(max_length=200)] | None = None,
    ) -> dict:
        def go(p: Principal):
            author(p)
            return {"kits": _kits(query)}

        return await run(go)

    @server.tool(
        annotations=WRITE,
        description="Start a Forge Immersive draft on a slide lesson that has no slides yet "
        "(make the lesson with forge_add_lesson, content_type slides). It starts with one "
        "title scene; build the rest with forge_immersive_edit." + NOT_LIVE,
    )
    async def forge_immersive_create(lesson_id: Id, title: Title) -> dict:
        def go(p: Principal):
            tenant = author(p)
            lesson = _lesson(tenant, lesson_id)
            deck = Deck.objects.select_for_update().filter(lesson=lesson).first()
            if deck is not None and (
                immersive.is_lesson(deck.draft) or deck.draft.get("slides") or deck.published
            ):
                raise ValidationError(
                    "This lesson already has content. Edit it with forge_immersive_edit, or "
                    "add a new slide lesson."
                )
            doc = immersive.starter(title)
            if deck is None:
                deck = Deck(tenant=tenant, lesson=lesson, revision=1)
            else:
                deck.revision += 1
            deck.draft, deck.format_version, deck.updated_by = doc, 2, p.member
            immersive.replaced(deck)
            deck.save()
            _audit(p, "builder.immersive.created", lesson, revision=deck.revision)
            return {**_state(lesson, deck), **immersive.outline(doc)}

        return await run(go)

    @server.tool(
        annotations=READ,
        description="A Forge Immersive lesson's draft as an outline: scenes, their stage and "
        "kit, element ids and anchors, beats with camera, narration and interaction, "
        "branches, plus the revision to base edits on and any publish blockers. Read one "
        "scene in full with forge_immersive_scene." + UNTRUSTED,
    )
    async def forge_immersive_outline(lesson_id: Id) -> dict:
        def go(p: Principal):
            lesson = _lesson(author(p), lesson_id)
            deck = _deck(lesson)
            return {**_state(lesson, deck), **immersive.outline(deck.draft)}

        return await run(go)

    @server.tool(
        annotations=READ,
        description="One scene of a Forge Immersive draft in full (answer keys and presenter "
        "notes included), to edit precisely." + UNTRUSTED,
    )
    async def forge_immersive_scene(lesson_id: Id, scene_id: Id) -> dict:
        def go(p: Principal):
            lesson = _lesson(author(p), lesson_id)
            deck = _deck(lesson)
            scene = next((s for s in deck.draft["scenes"] if s["id"] == scene_id), None)
            if scene is None:
                raise ValidationError(f'No scene "{scene_id}" in this lesson.')
            return {"revision": deck.revision, "scene": scene}

        return await run(go)

    @server.tool(
        annotations=WRITE,
        description="Edit a Forge Immersive draft with a list of ops (see "
        "forge_immersive_format), all or nothing, based on the revision you read. If someone "
        "changed the same scenes since, nothing changes and you get an error: read the "
        "outline again and redo the edit. Returns the new revision and any publish "
        "blockers (unknown kits, anchors or cameras)." + NOT_LIVE,
    )
    async def forge_immersive_edit(lesson_id: Id, base_revision: Revision, ops: Ops) -> dict:
        def go(p: Principal):
            lesson = _lesson(author(p), lesson_id)
            deck = _deck(lesson, lock=True)
            changed = immersive.apply_ops(deck, base_revision, ops, p.member)
            if changed:
                _audit(
                    p,
                    "builder.immersive.edited",
                    lesson,
                    revision=deck.revision,
                    ops=len(ops),
                    scenes=changed,
                )
            return {**_state(lesson, deck), "changedSceneIds": changed}

        return await run(go)

    @server.tool(
        annotations=READ,
        description="What the big screen shows at one beat of the draft: the stage, the "
        "camera, the visible and emphasized elements, narration, the interaction and the "
        "panel, plus `listFallback` (the visible elements as text). Use it to check a "
        "scene reads the way you meant." + UNTRUSTED,
    )
    async def forge_immersive_preview(
        lesson_id: Id,
        scene_id: Id,
        beat_index: Annotated[int, Field(ge=0, le=500, description="0 is the first beat.")] = 0,
    ) -> dict:
        def go(p: Principal):
            lesson = _lesson(author(p), lesson_id)
            deck = _deck(lesson)
            return immersive.plan(deck.draft, scene_id, beat_index)

        return await run(go)

    @server.tool(
        annotations=READ,
        description="The organization's Hazard Boards (quiz-show boards an instructor runs "
        "in a live class), with their clues and answers." + UNTRUSTED,
    )
    async def forge_hazard_boards() -> dict:
        def go(p: Principal):
            tenant = author(p)
            return {"boards": [_board(b) for b in HazardBoard.objects.filter(tenant=tenant)]}

        return await run(go)

    @server.tool(
        annotations=WRITE,
        description="Create a Hazard Board for live classes: topics across, clues down, each "
        "clue a multiple-choice question with 2 to 6 options and a short explanation shown "
        "after reveal. Write plausible wrong options; make points rise down each column.",
    )
    async def forge_hazard_board_create(title: Title, categories: Categories) -> dict:
        def go(p: Principal):
            tenant = author(p)
            data = _board_data(title, categories)
            item = HazardBoard.objects.create(
                tenant=tenant,
                title=data["title"],
                categories=board.normalize(data["categories"]),
                created_by=p.member,
            )
            _audit(p, "engage.board.created", item)
            return _board(item)

        return await run(go)

    @server.tool(
        annotations=WRITE,
        description="Replace a Hazard Board's title and clues. Games already played keep "
        "their own copy.",
    )
    async def forge_hazard_board_update(board_id: Id, title: Title, categories: Categories) -> dict:
        def go(p: Principal):
            tenant = author(p)
            item = one(
                HazardBoard.objects.select_for_update().filter(tenant=tenant), "board", pk=board_id
            )
            data = _board_data(title, categories)
            item.title = data["title"]
            item.categories = board.normalize(data["categories"])
            item.save(update_fields=["title", "categories", "updated_at"])
            _audit(p, "engage.board.updated", item)
            return _board(item)

        return await run(go)

    @server.tool(
        annotations=READ,
        description="The organization's crew game sets for live classes (Hazard Bingo, Two "
        "Safe One Not, Safety Tug-of-War), with their content and answers." + UNTRUSTED,
    )
    async def forge_crew_games() -> dict:
        def go(p: Principal):
            tenant = author(p)
            return {"games": [crew_games.set_out(g) for g in GameSet.objects.filter(tenant=tenant)]}

        return await run(go)

    @server.tool(
        annotations=WRITE,
        description="Create a crew game set an instructor can play in a live class. `kind` "
        "and `spec`: hazard_bingo `{size: 3|4|5, items: [{id, text}]}` with at least size x "
        "size short hazards (each learner gets a different card; the instructor calls them "
        "one by one); two_safe_one_not `{rounds: [{prompt?, statements: [three], "
        "unsafeIndex: 0-2, explain}]}` where two statements are safe practice and one is "
        "not; tug_of_war `{pullToWin: 1-20, questions: [{prompt, options: [2-6], "
        "correctIndex}]}`, rapid-fire questions for two crews. Ground the content in the "
        "course's own lessons." + NOT_LIVE,
    )
    async def forge_crew_game_create(
        kind: Annotated[str, Field(pattern="^(hazard_bingo|two_safe_one_not|tug_of_war)$")],
        title: Title,
        spec: dict[str, Any],
    ) -> dict:
        def go(p: Principal):
            tenant = author(p)
            stored = crew_games.normalize(kind, title, spec)
            item = GameSet.objects.create(
                tenant=tenant, kind=kind, title=title, spec=stored, created_by=p.member
            )
            _audit(p, "engage.game_set.created", item)
            return crew_games.set_out(item)

        return await run(go)

    @server.tool(
        annotations=WRITE,
        description="Replace a crew game set's title and content (same kind). Games already "
        "played keep their own copy.",
    )
    async def forge_crew_game_update(game_id: Id, title: Title, spec: dict[str, Any]) -> dict:
        def go(p: Principal):
            tenant = author(p)
            item = one(
                GameSet.objects.select_for_update().filter(tenant=tenant), "game", pk=game_id
            )
            item.title = title
            item.spec = crew_games.normalize(item.kind, title, spec)
            item.save(update_fields=["title", "spec", "updated_at"])
            _audit(p, "engage.game_set.updated", item)
            return crew_games.set_out(item)

        return await run(go)
