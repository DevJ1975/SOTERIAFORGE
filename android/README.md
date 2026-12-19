# Forge Immersive for Android

The learner app for Android phones, tablets, foldables (Galaxy Z Fold and Flip),
Samsung DeX and Chromebooks. Same app id and name as the iPhone/iPad app:
`com.soteriaforge.learner`, "Forge Immersive". Plan and phases:
[Android plan](https://claude.ai/artifact/9FVTMSXnKDBDfYsdTmc8wq).

It is native Kotlin with Jetpack Compose. The lesson engine, grading and offline
sync rules are the same Rust code the web and Apple apps use (`rust/forge-native`),
called through generated Kotlin bindings, so a lesson behaves the same everywhere.

## What is where

| Folder           | What it is                                                                                               | Needs the Android SDK? |
| ---------------- | -------------------------------------------------------------------------------------------------------- | ---------------------- |
| `forgekit/core`  | Kotlin wrapper over the Rust core: lesson format, learner copies, practice grading, sealed offline queue | No                     |
| `forgekit/api`   | HTTP client for the Forge API: tenant header, tokens, one refresh on 401, friendly errors                | No                     |
| `forgekit/auth`  | Every sign-in path (password, authenticator code, email code, tablet PIN) and the encrypted token store  | No                     |
| `forgekit/learn` | Courses, lessons, quizzes, card games, SCORM/cmi5, offline outbox, progress, arcade, pictures, versions  | No                     |
| `forgekit/live`  | Live classes: join, the class state and event stream, answers, Hazard Board, crew games, video rules     | No                     |
| `forgekit/brand` | Brand colors and sizes, the same tokens as `libs/ui/.../tokens.css` (a test checks they match)           | No                     |
| `app`            | The Android app: Compose screens, Keystore key, manifest                                                 | Yes                    |

The `forgekit` modules mirror `apple/ForgeKit` file for file where they can, so a
fix in one is easy to carry to the other.

## Why these choices

- **Android 10 (API 29) and newer.** That covers nearly every phone in use and the
  rugged devices (Zebra, Samsung XCover) sold in the last five years.
- **Targets API 36.** Google Play has required it for new apps and updates since
  31 August 2026. Lint fails the build if this falls behind.
- **One adaptive app.** Layouts follow the window size, not the device type, so a
  Fold opening or a DeX window resizing just works (Android 16 ignores portrait
  locks on large screens anyway).
- **Dynamic (wallpaper) color is off.** Training should look like the learner's
  company on every phone, like the web app.
- **Tokens sealed with the Android Keystore,** never in plain preferences, and never
  in a backup (the key can't leave the phone, so a restored copy would be useless).

## Building

Plain-Kotlin modules only (no Android SDK; Rust and Java 17+ needed). This is what
most changes to sign-in, the API client or lesson rules need:

```sh
cd android
./gradlew -Pforge.jvmOnly=true test
```

The whole app (one-time setup first):

```sh
rustup target add aarch64-linux-android armv7-linux-androideabi x86_64-linux-android
cargo install cargo-ndk
# Android Studio (or sdkmanager): SDK Platform 37.0 (`platforms;android-37.0`), Build-Tools 36, NDK 28.2
export ANDROID_NDK_HOME="$ANDROID_HOME/ndk/28.2.13676358"

cd android
./gradlew :app:assembleDebug :app:testDebugUnitTest :app:lintDebug
./gradlew :app:installDebug          # onto a plugged-in phone or a running emulator
```

`assembleDebug` builds the Rust core for each phone CPU first (the `buildRustAndroid`
task, into `app/src/main/jniLibs`, which git ignores).

Point a debug build at another server with `-Pforge.api=https://api-staging.example`.

## Server settings the app needs

Set these in the server's `deploy/vps/.env` (with `deploy/vps/set-secret.sh`), then
redeploy. None are secret; until they are set the app still works, minus passkeys.

| Variable                        | What it does                                                                                                                                                                                                                                                                                                  |
| ------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `FORGE_ANDROID_CERT_SHA256`     | The app's signing certificate fingerprints as Play Console shows them (App integrity), `AA:BB:..`, comma separated: the Play app-signing key, plus the upload or debug key for test builds. The storefront serves them in `/.well-known/assetlinks.json` and the API accepts passkey answers signed for them. |
| `FORGE_ANDROID_LATEST_VERSION`  | The newest `versionName` on Google Play. Older apps show an "update available" card.                                                                                                                                                                                                                          |
| `FORGE_ANDROID_MINIMUM_VERSION` | Only when old apps must stop (an API change they can't handle): they show "Please update Forge" and nothing else.                                                                                                                                                                                             |
| `FORGE_ANDROID_UPDATE_NOTE`     | Optional one line under the update card.                                                                                                                                                                                                                                                                      |

Notifications also need `FCM_SERVICE_ACCOUNT` (a secret) on the server and four
Firebase values when building the app; both are in
[docs/android-push.md](../docs/android-push.md).

Google reads `assetlinks.json` from the passkey domain itself (`soteriaforge.online`),
with no redirect, just like Apple's file.

### Company devices (Android Enterprise)

A device manager (Intune, Workspace ONE, Google Endpoint Management) can push two
settings, the same keys as the iPhone app:

- `forgeTenantNumber`: the organization's 6-digit Tenant ID. The tablet becomes that
  organization's shared tablet (username + PIN) with nobody typing anything.
- `forgeAPI`: a private deployment's API address (https only).
- `forgeKiosk` (Android only): keep Forge on screen (lock task mode). The device
  manager must also allow the app in its kiosk settings; see `Kiosk.kt` and
  [docs/android-emm.md](../docs/android-emm.md).

## Lessons and offline (how it works)

Every lesson type opens in the app. The lesson page (`ui/LessonScreen.kt`) draws what
`LessonSession` (in `forgekit/learn`, unit tested) decides:

| Lesson type             | Shown with                                    | Finishes when                    |
| ----------------------- | --------------------------------------------- | -------------------------------- |
| Slides (format 1)       | `SlideDeckView`: narration, clips, questions  | "I've finished the slides"       |
| Video                   | Media3 (uploaded) or the Vimeo/YouTube player | Played to the end, or the button |
| Quiz                    | `QuizView`, check or graded mode              | The server says so               |
| Game                    | `CardGameView`, the five card games           | The server grades the run        |
| SCORM, cmi5, Unity      | `PackagePlayer`, full-screen WebView          | The content reports it           |
| Immersive (format 2)    | Not yet: opens on the website                 | -                                |
| Floor check (`signoff`) | A note: the supervisor signs it off           | The supervisor signs             |

Answer keys never reach the phone, so anything graded needs a connection.

**Save for offline.** A course whose author allows it shows "Save for offline" on its
outline. That keeps the outline, each slide deck with its pictures, narration and
clips, and uploaded videos (Vimeo/YouTube can't be kept) under the app's
`noBackupFilesDir/forge-offline/<organization>/`. Course content is shared by everyone
in the organization on that device; each person's course list and outbox are their own.

**The outbox.** A lesson finished with no signal is queued for that person and sent
the next time the app comes to the front, at their next sign-in, or just before they
sign out. A completion the server refuses for good (for example the lesson was removed)
is dropped; anything else waits. On a shared tablet, signing out forgets that person's
course list but keeps their unsent completions until they sign in again.

## Progress, arcade and profile pictures (how it works)

| Screen      | File                   | Server endpoints                                                                      |
| ----------- | ---------------------- | ------------------------------------------------------------------------------------- |
| My progress | `ui/ProgressScreen.kt` | `me/progress`, `leaderboard/crews`, `me/badges`, `reports/certificates/<enrollment>`  |
| Arcade      | `ui/ArcadeScreen.kt`   | `arcade/games`, `arcade/daily`, `arcade/standings`, `arcade/me` (GET, PUT, DELETE)    |
| Account     | `ui/AvatarViews.kt`    | `me/avatar` (PUT a preset, DELETE for initials), `me/avatar/photo` (multipart upload) |
| Course page | `ui/WhatsNew.kt`       | `version`, `changelog` and `enrollment.completedVersion` on `courses/<id>`            |

Each screen is split in two: `ProgressScreen` / `ArcadeScreen` load the data and handle
taps, and `ProgressContent` / `ArcadeContent` only draw what they are given. The screen
tests draw the content half with fixed data, so they need no server.

**Sharing files.** Certificates and badge credential files are written to
`cache/shared/` and handed to other apps through the FileProvider declared in the
manifest (`res/xml/shared_files.xml` exposes that one folder only). `ui/Sharing.kt` does
the writing and clears the folder at sign-out.

**Preset pictures.** The 18 presets ship as `res/drawable-nodpi/avatar_<slug>.webp`
and are looked up by name from the member's `preset:<slug>` value, so
`res/raw/keep.xml` stops release builds from stripping them. When the artwork changes,
run `node scripts/avatars/generate-avatars.mjs` and then
`node scripts/avatars/android-avatars.mjs` (needs the repo's Playwright and
ImageMagick). A new preset also needs adding to `AvatarPreset.all` in
`forgekit/learn/.../Avatars.kt`; a test fails if a preset has no picture.

**Course versions.** `CourseVersions` (in `forgekit/learn`) holds the same rules as the
web's `sf-course-changelog` component: newest notes for most learners, every release
since theirs for someone who finished an older version, and nothing for courses built
in the admin app. See `docs/course-versioning.md` for how versions are set.

## Live classes (how it works)

A class is run from the trainer's Mac or the web; the phone follows it.

| Piece                    | File                                                           | Server endpoints (under `engage/`)                                                     |
| ------------------------ | -------------------------------------------------------------- | -------------------------------------------------------------------------------------- |
| Join by code, QR or link | `ui/LiveClassScreen.kt`, `AppViewModel.joinClass`              | `join`                                                                                 |
| Following the class      | `forgekit/live/.../LiveSession.kt`                             | `sessions/<id>/state`, `/lesson`, `/events-ticket` then the event stream, `/heartbeat` |
| Answers                  | `ui/LiveAnswers.kt`                                            | `sessions/<id>/answers`, `/board/answer`, `/game/move`, `/hand`                        |
| Stage drawing            | `ui/StageView.kt` (kits from `rust/forge-deck/tests/fixtures`) | none: the Rust core plans each beat from the lesson                                    |
| Folding phones           | `ui/AdaptiveStage.kt`                                          | none                                                                                   |
| Class video              | `ui/ClassVideo.kt`, `forgekit/live/.../ClassVideo.kt`          | `classrooms/<id>/join` (LiveKit token), `sessions/<id>/zoom` for Zoom classes          |
| Check this device        | `ui/DeviceCheckScreen.kt`                                      | `connection-check`                                                                     |

**Staying in step.** `LiveSession` keeps one `Snapshot` of the class. Every update
carries the session `version` and the pointer `seq`; anything older than what the phone
already has is dropped, so a slow poll can never move a learner backwards. While the
event stream is down the phone polls every 2 seconds, and the header says
"Reconnecting".

**Join links.** The QR code on the big screen holds `forgeimmersive://join?code=ABC123`
(and the company's tenant). `MainActivity` takes the
link, the app checks it is for the company the learner is signed in to, then joins.

**Video.** The phone joins the class video as soon as the class is known, with the
microphone and camera off, so the learner hears the trainer without a tap. The trainer
decides who may talk or show their camera (`me.sources` in the session state, and the
same grants on the video server); the buttons follow that. Who is a trainer comes from
the `role` the server puts in each person's video token metadata, as on the web.
LiveKit's SDK needs `com.github.davidliu:audioswitch` from JitPack; `settings.gradle.kts`
only lets that one group come from there.

**Trying it.** Start a class on the web (`/engage`) or the Mac presenter, then join from
the emulator with the code. For video, the server needs the LiveKit settings in
`docs/forge-live-classroom.md`.

## Notifications, messages and help (how it works)

- `push/Push.kt` makes the "Training and messages" channel and gets the Firebase token;
  `ForgeApp` sends it to the server after sign-in (`forgekit/learn` `registerPush`) and
  `AppViewModel.signOut` deletes it first. Without the `forge.fcm.*` build values the
  app never starts Firebase, so CI and most developer builds run without it.
- A notification's `link` (`forgeimmersive://messages?id=..`, `..training?course=..`,
  `..join?code=..`) goes through `MainActivity.handleLink` to `AppViewModel.openLink`.
  Join links go to the join screen; the others become a `route` that `LearnerShell`
  opens and then clears.
- Messages come from `GET announcements`. `ReadMessages` keeps the opened ids per person
  in SharedPreferences; the unread count is the bell's badge.
- Help and support (`ui/SupportScreens.kt`) uses the same support API as the web. The
  delete-account button opens a ticket; support does the deletion, because a company may
  have to keep training records.
- `ReportProblemButton` sits in the lesson and package player top bars and fills in a
  `ProblemContext` (course, lesson, slide) so the learner only picks a picture.
- `IntroSplash` plays `res/raw/trainovations_intro.mp4` (the web's copy) once per launch;
  `AppTour` shows once per person per phone (`TourSeen`), and again from Help.

## Tests

Every pull request runs `.github/workflows/android.yml`: the ForgeKit tests against
the real Rust core, then the app build, the Compose screen tests (Robolectric, at
phone and open-Fold sizes, English and Spanish) and Android lint. Both jobs must pass.

## Releasing

Raise `versionCode` and `versionName` in `app/build.gradle.kts` and add an entry to
[CHANGELOG.md](CHANGELOG.md), run the device checks in
[docs/android-app.md](../docs/android-app.md), then `./gradlew :app:bundleRelease` with
the upload key set up as in [docs/play-store.md](../docs/play-store.md). That page also
has the store listing (English and Spanish), the Data safety answers and the closed
test plan. Company devices: [docs/android-emm.md](../docs/android-emm.md).
