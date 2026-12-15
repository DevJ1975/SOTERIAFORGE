# Soteria Forge — Platform Plan: Angular 22 + Django on Railway

- **Status:** Draft v0.1 · 2026-10-26 · Jamil Jones
- **Implements:** SFG-SPC-FRG-011 (Learner Experience) on top of this repo
- **Supersedes (on acceptance):** ADR 0001 decisions 5–7 and the "Firebase/GCP hosts
  data and business logic" split in `docs/deployment.md`

> **Status update (2026-10-27): Firebase has been removed completely.** This plan
> originally kept Firebase Auth/GCIP and FCM; that was reversed. Sign-in is
> Django-native, push notifications are dropped, `apps/functions`, Firestore,
> Storage rules and `libs/data-access` are deleted, and Django on Railway is the
> only backend. The sections below are the original plan and are kept as a
> historical record: where they say "keep Firebase" or describe Firebase token
> auth, FCM or `firebase-admin`, they no longer apply.
> In particular, the MFA and SAML/OIDC SSO that Firebase/GCIP provided **left with
> it**: Django sign-in is email + password only today. TOTP MFA is planned (see
> `docs/compliance.md`, "Known gaps"); tenant SSO is not yet scheduled.

### Local AI pilot (2026-10-27)

The [local course tutor](../local-ai-tutor.md) now connects Angular tutor and
knowledge management to Django, native Ollama (Qwen3 8B), and pgvector
(Qwen3-Embedding 0.6B). It supports staff-approved text/Markdown/text-PDF
ingestion, course/enrollment-scoped retrieval, validated source/page citations,
and abstention. Tenant RLS covers sources and chunks. Chat is transient and
no grading decisions are delegated to the model.

Separate **AI for the Workplace** and **AI in Cybersecurity** profiles now use
the same local model with server-owned specialist instructions and
tenant/course/agent-isolated sources. NIST/CISA framework candidates are
available as metadata-only links pending instructor review; no public corpus
has been automatically ingested or used to fine-tune model weights. Existing
course material remains assigned to the general tutor.

This is a local, course-subject-independent foundation, not completion of the
Phase 4 streaming/diagram/review-queue scope. Production inference hosting,
instructor-reviewed evaluation, and an optional versioned OSHA corpus remain
separate work. Railway cannot access the Mac's localhost.

## 1. Decision summary

| Layer               | Today                                  | Target                                                                     | Why                                                                                                                 |
| ------------------- | -------------------------------------- | -------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| Frontend            | Angular ~20.0, Nx 20.4, AngularFire 19 | **Angular 22.2**, Nx 24, no AngularFire                                    | Newest Angular; AngularFire 21 only supports Angular ^21                                                            |
| Hosting (frontends) | Vercel                                 | Vercel (no change)                                                         | Already works; SSR storefront stays on the edge                                                                     |
| Identity            | Firebase Auth / GCIP multi-tenancy     | **Keep Firebase Auth / GCIP**                                              | Login, MFA, password reset and SAML/OIDC for Lakewood SSO already work; rebuilding them buys nothing                |
| Push                | FCM                                    | **Keep FCM** (sent from Django)                                            | Cheapest path to iOS/Android/web push                                                                               |
| Database            | Firestore                              | **Postgres on Railway** (+ pgvector)                                       | The spec's model is relational: cohorts → sections → crews, attempts, heat maps, crew totals, audit log, LMS export |
| Business logic      | 26 Cloud Functions (~2.6k LOC)         | **Django 5 + DRF** on Railway                                              | Spec SFG-SPC-FRG-010 names Django on Railway; server-authoritative logic is easier to test and audit in one place   |
| Background jobs     | Scheduled Functions, Storage triggers  | **Celery worker + Celery beat** (Redis)                                    | Leaderboard resets, streak reminders, SCORM parsing, embedding ingest                                               |
| Realtime (Engage)   | Firestore listeners                    | **Django Channels** (Redis)                                                | Live polls, block bar, Threat Hunt countdowns, crew scores, with server timestamps                                  |
| AI coach            | Genkit + Vertex, Firestore vectors     | **Python provider interface + pgvector**                                   | Same swappable-provider idea, one fewer runtime                                                                     |
| Files               | Cloud Storage + `storage.rules`        | **S3-compatible bucket** (Railway Bucket or Cloudflare R2) via signed URLs | Keeps education records with the database under one FERPA boundary                                                  |
| Removed             | —                                      | Firestore, Cloud Functions, Genkit, Storage rules, App Check, emulators    | —                                                                                                                   |

