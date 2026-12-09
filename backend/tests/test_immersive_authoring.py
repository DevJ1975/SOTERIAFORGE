"""Forge Immersive authoring: format 2 drafts, edit ops with rebase-or-409, and the
Claude (MCP) tools that edit the same drafts."""

import copy
import json
from pathlib import Path

import pytest

from apps.accounts.models import Role
from apps.audit.models import AuditEntry
from apps.builder import deck as rules
from apps.builder.models import Deck
from apps.engage.models import HazardBoard
from apps.learning.models import Lesson
from conftest import client_for, make_member, sign_in
from tests.content import build_course
from tests.mcp_harness import call, data, error, oauth_token

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.skipif(
        rules.forge_deck is None or not hasattr(rules.forge_deck, "lesson_try_apply_ops"),
        reason="forge_deck wheel with Forge Immersive not installed",
    ),
]

DEMO = Path(__file__).resolve().parent.parent / "data" / "immersive_demo"
LESSON = json.loads((DEMO / "forklift-preop.lesson.json").read_text())

FORKS_SCENE = {
    "id": "forks-up-close",
    "title": "Forks up close",
    "stage": {"kind": "layered", "kitRef": "kit:forklift-bay"},
    "elements": [
        {
            "type": "hotspot",
            "id": "fc-forks",
            "anchor": "forks",
            "label": "Forks",
            "detail": "Heel cracks fail under load.",
        }
    ],
    "beats": [
        {"id": "fc-b1", "camera": "forks", "show": ["fc-forks"], "emphasis": "pulse"},
        {
            "id": "fc-b2",
            "interaction": {
                "type": "vote",
                "prompt": "Would you drive this truck?",
                "options": [{"id": "yes", "text": "Yes"}, {"id": "no", "text": "No"}],
            },
        },
    ],
}


@pytest.fixture
def world(lakewood):
    teacher = make_member(lakewood, "teacher", Role.INSTRUCTOR)
    make_member(lakewood, "learner")
    content = build_course(lakewood, teacher)
    lesson = Lesson.objects.create(
        tenant=lakewood,
        module=content.module,
        title="Pre-op walkaround",
        order=4,
        content_type="slides",
    )
    return {"lesson": lesson, "module": content.module}


def as_(uid):
    return client_for(sign_in(uid))


def url(lesson, part):
    return f"/api/builder/lessons/{lesson.pk}/{part}"


def saved(lesson, doc=None):
    teacher = as_("teacher")
    res = teacher.put(url(lesson, "deck"), {"deck": doc or LESSON, "revision": 0}, format="json")
    assert res.status_code == 200, res.data
    return teacher, res.data


def ops(client, lesson, base, edits):
    return client.post(url(lesson, "ops"), {"baseRevision": base, "ops": edits}, format="json")


def retitle(scene_id, title):
    return {"op": "update_scene", "id": scene_id, "title": title}


# --- Drafts and ops over HTTP -----------------------------------------------------


def test_a_format_2_draft_saves_with_its_own_checks(world):
    _, body = saved(world["lesson"])
    assert body["deck"]["format"] == 2
    assert body["issues"] == []
    assert body["stats"]["slides"] == len(LESSON["scenes"])
    assert body["stats"]["questions"] >= 2  # inspect and hunt


def test_ops_apply_and_bump_the_revision(world):
    teacher, body = saved(world["lesson"])
    res = ops(
        teacher, world["lesson"], body["revision"], [{"op": "add_scene", "scene": FORKS_SCENE}]
    )
    assert res.status_code == 200, res.data
    assert res.data["revision"] == 2
    assert res.data["changedSceneIds"] == ["forks-up-close"]
    deck = Deck.objects.get(lesson=world["lesson"])
    assert deck.draft["scenes"][-1]["id"] == "forks-up-close"
    assert deck.scene_revisions["forks-up-close"] == 2


def test_stale_ops_on_other_scenes_go_on_top(world):
    teacher, body = saved(world["lesson"])
    base = body["revision"]
    assert ops(teacher, world["lesson"], base, [retitle("intro", "Hello")]).status_code == 200
    res = ops(teacher, world["lesson"], base, [retitle("preop", "Walk it")])
    assert res.status_code == 200, res.data
    titles = {s["id"]: s["title"] for s in res.data["deck"]["scenes"]}
    assert titles["intro"] == "Hello" and titles["preop"] == "Walk it"
    assert res.data["revision"] == base + 2


def test_stale_ops_on_the_same_scene_are_refused(world):
    teacher, body = saved(world["lesson"])
    base = body["revision"]
    assert ops(teacher, world["lesson"], base, [retitle("intro", "Hello")]).status_code == 200
    res = ops(teacher, world["lesson"], base, [retitle("intro", "Mine")])
    assert res.status_code == 409
    assert "scene intro" in str(res.data)
    assert Deck.objects.get(lesson=world["lesson"]).draft["scenes"][0]["title"] == "Hello"


