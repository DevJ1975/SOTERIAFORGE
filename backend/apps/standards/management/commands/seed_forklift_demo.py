"""Load the forklift demo course for a tenant: Coach Ray's first three lessons with
narrated slide lessons, two activities and a quiz in between.

    python manage.py seed_forklift_demo --tenant <id> \\
        --au-url https://games.<root>/forklift/<version>/index.html [--publish]

The course (`backend/data/forklift_demo/course.json`) has three sections, one for each of
Coach Ray's first three simulator lessons:

1. Coach Ray 01 (Unity) -> "Your truck, part by part" (slides) -> "Name the parts"
   (drag and drop).
2. Coach Ray 02 (Unity) -> "The pre-use inspection" (slides) -> "Inspect this truck"
   (point and click).
3. "Moving safely" (slides) -> Coach Ray 03 (Unity) -> the knowledge quiz.

Media (`backend/data/forklift_demo/media`): one picture per teaching slide and one
narration clip per slide, generated with ElevenLabs, and a short recording of the
simulator for the course card. They are stored as tenant assets;
a slide whose picture or clip is missing from the folder is loaded without it (the
point-and-click inspection is left out without its picture), and the command says which
files were missing.

Without `--au-url` the three Coach Ray lessons are left out (they need the simulator's
Forge WebGL build on its own origin), and the command says so.

A simulator lesson can also be an arcade cabinet (docs/arcade.md). Give it a stable
`key` (its content key), a forge-sim `scenario` file in the source folder, and `arcade`:

    {"type": "unity", "title": "Fire check", "run": "check",
     "key": "fire/pass-check", "scenario": "fire-check.scenario.json",
     "arcade": {"category": "general-industry"}, ...}

The lesson is then scored by the server's replay of its action log and listed in the
arcade. It is ranked only when the course carries an approved `review` (status approved,
reviewer, credential, reviewedOn), the same gate as a content pack; otherwise it plays as
practice.

Idempotent: matched by tenant + title (lessons by module + title, assets by file name).
The course is created as a draft; `--publish` publishes it. A simulator course is part of
formal instruction only: the description says it does not certify an operator.
"""

import copy
import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from rest_framework.exceptions import APIException, ValidationError

from apps.arcade import registry
from apps.assessments.grading import MalformedQuiz, parse_questions
from apps.assessments.models import Quiz
from apps.assets import service as assets
from apps.assets.models import Asset
from apps.builder import deck as rules
from apps.builder.models import Deck, DeckVersion, SlideClip, SlideNarration
from apps.games import sim
from apps.games.models import Game
from apps.games.validation import card_game_errors
from apps.learning import versioning
from apps.learning.models import Course, Lesson, Module, PublishStatus
from apps.library.packs import (
    ImportReport,
    PackError,
    _import_lesson,
    compile_pack,
    review_approved,
)
from apps.standards import storage
from apps.standards.models import Scenario
from apps.tenants import rls
from apps.tenants.models import Tenant

SEED_PACK = "seed"  # ArcadeGame.pack for cabinets loaded by this command, not a content pack
DATA = Path(settings.BASE_DIR) / "data" / "forklift_demo"
ASSET_PREFIX = "forklift-demo-"
PICTURE_REF = "picture:"
CONTENT_TYPES = {
    ".jpg": "image/jpeg",
    ".png": "image/png",
    ".mp3": "audio/mpeg",
    ".mp4": "video/mp4",
}


def load_course(source: Path) -> dict:
    path = source / "course.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as err:
        raise CommandError(f"Missing {path}.") from err
    except json.JSONDecodeError as err:
        raise CommandError(f"{path} is not valid JSON: {err}") from err


ARCADE_CATEGORIES = ("construction", "general-industry", "equipment", "cross-industry")


