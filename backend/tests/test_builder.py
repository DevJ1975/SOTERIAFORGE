"""Course builder: drafts, the publish checklist, versions and tenant isolation."""

import pytest
from django.db import connection

from apps.accounts.models import Role
from apps.assets.models import Asset
from apps.audit.models import AuditEntry
from apps.builder import deck as rules
from apps.builder.models import Deck, DeckVersion, SlideAnswer, SlideClip
from apps.games.models import Game
from apps.gamification.models import XpEvent
from apps.learning.models import Lesson
from apps.tenants import rls
from conftest import client_for, make_member, sign_in
from tests.content import build_course

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.skipif(rules.forge_deck is None, reason="forge_deck wheel not installed"),
]

VIDEO = "https://vimeo.com/76979871"


def slide(sid="s1", title="Lock it out", blocks=None, **extra):
    return {
        "id": sid,
        "title": title,
        "blocks": blocks
        if blocks is not None
        else [{"type": "text", "id": f"{sid}-t", "text": "Hi"}],
        **extra,
    }


def deck(*slides):
    return {"format": 1, "slides": list(slides)}


@pytest.fixture
def world(lakewood, acme):
    teacher = make_member(lakewood, "teacher", Role.INSTRUCTOR)
    make_member(lakewood, "learner")
    make_member(acme, "wile", Role.TENANT_ADMIN)
    content = build_course(lakewood, teacher)
    lesson = Lesson.objects.create(
        tenant=lakewood,
        module=content.module,
        title="Lockout basics",
        order=4,
        content_type="slides",
        quiz=content.check,
    )
    return {"lesson": lesson, "content": content}


def as_(uid):
    return client_for(sign_in(uid))


def url(lesson, part="deck"):
    return f"/api/builder/lessons/{lesson.pk}/{part}"


def save(client, lesson, doc, revision):
    return client.put(url(lesson), {"deck": doc, "revision": revision}, format="json")


# --- Drafts ------------------------------------------------------------------


def test_new_lesson_starts_with_an_empty_draft(world):
    res = as_("teacher").get(url(world["lesson"]))
    assert res.status_code == 200
    body = res.json()
    assert body["deck"] == {"format": 1, "slides": []}
    assert body["revision"] == 0
    assert body["publishedVersion"] is None
    assert [i["code"] for i in body["issues"]] == ["empty_deck"]


def test_save_normalizes_and_bumps_the_revision(world):
    teacher = as_("teacher")
    first = save(teacher, world["lesson"], deck(slide()), 0)
    assert first.status_code == 200, first.json()
    assert first.json()["revision"] == 1
    stored = first.json()["deck"]["slides"][0]
    assert stored["layout"] == "content"  # filled in by the Rust normalizer
    assert first.json()["stats"]["slides"] == 1

    second = save(teacher, world["lesson"], deck(slide(title="Lock it out, tag it out")), 1)
    assert second.json()["revision"] == 2
    assert (
        Deck.objects.get(lesson=world["lesson"]).draft["slides"][0]["title"].endswith("tag it out")
    )


def test_stale_save_is_a_conflict(world):
    teacher = as_("teacher")
    save(teacher, world["lesson"], deck(slide()), 0)
    stale = save(teacher, world["lesson"], deck(slide(title="Mine")), 0)
    assert stale.status_code == 409
    assert Deck.objects.get(lesson=world["lesson"]).draft["slides"][0]["title"] == "Lock it out"


@pytest.mark.parametrize(
    "bad",
    [
        {"format": 1, "slides": [], "extra": True},
        {"format": 99, "slides": []},
        deck(slide(blocks=[{"type": "video", "id": "v", "url": "https://evil.example.com/x"}])),
        deck(
            slide(blocks=[{"type": "picture", "id": "p", "assetRef": "https://x/y.png", "alt": ""}])
        ),
        deck(slide(), slide()),  # duplicate slide ids
    ],
)
def test_invalid_decks_are_refused_and_not_stored(world, bad):
    res = save(as_("teacher"), world["lesson"], bad, 0)
    assert res.status_code == 400
    assert "deck" in res.json()
    assert not Deck.objects.filter(lesson=world["lesson"]).exists()


