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
