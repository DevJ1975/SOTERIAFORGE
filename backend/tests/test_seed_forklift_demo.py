"""seed_forklift_demo: the forklift demo course, its decks, activities, quiz and media."""

import json
import shutil
import uuid
from io import StringIO
from pathlib import Path

import pytest
from django.conf import settings as django_settings
from django.core.management import CommandError, call_command
from django.db import connection

from apps.arcade.models import ArcadeGame
from apps.assessments.models import Quiz
from apps.assets.models import Asset
from apps.builder import deck as rules
from apps.builder.models import Deck, DeckVersion, SlideClip, SlideNarration
from apps.games import sim
from apps.games.models import Game
from apps.games.validation import card_game_errors
from apps.learning.models import Course, Enrollment, Lesson
from apps.standards.cmi5 import INITIALIZED, PASSED
from apps.standards.models import AuSession, Scenario
from conftest import client_for, make_member, sign_in

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.skipif(rules.forge_deck is None, reason="forge_deck wheel not installed"),
]

AU = "https://games.example.test/forklift/1.5.5/index.html"
DATA = Path(django_settings.BASE_DIR) / "data" / "forklift_demo"
TITLE = "Forklift Operator: Demo"


@pytest.fixture
def course_data():
    return json.loads((DATA / "course.json").read_text(encoding="utf-8"))


@pytest.fixture
def source(tmp_path, settings, course_data):
    """A copy of the course with a stand-in file for every picture and clip."""
    settings.DEBUG = True
    settings.STANDARDS_LOCAL_ROOT = str(tmp_path / "bucket")
    root = tmp_path / "demo"
    (root / "media").mkdir(parents=True)
    shutil.copy(DATA / "course.json", root / "course.json")
    for spec in course_data["pictures"].values():
        (root / "media" / spec["file"]).write_bytes(b"\xff\xd8\xff\xe0 picture")
    for slides in course_data["decks"].values():
        for slide in slides:
            (root / "media" / f"{slide['id']}.mp3").write_bytes(b"ID3 clip " + slide["id"].encode())
    (root / "media" / course_data["card"]).write_bytes(b"\x00\x00\x00\x18ftypmp42 card")
    return root


def seed(tenant, source, *extra) -> str:
    out = StringIO()
    call_command(
        "seed_forklift_demo", "--tenant", tenant.pk, "--source", str(source), *extra, stdout=out
    )
    return out.getvalue()


def lessons(tenant) -> list[Lesson]:
    return list(
        Lesson.objects.filter(tenant=tenant, module__course__title=TITLE).order_by(
            "module__order", "order"
        )
    )


def test_the_course_runs_ray_then_instruction_then_ray(lakewood, source):
    out = seed(lakewood, source, "--au-url", AU, "--publish")
    assert "9 lessons, 18 slides, 14 pictures, 18 narration clips, 0 videos (published)" in out
    assert "Missing" not in out and "Left out" not in out

    course = Course.objects.get(tenant=lakewood, title=TITLE)
    assert course.status == "published"
    assert "does not certify an operator" in course.description
    assert [(x.content_type, x.title) for x in lessons(lakewood)] == [
        ("unity", "Coach Ray 01 · Know your truck"),
        ("slides", "Your truck, part by part"),
        ("game", "Name the parts"),
        ("unity", "Coach Ray 02 · Pre-shift check"),
        ("slides", "The pre-use inspection"),
        ("game", "Inspect this truck"),
        ("slides", "Moving safely"),
        ("unity", "Coach Ray 03 · Start, stop, steer"),
        ("quiz", "Forklift demo knowledge quiz"),
    ]
    ray = Lesson.objects.get(tenant=lakewood, title="Coach Ray 02 · Pre-shift check")
    assert ray.external_url == f"{AU}?run=ray02"


