# Forge games: the scoring rulebooks (format 3)

The six reusable Forge games share one set of rules, written once in Rust
(`rust/forge-sim/src/games.rs`). The game runs them on the device to show the learner
their score, and the server runs the same rules on the learner's action log to record
the score that counts. A score the game reports is never trusted on its own.

This page explains how each game is scored, how to write a game file, and how to
check one before it ships.

## Rules every game shares

1. **The score is accuracy only, 0 to 100.** Speed never decides a pass.
2. **A time bonus of up to 15 points** is shown separately, only on a pass. A run at or
   under par earns all 15. The bonus falls in a straight line to 0 at twice par.
3. **Critical items fail the run.** A critical item is a call that would get someone
   hurt, like water on a live motor or staying in a smoke-filled room. Getting one
   wrong, or leaving it unanswered, fails the run whatever the score.
4. **Too fast to be real fails.** A run that ends sooner than `minDurationMs` can't have
   been played.
5. **The seed decides the run.** The launch seed shuffles the order, deals the waves and
   picks the starting job, so no two runs are the same. The game asks the rules for the
   plan (`plan_json`, or `forge_sim_plan` in Unity), so it plays exactly the run the
   server will replay.
6. **Every item gets a verdict** (`correct`, `partial`, `wrong`, `missed`) for the
   debrief, so the learner sees what they got wrong and why.

## The five rulebooks

Each game file is JSON with `"format": 3`, an `id`, a `passScore` and a `game` block
whose `template` names the rulebook. The sixth game, Shift Zero, strings the others
together and has no rulebook of its own.

| Game            | `template`        | What the log says                                              | How it scores                                                                                                                                                                      |
| --------------- | ----------------- | -------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Hazard Hunt     | `hazard_hunt`     | `tag:<spot>:<reason>`                                          | 2 points for a hazard tagged with the right reason, 1 for the wrong reason. A tag on something that was fine costs 1. The tag roll is limited (`tags`).                            |
| Conveyor Sort   | `conveyor_sort`   | `sort:<item>:<bin>`, `hold:<item>`, `miss:<item>`              | 1 point per item in the right bin. Items arrive in waves (1 to 5). Up to `holdSlots` items can wait in the hold bay past their wave.                                               |
| Switchboard     | `switchboard`     | `patch:<call>:<socket>`, `drop:<call>`                         | 1 point per call patched to the right socket. Sockets stay open after use, so the last calls can't be answered by elimination.                                                     |
| Shift Call      | `shift_call`      | `start:<beat>`, `stop:<beat>`, `answer:<beat>:<choice>:<hats>` | 1 point per right call. The learner bets 1 to 3 hard hats: won if right, lost if wrong. A STOP inside the beat's `stopWindow` earns one more hat. Hats are arcade points only.     |
| Procedure Bench | `procedure_bench` | `do:<step or trap>`, `flag:<step>`                             | 1 point per step done after the steps it depends on. A step done too early costs 1 and can be redone. A critical step missed or done out of order caps the score at `criticalCap`. |

### Shift Call in story order: role-play episodes

A Shift Call can set `"ordered": true`. That is how the "Your Call" role-play episodes
work (Construction Focus Four, First Week). Three things change:

- **Story order, not the seed's shuffle.** The beats play in the file's order. A beat that
  waits on a later one in the file moves to just after it. `plan` returns that order for
  every seed.
- **Branches.** A beat can say `"after": {"beat": "edge", "choice": "go-up"}`. It plays
  only if the learner made that choice on that beat. With no `choice`, it plays once that
  beat is answered, whatever the answer. A beat whose gate isn't met is **skipped**: it
  isn't shown, it isn't in `items` and it doesn't count toward the score. The skipped ids
  are listed in `game.skipped` (left out when empty).
- **One at a time.** `start` is rejected for a beat that isn't open yet (its gate beat
  isn't answered), for a beat off the learner's path, and for any beat while an earlier
  beat on the path is still waiting for an answer.