**Firebase verdict: keep it for identity and push only.** Those two pieces are
commodity, already integrated and expensive to rebuild. Everything that holds
education records or makes a grading, XP or badge decision moves to Django and
Postgres, so FERPA scope, audit logging and anti-cheat logic sit in one system.

### Where this plan departs from the spec

- **Angular, not HTMX.** SFG-SPC-FRG-010 says "Django/FastAPI + HTMX". This repo already
  has four Angular apps, a design system, offline support, accessible games and a
  passing test suite. Rewriting them in HTMX would throw that work away, and Engage and
  the animated coach diagrams need a rich client anyway. Django serves the API only.
- **Django only, no FastAPI.** DRF + Channels cover REST, SSE streaming and
  WebSockets, so a second Python framework isn't needed.

## 2. Target architecture

```
 Browser / PWA / native shells
   │  Firebase Auth SDK  ──────────────►  Firebase Auth / GCIP  (identity only)
   │  ID token (Bearer)
   ▼
 Vercel: learner · admin · superadmin · storefront (Angular 22)
   │ HTTPS + WSS                       api.soteriaforge.com
   ▼
 Railway project (envs: dev · staging · prod, PR environments)
   ├─ web     Django ASGI (gunicorn + uvicorn workers): DRF, SSE, Channels
   ├─ worker  Celery: SCORM parse, embeddings, xAPI forward, badge issuance, FCM sends
   ├─ beat    Celery beat: leaderboard resets, Pulse streak reminders, weekly coach review
   ├─ Postgres 16 + pgvector
   └─ Redis   (Channels layer, Celery broker, cache, rate limits)
   │
   ├─► S3-compatible bucket (SCORM/cmi5 packages, job aid PDFs, badge images)
   ├─► Self-hosted LiveKit WebRTC SFU (Django authorizes rooms and signs media JWTs)
   ├─► LLM provider (open question in the spec)
   ├─► Stripe (B2C storefront; not needed for the Lakewood cohort)
   └─► LRS / Lakewood LMS (xAPI, SCORM/cmi5 export)
```

**Auth flow.** The Angular app signs in with the Firebase JS SDK, which handles the GCIP
tenant, MFA and SSO. Every API call sends the ID token. A DRF authentication class
verifies it with `firebase-admin` (Python), then maps `uid` + GCIP tenant to a Django
`Member`. **Roles live in Postgres**, not custom claims, so a role change takes effect
immediately and is audited. Only `tenantId` stays as a claim. WebSockets authenticate
with a short-lived ticket from `POST /api/ws-ticket`.

**Tenant isolation.** One shared schema. Every tenant-owned table has `tenant_id`, a
`TenantScopedManager` filters on it from request context, and Postgres row-level security
policies enforce it again (`SET app.tenant_id` per request/transaction). Isolation tests
replace `firestore.rules.spec.ts`.

## 3. Repo changes

```
backend/                       NEW: Django project (uv + pyproject), Nx targets via run-commands
  forge/settings/{base,dev,prod}.py
  apps/
    tenants/      Tenant, branding, lifecycle, provisioning
    accounts/     Member, roles, invites, Firebase token auth, FCM device tokens
    learning/     Course, Module, Lesson, KeyPoint, Enrollment, framework tags
    assessments/  Quiz, Item, Attempt (first-try, server timestamp)
    gamification/ XpEvent, Level bands, PulseStreak, Crew, CrewLeaderboard, MissionBadge
    credentials/  BadgeAward, instructor sign-off, Open Badges 3.0 issuer, verify page
    coach/        KnowledgeSource, Chunk (pgvector), CoachTurn, rating, review queue
    engage/       LiveSession, SessionBlock, Poll, PollAnswer, GameRound, Attendance
    standards/    xAPI LRS, cmi5 launch/fetch, SCORM manifest parsing, LMS export
    commerce/     Stripe checkout, portal, webhook (idempotent), entitlements
    compliance/   AuditLog, data export/delete, retention jobs
apps/functions/                DELETE at cutover
firebase.json                  REDUCE to auth config only (or delete; manage Auth in console/Terraform)
firestore.rules, firestore.indexes.json, storage.rules   DELETE
libs/data-access/              REWRITE internals: Firestore → HttpClient; keep public API
mobile/ios GoogleService-Info  KEEP (Auth + FCM)
```

