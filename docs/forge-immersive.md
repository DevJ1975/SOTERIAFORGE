# Forge Immersive

Forge Immersive is the native side of Soteria Forge: a Mac app that is both the lesson
studio and the live-class presenter, and an iPhone/iPad app for learners. Both run on the
Forge API. Claude builds the same lessons through the Forge MCP.

Plan (2026-12-08): the "Forge Immersive plan" doc. This file documents what is built.

| Phase                                                             | Status                           |
| ----------------------------------------------------------------- | -------------------------------- |
| 1. Lesson format 2 in Rust (`rust/forge-deck/src/immersive`)      | Built                            |
| 0. Apple workspace, ForgeKit, Swift bindings, macOS CI (`apple/`) | Built; first compile is macOS CI |
| 2. Demo slice (Mac presenter, iPads follow)                       | Not started                      |

## Lesson format 2

One crate, `forge-deck`, owns the format. It runs on the server (`forge-deck-py`), in the
browser (`forge-deck-wasm`) and, from phase 0, in the Swift apps. Lessons are never
placed by pixel: elements name **anchors** and beats name **camera framings**, both
defined once in a **scene kit**.

```
Lesson { format: 2, scenes: [Scene] }
Scene  { id, title, stage, panel?, elements[], beats[], next[], notes, hidden, transition }
Stage  = flat { background? }                       today's slides
       | layered   { kitRef, ambience?, mood }      2.5D depth layers, parallax
       | panorama  { kitRef, ambience?, mood }      360 photo
       | video     { kitRef, ambience?, mood }      looping clip
Element = hotspot { id, anchor, label, detail } | label { id, anchor, text }
        | callout { id, anchor, tone, text }
Beat   { id, camera?, move, show[], hide[], emphasis, narration?, interaction?,
         reveal?, autoAdvanceS? }
Interaction = hunt { prompt, targets[], decoys[], timeLimitS?, xp }
            | sequence { prompt, steps[{id, text}], timeLimitS?, xp }
            | inspect { prompt, hotspots[], xp }
            | vote { prompt, options[{id, text}], timeLimitS? }
NextRule { when: { beat, result: passed | missed | <vote option id> }, goto: sceneId }
```

The panel holds ordinary format 1 blocks (text, bullets, picture, video, callout, check,
game, acknowledge, question), with the same rules. A format 1 deck parses as a lesson:
each slide becomes a flat scene with a full-size panel and one beat.

Ids share one space across the lesson (scenes, beats, elements, panel blocks, steps), so
edits and the live pointer can address anything by id.

Example: `rust/forge-deck/tests/fixtures/immersive/forklift-preop.lesson.json` on the kit
`forklift-bay.kit.json` in the same folder.

### Scene kits

A kit has a slug (`kit:<slug>`), a kind (`layered`, `panorama`, `video`), its layers
(uploaded pictures or a clip, each with a depth from 0 = far to 1000 = near), named
anchors (a region) and named cameras (a centre and a zoom, 1000 = whole scene). Every
anchor and camera has a plain description, so Claude can choose by name without seeing the
picture. Coordinates are thousandths of the canvas (0 to 1000); panorama `x` wraps.
`wide` always exists. `check_against_kits` lists anchors and cameras a lesson uses that
its kit lacks.

### What learners receive

`learner_lesson` takes out everything that is an answer: hunt targets **and the elements
they point at** (an element's anchor would show where the hazard is), sequence order (steps
come in a fixed shuffle), question answers and explanations, presenter notes, hidden
scenes. The copy is still a valid lesson. At reveal the server sends the hidden elements.

### Grading (server side)

- `grade_hunt`: taps are `{x, y}` in thousandths. A tap counts within the target anchor's
  region plus 30 thousandths. A pass is every target found with no more wrong taps than
  targets; XP drops by a share for each miss or extra wrong tap. At most 60 taps.
- `grade_sequence`: every step once; passed when all are in place.
- `grade_inspect`: passed when every listed hotspot was opened.

### Edit operations