def load_scenarios(source: Path, course: dict) -> dict[str, dict]:
    """The forge-sim scenario of each simulator lesson that names one, checked against
    the installed rules, by lesson title."""
    out = {}
    for module in course["modules"]:
        for spec in module["lessons"]:
            name = spec.get("scenario")
            if not name:
                if spec.get("arcade"):
                    raise CommandError(f"'{spec['title']}': an arcade lesson needs a scenario.")
                continue
            if spec["type"] != "unity":
                raise CommandError(f"'{spec['title']}': only simulator lessons have a scenario.")
            if not spec.get("key"):
                raise CommandError(f"'{spec['title']}': a scored lesson needs a content key.")
            arcade = spec.get("arcade")
            if arcade and arcade.get("category") not in ARCADE_CATEGORIES:
                raise CommandError(
                    f"'{spec['title']}': arcade category must be one of "
                    + ", ".join(ARCADE_CATEGORIES)
                )
            path = source / name
            try:
                scenario = json.loads(path.read_text(encoding="utf-8"))
            except FileNotFoundError as err:
                raise CommandError(f"Missing {path}.") from err
            except json.JSONDecodeError as err:
                raise CommandError(f"{path} is not valid JSON: {err}") from err
            try:
                sim.validate_scenario(scenario)
            except sim.SimUnavailable as err:
                raise CommandError(
                    "forge_sim isn't installed here, so the scored lessons can't be checked."
                ) from err
            except ValidationError as err:
                raise CommandError(f"forge-sim rejects {name}: {err.detail}") from err
            out[spec["title"]] = scenario
    return out


def compile_procedures(course: dict) -> dict[str, list]:
    """Each `procedure` lesson's pack-format spec compiled with the content-pack compiler
    (apps.library.packs), by lesson title: the simulator run for the Unity player and its
    text version, checked against forge-sim. Raises CommandError on the first problem."""
    out = {}
    for module in course["modules"]:
        for spec in module["lessons"]:
            if spec["type"] != "procedure":
                continue
            lesson = dict(spec["procedure"], kind="procedure")
            pack = {
                "format": 1,
                "pack": course.get("pack", SEED_PACK),
                "version": str(course.get("version", "0")),
                "title": course["title"],
                "category": course.get("category", "general-industry"),
                "review": course.get("review") or {"status": "draft"},
                "courses": [
                    {
                        "slug": "seed",
                        "title": course["title"],
                        "description": course.get("description", ""),
                        "modules": [
                            {"slug": "seed", "title": module["title"], "lessons": [lesson]}
                        ],
                    }
                ],
            }
            try:
                out[spec["title"]] = list(compile_pack(pack).lessons())
            except PackError as err:
                raise CommandError(f"'{spec['title']}': {err.detail}") from err
            except sim.SimUnavailable as err:
                raise CommandError(
                    "forge_sim isn't installed here, so the procedure lessons can't be checked."
                ) from err
    return out


def store_asset(tenant: Tenant, path: Path, prefix: str = ASSET_PREFIX) -> Asset:
    """The tenant asset for a media file: reused when already stored at this size."""
    filename = prefix + path.name
    size = path.stat().st_size
    existing = Asset.objects.filter(tenant=tenant, filename=filename, size=size).first()
    if existing:
        return existing
    content_type = CONTENT_TYPES[path.suffix.lower()]
    with path.open("rb") as stream:
        asset_id, key = assets.store(tenant.pk, stream, content_type)
    return assets.register(
        tenant=tenant,
        member=None,
        asset_id=asset_id,
        key=key,
        filename=filename,
        content_type=content_type,
        size=size,
        action="assets.asset.seeded",
        source="seed_forklift_demo",
    )