def test_a_whole_lesson_save_makes_older_ops_stale(world):
    teacher, body = saved(world["lesson"])
    doc = copy.deepcopy(body["deck"])
    doc["scenes"][0]["title"] = "Replaced"
    res = teacher.put(url(world["lesson"], "deck"), {"deck": doc, "revision": 1}, format="json")
    assert res.status_code == 200
    assert ops(teacher, world["lesson"], 1, [retitle("preop", "x")]).status_code == 409
    assert ops(teacher, world["lesson"], 2, [retitle("preop", "x")]).status_code == 200


def test_a_bad_op_names_itself_and_changes_nothing(world):
    teacher, body = saved(world["lesson"])
    res = ops(
        teacher,
        world["lesson"],
        body["revision"],
        [retitle("intro", "ok"), {"op": "remove_beat", "id": "ghost"}],
    )
    assert res.status_code == 400
    assert "Edit 2" in str(res.data)
    assert Deck.objects.get(lesson=world["lesson"]).revision == 1


def test_ops_need_a_format_2_draft_and_staff(world):
    teacher = as_("teacher")
    edit = [retitle("intro", "x")]
    assert ops(teacher, world["lesson"], 1, edit).status_code == 409  # no draft yet
    slides = {"format": 1, "slides": [{"id": "s1", "title": "T", "blocks": []}]}
    teacher.put(url(world["lesson"], "deck"), {"deck": slides, "revision": 0}, format="json")
    assert ops(teacher, world["lesson"], 1, edit).status_code == 409  # a slide deck
    assert ops(as_("learner"), world["lesson"], 1, edit).status_code == 403


def test_publish_checks_kits(world):
    doc = copy.deepcopy(LESSON)
    doc["scenes"][1]["stage"]["kitRef"] = "kit:nowhere"
    teacher, body = saved(world["lesson"], doc)
    assert body["issues"][0]["code"] == "kit_reference"
    res = teacher.post(url(world["lesson"], "publish"), {"revision": 1}, format="json")
    assert res.status_code == 400
    fixed = ops(
        teacher,
        world["lesson"],
        1,
        [
            {
                "op": "update_scene",
                "id": doc["scenes"][1]["id"],
                "stage": LESSON["scenes"][1]["stage"],
            }
        ],
    )
    assert fixed.status_code == 200 and fixed.data["issues"] == []
    res = teacher.post(url(world["lesson"], "publish"), {"revision": 2}, format="json")
    assert res.status_code == 201, res.data


# --- Claude, through the MCP ------------------------------------------------------


@pytest.fixture
def ana(lakewood):
    return oauth_token(make_member(lakewood, "ana", Role.INSTRUCTOR), lakewood)


def test_claude_builds_a_lesson_from_scratch(ana, world):
    lesson_id = str(world["lesson"].pk)
    fmt = data(call(ana, "forge_immersive_format"))
    assert "add_scene" in fmt["ops"] and fmt["example"]["format"] == 2
    kits = data(call(ana, "forge_scene_kits", query="forklift"))["kits"]
    assert kits[0]["kitRef"] == "kit:forklift-bay"
    assert "forks" in [a["name"] for a in kits[0]["anchors"]]
    assert kits[0]["cameras"][0]["name"] == "wide"
    assert data(call(ana, "forge_scene_kits", query="spaceship"))["kits"] == []

    made = data(call(ana, "forge_immersive_create", lesson_id=lesson_id, title="Pre-op"))
    assert made["revision"] == 1 and made["scenes"][0]["title"] == "Pre-op"
    edited = data(
        call(
            ana,
            "forge_immersive_edit",
            lesson_id=lesson_id,
            base_revision=1,
            ops=[{"op": "add_scene", "scene": FORKS_SCENE}],
        )
    )
    assert edited["revision"] == 2 and edited["changedSceneIds"] == ["forks-up-close"]
    assert edited["issues"] == [] and edited["publishedVersion"] is None

    outline = data(call(ana, "forge_immersive_outline", lesson_id=lesson_id))
    scene = outline["scenes"][1]
    assert scene["kitRef"] == "kit:forklift-bay"
    assert scene["elements"] == [{"id": "fc-forks", "type": "hotspot", "anchor": "forks"}]
    assert scene["beats"][1]["interaction"]["type"] == "vote"

    full = data(call(ana, "forge_immersive_scene", lesson_id=lesson_id, scene_id="forks-up-close"))
    assert full["scene"]["elements"][0]["detail"].startswith("Heel")
    plan = data(
        call(
            ana,
            "forge_immersive_preview",
            lesson_id=lesson_id,
            scene_id="forks-up-close",
            beat_index=0,
        )
    )
    assert plan["camera"] == "forks"

    actions = list(
        AuditEntry.objects.filter(action__startswith="builder.immersive").values_list(
            "action", flat=True
        )
    )
    assert sorted(actions) == ["builder.immersive.created", "builder.immersive.edited"]
    assert not Deck.objects.get(lesson=world["lesson"]).published  # nothing published


