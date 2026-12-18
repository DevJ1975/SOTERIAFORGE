# forge-sim: simulator rules in Rust

Deterministic rules and scoring for Soteria Forge simulators, shared by the game and
the server. The game sends the server its **action log**, never a score; Django replays
the log with this same code and records the score it computes. See
[docs/unity-games-plan.md](../docs/unity-games-plan.md), Phase 4.

| Crate           | What it is                                   | Used by                     |
| --------------- | -------------------------------------------- | --------------------------- |
| `forge-sim`     | The rules. Pure Rust, no I/O.                | The two crates below        |
| `forge-sim-ffi` | C ABI (`forge_sim_replay`, `forge_sim_free`) | Unity, through P/Invoke     |
| `forge-sim-py`  | Python module `forge_sim` (PyO3)             | Django, `apps/games/sim.py` |

## forge-deck: course builder slide rules

The format of a course builder slide deck (a `slides` lesson), its limits, and the
publish checklist. The editor runs it as WebAssembly while the author works; Django
runs the same code before it stores a draft (`normalize`) and before it publishes
(`check`), so the two can never disagree. Video links must be Vimeo (YouTube plays,
with a warning); pictures are `asset:<uuid>` references. Each slide can have a
transition (`fade`, `slide`, `zoom`, `wipe`) and a background (a `#RRGGBB` colour or
a picture, dimmed by default). Narration voices come from the catalog in
`forge-deck/src/voices.rs` (Kokoro built-in voices, or `eleven:<id>` for a tenant's
own ElevenLabs voice). The checklist includes an American English spell check
(SCOWL dictionary in `forge-deck/dict/`, see its licence file; `spellbook`, MPL-2.0)
that knows common safety terms and accepts a tenant's own words. Any change to the JSON
format bumps `FORMAT_VERSION`.

It also grades activities (the card games in `Game.config`): `grade_activity` scores
what a learner did (where each card went, each OK/Defect verdict and the final decision,
the scenario choices) and applies the activity's optional `passMark`; `learner_activity`
takes the answer key out of sort boards and inspections before a learner gets them.
Django grades with it (`apps/games/activity.py`, `POST /api/lessons/{id}/activity`), so
the browser never sends a score. The editor preview's TypeScript copy
(`libs/games/src/lib/activity-grade.ts`) runs the same cases as the Rust tests, from
`forge-deck/tests/fixtures/activity-grading.json`.

And it grades quizzes (`assessments.Quiz`: mcq, multi-select, true/false, ordering,
matching, fill-in): `grade_quiz` scores an attempt against the pass threshold and
`quiz_answer_correct` marks one knowledge-check answer. Django grades with it
(`apps/assessments/grading.py`), falling back to a Python copy while the API image is on
a wheel without `grade_quiz`. The apps can call the same code as WebAssembly
(`gradeQuiz`, `quizAnswerCorrect`), and `libs/shared/src/lib/util/quiz-grading.ts` is the
TypeScript copy. All three run `forge-deck/tests/fixtures/quiz-grading.json`. Scores
round exact halves up (23 of 40 points is 58%).

| Crate             | What it is                                   | Used by                        |
| ----------------- | -------------------------------------------- | ------------------------------ |
| `forge-deck`      | Deck format, validation, checklist, stats    | The two crates below           |
| `forge-deck-py`   | Python module `forge_deck` (PyO3)            | Django, `apps/builder/deck.py` |
| `forge-deck-wasm` | `normalize`, `check`, `stats` (wasm-bindgen) | The course builder editor      |

Build the Python module for local tests:
`uvx maturin build --release -m forge-deck-py/Cargo.toml -i ../backend/.venv/bin/python`
then `uv pip install` the wheel. Without it the builder API answers 503 and its tests
are skipped. Like `forge_sim`, it is not in the API image yet.

**Forge Immersive lessons (format 2)** live in `forge-deck/src/immersive`: scenes,
beats, scene kits, hunts/sequences/inspections/votes, the edit ops and the beat plan.
See `docs/forge-immersive.md`; tests in `forge-deck/tests/immersive.rs`.
`forge-native` exposes it (and `forge-sync`) to Swift and Kotlin with UniFFI for the Forge
Immersive apps: `scripts/build-apple-xcframework.sh` builds it on a Mac (`apple/README.md`),
and the Android build (`android/README.md`) builds it with Gradle and cargo-ndk.