### Porting the Cloud Functions

| Cloud Function                                                             | Django replacement                                                                                                              |
| -------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| `setMemberRole`                                                            | `PATCH /api/members/{id}/role` (admin only, audited)                                                                            |
| `provisionTenant`, `setTenantStatus`, `updateBranding`                     | `tenants` API; provisioning also creates the GCIP tenant via firebase-admin                                                     |
| `inviteMember`, `deactivateMember`                                         | `accounts` API; deactivate also disables the Firebase user                                                                      |
| `registerFcmToken`                                                         | `POST /api/devices`                                                                                                             |
| `submitQuiz`, `completeModule`, `assignCourse`                             | `assessments` / `learning` API; keep the anti-cheat and server-authoritative completion rules from commits `321ad2c`, `ab60149` |
| `onScormUpload`                                                            | Signed upload URL → `POST /api/packages/{id}/uploaded` → Celery parse                                                           |
| `platformAnalytics`                                                        | SQL aggregates / materialized views                                                                                             |
| `shareLibraryCourse`                                                       | `learning` API                                                                                                                  |
| `stripeWebhook`, `createCheckoutSession`, `createBillingPortalSession`     | `commerce` (port idempotency + cancellation revocation from `a39d1c8`)                                                          |
| `ingestStatement`, `xapi`, `launchCmi5`, `cmi5Fetch`                       | `standards` app                                                                                                                 |
| `askTutor`, `ingestKnowledge`                                              | `coach` app (SSE streaming answer) + Celery ingest                                                                              |
| `exportUserData`, `deleteUserData`                                         | `compliance` app                                                                                                                |
| `resetDailyLeaderboards`, `resetWeeklyLeaderboards`, `sendStreakReminders` | Celery beat                                                                                                                     |

The ~25 function specs (anti-cheat, privilege escalation, webhook idempotency, leaderboard,
completion) are the acceptance tests for the port. Rewrite each as a pytest case
before porting its function.

### Frontend data layer

`BaseRepository` keeps its method signatures (`getById`, `watch`, `list`, writes), so
components and services change very little. Inside it:

- `getById` / `list` / writes → `HttpClient` against DRF.
- `watch` → a shared WebSocket multiplexer (Channels) for the few live views (Engage,
  crew leaderboard). Everything else becomes fetch-on-navigate.
- Zod schemas in `libs/shared` remain the client-side contract. `drf-spectacular`
  publishes OpenAPI, and a CI contract test checks the zod schemas against it.
- `httpsCallable` call sites (about 12 files in `lms-core`, `tenant`, `payments`,
  `standards`, `ai-tutor`, `superadmin`) become typed `ApiClient` methods.
- Offline outbox (IndexedDB, MO-07/MO-09): it now replays to REST with an
  `Idempotency-Key` header. Django stores the keys so a replay can't double-award XP.

## 4. Angular 22 upgrade

Do this **first, before the backend swap**. It's a mechanical change with a clean diff,
and it removes AngularFire, which the new data layer no longer needs.

1. `nx migrate` in one hop per major: Nx 20 → 21 → 22 → 23 → 24, running migrations at
   each step. Angular follows (20 → 21 → 22). Commit after each hop with green CI.
2. **Replace `@angular/fire` with the `firebase` JS SDK** (v13) in `libs/auth`,
   `libs/auth-ui` and `apps/learner` push. This is required because AngularFire 21 only
   peers on Angular ^21. Firestore/Functions imports elsewhere are removed later
   in Phase 2, so in the interim keep them behind the SDK directly.
3. Bump companions to their Angular 22 lines: PrimeNG 22 (+ `@primeng/themes`), NgRx 22
   (store + signals), Transloco 8, ngx-quill 31, ag-grid-angular 36, ng-apexcharts 3,
   ngx-extended-pdf-viewer 31, `@angular/cdk` 22. Read the PrimeNG 19 → 22 theming
   changes before starting; the `@assurance/ui` wrapper should absorb most of them.
