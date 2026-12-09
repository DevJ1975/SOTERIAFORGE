# Public website (storefront app)

The storefront app is the public marketing site at www.soteriaforge.online.

## Pages

- `/` home: three.js hero over looping banner videos, industries, the 3-minute tour,
  course builder, the forklift simulator (real captures), Forge Immersive in the
  training room, compliance reports, iPhone/iPad, Otis, security, demo form.
- `/demo` (and `/contact`, `/trial`): demo request form. Posts to `/api/public/leads`,
  which forwards to GoHighLevel through the CRM outbox (`docs/gohighlevel.md`).
- `/login`: Student login. Takes a company address or 6-digit Tenant ID and sends the
  learner to `https://<company>.<root domain>/login`.
- `/catalog`, `/privacy`, `/terms` unchanged.

## Media

All photos, loops, the walkthrough video and Otis's welcome audio live in
`apps/storefront/public/assets/site/` and are served by the storefront container, so
the site needs no third-party CDN. Photos are AI-generated (no real people or logos);
product screens in `assets/site/product/` are real captures.

## Otis

The floating Otis widget plays a recorded welcome (only after a click) and answers
questions. With `OTIS_PUBLIC_ENABLED=true`, `COACH_PROVIDER=gateway` and the gateway
key on the API, answers come from `POST /api/public/otis` (product facts prompt in
`backend/apps/coach/site_guide.py`, 40 requests/hour per IP). Without it, the widget
uses built-in answers from `core/otis-answers.ts`. Spoken replies use the browser's
speech voice; visitors can mute.

## Build

Build with `FORGE_ROOT_DOMAIN=soteriaforge.online` and
`FORGE_API_BASE_URL=https://api.soteriaforge.online` so Student login and the forms
point at production.