## forge-live: the live classroom's rules

`forge-live` holds the rules of Forge's own live classroom
([docs/forge-live-classroom.md](../docs/forge-live-classroom.md)): which media sources
a person may publish (class policy, role, per-person override, "hands only"), how
breakout rooms are filled (by crew or random, lone crew members merged, 21-person cap,
deterministic per seed), and the suggested result at trainer sign-off (present 80% and
answered half the activities by default, thresholds round up). Pure, no I/O; tests in
`forge-live/tests/live.rs`. Until the Python binding ships (following the `forge-sync`
pattern), Django keeps a small mirror of the media rule in `backend/apps/engage/room.py`;
both sides run the shared case table `forge-live/tests/vectors/policy.json`, so a rule
change that updates one side and not the other fails a test.

## forge-sync: the offline queue's rules

One crate for the learner app's offline queue, used on the device and on the server:

| Crate             | What                                                   | Used by                                     |
| ----------------- | ------------------------------------------------------ | ------------------------------------------- |
| `forge-sync`      | Item format, checks, dedupe, merge, sealing (AES-GCM)  | The two crates below                        |
| `forge-sync-py`   | Python module `forge_sync`: `plan_batch`, `merge`      | `POST /api/sync/batch` (`learning/sync.py`) |
| `forge-sync-wasm` | `seal`, `open`, `compact`, `retryDelayMs`, `planBatch` | `SyncQueue` in the learner app              |

- Every item has a UUID; the server keeps a `SyncReceipt` per (learner, id), so a
  resend is answered `duplicate` and never applied twice.
- Merge keeps the furthest progress, the earliest completion and the latest bookmark,
  in any order and any number of times (tested in `forge-sync/tests/sync.rs`).
- Items are sealed on the device with a 32-byte key (Keychain on iPhone / iPad), the
  learner's uid bound in, so another learner on a shared iPad can't open them.

Rebuild the app's copy after a change: `scripts/build-forge-sync-wasm.sh` (needs the
`wasm32-unknown-unknown` target and `wasm-bindgen-cli` 0.2.130). Without the Python
wheel the endpoint answers 503 and the app keeps its queue.

## forge-report: reports and certificates

Renders the client compliance & competency report (PDF and PowerPoint) and Certificates
of Completion (PDF). Django works out the numbers and all the wording
(`backend/apps/reports/client_export.py` `spec()`, `certificates.py`) and sends a JSON spec;
this crate only lays it out. No I/O; the tenant logo arrives as PNG bytes Django already
fetched and checked (`apps/reports/logo.py`).

| Crate             | What it is                                     | Used by                 |
| ----------------- | ---------------------------------------------- | ----------------------- |
| `forge-report`    | PDF (pdf-writer, standard fonts) and .pptx     | The crate below         |
| `forge-report-py` | Python module `forge_report` (PyO3, GIL freed) | Django, `apps/reports/` |

- PDFs use the 14 standard PDF fonts (Helvetica, Times) with WinAnsi encoding, like the
  reportlab version; characters outside Latin-1 print as `?`. Widths in `src/metrics.rs`
  come from the Adobe AFM files.
- The deck is written as Office Open XML directly. Charts are native and editable: each
  embeds its data as an .xlsx. Theme, master and blank layout (`forge-report/ooxml/`)
  are python-pptx's default template (MIT).
- If the wheel isn't installed, or a render fails, Django falls back to reportlab and
  python-pptx, so nothing breaks before a release ships.

Speed, end to end from Django (spec and JSON included), on a synthetic tenant:

| Output            | Size            | Python | Rust   |
| ----------------- | --------------- | ------ | ------ |
| Report PDF        | 500 learners    | 784 ms | 15 ms  |
| Report PDF        | 10,000 learners | 10.5 s | 140 ms |
| Report PowerPoint | 500 learners    | 310 ms | 13 ms  |
| Certificates PDF  | 1,000 pages     | 1.1 s  | 41 ms  |

Build it for local tests the same way as `forge_deck`:
`uvx maturin build --release -m forge-report-py/Cargo.toml -i ../backend/.venv/bin/python`.

## forge-matrix: training matrix rules