def test_decks_are_published_with_their_pictures_and_narration(lakewood, source):
    seed(lakewood, source, "--au-url", AU, "--publish")
    make_member(lakewood, "learner")
    lesson = Lesson.objects.get(tenant=lakewood, title="The pre-use inspection")
    assert "tag it out and report it" in lesson.transcript

    res = client_for(sign_in("learner")).get(f"/api/builder/lessons/{lesson.pk}/published")
    assert res.status_code == 200, res.json()
    body = res.json()
    slides = body["deck"]["slides"]
    assert [s["id"] for s in slides] == ["b1", "b2", "b3", "b4", "b5", "b6"]
    assert set(body["narration"]) == {s["id"] for s in slides}
    clip = Asset.objects.get(pk=body["narration"]["b3"].removeprefix("asset:"))
    assert (clip.filename, clip.content_type) == ("forklift-demo-b3.mp3", "audio/mpeg")

    picture = next(b for b in slides[1]["blocks"] if b["type"] == "picture")
    assert Asset.objects.get(pk=picture["assetRef"].removeprefix("asset:")).filename == (
        "forklift-demo-inspect_when.jpg"
    )
    assert picture["alt"]
    assert slides[0]["background"]["kind"] == "picture"
    assert all(s["narration"]["script"] for s in slides)


def test_activities_and_quiz(lakewood, source, course_data):
    seed(lakewood, source, "--au-url", AU)
    parts = Lesson.objects.get(tenant=lakewood, title="Name the parts")
    board = Game.objects.get(pk=parts.asset_ref).config
    assert board["kind"] == "sort_buckets" and len(board["cards"]) == 8
    placed = [c for b in board["buckets"] for c in b["correctCardIds"]]
    assert sorted(placed) == sorted(c["id"] for c in board["cards"]), "every card has one home"

    inspect = Lesson.objects.get(tenant=lakewood, title="Inspect this truck")
    config = Game.objects.get(pk=inspect.asset_ref).config
    assert config["kind"] == "inspect_hotspots" and card_game_errors(config) == []
    assert config["imageUrl"].startswith("asset:")
    assert len(config["spots"]) == 8
    assert sorted(s["id"] for s in config["spots"] if s["defect"]) == ["chains", "hoses"]

    quiz = Quiz.objects.get(tenant=lakewood, title="Forklift demo knowledge quiz")
    assert len(quiz.questions) == 10 and quiz.pass_threshold == 80
    assert {q["type"] for q in quiz.questions} == {
        "mcq",
        "true_false",
        "multi_select",
        "ordering",
        "matching",
    }
    assert Lesson.objects.get(tenant=lakewood, content_type="quiz", quiz=quiz)
    assert Course.objects.get(tenant=lakewood, title=TITLE).status == "draft"


def test_running_it_again_changes_nothing(lakewood, source):
    seed(lakewood, source, "--au-url", AU)
    before = (
        Asset.objects.count(),
        Lesson.objects.count(),
        Game.objects.count(),
        DeckVersion.objects.count(),
        SlideNarration.objects.count(),
    )
    seed(lakewood, source, "--au-url", AU)
    assert before == (
        Asset.objects.count(),
        Lesson.objects.count(),
        Game.objects.count(),
        DeckVersion.objects.count(),
        SlideNarration.objects.count(),
    )
    assert before[0] == 33 and before[3] == 3 and before[4] == 18
    assert all(d.published.number == 1 for d in Deck.objects.all())


def test_without_media_or_the_simulator_it_still_loads(lakewood, source):
    shutil.rmtree(source / "media")
    out = seed(lakewood, source)
    assert "5 lessons, 18 slides, 0 pictures, 0 narration clips, 0 videos (draft)" in out
    assert "Left out: Coach Ray 01 · Know your truck (no --au-url)" in out
    assert "Inspect this truck (its picture is missing)" in out
    assert "a1.mp3" in out and "cover.jpg" in out
    assert not Lesson.objects.filter(tenant=lakewood, content_type="unity").exists()

    deck = Deck.objects.get(lesson__title="Your truck, part by part")
    slides = deck.published.doc["slides"]
    assert all(b["type"] != "picture" for s in slides for b in s["blocks"])
    assert slides[0]["background"] == {"kind": "color", "color": "#0F172A"}
    assert slides[1]["layout"] == "content"
    assert not SlideNarration.objects.exists()