def resolve_deck(
    slides: list[dict], pictures: dict[str, str], videos: dict[str, str] | None = None
) -> dict:
    """The deck document: `picture:<name>` refs become asset refs. A picture that isn't
    in the media folder is left out (its block, or the slide's background). A slide with
    a link under `videos` plays that video in place of its picture."""
    videos = videos or {}
    out = []
    for slide in copy.deepcopy(slides):
        background = slide.get("background")
        if background and background.get("kind") == "picture":
            ref = pictures.get(background["assetRef"].removeprefix(PICTURE_REF))
            if ref:
                background["assetRef"] = ref
            else:
                slide["background"] = {"kind": "color", "color": "#0F172A"}
        blocks = []
        video = videos.get(slide["id"], "")
        for block in slide["blocks"]:
            if block["type"] == "picture" and video:
                blocks.append({"type": "video", "id": f"{slide['id']}-v", "url": video})
                video = ""
                continue
            if block["type"] == "picture":
                ref = pictures.get(block["assetRef"].removeprefix(PICTURE_REF))
                if not ref:
                    continue
                block["assetRef"] = ref
            blocks.append(block)
        slide["blocks"] = blocks
        if not any(b["type"] in ("picture", "video") for b in blocks) and slide.get("layout") in (
            "media_left",
            "media_right",
        ):
            slide["layout"] = "content"
        out.append(slide)
    return {"format": rules.format_version(), "slides": out}


def publish_deck(tenant: Tenant, lesson: Lesson, doc: dict) -> int:
    """Save `doc` as the lesson's deck and publish it. Returns the published version."""
    try:
        doc = rules.normalize(doc)
    except ValidationError as err:
        raise CommandError(f"The deck for '{lesson.title}' is invalid: {err.detail}") from err
    games = Game.objects.filter(tenant=tenant).values_list("id", flat=True)
    context = {"questionIds": [], "unansweredQuestionIds": [], "gameIds": [str(g) for g in games]}
    blockers = [i for i in rules.check(doc, context) if i["severity"] == "blocker"]
    if blockers:
        raise CommandError(
            f"The deck for '{lesson.title}' can't be published: "
            + "; ".join(b["message"] for b in blockers)
        )
    deck, created = Deck.objects.get_or_create(
        lesson=lesson,
        defaults={"tenant": tenant, "draft": doc, "format_version": doc["format"]},
    )
    if not created and deck.draft != doc:
        deck.draft = doc
        deck.format_version = doc["format"]
        deck.revision += 1
        deck.save()
    digest = rules.sha256(doc)
    if deck.published and deck.published.sha256 == digest:
        return deck.published.number
    last = deck.versions.order_by("-number").first()
    version = DeckVersion.objects.create(
        tenant=tenant,
        deck=deck,
        number=(last.number + 1) if last else 1,
        doc=doc,
        format_version=doc["format"],
        sha256=digest,
    )
    deck.published = version
    deck.save(update_fields=["published", "updated_at"])
    return version.number


def load_view(source: Path, spec: dict, pictures: dict[str, str]) -> dict | None:
    """A Forge game's screen file (`view`, beside its scenario), its pictures mapped from
    library files to the asset refs just stored. A picture that wasn't stored is left out.
    """
    name = spec.get("view")
    if not name:
        return None
    path = source / name
    try:
        view = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as err:
        raise CommandError(f"'{spec['title']}': missing {path}.") from err
    except json.JSONDecodeError as err:
        raise CommandError(f"{path} is not valid JSON: {err}") from err
    view["pictures"] = {
        key: pictures[key] for key in (view.get("pictures") or {}) if key in pictures
    }
    return view


QUIZ_CLIP_REF = "media:"


def quiz_clip_names(questions: list) -> list[str]:
    """Files in the course's media folder that quiz questions use as read-aloud clips."""
    if not isinstance(questions, list):
        return []
    return [
        q["audio"].removeprefix(QUIZ_CLIP_REF)
        for q in questions
        if isinstance(q, dict) and str(q.get("audio", "")).startswith(QUIZ_CLIP_REF)
    ]


