# Soteria Forge Core

Connects a Unity build to a Soteria Forge lesson. The contract is
`docs/unity-cmi5-contract.md`: launch parameters in, xAPI statements out.

## Use

1. Add a `ForgeLesson` component to one GameObject in the first scene.
2. Report what the learner does:

```csharp
var lesson = ForgeLesson.Current;
lesson.Record("isolated-energy", "isolated energy");   // in-game event
lesson.Completed();                                    // experienced the content
lesson.Passed(0.9f);                                   // or lesson.Failed(0.4f)
await lesson.EndAsync();                               // sends `terminated`
```

`ForgeLesson` reads the launch from the page URL (WebGL). Without launch
parameters, as in the Editor, it runs in preview mode: calls are logged and
nothing is sent.

## Simulator lessons

A lesson with a scenario attached is scored by the server, not by the build. Report
every step the learner performs, right or wrong; the log is sent with the verdict and
the server replays it with the same rules (`rust/forge-sim`):

```csharp
lesson.Perform("isolate");        // a step id from the scenario
lesson.Passed(0.8f);              // the score here is only this build's estimate
```

`lesson.LaunchParameters` is JSON text with the `scenario`, the run's `seed` (a
decimal string) and the `rulesVersion`; it is empty for a lesson with no scenario.
For these lessons `Completed` alone completes nothing: only a pass the server
replayed does. A statement is limited to 64 KB, about 1,500 logged steps.

## Rules the server enforces (mirrored here so a game cannot trip them)

- `Completed` once per session; one of `Passed` / `Failed` per session.
- Nothing is accepted after `EndAsync`.
- The lesson completes on `Completed` or `Passed`. `Failed` alone does not.
- Scores are scaled, -1 to 1.

## Delivery

Statements are sent one at a time, in order. A network failure or a 5xx is
retried with backoff; a 4xx other than 401/403 drops that statement and logs why;
401/403 means the launch has ended and the learner must reopen the lesson.
The queue is in memory. In a WebGL build the page also holds the statements not yet
delivered, plus `terminated`, and sends them in one `fetch` with `keepalive` when the
page closes (`Plugins/WebGL/ForgeLesson.jslib`). The browser finishes that request after
the page is gone. `terminated` keeps one id, so if both copies arrive the server keeps
one. A batch over 60 KB (a very long action log) isn't sent that way. Nothing can be
sent by a later launch: the token is one-time, and a new launch revokes the session.

## Relaunch in place

A WebGL build tells its host it can start a new attempt without reloading
(`{type: 'forge:ready', payload: {relaunch: true}}`). The learner app's launcher then
posts a fresh launch of the same lesson as `{type: 'forge:relaunch', url}`. `ForgeLesson`
accepts it only from the parent window, and only for the same page and `run`. It starts
a new session and raises `Relaunched`, where the game resets its run.

## Version numbers

Every statement carries the build's id and version in
`context.extensions["https://soteriaforge.com/xapi/extensions/app-version"]`:
`{ "app": "fire-trainer", "version": "1.4.0", "build": "212", "core": "0.2.0" }`. Forge keeps it on
the cmi5 session and the arcade best score. `ForgeVersion` reads the Player settings (Product Name,
Version) and `Resources/forge-build.txt` / `forge-app.txt` when the build script writes them; call
`ForgeVersion.Set("my-game")` to name the game yourself, and show `ForgeVersion.Label` on the title
or results screen (or add a `ForgeVersionLabel`). How to release a version: `docs/versioning.md`.
