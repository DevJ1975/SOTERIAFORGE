# Changelog: forge-unity

The Soteria Forge Unity project. It makes two builds, and both carry this project's version:

| Build                                             | App id (sent to Forge) | Entry point                   |
| ------------------------------------------------- | ---------------------- | ----------------------------- |
| Lockout / tagout drill (pipeline test)            | `lockout-drill`        | `ForgeBuild.BuildWebGL`       |
| Forge Player (arcade cabinets from content packs) | `forge-player`         | `ForgeBuild.BuildPlayerWebGL` |

Versions are MAJOR.MINOR.PATCH in the `VERSION` file next to `Assets`. The build number is the git commit count,
stamped by the build. How to release a new version: [docs/versioning.md](../../docs/versioning.md). The Core
package has its own changelog: [Packages/com.soteriaforge.core/CHANGELOG.md](Packages/com.soteriaforge.core/CHANGELOG.md).

Versions before 0.5.0 were numbered afterwards from the git history; builds made then reported no version.

## 0.5.0 (2026-12-11)

- Version numbers: each build reads `VERSION`, stamps its app id and build number, and sends
  `{app, version, build}` with every statement, so Forge records which version a learner played.
- The Forge Player shows "Forge Player v0.5.0 (build)" on its start and results screens; the drill shows it in
  the corner.
- Forge games kit (PR 103): reports itself as `forge-games`; `ForgeGameSession.VersionLabel` is ready for the
  results screen.
- Uses Soteria Forge Core 0.2.0.

## 0.4.0 (2026-11-28)

- Forge Player: one WebGL build (ForgePlayer scene) plays every content-pack lesson and arcade cabinet from the
  lesson's launch data, so a new module needs no new build. Attract screen, streaks, daily challenge, results.

## 0.3.0 (2026-11-27)

- Try again in place: the build accepts `forge:relaunch` from the lesson page and starts a new session without
  downloading the game again.
- A closing page still delivers its last statements (and `terminated`) with fetch keepalive.

## 0.2.0 (2026-11-21)

- Simulator lessons: the drill sends its action log with `passed` / `failed`, and the server replays it to
  score the run (`lockout-drill.scenario.json`).

## 0.1.0 (2026-11-20)

- First version: the Unity project (Unity 6000.6.10f1, URP), the Soteria Forge Core package and a lockout /
  tagout ordering drill that tests the cmi5 pipeline end to end.