Everything else is the same as a flat Shift Call. Accuracy over the beats on the path
decides the pass. A wrong critical call fails the run, even if the story carries on to
show what happens next. The time bonus stays capped at 15 and only comes with a pass.
`after` without `ordered`, a gate naming an unknown beat or a choice that beat doesn't
offer, and gates that loop back on themselves are all rejected when the game is checked.
A game without `ordered` plays and replays exactly as before.

### Procedure Bench traps, conditions and inherited jobs

**Traps** are the unsafe moves offered beside the real steps, like "press stop and reach
in". Taking one costs a point. Taking a critical trap fails the run.

**Conditions** are what the learner finds on the job, like a second feed that isn't in
the written procedure. The seed picks one condition (weighted), and a step marked
`onlyWhen` is needed only under its condition. Doing a step the job doesn't need costs
a point. A step can't wait on a conditional step unless both share the condition.

**Inherited jobs:**

A Procedure Bench game can list `inherited` jobs. When the seed picks one, the run
starts with last shift's work half done and one step done wrong. The learner must
`flag` the wrong step before redoing it. Flagging good work costs a point. The seed can
also pick a fresh job, so learners can't assume there is always something to flag.

## Writing a game file

Here is the Lesson 3 exit route hunt as a game file:

```json
{
  "id": "exit_fire.hunt",
  "format": 3,
  "passScore": 80,
  "parTimeMs": 60000,
  "minDurationMs": 5000,
  "game": {
    "template": "hazard_hunt",
    "reasons": ["narrows-route", "locked-exit", "unlit-sign", "blocks-extinguisher"],
    "tags": 4,
    "spots": [
      { "id": "pull" },
      { "id": "pallets", "reason": "narrows-route" },
      { "id": "chain", "reason": "locked-exit", "critical": true },
      { "id": "sign", "reason": "unlit-sign" },
      { "id": "ext" },
      { "id": "floor" }
    ]
  }
}
```

Labels, pictures, feedback text and sounds live in the lesson's presentation data, not
here. The game file holds only what decides the score, so it stays short enough for a
subject expert to check against the answer key.

## The screen's text: view files

Beside each game file, `build_games.py` writes `<key>.view.json`: the game's title, its
kind, the lesson's own game config (labels, findings, feedback, spot positions, the
procedure's steps, shortcuts and site conditions) and the picture files it names. Each
translation of the lesson (`i18n/<lang>/course.json`) gets its own
`i18n/<lang>/games/<key>.view.json` with the same ids, so the Unity screens show any
language without code changes. The launch passes the view as `view` beside `scenario` and
`seed`. From Forge, each entry of `view.pictures` is a short-lived picture URL and `media`
is empty; in the Editor preview, pictures come from `Resources/ForgeGames`.

### Loading the games into Forge

    python manage.py seed_forge_manufacturing --tenant <id> --all --publish \
        --games-url https://games.<root>/forge-games/<version>/index.html

