# VR headset (Meta Quest) lessons

The fire extinguisher trainer also runs as a native Meta Quest 3 app (Unity, in the
`ForkliftSim` repository, `PassTrainer/`). It reports to Forge exactly like the browser
build: it plays each lesson as a cmi5 Assignable Unit, so results, the server's replay of
the scored Fire Check, transcripts, certificates, a tenant's own LRS and the arcade all work
unchanged. Only two things are new: how the headset signs in, and how it finds its lessons.

## Signing a headset in

A headset has no keyboard worth typing a password on, so it borrows the learner's sign-in
(the device code pattern, RFC 8628). Code: `backend/apps/accounts/headset.py`.

1. The headset calls `POST /api/auth/headset/start` (`{"label": "Meta Quest 3"}`) and gets
   a secret `deviceCode`, a short `userCode` such as `KQ7F-M3TX`, `expiresIn` (10 minutes)
   and `interval` (5 s). It shows the short code.
2. The learner opens the learner app, **Profile → VR headset → Link a headset** (`/headset`),
   and types the code: `POST /api/auth/headset/approve` (signed in).
3. The headset polls `POST /api/auth/headset/token` with the `deviceCode`: `202` while
   waiting, then `200` once with `access`, `refresh`, `member` and `tenant`, then `400`.
4. From then on it uses the normal `POST /api/auth/refresh` (`client: "mobile"`) and
   `POST /api/auth/logout` with its refresh token. A superadmin's headset sends the
   returned `tenant` as `X-Forge-Tenant`.

Approval and the headset's sign-in are in the audit trail (`auth.headset.approved`,
`auth.headset.signed_in`). Only a keyed hash of the device secret is stored. Settings:
`FORGE_HEADSET_CODE_TTL_SECONDS`, `FORGE_HEADSET_POLL_SECONDS`, `FORGE_HEADSET_VERIFY_URL`
(optional page the headset names), and the throttles `FORGE_HEADSET_START_RATE`,
`FORGE_HEADSET_POLL_RATE`, `FORGE_HEADSET_APPROVE_RATE`.

## Finding and starting lessons

`GET /api/standards/headset/lessons?app=fire` lists the Unity lessons whose content key
starts with `fire-vr/`, in published courses the learner is enrolled in, with `run`
(from the lesson URL's `?run=`), whether it is `scored`, and whether it is `completed`.
The headset starts one with the usual `POST /api/standards/lessons/<id>/cmi5/launch`,
builds the cmi5 launch URL from the answer (`endpoint`, `fetch`, `actor`, `registration`,
`activityId`) and hands it to `ForgeLesson.Launch(url)` in `com.soteriaforge.core`.

## The VR lessons in a course

Each VR lesson is an accessible alternative (`Lesson.alternative_for`) of its browser
lesson, so doing either one completes that place in the course. In the course file that
`seed_forklift_demo` reads:

```json
{
  "type": "unity",
  "title": "Fire check (VR headset)",
  "run": "check",
  "key": "fire-vr/pass-check",
  "page": "quest.html",
  "alternativeFor": "check",
  "scenario": "fire-check.scenario.json",
  "arcade": { "category": "general-industry" }
}
```

`page` replaces the file name of `--au-url`, so a browser learner who opens the VR lesson
sees `quest.html`, which explains how to do it on the headset. The VR Fire Check is its own
arcade cabinet (`fire-vr/pass-check`), because headset and touchscreen scores aren't a fair
comparison; it is scored by the same scenario.