The Mac studio and Claude edit through one API, `apply_ops(lesson, ops)`: `add_scene`,
`update_scene`, `remove_scene`, `move_scene`, `add_element`, `update_element`,
`remove_element`, `add_beat`, `update_beat`, `remove_beat`, `move_beat`. A list is all or
nothing; the error names the failing edit (`Edit 2: no beat "ghost".`). Removing an
element, beat or scene also removes what pointed at it (shows, hunt targets, reveals,
branches). The result lists the scenes that changed, which the server will use to decide
whether edits based on an older revision can be applied on top (see phase 4 below).

### Beat plans

`plan(lesson, sceneId, beatIndex)` is what is on screen: the stage, the camera to end on
(cameras carry over between beats; `wide` to start), the visible elements (shows and hides
accumulate through the scene), the elements to emphasize, narration, the interaction,
the panel, and `listFallback` (the visible elements as text for screen readers and the
list form). Renderers draw plans and nothing else; animation between plans is theirs.

### Bindings

| Python (`forge_deck`) | WebAssembly       | Rust                      |
| --------------------- | ----------------- | ------------------------- |
| `lesson_normalize`    | `lessonNormalize` | `normalize_lesson_json`   |
| `lesson_learner`      | `lessonLearner`   | `learner_lesson_json`     |
| `lesson_apply_ops`    | `lessonApplyOps`  | `apply_ops_json`          |
| `lesson_plan`         | `lessonPlan`      | `plan_json`               |
| `lesson_grade_hunt`   | (server only)     | `grade_hunt_json`         |
| `lesson_check_kits`   | `lessonCheckKits` | `check_against_kits_json` |
| `kit_normalize`       | `kitNormalize`    | `normalize_kit_json`      |

These ship in the next `rust-wheels` release with the rest of `forge_deck`; nothing on the
server calls them yet.

## Live sessions (Engage)

A Forge Engage session can follow a published lesson. Start it with
`POST /api/engage/classrooms/<id>/sessions` and `{"lessonId": "<lesson id>"}`; the
lesson's published deck version is pinned to the session for its whole run.

| Endpoint                                       | Who                 | What                                                                                                            |
| ---------------------------------------------- | ------------------- | --------------------------------------------------------------------------------------------------------------- |
| `GET /api/engage/sessions/<id>/lesson`         | anyone in the class | The lesson, once, at join. Hosts get the full lesson; everyone else gets the learner copy.                      |
| `POST /api/engage/sessions/<id>/pointer`       | host                | `{sceneId, beatIndex, followMode?}`. Moves the class.                                                           |
| `POST /api/engage/join`                        | signed-in member    | `{code}`: the six-character code on the big screen (spaces, dashes and case ignored).                           |
| `POST /api/engage/sessions/<id>/events-ticket` | anyone in the class | A one-minute ticket for the event stream.                                                                       |
| `GET /api/engage/events?ticket=...`            | ticket holder       | Server-Sent Events: `ready`, then `state` on every change, keepalives every 15 s, `reconnect` after 10 minutes. |

The session state (`/state`) carries `pointer`:
`{lessonId, deckVersionId, deckVersion, sceneId, beatIndex, beatStartedAt, followMode, seq}`.
`followMode` is `follow` (devices show the presenter's beat), `free` (devices explore the
lesson on their own) or `eyes_up` (devices dim and point at the big screen).
`beatStartedAt` is the server's clock and only changes when the scene or beat changes,
so timers agree across devices. `seq` goes up on every pointer change. Hosts also get
`joinCode` while the session is live.

Events go through Postgres `LISTEN/NOTIFY` on the `forge_engage` channel. Each API
process holds one listening connection and fans out to its streams
(`apps/engage/events.py`); the stream is served beside Django in `forge/asgi.py` so it
holds no worker thread or database connection. An event carries only the session id,
`version` and `pointer`. Devices still poll `/state` as a fallback.

Demo data: `python manage.py seed_immersive_demo --tenant <id> --author <staff email>`
loads the forklift pre-op lesson (`backend/data/immersive_demo`, a copy of the Rust
fixture that CI checks) and a classroom.