4. Take the defaults the new versions push: zoneless change detection (drop `zone.js`
   once tests pass), `@if`/`@for` control flow, signal inputs, the Vitest runner if Nx
   offers it. One app at a time, starting with `learner`.
5. Gate: all 92 spec files pass, axe a11y specs pass, Lighthouse PWA score unchanged,
   storefront SSR renders on Vercel preview.

### Phase 0 outcome (2026-10-26)

Done on `feat/angular-22-upgrade`: Nx 24.0 and Angular 22.2.3 (via Angular 21),
TypeScript 6, Jest 30; lint, all tests (including 61 Firestore-rules tests) and
all builds green. Auth runs on the plain `firebase/auth` SDK and is browser-only,
which fixed Angular 22's now-fatal SSR prerender error. WebMCP course tools ship
in admin (`docs/webmcp.md`).

Held back, each needing a decision or a later phase:

- **PrimeNG stays on 19 (MIT).** PrimeNG 22 moved to a commercial license with a
  license key (free only under $1M revenue, fewer than 5 developers and 10
  employees). It runs on Angular 22 today, outside its declared peer range.
  Options: buy PrimeNG licenses, or retire it in favor of the Forge design kit
  components (`materials/soteria-forge-design-kit`) on Angular CDK.
- **ApexCharts (`ng-apexcharts`) not upgraded and not imported anywhere.** Its
  license needs an OEM license for platforms used by others. Remove it, or use
  a permissively licensed chart library.
- **`@angular/fire` 19 + `firebase` 11 stay** until Phase 2 removes Firestore and
  Functions calls; AngularFire has no Angular 22 release.
- **`ngx-toastr`** has no Angular 22 release yet (not imported anywhere).
- **Zoneless change detection** deferred to the design-kit rollout, one app
  at a time, with browser testing.

### Phase 1 progress (2026-10-26)

Started in `backend/`: Django 6.1 + DRF on Python 3.13, Firebase ID-token auth
(tenant from the GCIP pool, or `X-Forge-Tenant` for shared-pool tenants;
membership rows decide access), tenants, members and roles in Postgres, the
`setMemberRole` port (`PATCH /api/members/{id}/role`, audited, mirrored to
claims inside the transaction), an append-only audit log enforced by a Postgres
trigger, `/api/me`, `/healthz`, OpenAPI at `/api/schema`, 23 pytest tests, a
Dockerfile and a CI job.