def test_claude_is_told_when_someone_else_edited_the_scene(ana, world):
    lesson_id = str(world["lesson"].pk)
    data(call(ana, "forge_immersive_create", lesson_id=lesson_id, title="Pre-op"))
    teacher = as_("teacher")
    assert ops(teacher, world["lesson"], 1, [retitle("intro", "Teacher's")]).status_code == 200
    message = error(
        call(
            ana,
            "forge_immersive_edit",
            lesson_id=lesson_id,
            base_revision=1,
            ops=[retitle("intro", "Claude's")],
        )
    )
    assert "Re-read" in message
    assert Deck.objects.get(lesson=world["lesson"]).draft["scenes"][0]["title"] == "Teacher's"


def test_create_refuses_a_lesson_with_content(ana, world):
    saved(world["lesson"])
    message = error(
        call(ana, "forge_immersive_create", lesson_id=str(world["lesson"].pk), title="x")
    )
    assert "already has content" in message
    video = Lesson.objects.create(
        tenant=world["lesson"].tenant,
        module=world["module"],
        title="v",
        order=9,
        content_type="video",
    )
    assert "slide lesson" in error(
        call(ana, "forge_immersive_create", lesson_id=str(video.pk), title="x")
    )


def test_learners_cant_author(lakewood, world):
    lee = oauth_token(make_member(lakewood, "lee", Role.LEARNER), lakewood)
    assert error(call(lee, "forge_immersive_outline", lesson_id=str(world["lesson"].pk)))
    assert error(call(lee, "forge_hazard_boards"))


CATEGORIES = [
    {
        "title": "Forks",
        "clues": [
            {
                "points": 100,
                "prompt": "Where do fork cracks start?",
                "options": ["At the heel", "At the tip"],
                "correctIndex": 0,
                "explain": "The heel carries the load.",
            }
        ],
    }
]


def test_claude_makes_and_updates_a_hazard_board(ana, world):
    made = data(call(ana, "forge_hazard_board_create", title="Forklift", categories=CATEGORIES))
    stored = HazardBoard.objects.get(pk=made["id"])
    assert stored.categories[0]["clues"][0]["correct"] == "a"
    changed = copy.deepcopy(CATEGORIES)
    changed[0]["clues"][0]["correctIndex"] = 1
    updated = data(
        call(
            ana,
            "forge_hazard_board_update",
            board_id=made["id"],
            title="Forklift 2",
            categories=changed,
        )
    )
    assert updated["title"] == "Forklift 2"
    assert updated["categories"][0]["clues"][0]["correctIndex"] == 1
    listed = data(call(ana, "forge_hazard_boards"))["boards"]
    assert [b["id"] for b in listed] == [made["id"]]
    bad = copy.deepcopy(CATEGORIES)
    bad[0]["clues"][0]["correctIndex"] = 5
    assert "correctIndex" in error(
        call(ana, "forge_hazard_board_create", title="Bad", categories=bad)
    )
    assert AuditEntry.objects.filter(action="engage.board.updated").count() == 1


def test_the_mac_polls_drafts_cheaply(world):
    teacher, body = saved(world["lesson"])
    listed = teacher.get("/api/builder/immersive").data
    assert [d["lessonId"] for d in listed] == [str(world["lesson"].pk)]
    assert listed[0]["revision"] == 1 and listed[0]["publishedVersion"] is None
    assert teacher.get(url(world["lesson"], "deck") + "?since=1").status_code == 204
    ops(teacher, world["lesson"], 1, [retitle("intro", "New")])
    res = teacher.get(url(world["lesson"], "deck") + "?since=1")
    assert res.status_code == 200 and res.data["revision"] == 2
    assert as_("learner").get("/api/builder/immersive").status_code == 403


def test_the_studio_reads_whole_scene_kits(world):
    kits = as_("teacher").get("/api/builder/kits")
    assert kits.status_code == 200
    bay = next(k for k in kits.data if k["slug"] == "forklift-bay")
    assert bay["anchors"] and "region" in bay["anchors"][0]
    assert bay["cameras"] and "zoom" in bay["cameras"][0]
    assert as_("learner").get("/api/builder/kits").status_code == 403


@pytest.mark.skipif(
    rules.forge_deck is None or not hasattr(rules.forge_deck, "game_problem"),
    reason="forge_deck wheel with crew games not installed",
)
def test_claude_makes_crew_games(ana, world):
    spec = {
        "rounds": [
            {
                "statements": ["Chock the wheels", "Walk under the load", "Sound the horn"],
                "unsafeIndex": 1,
            }
        ]
    }
    made = data(
        call(ana, "forge_crew_game_create", kind="two_safe_one_not", title="Docks", spec=spec)
    )
    assert made["kind"] == "two_safe_one_not" and made["rounds"] == 1
    spec["rounds"].append({**spec["rounds"][0], "unsafeIndex": 2})
    updated = data(
        call(ana, "forge_crew_game_update", game_id=made["id"], title="Docks", spec=spec)
    )
    assert updated["rounds"] == 2
    assert [g["id"] for g in data(call(ana, "forge_crew_games"))["games"]] == [made["id"]]
    bad = {"rounds": [{"statements": ["a", "b"], "unsafeIndex": 0}]}
    assert "three statements" in error(
        call(ana, "forge_crew_game_create", kind="two_safe_one_not", title="Bad", spec=bad)
    )
    assert AuditEntry.objects.filter(action="engage.game_set.created").count() == 1