The daily `run_training_matrix` job's decisions: when position training unlocks and is
due, its state (`not_started` ... `overdue`, `expiring`, `expired`), certification expiry
(`add_months`, clamped to month end), the reminder due today (7 and 1 days before by
default, overdue weekly, refresher once per retake, expiring and expired) and who gets
it (`notify_route`, supervisor copied once overdue). Pure functions over plain values;
Django loads the rows and acts on the answers. Dates are Python `date.toordinal()`
integers, so no date library is needed.

| Crate             | What it is                          | Used by                           |
| ----------------- | ----------------------------------- | --------------------------------- |
| `forge-matrix`    | The rules. Pure Rust, no I/O.       | The crate below                   |
| `forge-matrix-py` | Python module `forge_matrix` (PyO3) | Django, `apps/workforce/rules.py` |

`rules.py` keeps a Python copy of every rule and uses it when the wheel isn't installed
(`FORGE_MATRIX_ENGINE=auto|rust|python`). A change to a rule changes both, and
`backend/tests/test_matrix_rules.py` fails until they agree.

## forge-package: SCORM package import

Uploaded SCORM ZIPs are opened here instead of in Python's `zipfile` + `defusedxml`.

| Crate              | What it is                                         | Used by                              |
| ------------------ | -------------------------------------------------- | ------------------------------------ |
| `forge-package`    | ZIP limits, path checks, manifest rules            | The crate below                      |
| `forge-package-py` | Python module `forge_package` (PyO3, releases GIL) | `backend/apps/standards/packages.py` |

- Limits come from the central directory before anything is inflated: 50 MB upload,
  2,000 entries, 200 MB expanded, 25 MB per file, 200:1 compression ratio, 1 MB
  manifest. Each entry is then inflated through a reader capped at its declared size,
  so a header that lies is refused rather than trusted. Only stored and deflated
  entries; encrypted entries and symbolic links are refused.
