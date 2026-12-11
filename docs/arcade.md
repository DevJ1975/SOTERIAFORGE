# The Forge Arcade

- **Status:** v1 · 2026-11-28 · drafted with Claude (Opus, with a design review by Fable)
- **Code:** `backend/apps/arcade`, `apps/learner/src/app/pages/arcade`,
  `games/forge-unity/Assets/Player` + `Packages/com.soteriaforge.core/Runtime/PlayerRun.cs`
- **Builds on:** [content-packs.md](./content-packs.md), [unity-cmi5-contract.md](./unity-cmi5-contract.md)

Every simulator lesson is an arcade cabinet with seasonal high-score boards, a daily
challenge, and a league between employers. It is built so that the fun parts never reward
the unsafe thing, and nobody is ranked who did not choose to be.

## Where cabinets come from

- **Content packs** (`import_content_pack`): every `procedure` and `arcade-quiz` lesson.
- **Seeded simulator courses** (`seed_forklift_demo --source <folder>`): a `unity` lesson
  that names a `key`, a forge-sim `scenario` file in the folder and an `arcade` category.
  The Coach Ray fire extinguisher course does this for its **Fire check**
  (`fire/pass-check`, from `PassTrainer/Forge` in DevJ1975/ForkliftSim). It is ranked only
  when the course.json carries an approved `review`, the same gate as a pack; until then it
  plays as practice.

## What counts

A run reaches a board only if **all** of these hold (`apps/arcade/scoring.py`):

1. The server replayed its action log with forge-sim (`standards.cmi5._judge`). The AU's
   own score is never used.
2. The lesson is a ranked game: a `procedure` from a pack whose review is **approved**.
   Arcade quizzes are always practice (their answer key is in the launch data).
3. The session's scenario has the same SHA-256 as the library's, so a tenant that edits
   its copy (an easier pass mark) plays unranked.
4. The run is plausible: the log is no longer than the session on the server's clock
   (5 s slack), the median gap between actions is at least 250 ms, and the scenario's
   `minDurationMs` is met. An implausible run is audited (`arcade.run.implausible`); the
   lesson result itself stands.
5. Not the library tenant.

## Ranking

- **Per game, per season** (calendar month, UTC): the best of a member's **first three
  ranked attempts**. Later runs are practice and are counted, not ranked. This stops the
  board becoming a wall of 100s by whoever grinds longest.
- **Order:** score, then fewer mistakes (deductions + out-of-order picks), then who got
  there first. **Never speed**; the player has no timer.
- **Season points:** the sum of a member's per-game bests (passed runs only) plus 20 per
  clean run (passed, no mistakes). Breadth across modules beats repeating one.
- **Daily challenge:** one ranked game a day, the same for everyone (rotates through the
  ranked games). Its seed is `HMAC(SECRET_KEY, day | game)`, so everyone faces the same
  hazard and nobody can work out tomorrow's. One ranked attempt; its own board; it does
  not change season standings.
- **League:** tenants ranked by average season points per participant, only tenants with
  at least **5** participants (so a small crew cannot be singled out), never the library.

## Privacy and consent

The rest of the platform ranks crews, never learners (`gamification/leaderboard.py`).
The arcade keeps that default and adds individual boards only on two opt-ins:

| Who          | Chooses                                                                            | Default |
| ------------ | ---------------------------------------------------------------------------------- | ------- |
| Tenant admin | `league` (take part), `individuals` (members may join boards), `showName`, `alias` | all off |
| Member       | a handle, and confirms they are 18 or over                                         | none    |

- Handles: 3–16 characters, no real name, email or employer name, no reserved or offensive
  words (`apps/arcade/handles.py`), unique across tenants. Superadmins can remove one
  (`DELETE /api/arcade/handles/<handle>`, audited).
- Leaving (`DELETE /api/arcade/me`) takes the member off every board at once;
  `?erase=1` deletes their arcade results too. A tenant turning `individuals` off hides
  all its members immediately.
- No endpoint maps a handle to a person, for anyone, including tenant admins: the arcade
  can't become a performance-monitoring tool. Boards return handles, scores and tenant
  labels only.
- Have counsel review before enabling public boards in a jurisdiction with works councils
  or specific employee-monitoring rules.

## Performance

Writes happen once per judged run, inside the statement transaction: one upsert of
`ArcadeBest`, and on an improvement one of `ArcadeStanding` plus an `F()` increment of
`LeagueStanding`. Nothing aggregates on read:

- Game boards: a partial index `(game, season, score desc, mistakes, achieved_at) WHERE
visible`; top ten is an index range scan. Standings likewise.
- "Where am I": one indexed `COUNT` of rows that beat you; below the top ten you see a
  band (top 10 / 25 / 50 %), not an exact place.
- Top lists are cached for 20 seconds per board.
- `tests/test_arcade.py` checks that a board read costs the same number of queries with 5
  players as with 15.

Every arcade table with a tenant column is under row-level security. Boards read across
tenants only in `boards.py`, inside `rls.bypass()`, read-only, selecting public columns.

## API

| Method and path                                                        | Who          |                                           |
| ---------------------------------------------------------------------- | ------------ | ----------------------------------------- |
| `GET /api/arcade/games`                                                | member       | cabinets, your lesson for each, your best |
| `GET /api/arcade/daily`                                                | member       | today's challenge and its board           |
| `GET /api/arcade/games/<key>/board?season=`                            | member       | top ten and your place                    |
| `GET /api/arcade/standings?season=`                                    | member       | season points                             |
| `GET /api/arcade/league?season=`                                       | member       | employers                                 |
| `GET/PUT/DELETE /api/arcade/me`                                        | member       | your handle                               |
| `GET/PUT /api/arcade/settings`                                         | tenant admin | what the tenant shows                     |
| `DELETE /api/arcade/handles/<handle>`                                  | superadmin   | moderation                                |
| `POST /api/standards/lessons/<id>/cmi5/launch` `{"challenge":"daily"}` | member       | play the daily challenge                  |

`season` is `current` (default), `daily`, or `YYYY-MM`. The cmi5 session status includes
`arcade` (ranked or practice, attempts left, points) for the debrief.

## Not done yet

- Admin app screen for `/api/arcade/settings` (the API and tests exist).
- The lesson debrief does not yet show the session's `arcade` block.
- Season archive page and arcade badges ("clean run", "first-try clean").
- Spanish strings in the packs (the format and player support locales today).
- A non-Unity alternative path for every simulator lesson, and an audited waiver
  (forklift plan §3.5).
- Statement intake still checks for duplicates one statement at a time; batch it before
  large cohorts (see `standards.cmi5.record`).