## Phase 2 apps

- **ForgeKit** adds `ForgeLive` (live-session API, the SSE event stream with a polling
  fallback, `LiveSession`) and `ForgeStage` (the SwiftUI scene renderer, `StageView`,
  and the bundled forklift bay kit; CI checks it matches the Rust fixture).
- **Mac presenter**: pick a classroom and lesson, start the class. The instructor window
  shows what the big screen shows, the next beat, the lesson outline, notes, the join
  code and the controls: Right / Space / Page Down next, Left / Page Up back (clickers
  send Page Up and Page Down), B black screen, F freeze, J join code, and the device
  mode (follow me, explore, eyes up). The student view window moves itself to the
  external display (HDMI or AirPlay) in full screen, and back when displays change.
- **iPad / iPhone**: join by typing the code or scanning the QR code (VisionKit; the
  Camera app works too, through the `forgeimmersive://join` link), then follow the
  presenter, explore in free mode, or dim when the presenter asks for eyes up.

Kit art is not in yet: stages draw a mood-lit backdrop with the kit's anchors outlined.

## Phase 3: answers on devices and Hazard Board

| Endpoint                                                                | Who                 | What                                                                                                                                                                                     |
| ----------------------------------------------------------------------- | ------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `POST /api/engage/sessions/<id>/answers`                                | anyone in the class | `{beatId, taps \| order \| opened \| optionId}` for the beat the class is on, within its time limit (plus 3 s). Graded by `forge_deck.lesson_grade`. The first answer of a round stands. |
| `GET /api/engage/sessions/<id>/answers?beatId=`                         | anyone in the class | Your answer. Hunt misses and the right order show only once revealed.                                                                                                                    |
| `GET /api/engage/sessions/<id>/results?beatId=`                         | host                | Counts for the latest round: answered, passed, votes per option, finds per hazard. No names.                                                                                             |
| `GET/POST /api/engage/boards`, `GET/PUT/DELETE /api/engage/boards/<id>` | host                | Hazard Boards: up to 6 categories of up to 5 multiple-choice clues.                                                                                                                      |
| `POST /api/engage/sessions/<id>/board`                                  | host                | `{boardId}`: start a game (the board is copied into it).                                                                                                                                 |
| `POST .../board/clue`, `.../board/reveal`, `.../board/finish`           | host                | Open a clue `{category, index, seconds}`, reveal it, finish the game.                                                                                                                    |
| `POST .../board/answer`                                                 | anyone in the class | `{optionId}` while the clue is open.                                                                                                                                                     |

A round is one run of a beat: going back to a beat starts a new round. XP: the
beat's XP once per beat per session (`live_beat`), and 10 XP per right Hazard Board
answer at the reveal (`hazard_board`). A crew's board score is the average of its
players' points, so crew size doesn't decide the game. The session state carries the
game as `board`; devices never see a clue's right answer before the reveal.

On the Mac, R shows the class's answers on the big screen (they show on their own at a
reveal beat), and the Hazard Board section starts a game, opens clues from the grid,
reveals and finishes. Devices answer under the scene (tap hazards on the scene itself
for a hunt) and switch to the clue while a board clue is up.

## Phase 4: Claude authoring

