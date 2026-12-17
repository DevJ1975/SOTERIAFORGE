# Screen loops for the public site

The "moving screenshots" on www.soteriaforge.online are short, muted screen recordings
of the real learner app. These scripts made the December 2026 set in
`public/assets/site/learn/`. They are kept so the next person can re-record a clip when a
lesson changes, instead of starting from nothing (the first set's scripts were lost).

## What you need

1. A local Forge: Postgres with pgvector, `backend/install_rust_wheels.py`, `migrate`,
   then `seed_showcase --tenant granite` and `seed_forge_manufacturing --tenant granite
--source data/library/<folder> --publish` for each course you want to film, then
   `seed_course_folders --tenant granite`.
2. The API on port 8010 (`DJANGO_DEBUG=true DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,.localhost`)
   and `nx serve learner --port 4200` (set `NX_NO_CLOUD=true`).
3. A learner from the demo company in `FORGE_LEARNER_EMAIL` and `FORGE_LEARNER_PASSWORD`.

## Recording

`rec.cjs` signs in, opens the lesson once to warm the cache, then records a fresh page
while the `r-*.cjs` script plays the activity (drags cards, taps spots, answers). The
lesson ids in the `r-*.cjs` files come from one local database, so look yours up on the
course page first. Raw video lands in `raw/<name>/`.

## Encoding

`enc.sh <name> <crop w:h:x:y> <start s> <length s> <width px> [poster at s]` crops to the
lesson card, trims the page load, and writes `out/<name>.webm` (VP9), `.mp4` (H.264,
faststart) and `.webp` (poster). Aim for under ~350 KB per format. Copy the three files to
`public/assets/site/learn/` and add the clip to `SCREEN_LOOPS` in
`src/app/core/lms-content.ts` and to `public/sitemap.xml` (the spec checks both).