def test_only_slide_lessons_use_the_builder(world):
    res = as_("teacher").get(url(world["content"].video))
    assert res.status_code == 409


def test_learners_cannot_read_or_write_drafts(world):
    learner = as_("learner")
    assert learner.get(url(world["lesson"])).status_code == 403
    assert save(learner, world["lesson"], deck(slide()), 0).status_code == 403
    assert learner.post(url(world["lesson"], "publish"), {"revision": 1}).status_code == 403


# --- Publishing --------------------------------------------------------------


def test_publish_freezes_a_version_learners_can_play(world):
    teacher = as_("teacher")
    save(teacher, world["lesson"], deck(slide()), 0)
    res = teacher.post(url(world["lesson"], "publish"), {"revision": 1}, format="json")
    assert res.status_code == 201, res.json()
    assert res.json()["number"] == 1
    assert AuditEntry.objects.filter(action="builder.deck.publish").count() == 1

    # Editing the draft doesn't change what learners see.
    save(teacher, world["lesson"], deck(slide(title="Draft only")), 1)
    played = as_("learner").get(url(world["lesson"], "published"))
    assert played.status_code == 200
    assert played.json()["version"] == 1
    assert played.json()["deck"]["slides"][0]["title"] == "Lock it out"

    teacher.post(url(world["lesson"], "publish"), {"revision": 2}, format="json")
    versions = teacher.get(url(world["lesson"], "versions")).json()
    assert [v["number"] for v in versions] == [2, 1]
    assert teacher.get(url(world["lesson"])).json()["publishedVersion"] == 2


def test_nothing_to_play_before_publishing(world):
    save(as_("teacher"), world["lesson"], deck(slide()), 0)
    assert as_("learner").get(url(world["lesson"], "published")).status_code == 404


def test_publish_is_blocked_by_checklist_blockers(world):
    teacher = as_("teacher")
    broken = slide(
        blocks=[
            {"type": "check", "id": "c1", "questionId": "nope"},
            {"type": "game", "id": "g1", "gameId": "00000000-0000-4000-8000-000000000000"},
        ]
    )
    save(teacher, world["lesson"], deck(broken), 0)
    res = teacher.post(url(world["lesson"], "publish"), {"revision": 1}, format="json")
    assert res.status_code == 400
    codes = {i["code"] for i in res.json()["issues"]}
    assert codes == {"question_missing", "game_missing"}
    assert not DeckVersion.objects.exists()


def test_checklist_knows_the_lessons_questions_and_the_tenants_games(world, lakewood):
    teacher = as_("teacher")
    game = Game.objects.create(tenant=lakewood, title="Spot the hazard")
    good = slide(
        blocks=[
            {"type": "check", "id": "c1", "questionId": "q1"},
            {"type": "game", "id": "g1", "gameId": str(game.pk)},
        ]
    )
    save(teacher, world["lesson"], deck(good), 0)
    res = teacher.post(url(world["lesson"], "publish"), {"revision": 1}, format="json")
    assert res.status_code == 201, res.json()


def test_another_tenants_game_does_not_count(world, acme):
    other = Game.objects.create(tenant=acme, title="Not yours")
    teacher = as_("teacher")
    save(
        teacher,
        world["lesson"],
        deck(slide(blocks=[{"type": "game", "id": "g", "gameId": str(other.pk)}])),
        0,
    )
    res = teacher.post(url(world["lesson"], "publish"), {"revision": 1}, format="json")
    assert res.status_code == 400
    assert [i["code"] for i in res.json()["issues"]] == ["game_missing"]


def test_publish_must_name_the_current_revision(world):
    teacher = as_("teacher")
    save(teacher, world["lesson"], deck(slide()), 0)
    save(teacher, world["lesson"], deck(slide(title="Newer")), 1)
    res = teacher.post(url(world["lesson"], "publish"), {"revision": 1}, format="json")
    assert res.status_code == 409


def test_published_versions_are_immutable(world):
    teacher = as_("teacher")
    save(teacher, world["lesson"], deck(slide()), 0)
    teacher.post(url(world["lesson"], "publish"), {"revision": 1}, format="json")
    version = DeckVersion.objects.get()
    version.doc = {}
    with pytest.raises(RuntimeError):
        version.save()


