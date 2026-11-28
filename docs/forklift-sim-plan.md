# Soteria Forge — Plan: the Forklift Simulator as a Forge course

- **Status:** Draft v0.1 · 2026-11-27 · Jamil Jones, drafted with Claude (Opus and Fable)
- **Builds on:** [unity-games-plan.md](./unity-games-plan.md),
  [unity-cmi5-contract.md](./unity-cmi5-contract.md), [rust/README.md](../rust/README.md)
- **Source game:** `~/dev/ForkliftSim` (Trainovations Forklift Academy, Unity 6000.6.10f1,
  URP, v1.5.5). Public demo: `~/dev/ForkliftSim-web`.
- **Does not change:** the cmi5 launch and xAPI contract, the Django API as the only
  backend, the public web demo.

## 1. Summary

The Forklift Simulator already exists as a finished standalone product. It has 10
voiced Coach Ray lessons, 15 timed shifts mapped to 29 CFR 1910.178, a 30-question
quiz, a four-leg Skills Test, a class roster and a PDF practical record. All of its
records are local to the device.

This plan turns it into a Forge course. The approach in one line: **Unity does the
driving; briefing, debrief, quiz, records, rewards and the trainer's evaluation move
to Forge.** Each run is its own cmi5 session against one shared WebGL build, so every
module gets enrollment progress, reports, at-risk signals and XP without new
per-module backend work.