- Paths: relative, `/`-separated, no empty, `.` or `..` parts, no `\`, `:`, NUL, or
  `%XX` escapes. `extract` writes with `create_new` under a fresh directory and never
  follows or makes links.
- `imsmanifest.xml` is parsed with `roxmltree`: any `<!ENTITY` is refused (as
  defusedxml does), at most 200,000 nodes, UTF-8 / UTF-16 / ISO-8859-1. Then the
  import rules: SCORM 1.2 or single-SCO 2004, one item pointing at the one SCO, no
  sequencing, no dependencies, no `xml:base`, a local launch file that exists.
- A 30-second budget covers the whole package. Messages match the Python importer word
  for word; `backend/tests/test_package_import.py` runs 48 packages through both and
  fails if they disagree. Without the wheel, Python does the work in a
  resource-limited child process, as before.

## forge-media: upload checks and media processing

Heavy media work, kept off Django's request path where it can be.

| Crate            | What it is                                       | Used by                                     |
| ---------------- | ------------------------------------------------ | ------------------------------------------- |
| `forge-media`    | Type sniffing, pictures, video plans and ffmpeg  | The crate below                             |
| `forge-media-py` | Python module `forge_media` (PyO3, releases GIL) | `backend/apps/assets/media.py`, `worker.py` |

- **Every upload** is judged by its bytes (`check_upload`), not its name or the
  browser's type. HTML, SVG, XML, scripts and programs are refused however they are
  named; a PNG named `.jpg` is stored as PNG; text that claims to be a PDF is refused;
  iPhone HEIC photos get a "save it as a JPEG" message.
- **Pictures** are processed during the upload: decoded with pixel and memory limits
  (decompression bombs are refused from the header), turned upright from the camera's
  orientation tag, shrunk to 1920 px, re-encoded (JPEG, or PNG when see-through), which
  drops camera metadata such as GPS position, plus a 480 px thumbnail. Animated GIFs are
  kept as they are (thumbnail only). `avatar` makes a 512 px square profile photo.
- **Videos** are stored as uploaded and queued. `manage.py process_media` (a cron job,
  like `process_scorm`) converts them: a video that is already H.264 / AAC MP4 at 720p
  or less is only remuxed (cheap); anything else is encoded with libx264 `veryfast`,
  CRF 23, at most 1280 x 720 (720 x 1280 for portrait), AAC 128k, metadata dropped,
  `+faststart`. Then a poster frame and thumbnail. The encoding is ffmpeg's, on the CPU
  (Railway has no GPU); Rust decides the plan and runs ffmpeg with the demuxer forced
  from the sniffed type, `-protocol_whitelist file`, and a time limit. Videos over 15
  minutes are refused (they belong on Vimeo). The original plays until the new file is
  ready.

Without the wheel, uploads fall back to the old declared-type check and nothing is
processed, so nothing breaks while a release is pending. Settings:
`FORGE_MEDIA_FFMPEG`, `FORGE_MEDIA_FFPROBE`, `FORGE_MEDIA_MAX_VIDEO_SECONDS` (900),
`FORGE_MEDIA_VIDEO_TIMEOUT` (1800), `FORGE_MEDIA_THREADS` (0, ffmpeg decides).

## What it does today

Rules version 2. Two scenario formats:

- **Format 1, procedure.** Steps have points and prerequisites; a step done before its
  prerequisites earns nothing and costs a penalty. The sample scenario in
  `forge-sim/tests/replay.rs` is a lockout/tagout procedure and is an illustration, not
  reviewed safety content. Format 1 replays exactly as it did under rules version 1.
- **Format 2, deductions**, for continuous simulators such as the forklift sim. Steps
  are milestones the run must reach (they may be worth 0). `deductions` are mistakes the
  log may report: each costs its points every time, and the score is 100 less them. A
  `critical` deduction fails the run; so do `maxDeductions` strikes (deductions that cost
  points and are not critical) and a log shorter than `minDurationMs`. Tests:
  `forge-sim/tests/deductions.rs`.

In both, the launch seed picks one of the scenario's faults, which makes extra steps
required for that run. Format 2 faults may carry a `weight`; with every weight 1 the pick
is the same draw as format 1.

The replay checks what the log claims. It can't see what the log leaves out: a client
that omits a mistake is scored as if it hadn't happened. For a driving simulator,
the practical evaluation on the real truck is the gate, not this score.

## Work on it

```sh
cd rust
cargo test                                 # rules, C ABI
cargo clippy --all-targets -- -D warnings
cargo fmt --check
```

Build the Python module into the backend's environment, then run the Django tests:

```sh
cd rust
uvx maturin build --release -m forge-sim-py/Cargo.toml -i ../backend/.venv/bin/python
cd ../backend
uv pip install --force-reinstall ../rust/target/wheels/forge_sim-*.whl
uv run pytest tests/test_sim.py
```

`uv run` keeps the module installed; **`uv sync` removes it** (it isn't in
`pyproject.toml` yet), so rebuild after a sync. Without it `tests/test_sim.py` is
skipped and `apps.games.sim` answers 503.

## Rules for changing the rules

A replay must give the same answer on a phone, in a browser and on the server.

- No I/O, clock, threads or global state in `forge-sim`.
- Integers only for anything that reaches the score. No floats.
- Randomness only from `forge_sim::Rng`, seeded by the launch. Its output is pinned by
  a test; changing it breaks every recorded log.
- Any change that could alter an outcome bumps `RULES_VERSION`. A log is replayed with
  the version it was recorded under.

## Not done yet

- **Not played end to end.** The cmi5 statements endpoint replays the action log of a
  lesson with a scenario attached (docs/unity-cmi5-contract.md, section 5) and the
  Unity package sends it, but no WebGL build has been run against such a lesson yet.
- **Not in the API image.** CI builds the Linux wheel on every run and the backend job
  tests against it. Pushing a tag `forge-sim-v<version>` (matching `rust/Cargo.toml`)
  publishes the wheel and its SHA-256 as a GitHub release. Still to do after the first
  release: superseded. The API image now installs the wheels pinned in
  `backend/rust-wheels.lock` (see "Shipping the wheels" below).
- **Unity builds.** The C ABI is tested from Rust only. Building it for iOS
  (`aarch64-apple-ios`, static), Android (`aarch64-linux-android`) and WebGL is the
  Phase 0 spike.
- **Old rules versions.** Only the current `RULES_VERSION` can be replayed.

## Shipping the wheels

The API image installs `forge_sim`, `forge_deck`, `forge_report`, `forge_matrix`, `forge_media` and `forge_sync` from a GitHub release, pinned by
SHA-256 in `backend/rust-wheels.lock` (`backend/install_rust_wheels.py`). To ship a
change to any of them: bump `version` in `rust/Cargo.toml`, merge, then create a
release with the tag `rust-wheels-v<version>` on GitHub's Releases page (or push the
tag). The `rust wheels release` workflow attaches the wheels and `SHA256SUMS`; copy
those lines into the lock in a pull request.