# --- Tenant isolation --------------------------------------------------------


def test_other_tenant_staff_get_404_everywhere(world):
    teacher = as_("teacher")
    save(teacher, world["lesson"], deck(slide()), 0)
    teacher.post(url(world["lesson"], "publish"), {"revision": 1}, format="json")

    wile = as_("wile")
    assert wile.get(url(world["lesson"])).status_code == 404
    assert save(wile, world["lesson"], deck(slide(title="pwned")), 1).status_code == 404
    assert wile.post(url(world["lesson"], "publish"), {"revision": 1}).status_code == 404
    assert wile.get(url(world["lesson"], "versions")).status_code == 404
    assert wile.get(url(world["lesson"], "published")).status_code == 404
    assert Deck.objects.get(lesson=world["lesson"]).draft["slides"][0]["title"] == "Lock it out"


def test_a_foreign_tenant_header_does_not_cross_tenants(world):
    wile = client_for(sign_in("wile"), tenant="lakewood")
    assert wile.get(url(world["lesson"])).status_code in (403, 404)


def test_rls_hides_other_tenants_decks(world):
    teacher = as_("teacher")
    save(teacher, world["lesson"], deck(slide()), 0)
    teacher.post(url(world["lesson"], "publish"), {"revision": 1}, format="json")
    rls.set_bypass(False)
    rls.set_tenant("acme")
    assert Deck.objects.count() == 0
    assert DeckVersion.objects.count() == 0
    rls.set_tenant("lakewood")
    assert Deck.objects.count() == 1
    assert DeckVersion.objects.count() == 1


def test_switching_the_module_off_blocks_the_builder(world, lakewood):
    lakewood.modules = [m for m in lakewood.modules if m != "course_builder"]
    lakewood.save(update_fields=["modules"])
    assert as_("teacher").get(url(world["lesson"])).status_code == 403


def test_deck_tables_have_rls_policies():
    with connection.cursor() as cur:
        cur.execute(
            "SELECT relname, relrowsecurity, relforcerowsecurity FROM pg_class "
            "WHERE relname IN ('builder_deck', 'builder_deckversion', 'builder_slideanswer') "
            "ORDER BY relname"
        )
        assert cur.fetchall() == [
            ("builder_deck", True, True),
            ("builder_deckversion", True, True),
            ("builder_slideanswer", True, True),
        ]


# --- Transitions, backgrounds, voices, spelling --------------------------------


def test_transition_background_and_voice_are_kept(world):
    styled = slide(
        transition="fade",
        background={"kind": "color", "color": "#0B3D5C"},
        narration={"script": "Lock it out first.", "voice": "bm_george"},
    )
    res = save(as_("teacher"), world["lesson"], deck(styled), 0)
    assert res.status_code == 200, res.json()
    stored = res.json()["deck"]["slides"][0]
    assert stored["transition"] == "fade"
    assert stored["background"] == {"kind": "color", "color": "#0B3D5C"}
    assert stored["narration"]["voice"] == "bm_george"


def test_unknown_voice_is_refused(world):
    bad = slide(narration={"script": "Hi", "voice": "robot"})
    assert save(as_("teacher"), world["lesson"], deck(bad), 0).status_code == 400


def test_voice_list_for_the_picker(world):
    res = as_("teacher").get("/api/builder/voices")
    assert res.status_code == 200
    voices = res.json()
    assert voices[0]["id"] == "af_heart"
    assert {v["gender"] for v in voices} == {"female", "male"}
    assert as_("learner").get("/api/builder/voices").status_code == 403


def test_spelling_mistakes_are_warnings_not_blockers(world):
    teacher = as_("teacher")
    typo = slide(title="Ladder safty")
    body = save(teacher, world["lesson"], deck(typo), 0).json()
    spelling = [i for i in body["issues"] if i["code"] == "spelling"]
    assert spelling[0]["severity"] == "warning"
    assert spelling[0]["words"] == ["safty"]
    res = teacher.post(url(world["lesson"], "publish"), {"revision": 1}, format="json")
    assert res.status_code == 201