This replaces Phase 5 of the Unity games plan ("first real workplace simulator, 4–6
weeks plus art"). The work is now integration, not a new build.

## 2. Decisions

1. **The sim stays in its own repo.** It consumes `games/forge-unity/Packages/com.soteriaforge.core`
   as a UPM package (git URL or local path). This amends decision 1 of the Unity games plan
   (one Unity project). Both projects use the same Unity version, and merging a shipped
   product into the drill project gains nothing.
2. **WebGL is the first tier.** It already ships. Native embedding (Unity games plan
   Phase 3) is off the critical path for this course.
3. **One build, one Forge lesson per run.** Each lesson's external URL is the shared
   build plus a run id: `index.html?run=ray04`, `?run=m03`, `?run=skills` or
   `?run=skills-wh`. The platform keeps the lesson URL's own query string when it adds the
   cmi5 parameters, so the sim reads the run before the first scene loads. (Launch data
   was the first idea, but it is empty for a lesson with no scenario, and it arrives
   only after the token exchange.) One AU with its own
   menu would be wrong: the server allows one verdict per session, so the platform
   would never see per-module results.
4. **The server recomputes the score from the events the client reports.** It does not
   replay physics. PhysX does not give the same result on every device, and forge-sim
   uses whole numbers only. Section 6 says exactly what this does and does not prove.
5. **The simulator does not certify anyone.** It is part of formal instruction under
   1910.178(l)(2)(ii). The practical evaluation is done on a real truck by a person the
   employer names as qualified, and the employer certifies. Forge stores that record;
   the sim never produces it.
6. **No server saves are needed.** A run lasts 7 minutes or less (the Skills Check about
   23). The xAPI State API (Unity games plan Phase 6) is not a prerequisite.
7. **One shared CDN origin for first-party builds.** One versioned path, not an upload
   per tenant (amends contract §1 for first-party games). It must be an origin that is
   neither the learner app nor the API.

## 3. How the learner engages with it

### 3.1 The journey

| #   | Step                             | Where                       | What the learner does and sees                                                                                                                                           |
| --- | -------------------------------- | --------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 1   | Enrollment                       | Platform                    | Usually assigned by their employer's cohort. The `forklift-safety` catalog entry states plainly: "Simulator course. Does not certify an operator."                       |
| 2   | Orientation                      | Platform, native lesson     | What the course is and is not, who their evaluator is, and a device check: download the game on Wi-Fi, try the controls, test the sound.                                 |
| 3   | Learn the truck (10 Ray lessons) | Unity, ungraded             | Coach Ray teaches each control with guide arrows and no strikes. Sending `completed` completes the lesson. Small XP, no score.                                           |
| 4   | Modules 1–15, three lessons each | Platform → Unity → Platform | See 3.2.                                                                                                                                                                 |
| 5   | Knowledge quiz                   | Platform, native quiz       | The 30 questions from `QuizData.cs`, graded on the server; answer keys never reach the browser. Pass mark 24 of 30. Each missed question shows its reason and OSHA cite. |
| 6   | Simulator Skills Check           | Unity, one session          | Unlocked after the modules and the quiz. Four legs back to back. The result page shows the score, the errors in each leg, and any critical error.                        |
| 7   | Practical evaluation             | Platform, on the floor      | The evaluator opens the learner's record on a phone, sees their weak spots from the sim, and fills in the nine-skill checklist on the real truck.                        |
| 8   | Certification                    | Platform                    | Two separate things: "Simulator course complete" (a Forge badge), and "Evaluated by _name_ on _truck_, _date_. Next evaluation due _date_" (an employer record, §7).     |

### 3.2 One module (repeated for M1–M15)

1. **Pre-brief (native lesson).** The objective, teach points, images, OSHA cite and
   the strike rule, all from `Classroom/course.json`, plus one or two knowledge-check
   questions.
2. **Shift (Unity lesson).** One shift under strict rules. The in-game end screen shows
   only the outcome and a **Continue** button that hands back to Forge.
3. **Debrief (native, built from the cmi5 session status the app already polls).**
   - The verdict, then a timeline of violations (code, description, time into the run).
   - The nine-skill card (`SkillsTest.Skills` 01–09), with the skills this run touched
     highlighted.
   - The module's `debrief` questions as a short reflection.
   - The module's `real` field as a task to do on their own truck with their trainer.
   - "Ask Forge why", scoped to the module and the violation code.

### 3.3 Retries and rewards

- Unlimited retries; the best result counts. Retrying must not need a page reload: the
  host sends fresh launch parameters to the live iframe (§5, platform work).
- XP on the first pass only. XP never goes down.
- A "clean run" badge for a pass with no violations.
- **No speed rewards.** The local `Leaderboard.Score(TimeLeft, Strikes)` rewards hurry,
  which teaches the wrong thing. The leaderboard is not used in Forge.
- Skills Check: running out of time is a retake that does not count as an attempt.
  After a critical error, the learner replays the module that owns that skill before
  trying again.

### 3.4 Three ways to run a class

| Mode                      | How it works                                                                                                                                                                                                                                                                                                |
| ------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Self-paced (default)      | The learner works through the course on their own device.                                                                                                                                                                                                                                                   |
| Instructor-led            | A Forge Engage live session. The block bar follows the module, debrief questions become polls, and the instructor sees the class's weak spots live. This replaces the sim's Classroom mode lock.                                                                                                            |
| Shared device ("station") | An instructor opens a station page tied to the Engage session; the cohort is the roster. Picking a learner starts a launch on their behalf (actor = learner, instructor recorded and audited). The learner confirms with a short code or a QR from their phone. Replaces the in-game `Roster` and `PinPad`. |

### 3.5 Learners who cannot use the sim

- Every Unity lesson has an alternative: a captioned video of the shift plus
  decision-point questions in the existing accessible card games (`apps/games`),
  meeting the same objective.
- Instructors get an audited **waive with reason** action, because `unity` lessons
  cannot be marked complete. Nobody is kept from a real-truck evaluation because they
  cannot drive a game.
- Spanish today covers the quiz and Ray's lesson 1 only. The course page says so.

## 4. Course structure

Two courses, so sites without a yard or rail spur are not forced through them
(1910.178(l)(3) asks for training on topics that apply to the workplace):

**Forklift Operator: Warehouse.** Orientation → 10 Ray lessons → M1–M10 (pre-brief,
shift, debrief each) → quiz → Simulator Skills Check (warehouse legs) → practical
evaluation.

**Forklift Operator: Yard and Rail add-on.** M11–M15 → Skills Check yard leg →
practical evaluation addendum.

Rename "Skills Test" to **"Simulator Skills Check"** throughout Forge.

## 5. Engineering phases

Rough estimates for one developer, excluding the alternative-path video production.

### Phase A — Forge mode in the sim (about 2 weeks)

> **Built 2026-11-27** on the sim's `forge-mode` branch: `Assets/Scripts/Forge.cs`,
> 6 new EditMode tests (61 in all, passing), and a separate Forge WebGL build
> (ForkliftSim > Build > Soteria Forge course, written to `Builds/WebGL-Forge`).
> **End to end on a local stack:** a `unity` lesson with `?run=m03`, launched through
> `POST /cmi5/launch`, played in headless Chrome inside a sandboxed iframe. It sent
> `initialized`, three `violated` events (code, points, skill, time), `finished-run`,
> `failed` (0.7) and `terminated`. The session reads failed, score 70, not complete. The
> host page got `forge:finished`. The package is a local `file:` dependency on this repo,
> so a clone elsewhere needs the same folder layout until the package is published. The
> seed moved to Phase B, since it only matters once the server knows the rules. The Unity
> Gaming Services packages are skipped in Forge mode, not removed: no game code uses
> them. Not yet run: a passed module, a Ray lesson and the Skills Check. The debrief view
> itself is Phase C.

- Add `com.soteriaforge.core` to `ForkliftSim/Packages/manifest.json`.
- Add a `Forge.Active` switch, true when cmi5 launch parameters are present. Today
  `Demo.Active` is true on every WebGL build and shows a personal contact card.
  Forge mode turns demo mode off; the public demo keeps working.
- Read the run id (decision 3) and open straight into that run: a Ray lesson, a module
  shift or a Skills Check leg set. Make `SkillsTest.Legs` (currently
  hard-coded `{10, 8, 9, 15}`) scenario data so a warehouse-only check exists.
- Send `initialized`, then the event log on `passed` / `failed`, then `completed` and
  `terminated`. Send violations as in-game events as they happen.
- In Forge mode, hide the leaderboard, name entry, `Roster`, `PinPad`, `ClassroomPanel`,
  the in-game quiz, the PDF export and the local badge panel.
- Remove the Unity Gaming Services authentication and cloud-save packages from the
  Forge build (`Assets/PlayerAuthentication`, `Assets/PlayerSave`). That removes a second
  identity system and a third-party data flow.
- Namespace PlayerPrefs by registration, or clear them at launch. In the browser they
  sit in IndexedDB, shared by everyone on that device.
- **Exit:** a WebGL build in Forge mode completes one module lesson on a local stack,
  and the debrief shows its violations.

### Phase B — forge-sim rules version 2 (about 1–2 weeks)

> **Built 2026-11-27.** forge-sim rules version 2 adds scenario format 2 (deductions,
> `maxDeductions`, `minDurationMs`, fault weights); format 1 replays unchanged. 12 new Rust
> tests and 5 Django tests (`backend/tests/test_cmi5_forklift.py`). In the sim (`forge-mode`
> branch): a C# port of the seeded RNG pinned to the Rust reference values; the scenario
> for every run generated from the game's own tables (`ForgeScenarios`), exported by
> ForkliftSim > Forge > Export scenarios to `Classroom/forge-scenarios`. All 17 files pass
> the Rust validator. Milestones (start, inspect, tag-out, deliveries, legs, shutdown) and
> violations go in the action log. **End to end:** m03 with its scenario attached through
> the staff endpoint was scored by the server's replay (struck out, 70, no mismatch), and
> m06's seeded defect matched the server's pick. Changes from the list below: the
> trailer restraint fault is not seeded (it re-rolls each time the dock light changes, so
> it is not one per-run fault). The Skills Check legs are not seeded either. In Forge
> mode a retry means opening the lesson again, so the log holds a single attempt.
> Not yet done: the API image does not install the wheel (rust/README.md).

- Add deductions next to steps: `deductions: [{ id, points, critical }]`, generated
  from the sim's `Violations` table so the codes, points and `criticalInTest` flags have
  one source. Score = 100 − total points. Pass = no critical error, every required step
  done, score ≥ 80. Bump `RULES_VERSION` to 2; logs from version 1 still replay under
  version 1.
- Steps for the procedural part: `inspect → belt → … → deliver×N → park → forks-down
→ key-off`, and `stop-at-door → check-restraint → enter-trailer`.
- Seed-dependent requirements: if the seed planted a defect, `tag-out` is required.
- The sim takes its seed from the launch data (moved here from Phase A): it picks the
  inspection defect and whether the green dock light is lying (today a local 35% roll).
- One scenario file per lesson, generated from `course.json` by a script in the sim's
  `Tools/`.
- **Exit:** tests show a log with a missing required step, wrong arithmetic or an
  impossible duration rejected, and the same scenario gives the same result in Unity and
  in Django.

### Phase C — Platform work (about 3 weeks)

> **Started 2026-11-27.** Built: the debrief. `GET /cmi5/sessions/{id}` returns the run's
> in-game `events` and, for a simulator lesson, the replayed `verdict`. The lesson player
> shows it when the run ends (`assurance-au-debrief`, `libs/standards`): verdict, reasons,
> timeline, and the skills behind the mistakes. The content iframe may use gamepads,
> autoplay and fullscreen. Tested in the backend and the library, and the learner app
> builds. Not yet looked at in a browser. **Also built:** Try again relaunches in place
> (`forge:relaunch`, no reload of the 50 MB build), and a closing page sends what is
> still queued plus `terminated` with `fetch` keepalive. Both verified end to end: a
> relaunch started a new session with no iframe navigation, and a page left mid-run
> still delivered its violation and `terminated`. **Correction to the outbox item below:** a
> closed tab's statements can't be sent later. The fetch token is one-time and a new
> launch revokes the old session, so the next launch can't post them. What can be done:
> send `terminated` with `fetch(..., {keepalive: true})` on `pagehide`, and keep retrying
> transient failures while the tab is open (already the case). **And:** `manage.py
seed_forklift_course --tenant … --source <ForkliftSim>/Classroom --au-url …` builds both
> courses from the simulator's own exports (ForkliftSim > Forge > Export course data),
> including the 30-question quiz (pass 24/30, reasons and citations kept), with every
> scored lesson's scenario attached. **Change from §3.2 and §4:** a module is one lesson,
> not three. The briefing is the lesson's key points and citation tag, and the debrief is
> the player's, both on the shift's own page, so no new lesson type is needed. Not
> started: lesson gating, the waiver, hosting (they need decisions, §10).

- **Debrief lesson type:** reads the cmi5 session for the previous lesson and renders
  the timeline, skill card and reflection.
- **Relaunch without reload:** the host posts new launch parameters to the running
  iframe so a retry skips the 50 MB reload.
- **Persistent statement outbox** in the core package, so a 23-minute Skills Check
  result survives a closed tab. Required before the Skills Check ships.
- **Iframe permissions:** fullscreen, gamepad, autoplay. The sim already has
  tap-to-start (`GameLoop.WebStart`).
- **Lesson gating** for the Skills Check (modules and quiz first). I could not find
  lesson prerequisites in `backend/apps/learning/models.py`; confirm or build.
- **Waive with reason** for `unity` lessons, audited.
- **Native quiz** seeded from `QuizData.cs`.
- **Course seed:** both courses, all lessons, all scenarios attached.
- **Hosting:** the WebGL build on the shared CDN origin; set the CSP `frame-src` and the
  `unity` lessons' `externalUrl`.
- **Exit:** a learner completes the Warehouse course up to the Skills Check on staging,
  in the learner app, including one retry and one waived lesson.

### Phase D — Practical evaluation records (about 2 weeks)

- A new `PracticalEvaluation` model, immutable and audited. It holds:
  - the operator, the evaluator, and the tenant admin's designation of that evaluator
    as qualified (the (l)(2)(iii) attestation);
  - truck type and model, site, nine-skill results and notes;
  - training date and evaluation date, the fields (l)(6) requires;
  - the next evaluation due date (three years, (l)(4)(iii)) and refresher triggers
    ((l)(4)(ii): unsafe operation, near miss, accident, poor evaluation, different truck
    or workplace).
- This cannot be a `BadgeAward`: awards are one per member per badge and never change,
  so they cannot expire or repeat.
- A mobile evaluator checklist page.
- A generated PDF that is a view of the record, replacing `PracticalRecordPdf.cs`.
- An Open Badge, if any, issued in the **tenant's** name with the evaluator named, never
  as a Soteria certification.
- Reports: who is due, overdue, or triggered for refresher training.
- **Exit:** an evaluator records an evaluation on a phone, the learner sees it, and the
  PDF matches the record.

### Phase E — Station mode and the alternative path (about 2–3 weeks plus video)

- A delegated-launch endpoint, the station page, and confirmation by code or QR.
- Members without email addresses, which is common for warehouse hires.
- Alternative-path videos and card-game question sets, 25 in all (10 Ray lessons, 15
  modules).
- **Exit:** a class of six shares one device in an Engage session and each learner's
  results land on their own record.

### Phase F — Pilot (about 2 weeks elapsed)

- Subject-matter expert sign-off on points, critical errors and wording before pilot.
- One site, one cohort, Warehouse course.
- Measure: completion, retries per module, time on the download, Skills Check pass
  rate, and how many evaluators used the sim weak spots.

```
A ─► B ─► C ─► F
          └──► D ─┘
     E (after C; video starts any time)
```

## 6. What the server verifies, stated honestly

| Verified by the server                                                  | Trusted from the client                                                                            |
| ----------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| Score arithmetic and the pass rule                                      | That no violation was left out of the log                                                          |
| Required steps present and in order                                     | That the driving actually happened                                                                 |
| Delivery count matches the level                                        | Speed, fork height and near-pass distance, which reach the server only as events the client judged |
| Time always moving forward, and a plausible duration                    |                                                                                                    |
| Requirements that depend on the seed (planted defect, lying dock light) |                                                                                                    |
| Leg order in the Skills Check                                           |                                                                                                    |

A forged clean log can still pass. That is acceptable because the sim gates nothing
legal: the evaluator on the real truck does. Do not build heavier anti-cheat. Product
and sales copy should say "scored on the server from the simulator's event log", not
"server-verified".

Never log positions; events stay well under the 64 KB statement limit.

## 7. Compliance boundaries

- **The sim may claim:** formal instruction under 1910.178(l)(2)(ii) (interactive
  computer learning), plus practice.
- **The sim must not claim:** practical training, workplace evaluation, or that anyone
  is certified or licensed.
- **The employer certifies,** through the `PracticalEvaluation` record (Phase D).
  Soteria provides the record, not the certification.
- Get legal and CSP review of every certification-related word and credential before
  Phase D ships.

## 8. Delivery on the warehouse floor

- The 91 MB WebGL folder holds two texture sets. One device downloads about 56 MB
  (DXT, computers) or about 50 MB (ASTC, phones and tablets). On floor Wi-Fi that takes
  minutes, and Safari may evict it.
- Mitigations: the download in the orientation lesson, a service-worker cache, and later
  splitting the yard content and the Spanish audio out of the base build.

## 9. Risks

| Risk                                                      | Mitigation                                                                      |
| --------------------------------------------------------- | ------------------------------------------------------------------------------- |
| Wording or credential implies Soteria certifies operators | Decision 5; legal and CSP review before Phase D; tenant-named credential        |
| Buyers read "server-verified" as anti-cheat               | Section 6 wording in product and sales copy                                     |
| Retries and results lost on poor floor networks           | Relaunch without reload, persistent outbox, preflight download                  |
| Scoring teaches the wrong behaviour                       | SME sign-off on points and critical errors (Phase F); no speed rewards          |
| Shared-device identity mix-ups                            | Station mode with learner confirmation; PlayerPrefs namespaced per registration |
| Sim and platform drift (violation codes, quiz, scenarios) | Generate scenarios and the quiz from the sim's own tables, in CI                |

## 10. Open questions for the product owner

1. Who signs credentials, and in whose name? (Blocks Phase D.)
2. Is "scored on the server from the event log" acceptable to buyers?
3. Split into Warehouse and Yard and Rail courses, or one course with optional modules?
4. Which quiz is the source of truth: `QuizData.cs` (30 questions, printed in the
   instructor binder) or `course.json` (10)? This plan assumes the 30.
5. Who produces the 25 alternative-path videos and question sets?
6. Who is the subject-matter expert who signs off scoring?
7. Spanish: is quiz-only coverage enough for the pilot?
8. ~~Can a `unity` lesson's `externalUrl` carry its own query string?~~ Yes: the learner
   app adds the cmi5 parameters to the URL and keeps the query string it already has
   (`buildLaunchUrl` in `libs/standards`). The run id travels there (decision 3).