def test_bad_arguments(lakewood, source):
    with pytest.raises(CommandError, match="no query string"):
        seed(lakewood, source, "--au-url", AU + "?run=ray01")
    with pytest.raises(CommandError, match="No tenant"):
        call_command("seed_forklift_demo", "--tenant", "nope", "--source", str(source))
    with pytest.raises(CommandError, match="Missing"):
        call_command("seed_forklift_demo", "--tenant", lakewood.pk, "--source", str(source / "x"))


def test_narration_is_only_served_for_slides_in_the_published_deck(lakewood, source):
    seed(lakewood, source, "--publish")
    make_member(lakewood, "learner")
    lesson = Lesson.objects.get(tenant=lakewood, title="Moving safely")
    SlideNarration.objects.create(
        tenant=lakewood,
        lesson=lesson,
        slide_id="gone",
        asset=Asset.objects.filter(tenant=lakewood, content_type="audio/mpeg").first(),
    )
    body = client_for(sign_in("learner")).get(f"/api/builder/lessons/{lesson.pk}/published").json()
    assert "gone" not in body["narration"] and len(body["narration"]) == 6


def test_another_tenant_cannot_play_the_demo(lakewood, acme, source):
    seed(lakewood, source, "--publish")
    make_member(acme, "wile")
    lesson = Lesson.objects.get(tenant=lakewood, title="Moving safely")
    res = client_for(sign_in("wile")).get(f"/api/builder/lessons/{lesson.pk}/published")
    assert res.status_code == 404


def test_narration_table_has_rls():
    with connection.cursor() as cur:
        cur.execute(
            "SELECT relrowsecurity, relforcerowsecurity FROM pg_class "
            "WHERE relname = 'builder_slidenarration'"
        )
        assert cur.fetchall() == [(True, True)]


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"imageUrl": ""}, "imageUrl is required"),
        ({"imageAlt": " "}, "imageAlt is required"),
        ({"spots": []}, "at least 2 spots"),
    ],
)
def test_inspection_config_rules(course_data, change, message):
    config = {**course_data["games"]["inspection"]["config"], **change}
    assert any(message in e for e in card_game_errors(config))


def test_inspection_spot_rules(course_data):
    config = json.loads(json.dumps(course_data["games"]["inspection"]["config"]))
    config["spots"][0].update(x=140, defect="yes", finding="")
    config["spots"][1]["id"] = config["spots"][2]["id"]
    errors = card_game_errors(config)
    assert "inspect_hotspots.spots[0]: x must be between 0 and 100" in errors
    assert "inspect_hotspots.spots[0]: defect must be true or false" in errors
    assert "inspect_hotspots.spots[0]: finding is required" in errors
    assert "inspect_hotspots: spot ids must be unique" in errors


def test_a_slide_with_a_video_link_plays_it_in_place_of_its_picture(course_data):
    from apps.standards.management.commands.seed_forklift_demo import resolve_deck

    slides = course_data["decks"]["a"]
    pictures = {"mast_forks": "asset:00000000-0000-0000-0000-000000000001"}
    doc = resolve_deck(slides, pictures, {"a2": "https://vimeo.com/123456789"})
    a2 = next(s for s in doc["slides"] if s["id"] == "a2")
    assert [b["type"] for b in a2["blocks"] if b["type"] in ("picture", "video")] == ["video"]
    assert a2["layout"] == "media_right"
    rules.normalize(doc)
    assert not [i for i in rules.check(doc, {}) if i["code"].startswith("video")]

    plain = resolve_deck(slides, pictures, {"a2": ""})
    a2 = next(s for s in plain["slides"] if s["id"] == "a2")
    assert [b["type"] for b in a2["blocks"] if b["type"] in ("picture", "video")] == ["picture"]


def test_a_video_file_for_a_slide_is_stored_and_served_with_it(lakewood, source):
    (source / "media" / "c2.mp4").write_bytes(b"\x00\x00\x00\x18ftypmp42 clip")
    out = seed(lakewood, source, "--publish")
    assert "1 videos" in out
    make_member(lakewood, "learner")
    lesson = Lesson.objects.get(tenant=lakewood, title="Moving safely")
    body = client_for(sign_in("learner")).get(f"/api/builder/lessons/{lesson.pk}/published").json()
    assert list(body["clips"]) == ["c2"]
    asset = Asset.objects.get(pk=body["clips"]["c2"].removeprefix("asset:"))
    assert asset.content_type == "video/mp4"
    seed(lakewood, source, "--publish")
    assert SlideClip.objects.filter(tenant=lakewood).count() == 1