Format 2 lessons live in the course builder's draft like format 1 decks (`PUT
/api/builder/lessons/<id>/deck` takes either; publish checks kits instead of the slide
rules). Edits go through `POST /api/builder/lessons/<id>/ops` with `{baseRevision, ops}`.
`Deck.scene_revisions` records which revision last changed each scene (`*` for a write
that replaced the whole lesson). Ops based on an older revision go on top when none of
the scenes they change were changed since; otherwise 409 and nothing changes. Ops that
fail against the current draft are a 409 when stale (re-read), a 400 naming the edit
when not. The answer is the draft body plus `changedSceneIds`.

Claude uses the same path through the Forge MCP (`apps/mcp/tools/immersive.py`):

| Tool                                                                            | What it does                                                            |
| ------------------------------------------------------------------------------- | ----------------------------------------------------------------------- |
| `forge_immersive_format`                                                        | Format and ops reference, plus the forklift lesson as an example        |
| `forge_scene_kits`                                                              | Kits with anchors and cameras, each described in words; `query` filters |
| `forge_immersive_create`                                                        | Starts a format 2 draft (one title scene) on an empty slide lesson      |
| `forge_immersive_outline`                                                       | Scenes, elements, beats, branches, revision and publish blockers        |
| `forge_immersive_scene`                                                         | One scene in full, answer keys and notes included                       |
| `forge_immersive_edit`                                                          | Applies ops at a base revision (rebase or refuse)                       |
| `forge_immersive_preview`                                                       | The beat plan the big screen draws                                      |
| `forge_hazard_boards`, `forge_hazard_board_create`, `forge_hazard_board_update` | Hazard Boards                                                           |

Watching Claude work: the Mac app's **Preview drafts** window lists lessons with a format 2
draft (`GET /api/builder/immersive`, newest edit first) and draws the chosen draft with
the same stage renderer as the live class. It polls `GET .../deck?since=<revision>`
every two seconds (204 while nothing changed), reloads when the revision moves, keeps
your scene and beat, and shows when it last updated and any publish blockers.

Every write is audited with `via=mcp`. Nothing publishes: a person publishes in the Mac
app or Forge admin. Still to come in later phases: generating narration audio and kit
pictures from the tools, and a rendered picture preview (today's preview is the plan).

## Branding in the apps

Both apps use the Soteria Forge design system through `ForgeKit/ForgeBrand`:

- `BrandToken` holds every `--sf-*` color from `libs/ui/src/styles/forge/tokens.css`.
  `ForgeBrandTests` fails if the two drift apart.
- After sign-in the apps fetch `GET /api/tenant/branding`. As on the web, a tenant's
  `colors` can override any token by its CSS name (`--sf-ember`), and its logo replaces
  the Forge shield. `ForgeTheme` carries the result through the SwiftUI environment and
  tints every control.
- `ForgeShield` draws the shield from `forge-shield.svg` as vector art. `BrandLockup`
  shows the tenant logo, or the shield with "Soteria Forge Immersive".
- Controls use `.forgePrimary` / `.forgeSecondary` buttons, `.forgeCard()` and
  `BrandFont`, which uses the token sizes. The type is SF Pro, the system font closest
  to the web's Inter.
- Screens:
  - Sign-in and learner screens: cream canvas.
  - Instructor window: the same.
  - TV view: charcoal background with ember and gold.
  - Hazard Board: charcoal tiles, ember headers, gold points.
  - Stage art keeps Forge's own colors for every tenant.
- App icons (`Apps/iOS|Mac/Assets.xcassets`): the shield on charcoal. The accent color
  is ember.

## Phase 5: lessons on your own (iPhone and iPad)

The learner app has two tabs: **My training** and **Join a class**. A scanned join link
switches to Join.

- **My training** lists `GET /api/enrollments/me` with progress bars and the next
  lesson. A course (`GET /api/courses/<id>`) lists its lessons. Slide lessons play in the
  app (format 1 decks are upgraded to format 2 by the Rust core). Other lesson types say
  to open them in Forge on the web.
- **The lesson player** (`ForgeLearn.LessonPlayer`) steps through scenes and beats with
  Back and Next, using the same stage renderer as the live class. Activities (vote,
  sequence, inspect, hunt) are answered under the scene. Next waits until the activity
  is answered.
- **Grading** stays on the server. `POST /api/builder/lessons/<id>/beats` grades with
  `forge_deck.lesson_grade` and records a `BeatAttempt` per learner and beat. The first
  answer settles the XP (`XpSource.LESSON_BEAT`). Later tries are practice. After the
  first answer the response carries the full result, and for hunts the hidden target
  elements (`reveal`), which the player adds to the scene so the learner sees what they
  missed. `GET .../beats` returns earlier attempts so a lesson resumes where it was.
  Format 1 decks answer 409 here (they keep the slide question endpoints).
- **The last beat** completes the lesson (`POST /api/lessons/<id>/complete`).

### Offline

When a course has `availableOffline`, the course screen offers **Save for offline**.
`OfflineLibrary` keeps the learner copies (no answer keys) and the course in the app's
Application Support folder, per organization. Offline, the app shows what's saved.
Answers and completions go into an outbox and are sent, then graded, when the
connection comes back (on opening My training, on pull to refresh, and before sign-out).
A queued answer lets the learner continue. Its result shows once graded.

### Shared iPad

The sign-in screen has **Set up a shared iPad**. It asks once for the organization's
6-digit Tenant ID (`GET /api/tenant/lookup`) and remembers it. From then on the
screen asks for a username and PIN (`POST /api/auth/pin`). Signing out on a shared iPad
sends the outbox, then deletes the saved lessons and anything left in the outbox, so
nothing is sent later under another person's sign-in.

## Phase 6: the Mac studio

**Open studio** (or Shift-Command-E) opens Forge Studio next to the presenter.

- **Lessons:** the sidebar lists Forge Immersive drafts. **New lesson** adds a slide
  lesson to a course module (`POST /api/modules/<id>/lessons`) and starts a draft on it
  with one title scene.
- **Editing:** scenes on the left (add on a scene kit, move, hide, delete), the stage in
  the middle drawn by the same renderer as the class, the beat timeline under it, and
  an inspector on the right:
  - **Scene:** title, stage (a kit or a plain title scene), lighting, transition,
    presenter notes, and branching ("if they pass / miss / vote X, go to scene Y").
  - **Beat:** camera framing and move, which elements show or hide, emphasis,
    narration script, auto-advance, the activity (hazard hunt, put in order, inspect,
    vote) with its answer key, XP and time limit, and revealing an earlier answer.
  - **Element:** hotspots, labels and callouts pinned to the kit's anchors.
- **Saving:** every change is an edit op (`ForgeStudio.StudioOp`), the same ops Claude
  sends through the Forge MCP. The Mac applies it at once with the Rust core, then
  sends it to `POST .../ops` in order. Text fields save when you press Return or leave
  them. When someone else (or Claude) changed the same scene first, the server answers 409. The studio then reloads the draft and says so. **Reload** shows Claude's edits
  to other scenes.
- **Publishing:** **Publish…** lists what blocks it (unknown kits, anchors or cameras)
  and publishes the saved revision. Publishing is always a person's step.
- **Scene kits:** `GET /api/builder/kits` returns every kit whole (anchors with regions,
  cameras), so the stage, the anchor picker and the camera picker match the server.
  Kits built into the app are the fallback.
- **Hazard Boards:** the sidebar lists boards. The builder shows the board as the TV
  does. Click a tile to write its question, answers (pick the right one), points and
  the explanation shown at the reveal. Up to 6 categories of up to 5 clues. It saves to
  `/api/engage/boards`, the same boards Claude makes with `forge_hazard_board_create`.

Still to come: narration audio and kit pictures generated from the studio, and dragging
elements on the stage (today they pin to named anchors).

## Phase 7: crew games

Three group games run inside a live class. The rules live in Rust
(`rust/forge-deck/src/games.rs`): checking a game, the rounds, each player's
bingo card, bingo lines, speed points and the rope's position. The backend
(`apps/engage/crew_games.py`) keeps the clock, the answers and the XP.

| Game              | How it plays                                                                                                                                            | XP                 |
| ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------ |
| Hazard Bingo      | Each player gets their own card of hazards. The presenter calls hazards; players tap them. Lines count only for called squares.                         | 10 per line, max 3 |
| Two Safe, One Not | Three statements, one unsafe. Players pick the unsafe one before the timer runs out. Faster right answers score more.                                   | 5 per right answer |
| Safety Tug-of-War | Two crews. Each right answer pulls the rope toward that crew, weighted per player so crew size doesn't matter. Any Hazard Board can be played this way. | 5 per right answer |

- Game sets: `GET/POST /api/engage/games/sets`, `GET/PUT/DELETE /api/engage/games/sets/<id>`.
- In a class: `POST sessions/<id>/game` (`gameSetId` or `boardId`), then `game/next`,
  `game/reveal`, `game/finish`; learners post `game/move` (`optionId`, or `cell` for bingo).
- The session state carries `game`. Learners never see the answer before the reveal. The big
  screen shows counts, crew scores and the rope, never names; bingo winner names go to the
  instructor view only.
- Claude: `forge_crew_games`, `forge_crew_game_create`, `forge_crew_game_update`.
- Apps: the phone shows the round, the bingo card or the rope; the Mac sidebar has a Crew games
  section; the TV shows `CrewGameScreen`.

### The web player

Format 2 lessons also play in the learner web app
(`apps/learner/src/app/pages/lesson/immersive/`). The beat plans come from the same Rust
core, compiled to WebAssembly by `scripts/build-forge-deck-wasm.sh` (the glue and the
`.wasm` file are committed, like forge-sync's). The file is about 1.9 MB (570 KB
gzipped) and loads only when a format 2 lesson opens. The published lesson
(`GET /api/builder/lessons/<id>/published`) now carries the `kits` its scenes use, since
the web has no kit library. Activities are answered through `builder/lessons/<id>/beats`,
exactly as on iPhone and iPad.

## Phase 8: push, packages, Zoom and panoramas

### Push notifications

The iPhone/iPad app sends its Apple push token after sign-in (`POST /api/notify/devices`)
and drops it on sign-out (`DELETE`, same body), so a shared iPad never gets the last
person's messages. The server (`apps/notify`) tells learners about:

| When                                                       | Message                  | A tap opens                  |
| ---------------------------------------------------------- | ------------------------ | ---------------------------- |
| Training is assigned (by an admin or the matrix)           | "New training"           | My training                  |
| A training reminder email goes out (`run_training_matrix`) | the email's subject      | My training                  |
| A class starts in a classroom with a cohort                | "Your class is starting" | Join a class, code filled in |
| A company admin, or Soteria Forge, sends an announcement   | the announcement's title | Messages, on that message    |

Messages go to an outbox (`PushMessage`, one per member and key, so re-runs send
nothing twice). They are sent right after the commit from a background thread, and
`python manage.py send_push` (on the VPS, `deploy/vps/jobs.sh` runs it every minute)
retries anything left, with backoff. A token Apple calls dead is switched off.

**To switch it on**, in the Apple Developer account: Certificates, Identifiers & Profiles,
Keys, add a key with Apple Push Notifications service, download the `.p8` file, then
set on the API service:

- `APNS_KEY_ID`: the key's 10-character id
- `APNS_TEAM_ID`: the team id
- `APNS_KEY`: the `.p8` file's text (newlines may be written as `\n`)

Until then messages are marked skipped. The app id `com.soteriaforge.learner` needs the
Push Notifications capability (the app's entitlements already ask for it).

### Announcements (company and Forge-wide)

- **A company's admins:** admin app, Announcements. Title, message, an optional https
  link, who gets it (everyone, learners, or admins and instructors) and whether to send
  it as a notification too. Ten a day per company, so people don't learn to ignore them.
  Remove takes it out of everyone's Messages (a notification already on a phone stays).
- **Soteria Forge:** console, Announcements. The same message copied into every active
  company, or only the ones ticked, marked "From Soteria Forge" in the app. Not counted
  against a company's own ten.
- **In the app:** Messages (a tab on iPhone, in the iPad sidebar) lists them all with an
  unread badge, and Home shows the newest unread one. Reads are kept on the device per
  person, so a shared iPad keeps each person's badge separate.
- API: `GET/POST /api/announcements` (`?manage=1` for an admin's full list),
  `DELETE /api/announcements/<id>`, `GET/POST /api/platform/announcements` (superadmin).
  Every send and removal is in the audit log.

### App updates

`GET /api/app/ios` (no sign-in) tells the app which version is current. The app asks on
launch and whenever it comes back to the front. Set on the API service:

- `FORGE_IOS_LATEST_VERSION`: e.g. `1.4.0`. Older builds get an "update available" card
  on Home.
- `FORGE_IOS_MINIMUM_VERSION`: older builds show a full-screen "Update Forge to keep
  going" in front of everything (sign-in too). Use only when an old build would break.
- `FORGE_IOS_STORE_URL`: the App Store page, for the Update button. Leave empty for
  TestFlight or company-managed installs; the app then says where to look instead.
- `FORGE_IOS_UPDATE_NOTE`: optional line shown with either.

All empty (the default) and the app says nothing. To tell everyone about a new version
with a notification as well, send a Forge announcement from the console.

### SCORM, cmi5 and Unity lessons in the app

These lessons now open in the iPhone/iPad app instead of sending learners to the web.
They need a connection; nothing is kept on the device (the web view stores nothing).

- **SCORM:** the app hosts the SCORM player page under `STANDARDS_NATIVE_ORIGIN`
  (default `https://native-app.soteriaforge.com`, never fetched; the launch response
  carries it as `nativeOrigin`). The player treats that origin like the web apps, and
  the app saves each commit through `standards/launches/<id>/commit`, then acks it.
