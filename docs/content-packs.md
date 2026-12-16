# Content packs: lesson content as data

- **Status:** v1 · 2026-11-28
- **Code:** `backend/apps/library/packs.py` (compiler and importer),
  `backend/apps/library/presentation.py` (what the player shows), `backend/apps/arcade`
- **Packs:** `content/packs/<pack>.json`

A content pack is one JSON file that describes courses, modules and lessons in plain
terms: the steps of a procedure in order, the unsafe things a learner might do instead,
the hazards a run can start with, and quiz items. Claude or a person writes it; a
qualified reviewer signs it off. One command turns it into everything the platform runs
and loads it into the course library, from where superadmins share it to tenants.

```
author (Claude + SME)  ──►  content/packs/x.json  ──►  validate_pack.py  (no DB)
                                                  ──►  import_content_pack / POST /api/library/packs
                                                         ├─ forge-sim scenario (format 2) per simulator lesson
                                                         ├─ presentation (labels, prompts, feedback) per lesson
                                                         ├─ server-graded quiz per quiz lesson
                                                         └─ arcade game registered per simulator lesson
library tenant  ──share──►  customer tenants (drafts; provenance kept; updates reported)
learner  ──►  one Unity player build (forge-player)  reads the lesson from cmi5 launch data
```

No Unity build is needed for a new module: every simulator lesson points at the same
player, and its scenario and presentation arrive in `LMS.LaunchData`.

## Commands

```sh
# Check packs (no database needed). Run this after every edit.
backend/.venv/bin/python backend/scripts/validate_pack.py content/packs/*.json

# Show what an import would change, then do it.
cd backend
python manage.py import_content_pack ../content/packs/*.json --au-url "$FORGE_PLAYER_URL" --dry-run
python manage.py import_content_pack ../content/packs/*.json --au-url "$FORGE_PLAYER_URL"
# Publish (needs an approved review in the pack):
python manage.py import_content_pack ../content/packs/construction-core.json --au-url ... --publish
```

The same as an API for the superadmin app: `POST /api/library/packs` with
`{ "pack": {...}, "auUrl": "...", "dryRun": true, "publish": false }`. The response is
the diff: each course, module and lesson as `created`, `updated` or `unchanged`, and
`orphaned` lessons (in the library but no longer in the pack; never deleted, because
learner records protect them).

Re-importing is safe. Everything is matched by `content_key`
(`<pack>/<course slug>`, `<pack>/<course>/<module>`, `<pack>/<lesson slug>`), never by
title.

## The format

```jsonc
{
  "format": 1,
  "pack": "construction-core", // = the file name; lowercase slug
  "version": "0.1.0", // bump on every change you want tenants to see
  "title": "Construction core",
  "category": "construction", // construction | general-industry | equipment | cross-industry
  "locale": "en", // the default locale of every string
  "review": {
    // the publishing gate, see "Review"
    "status": "draft", // draft | approved
    "reviewer": "",
    "credential": "",
    "reviewedOn": "",
    "reviewBy": "",
    "notes": "",
  },
  "disclaimer": "…", // optional; appended to every course description
  "courses": [
    {
      "slug": "fall-protection",
      "title": "Fall protection",
      "description": "…",
      "tags": ["1926 Subpart M"],
      "modules": [
        {
          "slug": "pfas",
          "title": "Personal fall arrest",
          "label": "Module 1",
          "lessons": [
            /* lessons, below */
          ],
        },
      ],
    },
  ],
}
```

### Lesson kinds

Common fields: `slug` (unique in the pack; it is the lesson's identity and its arcade
board), `kind`, `title`, `minutes`, `xp`, `cite` (list of citations, required except for
arcade quizzes), `keyPoints` (`[{title, body}]`, shown beside the lesson), `briefing`.

**`procedure`**: a simulator run in the Unity player.

```jsonc
{
  "slug": "pfas-inspect-don",
  "kind": "procedure",
  "title": "Inspect and don a full-body harness",
  "cite": ["29 CFR 1926.502(d)(21)"],
  "briefing": "You are about to work on a roof edge…",
  "steps": [
    // in the order they must be done
    { "id": "inspect-webbing", "label": "Inspect webbing and stitching", "why": "…" },
    { "id": "tag-out", "label": "Tag the harness out of service", "onlyWhen": "cut-webbing" },
    { "id": "don", "label": "Step in and fasten the leg straps", "hint": "…" },
    { "id": "chest", "label": "Fasten the chest strap at mid-chest", "after": ["don"] }, // default: the previous step without `onlyWhen`
  ],
  "hazards": [
    // unsafe choices offered beside the steps
    {
      "id": "skip-inspection",
      "label": "Skip the inspection: it was fine yesterday",
      "points": 20,
      "feedback": "Inspect before each use.",
    },
    {
      "id": "tie-to-rebar",
      "label": "Tie off to exposed rebar",
      "critical": true,
      "feedback": "Rebar is not a 5,000 lb anchorage.",
    },
  ],
  "faults": [
    // the condition a run starts in; the seed picks one
    { "id": "cut-webbing", "briefing": "You notice a cut in the webbing.", "weight": 1 },
    { "id": "sound", "briefing": "The harness looks serviceable.", "weight": 2 },
  ],
  "passScore": 80,
  "outOfOrderPenalty": 10,
  "maxMistakes": 3,
  "minSeconds": 20,
}
```