Since then: Postgres **row-level security** on tenant-owned tables, with the
web process connecting as `forge_app` (no superuser, no BYPASSRLS; superusers
skip RLS even when forced, and Railway's default user is one); migrations run
as the owner and `ensure_app_role` refreshes grants on each deploy. The learner
and admin apps call the API (`forgeApiInterceptor`, `ForgeSession` →
`/api/me`). **Exit gate met locally:** `backend/scripts/e2e_emulator.sh` (since removed with Firebase) signed
in real Firebase Auth emulator users against Django running as `forge_app` and
checks auth, tenant isolation, the role change, claim mirroring, audit and
revocation (10/10).

Railway is described in **`.railway/railway.ts` (Infrastructure as Code)**.
Railway deprecated `railway.toml`/`railway.json`: new services can't use them,
and existing ones stop on 2026-12-01. Remaining for Phase 1: create the Railway
project (`railway config plan` / `apply` with the team's account, then set
`DJANGO_SECRET_KEY`, `DB_APP_PASSWORD`, `FIREBASE_*`, `SENTRY_DSN`), confirm
Sentry from a deployed environment, and point the route guards at
`ForgeSession` instead of Firebase claims. Confirm that Railway's managed
Postgres offers `pgvector` before Phase 4.

CI now runs on Node 24: Angular 22 requires Node ^22.22.3 or ^24.15.

### Phase 2 progress (2026-10-27)

**Backend done** in two new apps, `learning` and `assessments`, all tables under
tenant RLS:

- **Content model follows the lesson screen:** course → module (with a label such
  as "Week 5") → lesson. A lesson carries its content type and asset, estimated
  minutes, framework tags ("OWASP LLM01:2025") and key points. Firestore's
  "module" (one content item) is now a **lesson**; a module groups lessons.
- **Authoring API** for staff: courses, modules, lessons, quizzes (questions
  validated on save). Status changes are audited. Learners see published courses only,
  and quiz answer keys never reach them.
- **Enrollment:** self-enroll in published courses (idempotent) and staff
  assignment (port of `assignCourse`; existing progress is never reset; audited).
  `GET /api/enrollments/me` returns progress and the next lesson for Home.
- **Completion** (port of `recordModuleCompletion`): under an enrollment row lock,
  first completion is decided exactly once, progress is recomputed on the server,
  and lesson and course completions are audited. Lessons with a quiz complete only
  through grading. SCORM/cmi5 runtime state is saved per lesson.
- **Knowledge checks with first-try answers:** one question at a time; the first
  answer is stored as given with a server timestamp, retries can still solve it,
  and the lesson score is the first-try score.
- **Graded quizzes** (port of `submitQuiz` + `gradeQuiz`): server grading,
  `maxAttempts` enforced under the lock, malformed quizzes refused, attempts
  audited.
- 49 new tests (100 total), including ports of the `gradeQuiz` and `submitQuiz` specs.
  The OpenAPI schema documents every response shape.

XP, badges, streaks and leaderboards join the completion path in Phase 3.

**Learner app switched to the API (2026-10-27).** Courses list, Home "Continue"
card, course outline and the new lesson screen (`courses/:courseId/lessons/:lessonId`)
read the Forge API through `LearningApi` (`libs/lms-core`). The lesson screen shows
framework tags and key points, runs knowledge checks one question at a time with
server feedback (first try recorded), and submits graded quizzes once. Opening a
lesson by direct link enrolls the learner in a published course. `manage.py
seed_course --tenant <id> [--publish]` loads a demo course.

**Removed from the learner course page** (they depended on the Firestore module
type): offline download, focused one-module-per-screen mode, the in-page module
player and live progress updates (progress refreshes on load).

### Phase 2 finished (2026-11-21)

- **Ordering and matching questions** are answerable in the learner app: Move up /
  Move down for ordering (no drag needed, keyboard and screen-reader friendly) and a
  menu per item for matching. The API shows ordering items in a stable shuffle, never
  the authored order (which is often the answer), and sends matching questions their
  two columns (`matching.left`, `matching.right`). The MCP quiz tools now refuse
  matching questions that couldn't be answered (fewer than 2 pairs, an empty side, a
  left item used twice).
- **Lesson players:** SCORM (managed player), cmi5 and Unity lessons play inside the
  app; uploaded videos (`asset:<id>`) play from a short-lived signed URL.
- **SCORM upload** runs against Railway Bucket, R2 or Amazon S3; it is switched on by
  configuring a bucket (docs/todo.md, "For you").
- **Zod contract:** `libs/shared/src/lib/schemas/learning.ts` describes the lesson
  model, and `LearningApi` uses its types. `learning-contract.spec.ts` checks it
  against the committed `backend/openapi.json`; CI fails when that file is stale. It
  caught two real gaps on the way in: the completion award's `badges` were missing
  from the schema, and enrollment dates were documented as never null. The schema
  build also had six existing warnings, now fixed (it uses separate request and
  response components). The Firestore `course` / `module` / `enrollment` schemas
  are deprecated.
- **Offline replay:** graded attempts accept an `Idempotency-Key`. A replay returns
  the original result without spending an attempt or paying XP twice; the same key
  with different answers is a 409. The learner app reuses the key when a submission's
  outcome is unknown (offline, timeout, 5xx).
- **Admin authoring** uses the API (no Firestore left in the admin app).
- **Performance:** `GET /api/enrollments/me` uses three queries however many
  enrollments there are (a test pins it). The learner initial bundle is 772 kB, under
  the 1 MB budget.

Not done, and moved to docs/todo.md: **offline download** of lessons. The old
`DownloadService` (libs/player) is still written against the Firestore module and
is not wired into any app.

### Phase 3 progress (2026-10-27)

**Slice 1 done: XP, levels, Pulse streak, crews and the crew leaderboard** in a new
`gamification` app under tenant RLS.

- **XP ledger.** `XpEvent` is append-only, enforced by a Postgres trigger and by revoking
  UPDATE/DELETE from the runtime role (like the audit log). `amount` can't be negative
  (database check), and each (member, source, source id) pays out once, so replays and
  races can't double-award. Every award is also audited.