def quiz_pictures(questions: list, pictures: dict[str, str], clips: dict | None = None) -> list:
    """The quiz questions with `picture:<name>` swapped for the stored picture's asset ref.

    Final-check questions and their answers can carry a photo (`"image": {"src", "alt"}`)
    for learners who read little. course.json names a picture from its own `pictures`
    list; the quiz needs a real `asset:` ref. A picture that isn't stored (missing file,
    or the early check before upload) is left off, so the question still reads in words.
    Read-aloud clips (`"audio": "media:<file>"`) swap the same way from `clips`.
    Returns a copy; course.json's own data is untouched.
    """
    out = copy.deepcopy(questions)

    def resolve(holder: dict) -> None:
        image = holder.get("image")
        if not isinstance(image, dict) or not str(image.get("src", "")).startswith(PICTURE_REF):
            return
        ref = pictures.get(image["src"].removeprefix(PICTURE_REF))
        if ref:
            image["src"] = ref
        else:
            holder.pop("image")

    for question in out if isinstance(out, list) else []:
        if isinstance(question, dict):
            resolve(question)
            # A Coach Ray clip reading the question aloud: `media:<file>.mp3` in
            # course.json, the stored file's asset ref here. Without it the learner's
            # device voice reads the question instead.
            audio = str(question.get("audio", ""))
            if audio.startswith(QUIZ_CLIP_REF):
                ref = (clips or {}).get(audio.removeprefix(QUIZ_CLIP_REF))
                if ref:
                    question["audio"] = ref
                else:
                    question.pop("audio")
            for option in question.get("options") or []:
                if isinstance(option, dict):
                    resolve(option)
    return out