How it is scored (forge-sim rules v2, deductions): a run starts at 100. Each hazard picked
costs its points (default 20). A `critical` hazard fails the run. A step done before the
steps it comes after costs `outOfOrderPenalty` (default 10). Every step without
`onlyWhen` is required; an `onlyWhen` step is required only in that fault. The run passes
with every required step done, no critical hazard, fewer than `maxMistakes` (0 = no limit)
and a score of at least `passScore` (default 80). A run shorter than `minSeconds` (default
2 s per step) can't have been played and fails.

Rules the compiler enforces: 2 to 60 steps, at least one hazard (otherwise it is a
click-through), a citation, unique slugs. Every fault scores the same maximum (100), so
every seed is fair on a leaderboard.

**`quiz`**: a native quiz, graded on the server; the answer key never reaches the
browser. Use it for anything that counts.

```jsonc
{
  "slug": "falls-knowledge",
  "kind": "quiz",
  "title": "…",
  "cite": ["29 CFR 1926.501"],
  "passScore": 80,
  "maxAttempts": 0,
  "questions": [
    {
      "prompt": "…",
      "answer": "…",
      "wrong": ["…", "…", "…"],
      "why": "…",
      "cite": "29 CFR 1926.501(b)(1)",
      // Optional, for learners who read little (see docs/picture-quizzes-and-read-aloud.md):
      "image": { "src": "asset:<uuid> or https://…", "alt": "What the photo shows" },
      "audio": "asset:<uuid> or https://… (Coach Ray reading the question)",
    },
  ],
}
```

**`arcade-quiz`**: the same items played in the Unity player as a lightning round. Each
question is a step and each wrong option a deduction. **The answer key is in the launch
data**, so arcade quizzes are practice: never ranked, and never the quiz that records
knowledge.

## Text and locales

Every learner-facing string may be a plain string (the pack's `locale`) or a locale map:
`{"en": "Inspect the harness", "es": "Inspeccione el arnés"}`. The player falls back to
the default locale. A Spanish translation is content: it needs the same review as the
English (OSHA expects training in a language the worker understands).

## Review

Claude drafts; a qualified person approves. Until `review.status` is `approved` with a
`reviewer`, `credential` and `reviewedOn`:

- the pack imports as **drafts** and `--publish` is refused;
- its simulator lessons are registered with the arcade but **not ranked**.

Reviewers check: each step and its order against the cited standard and the
manufacturer's instructions; that hazards are genuinely unsafe and their feedback
correct; that construction (29 CFR 1926) and general industry (29 CFR 1910) are not
mixed in one lesson; state-plan differences (for example Cal/OSHA) where they apply;
and that nothing implies the lesson qualifies, authorizes or certifies anyone. Set
`reviewBy` (a re-review date) when you approve.

## Writing guidance for authors (and for Claude)

- One observable behaviour per step. A label is an action a worker takes
  ("Test the meter on a known live source"), not a fact.
- Hazards are the shortcuts people really take, written as tempting as they are on a
  real site. Mark `critical` only for what kills or maims.
- A fault changes what the right procedure is (damaged gear, an unexpected energy
  source, a changed condition). Brief it as what the worker would notice.
- Feedback says what to do instead and why, in one or two sentences, with the cite.
- No speed: never write "quickly" or a timer into a step. Boards never rank on speed.
- Don't invent numbers. Every figure (feet, pounds, ppm, minutes) comes from the cited
  standard or is left out.

## Versioning and tenant copies

Tenants get **copies** of library courses (`POST /api/library/courses/<id>/share`), as
drafts. Copies keep `content_key`, `content_version` and each lesson's `content_hash`.
`GET /api/library/updates` (tenant staff) lists copies whose library source has a newer
version, changed lessons or new lessons. Copies are never overwritten; staff review the
new library version and share it again. A run is always scored against the scenario it
launched with.