- **Derived, not stored.** Total XP, level and streak are computed from the ledger and
  from `ActivityDay` rows, so there is no counter to drift. The level curve is a port of
  the shared TypeScript one (`floor(100 * N^1.5)`) with parity tests at the thresholds.
- **Where XP is earned** (one hook in `complete_lesson`, on a lesson's first completion
  only): the lesson's authored reward (default 20, set 0-1000 per lesson) plus 10 XP per
  quiz point. A graded quiz pays on a pass; a knowledge check pays for first-try-correct
  points only. The completion response carries an `award` (XP, level, level-up, streak)
  for the award overlay.
- **Pulse streak.** A streak is the run of consecutive UTC days with a first lesson
  completion, ending today or yesterday; otherwise it reads 0. The 14-day strip shows
  real activity days. Home's Pulse card now uses them (the member-doc values are only a
  fallback when the API is down).
- **Cohort -> section -> crew**, staff-managed (learners only, one crew per member per
  cohort, enforced by a database constraint; roster changes are audited).
- **Crew-only leaderboard.** `GET /api/leaderboard/crews?period=daily|weekly|allTime`
  ranks crews and never returns a learner's name or id. Daily and weekly boards are UTC
  date windows (ISO week, Monday start) over the ledger, so the leaderboard reset jobs
  are no longer needed. `GET /api/me/progress` is the private score card.

**Product decisions made here (change them if wrong):**

- A crew's score is the **average XP per crew member**, so a bigger crew has no head
  start. Ties share a rank.
- Crews are assigned by staff; learners can't pick or change their own.
- The streak counts a first lesson completion, not every knowledge-check answer.
- Only members with the `learner` role join crews.

**Remaining for Phase 3:**

- **Mission badges and credentials:** catalog and rules, instructor sign-off, Open Badges
  3.0 issuance with a public verify page. Signing needs an issuer key pair (see
  `docs/open-badges.md`), which is a deployment decision.
- **Learner screens:** My Progress (score card, crew standing), the crew leaderboard page
  (replaces the individual one), the award overlay driven by the completion `award`, and
  Home's XP bar and badges card on real data.
- **Staff screens:** cohort / section / crew management in the admin app.
- **Cleanup:** remove the Firestore XP, leaderboard and member-doc gamification code
  (`libs/gamification` services, `apps/functions` gamification and leaderboard jobs) at
  cutover.

**Slice 2 done (2026-10-27): badges, the award overlay and the staff screens.**

- **Mission badges** (`gamification.Badge`, `BadgeAward`, under tenant RLS): a per-tenant
  catalog with rules (lessons, courses, passed quizzes, streak, level, XP) checked on the
  server inside the completion transaction, so a replay never awards twice. New tenants get
  a starter catalog of eight; existing tenants were backfilled by migration.
- **Credentials** are always manual: an instructor signs them off (`POST /api/badges/{id}/award`).
- Learner Home reads `GET /api/me/badges`; the completion `award` lists the badges it earned
  and the award overlay shows them. Admin has Cohorts & crews and Badges pages.

**Slice 3 done (2026-11-21): signed credentials end to end.** Open Badges 3.0 signing and
the public endpoints, a public verification page (`/credentials/<award>`), and My Progress
lists earned badges with a verification link and a credential download. The issuer key is
provisioned on AWS. See `docs/open-badges.md`.

**Remaining for Phase 3:** run one issued credential through a public Open Badges 3.0
validator and walk My Progress and the award overlay against the walkthrough video. Both
need the API reachable at its public URL.

### Phase 4 progress (2026-11-21)

