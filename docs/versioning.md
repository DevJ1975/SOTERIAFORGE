# Versioning the sims and games

Every simulator and game has a version number, a changelog, shows its version to the learner, and tells
Forge which version was played. Forge stores that on each run, so an admin can see whether a learner
played an old build.

## The scheme

- **MAJOR.MINOR.PATCH** (semantic versioning), one number per product, in a plain `VERSION` file.
  - **PATCH** (1.4.0 → 1.4.1): a fix that changes nothing a learner or admin has to learn. A typo, a
    crash, a sound level, a visual polish.
  - **MINOR** (1.4.1 → 1.5.0): something new or different that works with what is already out. A new
    lesson, a new level, new art, a scoring tweak inside the same rules.
  - **MAJOR** (1.5.0 → 2.0.0): a change that breaks what is already out. New scoring rules that make old
    scores incomparable, a new launch contract, a lesson removed from a course.
- **Build number**: the git commit count when the build was made (`git rev-list --count HEAD`). Builds
  stamp it themselves; nobody types it. With the version it names the exact commit a build came from.
- **CHANGELOG.md** next to `VERSION`: newest first, one `## X.Y.Z (YYYY-MM-DD)` heading per release, plain
  bullets a trainer can read. Write the entry in the same commit as the bump.
- **Git tag** for each release that goes live: `<app>-vX.Y.Z` (e.g. `fire-trainer-v1.4.0`).

## What has a version

| Product                                                                                                        | App id (sent to Forge)                                                   | Repository   | `VERSION` + `CHANGELOG.md`                                     | Shown in game                                         |
| -------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------ | ------------ | -------------------------------------------------------------- | ----------------------------------------------------- |
| Forklift simulator (web, Forge lessons, arcade `forklift/m01..m15`)                                            | `forklift-sim` (its Forge code calls `ForgeVersion.Set("forklift-sim")`) | ForkliftSim  | repo root                                                      | Title screen, bottom corner                           |
| PASS fire extinguisher trainer (web, installable app, Quest 3, arcade `fire/pass-check`, `fire-vr/pass-check`) | `fire-trainer`                                                           | ForkliftSim  | `PassTrainer/`                                                 | Title menu; interactive lessons footer; app home page |
| Lockout / tagout drill                                                                                         | `lockout-drill`                                                          | SOTERIAFORGE | `games/forge-unity/`                                           | Corner label                                          |
| Forge Player (content-pack arcade cabinets)                                                                    | `forge-player`                                                           | SOTERIAFORGE | `games/forge-unity/`                                           | Start and results screens                             |
| Forge Manufacturing games (6 Unity templates, PR 103)                                                          | `forge-games`                                                            | SOTERIAFORGE | `games/forge-unity/`                                           | Results screen (once built)                           |
| Soteria Forge Core (Unity package all of the above use)                                                        | reported as `core`                                                       | SOTERIAFORGE | `package.json` + `Packages/com.soteriaforge.core/CHANGELOG.md` | n/a                                                   |

The game _content_ (scenarios, content packs, `*.game.json` rulebooks) is versioned separately by the
`version` / `rulesVersion` fields it already carries (`ArcadeGame.version`, forge-sim `rulesVersion`).
Changing a lesson's content does not need a new build, and a new build does not change the content.

## How a version reaches Forge

1. The build reads `VERSION` and writes it into the Player settings (Version), and the build number into
   the build (`Resources/forge-build.txt`, or Android `bundleVersionCode` for Quest).
2. At run time Soteria Forge Core (0.2.0+) adds to **every** xAPI statement:
   `context.extensions["https://soteriaforge.com/xapi/extensions/app-version"] = {app, version, build, core}`.
   The HTML interactive lessons send the same extension.
3. The server copies the first value it sees onto the cmi5 session (`AuSession.app_id`, `app_version`,
   `app_build`; a build can't change mid-run) and onto the arcade best score (`ArcadeBest.app_version`).
   The statement keeps the extension, so a tenant's own LRS receives it too.
4. Where it shows up: the session status (`GET /api/standards/cmi5/sessions/{id}` → `app`), and the
   client report's simulator table ("Game versions": runs per version). Builds older than this report no
   version; those runs show as "unknown".

## Releasing a new version (checklist)

1. Decide PATCH, MINOR or MAJOR (above).
2. Edit `VERSION` (one line, e.g. `1.4.1`).
3. Add the changelog entry at the top of `CHANGELOG.md`: `## 1.4.1 (2026-12-12)` and what changed, in words
   a trainer understands.
4. Commit both together: `git commit -m "fire-trainer 1.4.1: <what changed>"`.
5. Build as usual (each build stamps the version and build number itself):

   - Forklift sim: Unity menu, or `-executeMethod BuildTools.BuildForgeWebGL` (WarehouseBuilder reads `VERSION`).
   - Fire trainer: `-executeMethod BuildTools.BuildWebGL` (web) or PassTrainer > Quest > 2. Build (Quest).
   - forge-unity: `-executeMethod SoteriaForge.EditorTools.ForgeBuild.BuildWebGL` / `BuildPlayerWebGL`.

   Each build script moves `VERSION` aside while Unity compiles (macOS matches it to the C++ `<version>`
   header) and puts it back after; if a build crashes, rename `VERSION.build-hold` back to `VERSION`.

6. Check the version on the title screen of the new build before publishing it.
7. Publish the build, then tag the commit: `git tag fire-trainer-v1.4.1 && git push origin fire-trainer-v1.4.1`.
8. Changed Soteria Forge Core itself? Bump `package.json` **and** `ForgeVersion.CoreVersion`, add an entry to
   its CHANGELOG, then rebuild the games that use it (their own PATCH bump: "uses Core 0.2.1").

Unity builds run on Jay's Mac (Unity 6000.6.10f1); the cloud cannot build them.
