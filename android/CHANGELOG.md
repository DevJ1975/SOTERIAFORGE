# Forge Immersive for Android: changelog

Each Play upload raises `versionCode` and `versionName` in `app/build.gradle.kts`
and gets an entry here. The repository-wide log is the root `CHANGELOG.md`.

## 0.6.0 (versionCode 6), unreleased

Not on Google Play yet.

Phase 7 (store readiness) rides on this version: release builds are signed with the
upload key when `forge.upload.*` is set (`docs/play-store.md`), and the Play listing,
Data safety answers, closed test plan and company-device guide are written
(`docs/play-store.md`, `docs/android-emm.md`).

Phase 6: big screens, keyboards, company tablets and budget phones.

- Chromebook and Samsung DeX: the app opens in a 1024 x 720 window and can be resized
  down to 360 x 480 without losing the lesson.
- Keyboards and presenter clickers: right arrow, Page Down and Space go to the next
  slide; left arrow and Page Up go back. Focus is only taken when a keyboard is
  attached, so TalkBack on a phone still starts on the slide.
- Kiosk mode for shared tablets: a device manager sets `forgeKiosk` and allows the app
  in lock task mode, and Forge stays on screen. See `docs/android-emm.md`.
- Training and messages links (`forgeimmersive://training?course=..`,
  `forgeimmersive://messages`) now open the app from outside, not just from a
  notification.
- Budget phones: class video asks only for the size each tile is drawn at and nothing
  for tiles off screen, and our camera stops sending sizes nobody watches. Low-memory
  phones (Android Go) show a still logo instead of the intro video.
- TalkBack: "I can't keep going" in Report a problem is one checkbox, not two stops;
  message cards say "expanded" or "collapsed"; the intro says tapping skips it.
- Device checklist for releases: `docs/android-app.md`.
- 4 new tests: keys, kiosk rule, a desktop-size window and the Spanish Help page.

## 0.5.0 (versionCode 5), unreleased

Not on Google Play yet.

Phase 5: notifications, messages, help and "Report a problem", the same as the iPhone
app has.

- Notifications through Firebase Cloud Messaging (delivery only, no Firebase
  Analytics). The phone registers after sign-in and unregisters at sign-out, so a
  shared tablet stops getting the last person's notifications. Android 13 and up ask
  once. A tap opens the right page: the class, the course, or the message. Server
  setup and the Firebase project: `docs/android-push.md`.
- Messages: a bell on Home with the unread count, and a Messages page with news from
  the company and from Soteria Forge. Which ones were read is kept on the phone, per
  person.
- Help and support (from Account): the help center, the tour again, my questions
  (support tickets: ask, reply, mark sorted, open again), privacy policy, terms, and
  "Delete my account", which sends a request to support.
- Report a problem: a flag on every lesson and package player. Six picture choices
  (low-literacy friendly), an optional note and "I can't keep going". The page,
  course, lesson and slide go with it automatically.
- The Trainovations intro plays once when the app opens (tap or Skip to end it; a
  still logo when Android's "Remove animations" is on), then a five-card tour the
  first time each person signs in on that phone.
- New permission: notifications (Android 13 and up, asked once).
- New library: Firebase Cloud Messaging (firebase-bom 35.3.0).
- 19 new tests: 8 for messages, links and support in `forgekit/learn`, 11 screen tests.

## 0.4.0 (versionCode 4), unreleased

Not on Google Play yet.

Phase 4: live classes. A learner can join the trainer's class from the phone and
follow along, answer, play the crew games and see and hear the class.

- Join a class: type the six-letter code, scan the QR code on the big screen (Google's
  scanner, so the app needs no camera permission for it), or open a
  `forgeimmersive://join?code=...` link. "Join a live class" is on Home and My training.
- Follow mode: the phone shows the trainer's beat of the Immersive lesson (stage,
  captions, panels), planned by the same Rust core as the iPad and the web. In free
  mode the learner steps through on their own and can jump back to the class; in eyes-up
  mode the phone dims and points at the big screen.
- Answering: vote, put in order (up and down buttons, so it works with TalkBack and
  gloves), inspect and hunt (tap the stage or pick from a list). A countdown from the
  server's clock, the result card, and the answer reveal when the trainer shows it.
  An answer sent before a dropped connection comes back after reconnecting.
- Hazard Board clues and the crew games (quick rounds, Hazard Bingo, tug of war).
- Live updates over the server's event stream, with a 2-second poll while it reconnects.
- Folding phones: half open on a table, the stage sits on the top half and the answer
  buttons on the bottom; open like a book, they sit side by side.
- Class video (Forge's own classroom on LiveKit): joins with the microphone and camera
  off, shows a shared screen or the trainer big and the rest of the class in a row,
  waits in the lobby until the trainer lets the learner in, raises and lowers a hand.
  Microphone and camera buttons only appear when the trainer allows them, and Android
  asks for permission the first time one is turned on. Classes on Zoom get an "Open
  Zoom" button instead.
- "Check this device" from the join page: internet, camera and microphone as three
  plain answers, in a private room nobody else can see.
- New permissions: microphone and camera (asked only when used, as above).
- New library: LiveKit's Android SDK 2.32.0. One of its parts is only published on
  JitPack, so `settings.gradle.kts` adds JitPack for that one group only.
- 50 new tests: 27 for the class logic in `forgekit/live` (the beat plans come from
  the real Rust core) and 23 screen tests.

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