**Built on the local pilot:** module-scoped retrieval, streamed answers (SSE), the four
diagram types drawn as SVG with a text alternative, source chips, follow-up questions,
thumbs, the staff review queue with a weekly helpful rate, pre-model guardrails and a
pseudonymized exchange log with retention. Checked against the real local model through
the ASGI server. See [local AI tutor](../local-ai-tutor.md#ask-forge-phase-4).

**Remaining for Phase 4:**

- **Hosted inference.** The coach still only talks to Ollama on the same machine, so it
  cannot run on AWS or Railway. This needs the provider decision in §8.
- **Exit gate:** an instructor-reviewed corpus and an eval set scored at 85% helpful.
- **Look and feel:** the new chat features and diagrams have unit tests but have not been
  checked in a browser against the walkthrough video.
- **Operations:** schedule `purge_coach_log` daily and confirm the retention period.

### Phase 5 progress (2026-11-21)

**Built:** cohort access, live sessions with the block bar, Threat Hunt, live polls, the
crew panel, crew huddle notes, raised hands, host moderation, attendance, the debrief heat
map and crew-first paging of the video grid. Session state is in Postgres and announced
over LiveKit data messages rather than Channels on Redis; see
[video classrooms](../video-classrooms.md#live-sessions-phase-5) for why.

**Remaining for Phase 5:** captions (needs a speech-to-text provider), the 20-learner
load test with real browsers on a deployed media server, and the keyboard-only
run-through in a browser.

### Phase 6 progress (2026-11-21)

**Built:** xAPI statements for quiz attempts, course completion and cmi5 lessons, beside
the existing lesson completions; SCORM 1.2 and cmi5 export packages that list a Forge
course in a tenant's own LMS and report progress back; cohort analytics and a rule-based
at-risk list for instructors. See [SCORM and xAPI](../scorm-cmi5.md#exporting-to-an-lms).

**Remaining for Phase 6:**

- **Exit gate:** import both packages into Lakewood's LMS. Which LMS that is has not
  been recorded, so only a generic SCORM 1.2 runtime has been tried.
- **An LRS to send to.** Delivery (`forward_xapi`) has no destination configured on AWS
  or Railway.
- There is no TA role, so "instructor/TA" analytics means instructors and tenant admins.

## 5. Phases

Dates depend on the Cohort 1 target, which the spec leaves open. Sizes assume one
full-stack developer plus part-time design. Each phase ends with a demo against the
walkthrough video.

| #   | Phase                                 | Delivers                                                                                                                                                                                                                                                                                                      | Exit gate                                                                                            |
| --- | ------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| 0   | **Decide + upgrade** (≈1–2 wk)        | ADR 0002 (this plan), Angular 22 / Nx 24, AngularFire removed                                                                                                                                                                                                                                                 | CI green on Angular 22                                                                               |
| 1   | **Django foundation** (≈2 wk)         | Railway project + envs, Django skeleton, Firebase token auth, tenants, members, RBAC (learner, TA, instructor, Lakewood admin, SFG admin), audit log, RLS, CI (pytest, ruff, mypy), Sentry                                                                                                                    | Login in the learner app hits Django; isolation tests pass                                           |
| 2   | **Core learning on Postgres** (≈3 wk) | Courses → modules → lessons + key points + framework tags, enrollments, knowledge checks with first-try attempts, data-access rewrite, SCORM upload, offline replay                                                                                                                                           | **Home**, **Lesson + knowledge check** screens run on Django end to end; Firestore unused by learner |
| 3   | **Gamification to spec** (≈2–3 wk)    | XP events (never negative), level bands, Pulse streak + 14-day strip, cohorts/sections/**crews**, **crew-only leaderboard** (replaces today's individual leaderboard), private score card, mission badges, credentials with instructor sign-off, Open Badges 3.0 issuance + public verify page, award overlay | **My Progress** + award overlay match the video; no learner ranked by name                           |
| 4   | **Ask Forge coach** (≈3 wk)           | Corpus ingest to pgvector, retrieval scoped to module, SSE answers, **diagram spec** (linear flow, before/after, comparison, 2×2) rendered as animated SVG with text alternative, source chips, follow-ups, thumbs, weekly review queue, guardrails, pseudonymized logs                                       | Coach eval set ≥85% helpful in internal review; no-source answers say so                             |
| 5   | **Forge Engage** (≈4 wk)              | Self-hosted LiveKit WebRTC classroom foundation (implemented; see [video classrooms](../video-classrooms.md)); remaining: cohort access, crew-first paging, Channels session state, 30-min block bar, live polls, Threat Hunt, crew huddle notes, debrief heat map, host moderation, attendance and captions   | 20-learner load test with 3 sessions/week profile; keyboard-only run-through                         |
| 6   | **Standards + exports** (≈2 wk)       | xAPI statements to LRS, SCORM/cmi5 packages for Lakewood LMS, analytics for instructor/TA, at-risk list                                                                                                                                                                                                       | Lakewood LMS import verified                                                                         |
| 7   | **Cutover + hardening** (≈2 wk)       | Delete `apps/functions`, Firestore/Storage config and remaining Firebase deps (except Auth/FCM), WCAG 2.2 AA audit, pen test, backup/restore drill, runbooks                                                                                                                                                  | Pilot with internal cohort                                                                           |

The B2C storefront and Stripe port can slip behind Phase 6 because the Lakewood
cohort is B2B.

### Screen-to-phase map (SFG-SPC-FRG-011)

| Spec screen                                             | Exists today                                                         | Phase                        |
| ------------------------------------------------------- | -------------------------------------------------------------------- | ---------------------------- |
| Shell (88 px rail, top bar, cream canvas, brand tokens) | Partial: `@assurance/ui`, PrimeNG theme                              | 0–2 (retheme during upgrade) |
| Home                                                    | `dashboard.component` (generic)                                      | 2–3                          |
| Lesson + knowledge check                                | `course-detail` + player + quizzes                                   | 2                            |
| Ask Forge                                               | `tutor.component`, `libs/ai-tutor` (chat only, no diagrams)          | 4                            |
| Engage                                                  | Not built (games lib has accessible card games, Phaser host)         | 5                            |
| My Progress + award overlay                             | Leaderboard, XP badge, leveling, streaks libs (individual, no crews) | 3                            |

## 6. Data migration

There's no production cohort yet, so **plan for a clean start**. Content is
re-seeded from the curriculum (SFG-CNT-FRG-005) with a Django management command.
If any staging tenant data matters, run a one-off `manage.py import_firestore` that
reads a Firestore export and writes Postgres rows. Firebase Auth users stay where they
are, so nobody has to reset a password.

## 7. Security, privacy and operations

- **FERPA:** education records live only in Railway Postgres and the bucket. Firebase
  holds identity (email, name, MFA factors). Both vendors need to be in the Lakewood
  data-sharing agreement, and both need DPAs signed.
- **Encryption:** TLS everywhere. Confirm Railway's at-rest encryption for Postgres
  volumes and backups in writing. Field-level encryption for accommodations.
- **Audit log:** append-only table written in the same transaction as every grade,
  XP award, badge, credential and role change.
- **Backups:** Railway Postgres backups + nightly `pg_dump` to the bucket in a second
  provider; quarterly restore drill.
- **Observability:** Sentry (Django + Angular), structured logs, Railway metrics,
  uptime check on `/healthz`.
- **Rate limiting:** Redis-backed limits on coach and auth-adjacent endpoints (this
  replaces App Check).

## 8. Open questions added by this plan

- [ ] Accept Angular (not HTMX) as the frontend: update SFG-SPC-FRG-010
- [ ] Object storage: Railway Bucket vs Cloudflare R2
- [ ] Is Railway acceptable for the "GovCon / FedRAMP-adjacent" tenants named in ADR 0001?
      (If not, those tenants need a different deploy target; Django keeps that portable.)
- [ ] Keep GCIP per-tenant pools, or use one Firebase project with tenant in Postgres?
      (Per-tenant pools are recommended for Lakewood SSO.)
- [ ] LLM provider/hosting/cost (carried from the spec)
- [ ] PrimeNG 22 commercial license vs. replacing PrimeNG with the Forge design kit
- [ ] Remove `ng-apexcharts` (OEM license) or license it

## 9. Risks

| Risk                                               | Mitigation                                                                                                                       |
| -------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| Port regresses anti-cheat / privilege fixes        | Port the existing function specs to pytest first; they gate each endpoint                                                        |
| Engage realtime under live load                    | Phase 5 load test; Channels on Redis with sticky-free design; server-stamped answers                                             |
| PrimeNG 19 → 22 breaking theme changes             | Absorb in `@assurance/ui`; upgrade one app at a time                                                                             |
| Two vendors for one login (Firebase + Django)      | Thin, tested auth class; Firebase used only for identity                                                                         |
| Railway single-region outage during a live session | Existing media may continue if LiveKit is hosted independently; new joins require Django. Classroom state resumes from Postgres. |