def test_the_course_card_has_a_short_summary_and_a_recording_of_the_simulator(lakewood, source):
    seed(lakewood, source, "--publish")
    course = Course.objects.get(tenant=lakewood, title=TITLE)
    assert course.summary and len(course.summary) < len(course.description)
    card = Asset.objects.get(pk=course.cover_ref.removeprefix("asset:"))
    assert (card.tenant_id, card.content_type) == (lakewood.pk, "video/mp4")


# --- a simulator lesson as an arcade cabinet ------------------------------------------
FIRE_KEY = "fire/pass-check"
FIRE_SCENARIO = {
    "id": "fire.check",
    "format": 2,
    "passScore": 70,
    "steps": [
        {"id": "alarm", "points": 0, "required": False},
        {"id": "fire-a", "points": 0, "required": True},
        {"id": "fire-b", "points": 0, "required": True},
    ],
    "deductions": [
        {"id": "wrong_agent", "points": 10, "critical": False},
        {"id": "dangerous_agent", "points": 0, "critical": True},
    ],
}
APP = "https://learner.example.test"
LOG = "https://soteriaforge.com/xapi/extensions/action-log"


def with_cabinet(source: Path, *, review=None, **arcade) -> Path:
    """Make Coach Ray 01 a scored lesson and an arcade cabinet."""
    course = json.loads((source / "course.json").read_text(encoding="utf-8"))
    spec = course["modules"][0]["lessons"][0]
    assert spec["type"] == "unity"
    spec |= {
        "key": FIRE_KEY,
        "scenario": "check.scenario.json",
        "arcade": {"category": "general-industry", **arcade},
    }
    if review:
        course["review"] = review
    (source / "course.json").write_text(json.dumps(course), encoding="utf-8")
    (source / "check.scenario.json").write_text(json.dumps(FIRE_SCENARIO), encoding="utf-8")
    return source


@pytest.mark.skipif(sim.forge_sim is None, reason="forge_sim wheel not installed")
def test_a_scored_lesson_becomes_a_practice_arcade_cabinet(lakewood, source, settings):
    settings.STANDARDS_APP_ORIGINS = [APP]
    out = seed(lakewood, with_cabinet(source), "--au-url", AU, "--publish")
    assert f"Arcade: {FIRE_KEY} (practice until a reviewer signs it off)" in out

    lesson = Lesson.objects.get(tenant=lakewood, content_key=FIRE_KEY)
    assert lesson.external_url == f"{AU}?run=ray01"
    assert Scenario.objects.get(lesson=lesson).data == FIRE_SCENARIO
    game = ArcadeGame.objects.get(pk=FIRE_KEY)
    assert (game.category, game.kind, game.ranked) == ("general-industry", "procedure", False)
    assert game.title == "Coach Ray 01 · Know your truck"

    # Running it again changes nothing.
    seed(lakewood, source, "--au-url", AU, "--publish")
    assert Scenario.objects.filter(lesson__content_key=FIRE_KEY).count() == 1
    assert ArcadeGame.objects.count() == 1

    # The learner sees the cabinet and plays it: the server replays the log.
    member = make_member(lakewood, "player")
    Enrollment.objects.create(tenant=lakewood, course=lesson.module.course, member=member)
    client = client_for(sign_in("player"))
    games = client.get("/api/arcade/games").data["games"]
    assert [(g["key"], g["lessonId"], g["enrolled"]) for g in games] == [
        (FIRE_KEY, str(lesson.pk), True)
    ]
    launched = client.post(
        f"/api/standards/lessons/{lesson.pk}/cmi5/launch", {}, format="json", HTTP_ORIGIN=APP
    ).data
    token = client_for().post(launched["fetch"]).data["auth-token"]
    au = client_for()
    au.credentials(HTTP_AUTHORIZATION=f"Bearer {token}", HTTP_X_EXPERIENCE_API_VERSION="1.0.3")
    data = au.get("/api/standards/xapi/activities/state", {"stateId": "LMS.LaunchData"}).data
    assert json.loads(data["launchParameters"])["scenario"] == FIRE_SCENARIO

    def say(verb, **extra):
        body = {
            "id": str(uuid.uuid4()),
            "actor": {"account": {"homePage": "https://x", "name": "x"}},
            "verb": {"id": verb},
            "object": {"id": launched["activityId"]},
            **extra,
        }
        assert au.post("/api/standards/xapi/statements", body, format="json").status_code == 200

    say(INITIALIZED)
    steps = ["alarm", "fire-a", "wrong_agent", "fire-b"]
    say(
        PASSED,
        result={"extensions": {LOG: [{"t": 3000 * i, "step": s} for i, s in enumerate(steps, 1)]}},
    )
    session = AuSession.objects.get(pk=launched["id"])
    assert (session.success, session.score) == (True, 90)
    assert session.arcade == {"ranked": False, "reason": "practice game"}