# --- Questions on slides and XP ------------------------------------------------


def question(qid="q1", **extra):
    return {
        "type": "question",
        "id": qid,
        "prompt": "What do you do before you open the panel?",
        "choices": [
            {"id": "a", "text": "Lock it out"},
            {"id": "b", "text": "Call a friend"},
            {"id": "c", "text": "Nothing"},
        ],
        "correct": ["a"],
        "explain": "Energy must be isolated first.",
        "xp": 15,
        **extra,
    }


@pytest.fixture
def quiz_deck(world):
    teacher = as_("teacher")
    doc = deck(
        slide(notes="Mention the 2019 incident.", blocks=[question()]),
        slide("s2", blocks=[question("q2")], hidden=True),
    )
    assert save(teacher, world["lesson"], doc, 0).status_code == 200
    assert (
        teacher.post(url(world["lesson"], "publish"), {"revision": 1}, format="json").status_code
        == 201
    )
    learner = as_("learner")
    learner.post(f"/api/courses/{world['content'].course.pk}/enroll")
    return learner


def answer(client, lesson, block_id, *choices):
    return client.post(
        url(lesson, "answers"), {"blockId": block_id, "choiceIds": list(choices)}, format="json"
    )


def test_learners_get_no_answers_notes_or_hidden_slides(world, quiz_deck):
    played = quiz_deck.get(url(world["lesson"], "published")).json()["deck"]
    assert [s["id"] for s in played["slides"]] == ["s1"]
    q = played["slides"][0]["blocks"][0]
    assert "correct" not in q and "explain" not in q
    assert "notes" not in played["slides"][0]
    assert q["xp"] == 15
    # Staff still see everything in the draft.
    draft = as_("teacher").get(url(world["lesson"])).json()["deck"]
    assert draft["slides"][0]["blocks"][0]["correct"] == ["a"]


def test_right_first_answer_earns_xp_once(world, quiz_deck):
    res = answer(quiz_deck, world["lesson"], "q1", "a")
    assert res.status_code == 200, res.json()
    body = res.json()
    assert body["correct"] and body["solved"] and body["firstCorrect"]
    assert body["correctChoiceIds"] == ["a"]
    assert body["explain"] == "Energy must be isolated first."
    assert body["award"]["awarded"] == 15
    assert body["xpAwarded"] == 15

    again = answer(quiz_deck, world["lesson"], "q1", "a").json()
    assert again["award"] is None and again["attempts"] == 2
    assert XpEvent.objects.filter(source="slide_question").count() == 1
    assert XpEvent.objects.get(source="slide_question").amount == 15


def test_wrong_first_answer_earns_nothing_and_hides_the_answer(world, quiz_deck):
    wrong = answer(quiz_deck, world["lesson"], "q1", "b").json()
    assert not wrong["correct"] and not wrong["solved"]
    assert wrong["correctChoiceIds"] == []
    assert wrong["explain"] == "Energy must be isolated first."
    assert wrong["award"] is None

    right = answer(quiz_deck, world["lesson"], "q1", "a").json()
    assert right["correct"] and right["solved"] and not right["firstCorrect"]
    assert right["correctChoiceIds"] == ["a"]
    assert right["award"] is None and right["xpAwarded"] == 0
    assert not XpEvent.objects.filter(source="slide_question").exists()

    stored = SlideAnswer.objects.get()
    assert stored.first_choice_ids == ["b"] and stored.attempts == 2 and stored.version == 1

    listed = quiz_deck.get(url(world["lesson"], "answers")).json()
    assert [(a["blockId"], a["solved"], a["firstCorrect"]) for a in listed] == [("q1", True, False)]


@pytest.mark.parametrize(
    "block_id,choices",
    [("q1", []), ("q1", ["z"]), ("q1", ["a", "b"]), ("q2", ["a"]), ("s1-t", ["a"])],
)
def test_answers_a_learner_could_not_give_are_refused(world, quiz_deck, block_id, choices):
    res = answer(quiz_deck, world["lesson"], block_id, *choices)
    assert res.status_code == 400
    assert not SlideAnswer.objects.exists()


