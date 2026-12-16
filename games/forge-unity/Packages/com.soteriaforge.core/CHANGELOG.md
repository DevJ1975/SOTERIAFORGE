# Changelog: Soteria Forge Core (com.soteriaforge.core)

The package every Forge Unity build uses to talk to its lesson (forge-unity, the PASS fire trainer, the forklift
sim). Its version is in `package.json` and `ForgeVersion.CoreVersion`; change both together. Builds report it as
`core` next to their own version.

## 0.2.0 (2026-12-11)
- `ForgeVersion`: the game's id, version and build number (from the Player settings, or `ForgeVersion.Set`),
  and `ForgeVersion.Label` ("v1.4.0 (212)") for title and results screens.
- Every statement carries `context.extensions["https://soteriaforge.com/xapi/extensions/app-version"]` =
  `{app, version, build, core}`. Forge stores it on the session and the arcade best score.
- `ForgeVersionLabel`: drop it in a scene for a small version label in a corner (IMGUI, no UI package needed).

## 0.1.0 (2026-11-20 to 2026-11-28)
- 2026-11-20: cmi5 launch, fetch token exchange, xAPI statements in order with retry and backoff, preview mode.
- 2026-11-21: action log with `Passed` / `Failed` for server-replayed simulator lessons; launch parameters.
- 2026-11-27: relaunch in place (`forge:ready` / `forge:relaunch`); undelivered statements sent with fetch
  keepalive when the page closes.
- 2026-11-28: `PlayerRun` for the data-driven Forge Player.