With `--games-url`, every lesson game whose template has a Unity screen (`UNITY_SCREENS`
in the loader: Hazard Hunt and Procedure Bench today) loads as a Unity lesson instead of a
web activity. Its scenario is the `.game.json` (the server replays the learner's log
against it), its screen is the `.view.json` (stored on the lesson's `Scenario.view`, its
pictures mapped to the course's stored pictures) and its content key is
`forge-games/<topic>.<key>`. If the server's forge-sim is older than rules version 3, the
loader says so and keeps the web activities. Switching either way leaves no doubles: going
to Unity retires the procedure's own lessons, going back (a load without `--games-url`)
retires the Unity game lessons. A lesson a learner has already started is kept and named in
the output, so it can be hidden in the admin app. The picture bucket must allow the games
origin to read pictures (CORS GET), since WebGL downloads them from there.

After changing a lesson, from `backend/data/library/courses/forge-manufacturing/`:

    python3 build_games.py && npx prettier --no-error-on-unmatched-pattern --write \
        ../../general-industry/*/games \
        "../../general-industry/*/i18n/*/games" games.json

## The Unity screens

One Unity scene, `Assets/Scenes/ForgeGames.unity` (menu **Soteria Forge > Create Games
Scene**, built with **Build Games WebGL**), plays every game. `ForgeGameRouter` adds the
screen for the game's template:

- **Hazard Hunt** (`HazardHuntView`): the lesson's photo by flashlight. Tap a spot, then
  hang a DANGER tag and pick what's wrong (the hazards' own findings, shortened), or leave
  it as fine. The tag counter shows the one spare tag.
- **Procedure Bench** (`ProcedureBenchView`): every step, the steps for other site
  conditions and the real shortcuts, shuffled into one deck. Today's site condition is in
  the briefing and the header. A step out of order shakes and stays; a shortcut is pulled
  with its reason; a handed-over job lists the last shift's steps with FLAG buttons.

Both share `ForgeGameScreen`: Coach Ray's briefing, the HUD (status lamp, score, par
gauge), the scorecard (stars at 70, 90 and 100) and **What you learned**, which lists
every miss and wrong call first, each with the lesson's finding. In the Editor, with no
cmi5 launch, the session plays `Resources/ForgeGames/preview-hunt` (or `preview-bench`;
set **Preview Game** on the Forge Game object). Conveyor Sort and flat Shift Call screens,
and a flat Switchboard screen, come next; until then the router says the game is coming.
(Shift Call already plays in a 3D room, below.)

### 3D rooms

A view can name a 3D room in `config.scene` (for example `hazcom-storeroom`). The router
then loads that Unity scene on top of the games scene (`HazcomStoreroom`: the key in
PascalCase), switches the games camera off and adds the 3D screen for the template:

- **Hazard Hunt in a room** (`StoreroomHuntView`): the learner stands at fixed points
  (buttons, or the arrow keys), drags to look around (60 degrees either way, 20 up or
  down) and taps anything to lean in and read it. Same rules and tag counter as the flat
  hunt. The reason list comes from `config.reasons` (`{id, text}`), shuffled per run. A
  hung tag is a real DANGER tag on the spot. No verdicts until the debrief. Keyboard: Tab
  to the next spot from here, 1-9 to pick a reason, Enter to tag, Esc to step back.
  Two rooms use it: the Chemical Storeroom and Label Check (HazCom Lesson 2, labels checked
  against an SDS chart on the wall). A view can name its own Ray clips in `config.voice`
  (`intro`, `ugly`, `two-left`, `last-tag`, `pass`, `critical`, `not-yet`); missing ones
  fall back to the storeroom's. A layout spot can set `close` (meters) for a nearer
  close-up, so a bottle label can be read.
- **Switchboard in a room** (`GloveLockerView`, the HazCom Glove Locker): job cards
  (`config.calls`: `{id, job, excerpt, feedback}`) come off the bench one at a time; tap
  the bin (`config.sockets`: `{id, label, detail}`, matched to the room's spots by id) or
  press its number, confirm, and the card is clipped under the bin. A job with a spot
  `job-<id>` in the room gets a **Look at the machine** close-up. Cards left on the bench
  at the end are missed.
- **Procedure Bench in a room** (`ProcedureBenchView`, the HazCom Eyewash Drill): the same
  bench, with the deck on the right and the room in the middle. A layout's `beats` (keyed
  by step or trap id) show and hide objects and can move the camera to a stand when that
  step is done (push the paddle: the water comes on); `hidden` objects start switched off.
  `config.timer` runs a sped-up clock on one step (`{step, minutes, seconds, prompts:
[{at, text}], stop, keepLabel, stopLabel, label}`): at each prompt the clock holds and
  the learner keeps going or takes the `stop` trap. `config.voice` names Ray's `intro`,
  `pass`, `critical` and `not-yet` clips, and `config.handover` words an inherited job.
- **Shift Call in a room** (`ShiftCallRoomView`, HazCom Spill Bay 1): the beats play in
  the seed's order, one at a time. Each starts from the layout beat `reset`, then
  `<beat>-setup`; WATCH logs `start` and runs the beat's clock, which plays
  `config.beats[].moments` (`{at, beat}`, ms after start, layout beats such as `s3-a`:
  the puddle reaches the drain). STOP (button or space bar) logs `stop`; without it the
  question comes up at `askAt`. The learner picks a choice (`{id, text}`), bets 1 to 3
  hats and makes the call; a right call plays `<beat>-done` (the drain gets its cover).
  Each beat has a `name` for the debrief, `scene`, `question` and `lesson` text.
  `config.voice` names Ray's clips as above.
- **Role-play episode** (`RolePlayView`, Construction Focus Four "Your Call: First
  Week" on the `edge-work` deck): a Shift Call with `"ordered": true` and a view with
  `config.mode: "roleplay"`. Built for learners who don't read well, so nothing has to
  be read. Each beat is spoken: the `speaker` (a `config.cast` member: `name`, `role`,
  `art` cut-out) says the `line` (`voice` clip), the camera goes to the layout beat
  `set`, and the choices come up as **photo cards** (`picture`, a 1 to 4 word `label`).
  The learner drags a card onto YOUR CALL (or taps it, then the tick). No hats: each
  answer logs a wager of 1. Then the speaker nods or shakes their head, the learner's
  own character can answer (`say`: `{who, voice, text}`), and Ray says a short "good
  call" or "not that one" (`config.voice.right` / `wrong`) and the beat's rule
  (`rule`: `{voice, text}`). The chosen card stays up with a big tick or cross and the
  choice's own `feedback` with its rule number. Beats off the learner's path are passed
  over (`ForgeGame.BeatLive`), as the rules skip them. Captions show every spoken line
  (C turns them off; `config.voiceText` holds the captions for Ray's fixed lines);
  the speaker button or R replays the line; 1-9 pick a card, Enter confirms.
  `config.voice` may also name `intro`, `pass`, `critical` and `not-yet`. Voice paths may
  name a folder under `Resources/ForgeAudio` (`RolePlay/fw-edge-foreman`).
  Construction layouts can add `shots` (camera stands with no button), `hidden`
  objects, `beats` that show and hide objects, move to a shot and play a `sfx` or
  `voice`, and `pictures` (photo cards and cut-outs from the art folder, which the view
  finds with `ForgeWorld.PictureNamed`). The cut-outs and cards are made from source
  images by `Tools~/construction3d/cut_roleplay.py`.

Coach Ray's lines for the rooms are in `Resources/ForgeAudio/Ray` (`ForgeGameAudio.Voice`).
The rooms are built from layout files in `Assets/ForgeGames/Hazcom3D/*.layout.json` by
**Soteria Forge > HazCom 3D > Build Rooms**, then **Bake Lighting**; the models are Poly
Haven CC0, fetched by `Tools~/hazcom3d/fetch_polyhaven.py` (git-ignored, ~90 MB) and
imported with glTFast. `Tools~/hazcom3d/preview/render.mjs` renders a layout with three.js
to check placement without Unity. **Build Games WebGL** adds every built room to the build;
a build without the room shows "coming" instead of the 3D screen. Preview in the Editor:
set **Preview Game** to `preview-storeroom`, `preview-gloves`, `preview-labels`, `preview-eyewash` or `preview-spillbay`.

Ids can't contain `:` because the log uses it to separate a verb from its arguments.

## Checking a game file

The validator rejects a file that can't be played fairly before any learner sees it.
For example, it rejects:

- a hunt with fewer tags than hazards, or with no hazards at all;
- a sort item or a call that points at a bin or socket that doesn't exist;
- a Shift Call beat whose right answer isn't one of its choices;
- a Procedure Bench whose `criticalCap` isn't below its pass mark, whose steps depend on
  each other in a loop, or whose inherited job couldn't have happened.

To check a file:

- **In the API:** files are checked when a lesson is seeded or uploaded (the same
  `validate_scenario` call the simulators use).
- **On your machine:** from `rust/`, run `cargo test -p forge-sim`. The golden runs in
  `rust/forge-sim/tests/games.rs` show a scored run for every rulebook.

## Rules version

These rulebooks are rules version 3. Procedure and deduction scenarios (formats 1 and 2) score exactly as before. The server records the rules version with every result, so
a run is always replayed under the rules it was played with.

The server accepts format 3 files once a new `forge_sim` wheel is released and pinned
in `backend/rust-wheels.lock` (see `rust/README.md`). Until then it answers that the
file's format isn't supported.
