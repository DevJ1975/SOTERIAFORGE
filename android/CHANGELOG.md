# Forge Immersive for Android: changelog

Each Play upload raises `versionCode` and `versionName` in `app/build.gradle.kts`
and gets an entry here. The repository-wide log is the root `CHANGELOG.md`.

## 0.3.0 (versionCode 3), unreleased

Not on Google Play yet.

Phase 3: progress and rewards. Two new places in the navigation, My progress and
Arcade, and a profile picture on Account.

- My progress: level and XP (today and in total), the Pulse streak with the last 14
  days, and the crew leaderboard for today, this week or all time. Only crews are
  ranked; a learner's own score stays between them and their instructor.
- Certificates: every finished course lists its Certificate of Completion. Tapping it
  downloads the PDF and opens it in the phone's PDF viewer (or the share sheet when
  there is none), so it can be saved, printed or sent.
- Badges: earned badges and credentials, each with "Share link" (the public page an
  employer can check) and "Save file" (the signed credential a badge wallet imports),
  plus "Almost there" with progress bars for the four nearest badges.
- Arcade: today's daily challenge (one ranked run, then practice), the cabinets by
  category with this season's best score and clean-run tag, season standings and your
  place. Joining the public boards is opt-in, needs the 18-or-over box, and shows only
  first initial and last name; leaving can also delete your arcade results. A game
  opens in the same player a course uses.
- Profile picture: the 18 preset pictures (people and icons, shipped in the app so the
  picker works offline), a photo from the phone's photo picker (cropped square and
  shrunk to 512 px before upload, no storage permission), or back to initials.
- Course versions: a course page shows its version and "What's new". Someone who
  finished an older version sees everything that changed since, already open.
- Certificates and credential files handed to other apps are deleted on sign-out, so
  a shared tablet never keeps the last person's files.
- Wallet card: not yet. It waits on the server's wallet card endpoint, as on iPad.
- 124 tests (15 new for progress, arcade, pictures and versions; 13 new screen tests).

## 0.2.0 (versionCode 2), unreleased

Not on Google Play yet.

Phase 2: every lesson plays in the app, online or offline.

- Course outline from Home, My training and training programs (course folders).
  Opening a published course you aren't in yet enrolls you, as on the web.
- Slide lessons read straight from the published deck: recorded narration that plays
  as each slide opens (auto-play switch, script as "Read along" captions), uploaded
  clips, pictures, callouts, Vimeo/YouTube videos, and slide questions graded by the
  server. A question holds Next until it's answered right.
- Video lessons: uploaded videos in Media3 (captions, full screen), Vimeo and YouTube
  in their own players. Playing an uploaded video to the end finishes the lesson.
- Quizzes: check mode (one at a time, graded as you go) and graded mode (submit once,
  attempts and pass mark from the server, safe to resend). Pick one, pick many,
  ordering, matching (with pictures), fill in.
- The five card games: flip, match pairs, sort into boxes, scenarios, inspect a
  picture. Tap to place, so they work with TalkBack and gloves.
- Listen on every question and game (Coach Ray's clip when there is one, else the
  phone's voice), for learners who read little.
- SCORM, cmi5 and Unity sims full screen in a WebView. SCORM saves each commit through
  a bridge only our own host page can reach; a game that runs out of memory gets a
  "Try again" instead of a blank screen. Shared tablets keep nothing between learners.
- "Save for offline" on courses the author allows: slide decks with their pictures,
  narration and clips, and uploaded videos. Saved lessons open with no signal, and a
  lesson finished offline is queued per person and sent when the phone is back online
  (on return to the app, at sign-in and before sign-out).
- Forge Immersive (format 2) lessons still open on the website for now.
- 94 tests (32 new for lessons and offline, 6 new screen tests).

## 0.1.0 (versionCode 1), never released

Not on Google Play yet.

Phase 1: signing in and Home.

- Every way in, in English and Spanish: fingerprint or face (passkeys from Google
  Password Manager or Samsung Pass), work email + 6-digit code, email + password
  (with "forgot password"), authenticator code, choosing an organization.
- Shared tablets: set up once with the organization's 6-digit Tenant ID (or pushed by
  the company's device manager as `forgeTenantNumber`), then username + PIN.
- Navigation that follows the window: bottom bar on phones and a folded Fold, side
  rail on tablets, an open Fold and DeX.
- Home: greeting, "pick up where you left off", score card (level, XP, streak, crew),
  due soon. My training lists every course; Account shows who is signed in.
- The organization's colors after sign-in; "update available" card and an "update
  required" screen driven by `GET /api/app/android`.

Phase 0: the foundations.

- The Rust lesson engine runs on the phone through Kotlin bindings.
- ForgeKit for Android: API client, sign-in, Keystore-encrypted tokens, brand tokens,
  learner data (forgekit:learn).
- Tests on every pull request: 63 tests (ForgeKit on the real Rust core, Compose
  screens at phone and open-Fold sizes, English and Spanish) and Android lint.