- **cmi5 and Unity:** the app opens the AU with the cmi5 launch parameters. The content
  reports to the LRS on its own, as on the web.

### Zoom

When a class runs on Zoom (`ENGAGE_VIDEO_PROVIDER=zoom`, docs/zoom-setup.md), the Mac
presenter and the learner app show **Open Zoom**. It opens the Zoom app on the class
meeting (the presenter as host, with the host key; learners as attendees), or the
meeting in a browser when Zoom isn't installed. The lesson, answers and games stay in
Forge Immersive.

### 360 panoramas

A `panorama` kit is a full turn: `x` is the direction (0 to 1000 is 360 degrees) and `y`
is up and down. The screen shows a quarter turn at zoom 1000; cameras say which way to
face. On a phone, tablet or the web, learners drag to look around, and the next beat's
camera turns them back. Hunts work the same way: taps are sent in kit units and the
server's hit test wraps around (`Region::contains`). The first 360 kit is
`loading-dock-360` (dock door, leveler, wheel chock, chargers, eyewash, racking,
walkway, exit). Until 360 photos ship, the stage draws the kit's anchors with a horizon
and compass marks.

## Phase 9: accessibility, iPhone Duo, store prep, retiring the old shells

- **iPhone Duo** (`apple/Apps/iOS/AdaptiveStage.swift`). Layout follows size classes and
  the space given, never the device model: folded (466 x 678 pt, compact) stacks scene
  over panel; unfolded (669 x 951 pt, regular), iPad and phone landscape put them side
  by side; half open, the fold's reserved region (iOS 27.1 SDK,
  `reservedRegions(kind: .division)`, behind `FORGE_DUO_SDK`) splits scene and panel on
  either side of the crease. The same views stay alive across fold changes, so answers,
  taps and the live pointer carry on. CI job `forgekit-duo` builds with Xcode 27.
- **Accessibility.** Dynamic Type (`BrandFont` uses text styles), Reduce Motion
  (`StageView`: cuts instead of camera glides, no pulsing), and a "Choose from a list
  instead" alternative to hazard hunts on iOS (`HuntList`, open by default with
  VoiceOver) and on the web player. A ticked place sends a tap at its centre; the
  list is the kit's, the same for every hunt.
- **Store prep.** Privacy manifests, `ITSAppUsesNonExemptEncryption`, education
  category; checklist in `docs/app-store.md`.
- **MDM.** Managed app config `forgeTenantNumber` and `forgeAPI`
  (`ManagedConfig`); guide in `docs/apple-mdm.md`.
- **Retired.** `mobile/` (old SwiftUI / Compose slice), the Capacitor shell
  (`apps/learner/ios`, `capacitor.config.ts`, `learner:build:native`, `cap-sync`,
  `@capacitor/*`), and the `capacitor://localhost` CORS origin. Email-code sign-in,
  the device tenant and `/api/sync/batch` stay: the Swift app uses them.
