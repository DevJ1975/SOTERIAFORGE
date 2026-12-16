# Public website (storefront app)

The storefront app is the public marketing site at www.soteriaforge.online.

## Pages

- `/` home: three.js hero over looping banner videos, industries, the explainer video tour (3:45),
  course builder, the forklift simulator (real captures), Forge Immersive in the
  training room, compliance reports, iPhone/iPad, Otis, security, demo form.
- `/demo` (and `/contact`, `/trial`): demo request form. Posts to `/api/public/leads`,
  which forwards to GoHighLevel through the CRM outbox (`docs/gohighlevel.md`).
- `/login`: Student login. Takes a company address or 6-digit Tenant ID and sends the
  learner to `https://<company>.<root domain>/login`.
- `/support` (and `/help`): "Help and FAQ", linked from the footer only. Help topics
  for learners and admins, FAQ and the support@soteriaforge.online address. There is no
  request form: learners open support tickets in their portal (docs/support-tickets.md).
  `/api/public/leads` still accepts `kind: "support"` for old links.
- `/catalog`, `/privacy`, `/terms` unchanged.

## Media

All photos, loops, the explainer video and Otis's welcome audio live in
`apps/storefront/public/assets/site/` and are served by the storefront container, so
the site needs no third-party CDN. Photos are AI-generated (no real people or logos);
product screens in `assets/site/product/` are real captures.

The tour video is the Soteria Forge explainer (v2, 3:45) re-encoded for the web:
`soteria-forge-explainer.mp4` (720p H.264, AAC, faststart) with
`explainer-poster.jpg`. Captions are burned into the picture, so there is no separate
track. To replace it, encode the new master the same way:
`ffmpeg -i master.mp4 -vf scale=-2:720 -c:v libx264 -preset slow -crf 27 -pix_fmt yuv420p -c:a aac -b:a 96k -movflags +faststart soteria-forge-explainer.mp4`.

### Course library and screen loops (2026-12-16)

- The course list for the homepage `#library` section, `/catalog` and the demo form's
  `?course=` prefill is `src/app/core/catalog-data.ts`. A course is "Available now" only
  once it is merged to `main`; anything on a draft PR is "Coming soon", with no dates.
  When a coming course merges, flip its `status` and that's the whole change.
- Card trailers in `assets/site/courses/` are the learner-folder trailers from
  `backend/data/library/folders/media/`, re-encoded at 560 px (webm + mp4 + webp poster).
- Screen recordings in `assets/site/learn/` (`#learn-by-seeing`, `#hazcom`, library intro)
  come from a local build; see `apps/storefront/scripts/screen-loops/README.md`.
- Wording: "Covers the training topics in ...", never "meets" or "compliant"; no
  OSHA 10/30 card. `catalog.component.spec.ts` checks both.

## Otis

Otis only ever speaks in the Otis voice, "Otis (SoteriaOS)" on ElevenLabs
(voice id `GcBJF9PZXmF5livgmIHw`). The welcome, greeting and every built-in answer are
recorded clips in `assets/site/otis-welcome.mp3` and `assets/site/otis/`. Sound only plays
after a click, and visitors can mute him.

With `OTIS_PUBLIC_ENABLED=true`, `COACH_PROVIDER=gateway` and the gateway key on the API,
answers come from `POST /api/public/otis` (product facts prompt in
`backend/apps/coach/site_guide.py`, 40 requests/hour per IP). When `OTIS_VOICE_API_KEY`
(an ElevenLabs key with text-to-speech) is also set, each live answer comes back with
audio in the Otis voice. Without the API, the widget uses the built-in answers in
`core/otis-answers.ts`. If you change a built-in answer's text, re-record its clip with
the same voice.

## Build

Build with `FORGE_ROOT_DOMAIN=soteriaforge.online` and
`FORGE_API_BASE_URL=https://api.soteriaforge.online` so Student login and the forms
point at production.