def test_answering_needs_an_enrollment(world, quiz_deck):
    make_member(world["lesson"].tenant, "drifter")
    res = answer(as_("drifter"), world["lesson"], "q1", "a")
    assert res.status_code == 403


def test_other_tenants_cannot_answer(world, quiz_deck):
    assert answer(as_("wile"), world["lesson"], "q1", "a").status_code == 404


# --- Uploaded video clips -------------------------------------------------------


def video(tenant, content_type="video/mp4"):
    return Asset.objects.create(
        tenant=tenant,
        key=f"{tenant.pk}/clip",
        filename="clip.mp4",
        content_type=content_type,
        size=9,
    )


def clip_url(lesson, slide_id="s1"):
    return url(lesson, f"clips/{slide_id}")


def test_staff_put_an_uploaded_video_on_a_slide(world, lakewood):
    teacher = as_("teacher")
    save(teacher, world["lesson"], deck(slide()), 0)
    asset = video(lakewood)
    res = teacher.put(clip_url(world["lesson"]), {"assetRef": asset.ref}, format="json")
    assert res.status_code == 200, res.json()
    assert res.json() == {"clips": {"s1": asset.ref}}
    assert teacher.get(url(world["lesson"], "clips")).json() == {"clips": {"s1": asset.ref}}
    assert AuditEntry.objects.filter(action="builder.clip.set").count() == 1

    teacher.post(url(world["lesson"], "publish"), {"revision": 1}, format="json")
    published = as_("learner").get(url(world["lesson"], "published")).json()
    assert published["clips"] == {"s1": asset.ref}

    newer = video(lakewood)
    teacher.put(clip_url(world["lesson"]), {"assetRef": newer.ref}, format="json")
    assert SlideClip.objects.get().asset == newer

    assert teacher.delete(clip_url(world["lesson"])).json() == {"clips": {}}
    assert as_("learner").get(url(world["lesson"], "published")).json()["clips"] == {}


def test_a_clip_must_be_this_tenants_video_on_a_real_slide(world, lakewood, acme):
    teacher = as_("teacher")
    save(teacher, world["lesson"], deck(slide()), 0)
    put = lambda ref, sid="s1": teacher.put(  # noqa: E731
        clip_url(world["lesson"], sid), {"assetRef": ref}, format="json"
    )
    assert put(video(acme).ref).status_code == 400
    assert put(video(lakewood, "image/png").ref).status_code == 400
    assert put("https://example.com/a.mp4").status_code == 400
    assert put(video(lakewood).ref, "nope").status_code == 400
    assert SlideClip.objects.count() == 0


def test_only_staff_of_the_tenant_manage_clips(world, lakewood):
    save(as_("teacher"), world["lesson"], deck(slide()), 0)
    body = {"assetRef": video(lakewood).ref}
    assert as_("learner").put(clip_url(world["lesson"]), body, format="json").status_code == 403
    assert as_("learner").get(url(world["lesson"], "clips")).status_code == 403
    assert as_("wile").put(clip_url(world["lesson"]), body, format="json").status_code == 404
    assert as_("wile").delete(clip_url(world["lesson"])).status_code == 404


def test_clip_table_has_rls_and_hides_other_tenants(world, lakewood):
    teacher = as_("teacher")
    save(teacher, world["lesson"], deck(slide()), 0)
    teacher.put(clip_url(world["lesson"]), {"assetRef": video(lakewood).ref}, format="json")
    with connection.cursor() as cur:
        cur.execute(
            "SELECT relrowsecurity, relforcerowsecurity FROM pg_class "
            "WHERE relname = 'builder_slideclip'"
        )
        assert cur.fetchall() == [(True, True)]
    rls.set_bypass(False)
    rls.set_tenant("acme")
    assert SlideClip.objects.count() == 0
    rls.set_tenant("lakewood")
    assert SlideClip.objects.count() == 1


def test_learner_fallback_matches_the_rust_rules():
    doc = deck(
        slide(notes="Private.", blocks=[question()]),
        slide("s2", blocks=[question("q2")], hidden=True),
    )
    canonical = rules.normalize(doc)
    assert rules._learner_fallback(canonical) == rules.learner(canonical)