class Command(BaseCommand):
    help = "Load (or refresh) the forklift demo course for a tenant."

    def adapt_course(self, source: Path, course: dict, *, au_url: str) -> dict:
        """A hook for courses built on this loader: change `course.json` before loading."""
        return course

    def after_lessons(self, tenant: Tenant, course: Course, course_data: dict) -> None:
        """A hook run once the lessons are loaded, in the same transaction."""

    def add_arguments(self, parser):
        parser.add_argument("--tenant", required=True, help="Tenant id (slug)")
        parser.add_argument(
            "--au-url",
            default="",
            help="The simulator's Forge WebGL build index.html, on its own origin (no query "
            "string). Without it the Coach Ray lessons are left out.",
        )
        parser.add_argument(
            "--source", default=str(DATA), help="Folder with course.json and media/"
        )
        parser.add_argument(
            "--player-url",
            default="",
            help="The Forge player's WebGL build index.html (the one content packs use), for "
            "`procedure` lessons. Without it they load as their text version only.",
        )
        parser.add_argument("--publish", action="store_true", help="Publish the course")

    def handle(self, *args, tenant, au_url, source, publish, player_url="", **options):
        root = Path(source)
        course_data = self.adapt_course(root, load_course(root), au_url=au_url)
        for name, url in (("--au-url", au_url), ("--player-url", player_url)):
            if url and ("?" in url or not url.startswith(("https://", "http://"))):
                raise CommandError(f"{name} must be an absolute URL with no query string.")
        prefix = course_data.get("assetPrefix", ASSET_PREFIX)
        try:
            rules.format_version()
        except APIException as err:
            raise CommandError(
                "forge_deck isn't installed here, so the slide lessons can't be built. "
                "Build it first (rust/README.md)."
            ) from err
        try:
            # Checked now, before any upload; course pictures aren't stored yet, so this
            # pass leaves question pictures out. They go back in once stored, below.
            questions = parse_questions(quiz_pictures(course_data["quiz"]["questions"], {}))
        except (MalformedQuiz, KeyError) as err:
            raise CommandError(f"The demo quiz is malformed: {err}") from err
        scenarios = load_scenarios(root, course_data) if au_url else {}
        procedures = compile_procedures(course_data)
        ranked = review_approved(course_data.get("review"))

        media = root / "media"
        missing = []

        def media_file(name: str) -> Path | None:
            path = media / name
            if path.is_file() and path.suffix.lower() in CONTENT_TYPES:
                return path
            missing.append(name)
            return None

        picture_files = {
            key: media_file(spec["file"]) for key, spec in course_data["pictures"].items()
        }
        clip_files = {
            slide["id"]: media_file(f"{slide['id']}.mp3")
            for slides in course_data["decks"].values()
            for slide in slides
        }
        # Optional: a short video clip for a slide, shown in place of its picture.
        video_files = {
            slide["id"]: media / f"{slide['id']}.mp4"
            for slides in course_data["decks"].values()
            for slide in slides
            if (media / f"{slide['id']}.mp4").is_file()
        }

        quiz_clip_files = {
            name: media_file(name) for name in quiz_clip_names(course_data["quiz"]["questions"])
        }

        # The course card's picture: a short recording of the simulator.
        card_file = media_file(course_data["card"]) if course_data.get("card") else None

        # Files go to the bucket first: slow, and not something to hold a transaction for.
        with rls.bypass():
            try:
                tenant_obj = Tenant.objects.get(pk=tenant)
            except Tenant.DoesNotExist as err:
                raise CommandError(f"No tenant with id '{tenant}'.") from err
            try:
                pictures = {
                    key: store_asset(tenant_obj, path, prefix).ref
                    for key, path in picture_files.items()
                    if path
                }
                clips = {
                    slide_id: store_asset(tenant_obj, path, prefix)
                    for slide_id, path in clip_files.items()
                    if path
                }
                videos = {
                    slide_id: store_asset(tenant_obj, path, prefix)
                    for slide_id, path in video_files.items()
                }
                card = store_asset(tenant_obj, card_file, prefix).ref if card_file else ""
                quiz_clips = {
                    name: store_asset(tenant_obj, path, prefix).ref
                    for name, path in quiz_clip_files.items()
                    if path
                }
            except storage.StorageUnavailable as err:
                raise CommandError(f"Asset storage is unavailable: {err.detail}") from err

        try:
            questions = parse_questions(
                quiz_pictures(course_data["quiz"]["questions"], pictures, quiz_clips)
            )
        except MalformedQuiz as err:
            raise CommandError(f"The demo quiz is malformed: {err}") from err

        with transaction.atomic(), rls.bypass():
            quiz, _ = Quiz.objects.get_or_create(
                tenant=tenant_obj, title=course_data["quiz"]["title"]
            )
            quiz.questions = questions
            quiz.pass_threshold = course_data["quiz"]["passThreshold"]
            # A question bank: each attempt asks `drawCount` of the questions.
            quiz.draw_count = course_data["quiz"].get("drawCount")
            quiz.max_attempts = None
            quiz.save()

            games = {}
            for key, spec in course_data["games"].items():
                config = copy.deepcopy(spec["config"])
                if config.get("imageUrl", "").startswith(PICTURE_REF):
                    ref = pictures.get(config["imageUrl"].removeprefix(PICTURE_REF))
                    if not ref:
                        # The inspection is clicked on its picture: no picture, no lesson.
                        games[key] = None
                        continue
                    config["imageUrl"] = ref
                # Picture cards (a sort board of photos, the faces of a match game, the
                # beats of a story): one whose picture is missing keeps its words and
                # loses the picture.
                faces = list(config.get("cards", [])) + list(config.get("scenarios", []))
                for pair in config.get("pairs", []):
                    faces += [pair.get("question", {}), pair.get("answer", {})]
                # A story choice can carry Ray reading its outcome and coaching, and the
                # whole game can carry Ray reading its instructions (the Listen button).
                for scenario in config.get("scenarios", []):
                    faces += [c for c in scenario.get("choices", []) if c.get("audioUrl")]
                if config.get("audioUrl"):
                    faces.append(config)
                # A story beat's narration (`audioUrl`) is listed under the course's
                # pictures too (any media file goes there) and resolves the same way.
                for face in faces:
                    # The game itself is in `faces` only for its clip; its picture
                    # was handled above and must not be dropped here.
                    for field in ("audioUrl",) if face is config else ("imageUrl", "audioUrl"):
                        media_ref = face.get(field, "")
                        if media_ref.startswith(PICTURE_REF):
                            ref = pictures.get(media_ref.removeprefix(PICTURE_REF))
                            if ref:
                                face[field] = ref
                            else:
                                face.pop(field)
                errors = card_game_errors(config)
                if errors:
                    raise CommandError(f"Activity '{spec['title']}' is invalid: {errors[0]}")
                game, _ = Game.objects.get_or_create(tenant=tenant_obj, title=spec["title"])
                game.config = config
                game.asset_refs = [config["imageUrl"]] if config.get("imageUrl") else []
                game.asset_refs += [
                    f["imageUrl"] for f in faces if f is not config and f.get("imageUrl")
                ]
                game.asset_refs += [f["audioUrl"] for f in faces if f.get("audioUrl")]
                game.save()
                games[key] = game

            course, _ = Course.objects.get_or_create(
                tenant=tenant_obj,
                title=course_data["title"],
                defaults={"status": PublishStatus.DRAFT},
            )
            course.description = course_data["description"]
            course.summary = course_data.get("summary", "")
            course.cover_ref = card
            course.tags = course_data["tags"]
            # Only when the course file says, so a reseed doesn't undo an admin's own
            # setting: how long the certificate lasts (the training matrix reopens the
            # course after), and other courses this one covers (finishing it completes them).
            if "validForMonths" in course_data:
                course.valid_for_months = course_data["validForMonths"]
            if "alsoCompletes" in course_data:
                course.also_completes = course_data["alsoCompletes"]
            if "followUps" in course_data:
                course.follow_ups = course_data["followUps"]
            # The content's version and changelog (course.json "version" + CHANGELOG.md),
            # so learners' completions record which version they took.
            try:
                versioning.stamp(course, root)
            except versioning.VersionError as err:
                raise CommandError(f"Version files in {root}: {err}") from err
            if publish:
                course.status = PublishStatus.PUBLISHED
            course.save()

            counts = {"lessons": 0, "slides": 0, "skipped": [], "arcade": []}
            for module_order, module_data in enumerate(course_data["modules"], start=1):
                module, _ = Module.objects.get_or_create(
                    tenant=tenant_obj, course=course, title=module_data["title"]
                )
                module.order = module_order
                module.save()
                order = 0
                for spec in module_data["lessons"]:
                    order += 1
                    kind = spec["type"]
                    if kind == "procedure":
                        for compiled in procedures[spec["title"]]:
                            if compiled.scenario is not None and not player_url:
                                counts["skipped"].append(
                                    f"{compiled.title} (no --player-url; its text version is in)"
                                )
                                continue
                            _import_lesson(
                                compiled,
                                module=module,
                                tenant=tenant_obj,
                                au_url=player_url,
                                actor=None,
                                report=ImportReport(SEED_PACK, "", False, publish, ranked),
                                scenario_model=Scenario,
                            )
                            Lesson.objects.filter(
                                tenant=tenant_obj, module=module, content_key=compiled.key
                            ).update(order=order)
                            order += 1
                            counts["lessons"] += 1
                        order -= 1
                        continue
                    if kind == "unity" and not au_url:
                        counts["skipped"].append(f"{spec['title']} (no --au-url)")
                        continue
                    if kind == "game" and games[spec["game"]] is None:
                        counts["skipped"].append(f"{spec['title']} (its picture is missing)")
                        continue
                    lesson, _ = Lesson.objects.get_or_create(
                        tenant=tenant_obj,
                        module=module,
                        title=spec["title"],
                        defaults={"content_type": kind},
                    )
                    lesson.content_type = kind
                    lesson.order = order
                    lesson.estimated_minutes = spec["minutes"]
                    lesson.framework_tags = spec["tags"]
                    lesson.xp_reward = spec["xp"]
                    lesson.external_url = f"{au_url}?run={spec['run']}" if kind == "unity" else ""
                    lesson.asset_ref = str(games[spec["game"]].pk) if kind == "game" else ""
                    lesson.quiz = quiz if kind == "quiz" else None
                    lesson.content_key = spec.get("key", lesson.content_key)
                    # A "signoff" lesson (supervisor floor check) is its checklist: the
                    # key points the supervisor ticks before signing it off.
                    # Only when the spec has them, so a reseed keeps an admin's own points.
                    if "keyPoints" in spec:
                        lesson.key_points = spec["keyPoints"]
                    if kind == "slides":
                        slides = course_data["decks"][spec["deck"]]
                        lesson.transcript = "\n\n".join(
                            f"{s['title']}\n{s['narration']['script']}" for s in slides
                        )
                    lesson.save()
                    if kind == "slides":
                        publish_deck(
                            tenant_obj,
                            lesson,
                            resolve_deck(slides, pictures, course_data.get("videos")),
                        )
                        for slide in slides:
                            clip = clips.get(slide["id"])
                            if clip:
                                SlideNarration.objects.update_or_create(
                                    lesson=lesson,
                                    slide_id=slide["id"],
                                    defaults={"tenant": tenant_obj, "asset": clip},
                                )
                            video = videos.get(slide["id"])
                            if video:
                                SlideClip.objects.update_or_create(
                                    lesson=lesson,
                                    slide_id=slide["id"],
                                    defaults={"tenant": tenant_obj, "asset": video},
                                )
                        counts["slides"] += len(slides)
                    scenario = scenarios.get(spec["title"])
                    if scenario is not None:
                        Scenario.objects.update_or_create(
                            lesson=lesson,
                            defaults={
                                "tenant": tenant_obj,
                                "data": scenario,
                                "view": load_view(root, spec, pictures),
                            },
                        )
                        if spec.get("arcade"):
                            registry.register(
                                key=lesson.content_key,
                                title=spec["arcade"].get("title", spec["title"]),
                                category=spec["arcade"]["category"],
                                kind="procedure",
                                ranked=ranked,
                                scenario=scenario,
                                pack=SEED_PACK,
                                version=str(course_data.get("version", "")),
                            )
                            counts["arcade"].append(lesson.content_key)
                    elif kind == "unity":
                        Scenario.objects.filter(lesson=lesson).delete()
                    counts["lessons"] += 1
            self.after_lessons(tenant_obj, course, course_data)

        self.stdout.write(
            f"'{course.title}' for {tenant}: {counts['lessons']} lessons, "
            f"{counts['slides']} slides, {len(pictures)} pictures, {len(clips)} narration "
            f"clips, {len(videos)} videos ({course.status})"
            + (f", version {course.content_version}" if course.content_version else "")
        )
        if counts["arcade"]:
            self.stdout.write(
                f"Arcade: {', '.join(counts['arcade'])} "
                f"({'ranked' if ranked else 'practice until a reviewer signs it off'})"
            )
        if counts["skipped"]:
            self.stdout.write(self.style.WARNING("Left out: " + ", ".join(counts["skipped"])))
        if missing:
            self.stdout.write(
                self.style.WARNING(f"Missing from {media}: " + ", ".join(sorted(missing)))
            )
        refile(self, tenant_obj)


def refile(command, tenant) -> None:
    """Run the folder filing after a course loader, so a new course lands in its folder.

    A problem with the folders (say the folders file is missing) is reported, not
    raised: the course itself loaded fine and shouldn't look like it failed.
    """
    from .seed_course_folders import file_courses

    try:
        file_courses(tenant, command.stdout)
    except CommandError as err:
        command.stdout.write(command.style.WARNING(f"Course folders not updated: {err}"))