@pytest.mark.skipif(sim.forge_sim is None, reason="forge_sim wheel not installed")
def test_a_signed_off_course_ranks_its_cabinet(lakewood, source):
    review = {
        "status": "approved",
        "reviewer": "A. Reviewer",
        "credential": "CSP",
        "reviewedOn": "2026-12-11",
    }
    out = seed(lakewood, with_cabinet(source, review=review), "--au-url", AU)
    assert f"Arcade: {FIRE_KEY} (ranked)" in out
    assert ArcadeGame.objects.get(pk=FIRE_KEY).ranked


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda spec: spec.pop("key"), "needs a content key"),
        (lambda spec: spec.pop("scenario"), "an arcade lesson needs a scenario"),
        (lambda spec: spec["arcade"].update(category="fire"), "arcade category"),
        (lambda spec: spec.update(scenario="nope.json"), "Missing"),
    ],
)
def test_a_cabinet_must_be_complete(lakewood, source, change, message):
    with_cabinet(source)
    course = json.loads((source / "course.json").read_text(encoding="utf-8"))
    change(course["modules"][0]["lessons"][0])
    (source / "course.json").write_text(json.dumps(course), encoding="utf-8")
    with pytest.raises(CommandError, match=message):
        seed(lakewood, source, "--au-url", AU)
    assert not ArcadeGame.objects.exists()


def test_without_the_simulator_no_cabinet_is_registered(lakewood, source):
    out = seed(lakewood, with_cabinet(source))
    assert "Arcade" not in out
    assert not ArcadeGame.objects.exists()


def with_headset_version(source: Path, run_for="ray01") -> Path:
    """Add a VR headset version of Coach Ray 01 that stands in for it."""
    course = json.loads((source / "course.json").read_text(encoding="utf-8"))
    lessons_ = course["modules"][0]["lessons"]
    web = lessons_[0]
    lessons_.insert(
        1,
        {
            **{k: web[k] for k in ("type", "minutes", "tags", "xp")},
            "title": "Coach Ray 01 (VR headset)",
            "run": "ray01",
            "key": "forklift-vr/ray01",
            "page": "quest.html",
            "alternativeFor": run_for,
        },
    )
    (source / "course.json").write_text(json.dumps(course), encoding="utf-8")
    return source


def test_a_headset_version_stands_in_for_its_browser_lesson(lakewood, source):
    seed(lakewood, with_headset_version(source), "--au-url", AU)
    vr = Lesson.objects.get(tenant=lakewood, content_key="forklift-vr/ray01")
    web = Lesson.objects.get(tenant=lakewood, title="Coach Ray 01 · Know your truck")
    assert vr.external_url == "https://games.example.test/forklift/1.5.5/quest.html?run=ray01"
    assert vr.alternative_for_id == web.pk
    assert web.alternative_for_id is None
    # Running it again changes nothing.
    seed(lakewood, source, "--au-url", AU)
    assert Lesson.objects.get(pk=vr.pk).alternative_for_id == web.pk


def test_a_headset_version_must_name_a_lesson_it_stands_in_for(lakewood, source):
    with pytest.raises(CommandError, match="no lesson with run 'nope'"):
        seed(lakewood, with_headset_version(source, run_for="nope"), "--au-url", AU)
