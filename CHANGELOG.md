# Changelog

This is the master changelog for the whole Soteria Forge repository: the
Django API, the four Angular apps (learner, admin, console, public site), the
Rust modules, the deploy scripts and the content seeds. Games and sims that
ship on their own keep their own CHANGELOG.md beside their VERSION file (see
`docs/versioning.md` once PR 110 lands); this file links to those rather than
repeating them.

## How to update this file

Every pull request adds one line under **Unreleased**, in the section that
fits (Added, Changed, Fixed, Removed, Security). Write it for an admin or a
developer who was not in the room:

- Say what changed for a person using Forge, or for a developer, in one line.
- End the line with the PR number, for example `(#124)`.
- Refactors that change no behaviour still get a line under **Changed**, so
  the next developer knows where code moved.

When a release goes to the server, rename **Unreleased** to the date it was
deployed (`## 2026-12-20`) and start a new, empty **Unreleased** above it.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Dates are when the change merged to `main`. Entries before 2026-12-15 were
written after the fact from the git history.

## Unreleased

### Added

- Forge Immersive for Android, phase 4: live classes on Android phones and tablets: join by code, QR or link, follow the trainer's Immersive lesson, answer (vote, order, inspect, hunt), Hazard Board and crew games, tabletop layout on folding phones, class video on LiveKit with lobby, hand raise and trainer-controlled mic/camera, and "Check this device". Android app 0.4.0; see `android/CHANGELOG.md` (#175)
- Forge Immersive for Android, phase 5: notifications on Android through Firebase Cloud Messaging (server sends with `FCM_SERVICE_ACCOUNT`, see `docs/android-push.md`; push devices now carry a platform), a Messages page with unread badge, Help and support with tickets and a delete-account request, "Report a problem" on every lesson (problem reports accept `app: "android"`), the Trainovations intro and a first-run tour. Android app 0.5.0 (#175)
- Forge Immersive for Android, phase 6: Chromebook and DeX windows, keyboard and clicker slide control, kiosk mode for shared tablets (`forgeKiosk` managed setting), training and messages links from outside the app, lighter class video on budget phones, TalkBack fixes, and a device checklist in `docs/android-app.md`. Android app 0.6.0 (#175)
- Forge Immersive for Android, phase 7 (Play readiness): upload-key signing for release bundles, `docs/play-store.md` (English and Spanish listing, Data safety and content answers, 12-tester closed test plan, account conversion) and `docs/android-emm.md` for company-managed devices and kiosk tablets (#175)
- iPhone/iPad app, App Store readiness: privacy policy and terms links on sign-in and Account, "Delete my account" request in Account (opens a ticket to the company's admins), fuller privacy manifest (profile photo, support tickets, diagnostics, arcade scores), version 1.0.0, end-to-end UI tests on iPhone and iPad simulators in the `apple` CI workflow against a pretend server built into debug builds; submission checklist in `docs/app-store.md` (#172)
- Forge Immersive for Android, phase 3: My progress (level, streak, crew leaderboard, certificates as PDFs, badges with shareable signed credentials), Arcade (daily challenge, cabinets, season standings, opt-in public boards), profile pictures (presets or a photo) and course "What's new". Android app 0.3.0; see `android/CHANGELOG.md` (#173)

- Forge Immersive for Android, phase 1: every sign-in path (passkeys, email code, password, authenticator code, shared-tablet PIN with Tenant ID or managed config), adaptive navigation for phones, tablets and foldables, Home, My training and Account (#171)
- Android passkeys and app links on the server: the API accepts passkey answers from the Forge Android app's signing certificates and the storefront serves `/.well-known/assetlinks.json`, both from `FORGE_ANDROID_CERT_SHA256`; `GET /api/app/android` update check from `FORGE_ANDROID_*` (#171)
- Forge Immersive for Android, phase 0 (`android/`): native Kotlin + Compose app shell for phones, tablets and foldables, ForgeKit libraries (API client, all sign-in paths, Keystore-encrypted tokens, brand tokens), the Rust lesson core through Kotlin bindings, and an `android` CI workflow that gates every Android PR. See `android/CHANGELOG.md` (#171)
- Unity sims get their own fast host, `games.<root>`: Brotli files sent with the right headers so the browser unpacks them itself (engine starts about 3x sooner on the forklift sim), year-long caching per version, `deploy/vps/publish-game.sh` to put a build live, how-to in `docs/unity-web-delivery.md` (#170)
- 3D lessons check the browser can draw WebGPU or WebGL 2 first and explain what to do if it can't, with a "Try anyway" button (#170)
- Live classroom Phase 1, room control: trainer **Room control** panel with class rules for mics (open / hands only / off), cameras and screen sharing that the media server enforces, "Mute everyone" that sticks, per-person mic/camera/share exceptions, lobby (let in / turn away) and lock, co-host and observer roles (role badges from token metadata), call on from the hand queue, spotlight, class timer and eyes up; `POST /api/engage/sessions/<id>/room`, new moderate actions, migration `engage/0011`; Django rules mirror `forge-live` through a shared case table (#164)
- Live classroom Phase 0: "Check this device" page (`/engage/check`) that tests the class server, live video, the port-443 backup relay, microphone and camera and gives a green/yellow/red answer with a copy-for-IT report; `POST /api/engage/connection-check`; `media.set_publish_rights` for mute-all that sticks; new `rust/forge-live` crate (mic/camera/share policy, breakout room planning, sign-off suggestion); media server on the current VPS for the beta (`deploy/livekit/setup-same-host.sh`, Coolify proxy routes for video./turn., `video` and `turn` reserved as tenant addresses), own-server layout kept for later, how-to in `docs/forge-live-classroom.md` (#164)
- Lockout Breakout 3D (LOTO lesson 7): a Unity case-packer bay where the learner walks to the real
  devices (panel, disconnects, HPU, elevator, accumulator, air drop) and picks a picture card for
  each step. Same scoring rulebook as before, so results are unchanged; the web game stays as the
  fallback. New hands-on view, moving-part beats (handles, needles, lift) and a list view for
  keyboard and screen readers. LOTO course 0.4.0. Needs a Unity build on the Mac (#166).

- Oil and Gas Safety: Offshore Core (draft 0.1.0), the first course of the oil and gas module:
  a 12-part story course (Tasha's first hitch on the Iron Pelican) on Stop Work Authority,
  helicopter and basket transfers, alarms and muster, man overboard, permits to work and
  Piper Alpha, dropped objects, hands, H2S, leaks and ESD, and fatigue and weather, with 11
  games, Coach Ray narration and a 40-item final bank (15 drawn, 80% to pass). New company
  settings choose which oil and gas paths (Upstream, Midstream, Downstream) learners see, and
  six new site slots fill in alarms, muster, lifeboat, permit system and stop-work contact.
  New "Oil and Gas Safety" learner folder. (#165)
- Guard Check (3D), a new Unity walk in Forge Manufacturing Lesson 8 (machine guarding):
  the learner walks Line Two before first shift and tags what could take a hand (a
  bypassed interlock, a belt guard off, gloves at a drill press, grinder gaps, shop air at
  full pressure) and leaves ugly-but-safe guards alone. The room comes in three versions
  picked by the launch seed, so a retake moves the machines. Room layouts can now use
  cylinders, turned and glowing boxes, and side-angle close-ups (`angle`). Needs a new
  games WebGL build from the Mac. (#167)
- Tank Watch (3D), a new Unity shift in Forge Manufacturing Lesson 13 (confined spaces):
  the learner works in a tank bay while a permit crew gets ready to go into Tank Four and
  makes nine calls (a dropped wrench, a worker down, "just a look", an attendant who wants
  to go in, an engine at the blower, one gas reading, no rescue set up, an open pit, and
  one job done right). Awareness only: no right answer ever sends anyone in. The Shift
  Call room view's "didn't load" message no longer names the spill bay. Needs a new games
  WebGL build from the Mac. (#168)
- Public website: a course library section with every course and its trailer (Forge
  Manufacturing, Forklift and Hazard Communication as available now; Hospitality (until
  Jay signs off its content), Heat Illness, California Workplace Violence, Warehouse and Construction as coming soon), a
  "For crews who learn by seeing" section on photo drag-and-drop, picture questions and
  the Listen button, and a Hazard Communication spotlight, all with real screen recordings
  of the learner app. The /catalog page now lists the same courses, the header's
  "Manufacturing" link became "Courses", and the FAQ, sitemap and llms.txt name the new
  courses. Scripts to re-record the clips are in apps/storefront/scripts/screen-loops. (#158)
- Coach Ray reads every Listen in the Hospitality Safety courses (game instructions, story
  moments, the coaching after each choice, final check questions), and a story choice can
  now carry its own recorded clip. Learners can't press Next on a narrated slide until
  Coach Ray has finished it (they can pause and rewind, not skip ahead). (#159)
- Report a problem from any page. A flag in the learner and admin top bars (and on
  lessons and sims in the iPhone/iPad app) opens six picture buttons (wrong answer,
  wrong words, video/sound, stuck, broken page, other) with Listen and EN/ES. The
  report is a support ticket that already knows the page, course with its content
  version, lesson, slide or question, game, latest sim run and device; the support desk
  is emailed at once with a "Go to the spot" link that opens the lesson on that slide.
  How-to in `docs/report-a-problem.md`. Also updates the course-folders test for the new
  Hospitality folder (from #157), which broke the backend job on main. (#155)
- Hospitality Safety courses for hotels, casinos, restaurants and venues (draft for review):
  "Front to Back of House" for everyone, short Housekeeping and Laundry and Kitchen and
  Stewarding tracks, and a Nevada add-on, in a new "Hospitality Safety" learner folder with
  a preview trailer. Mostly photo games for learners who read little. New site profile
  fields for who handles needles and blood, the panic button, the safety committee and the
  nearest eyewash. The loader now swaps quiz photos and read-aloud clips for stored files.
  See docs/hospitality-courses.md. (#157)
- HazCom Label Check (3D) in Lesson 2: find what's wrong on 8 real container labels against
  an SDS chart (wrong signal word, missing hazard, no label, marker scrawl, torn). (#141)
- HazCom Eyewash Drill (3D) in Lesson 7: help Dee through a chemical eye splash in order, with a
  sped-up 15-minute flush that asks to stop early, a handover variant and Coach Ray. (#141)
- HazCom Spill Bay 1 (3D) in Lesson 7: six spill moments play out in a storeroom bay (a
  fuming leak, someone walking into it, the drain, paper towels, acid "to neutralize it",
  an unlabeled bottle). Hit STOP, make the call, bet hard hats; two calls are
  life-safety. First 3D Shift Call screen. (#141)
- HazCom: certificate good for 12 months (yearly refresher), finishing it completes Forge
  Manufacturing Lesson 6, and California sites get the California add-on next. (#141)
- HazCom: written performance objectives, one per lesson tag (course.json `objectives`), and
  the opening "What this course gives you" slide now lists things a worker does, not "know".
- HazCom: "Supervisor floor check" is now the course's last lesson (type signoff, six-item
  on-the-job checklist); the supervisor's sign-off completes the course. (#141)
- Marco's Shift: Coach Ray reads every beat (with a "Hear Coach Ray" replay), and the
  label, eyewash and spill beats end with "Now do it yourself" pointing to the hands-on
  lesson. Story beats can carry `audioUrl` and `practice`. (#141)
- Picture quizzes and read-aloud, for learners who read little or not at all. Any quiz
  question can show a photo, answers can be photos (a big tile grid), and a matching
  question with photos becomes photo drag-and-drop (drag the word onto the picture, or
  tap the word then the picture). Every question and every game has a Listen button that
  plays a recorded Coach Ray clip when the content has one and the device's own voice
  (English or Mexican Spanish) otherwise. Sort games get picture-only cards and pictured
  boxes. Works in the learner web app and the iPhone/iPad app; the admin quiz editor
  uploads pictures, descriptions and clips; the MCP quiz tools and content packs take them
  too. Pictures must be uploaded files or https links and need a description
  (`docs/picture-quizzes-and-read-aloud.md`). (#154)
- Drag-and-drop games and quizzes feel premium: cards you can drag with a finger on phones (lift, tilt, edge scroll), glowing drop boxes, landing sparks, a card-by-card reveal with a climbing chime, a score ring with three.js confetti, and eight new sounds through a Web Audio mixer. Reduced motion turns the movement off (#153)
- Learner lesson page: "Ask a qualified person" link opens a support ticket to the company's training team with the lesson named in the subject (OSHA expects online training to give access to a qualified person). (#144)
- Course credits and follow-ups: a course can list other courses it covers (`alsoCompletes`; finishing it marks them finished with their own certificate, audit `learning.course.credited`, no lesson XP) and follow-up courses to enroll the learner in when they finish, optionally only for one US state (`followUps`, using the new site profile field "US state of this site"). HazCom uses them to cover Forge Manufacturing Lesson 6 and to switch on its California add-on. The seeder also reads `validForMonths` (certificate length). Migration learning 0017. (#144)
- Supervisor floor checks: a new "signoff" lesson type whose key points are an on-the-job checklist. Learners can't finish it themselves; staff tick every item and sign it off from the admin app's new Floor checks page (phone-friendly), which completes the lesson and writes `learning.lesson.signed_off` to the audit log. Learner web and iPad lesson pages show "ask your supervisor" or who signed it and when. Migration learning 0016. (#144)
- 2027 rule updates, light pass: Forge Manufacturing Lesson 7 (Lockout/Tagout) has a new
  "What's coming: OSHA's lockout update" slide with a Coach Ray clip, and Lessons 4 and 7 now
  cite NFPA 70E (2027 edition) for electrical safe work. New `docs/regulatory-watch.md` lists
  course wording that waits on a rule (lockout update, respirator medical evaluation, Cal/OSHA
  first aid, NFPA 70E) with ready-to-swap replacement wording. (#146)
- Every course loaded from Forge's content files (Forklift, Forge Manufacturing lessons and
  final exam, HazCom Right to Know and California, content packs) now has a version and a
  plain-language changelog, back-filled from past changes. Forge records the version each
  learner finished (completions, certificates, certificate check, xAPI, data export).
  Admins get a Versions panel with "What's changed", finishes by version and "Reopen for
  retraining" after a major change; learners see "What's new". CI fails when course
  content changes without a version bump (`scripts/content/version.py`,
  `docs/course-versioning.md`). (#136)
- Email for invites and notices: every email in English or Spanish (per person or per organization), invites say "emailed" with the copy-and-paste link folded away, invite email status and Resend in the console and admin People page, a console Email page (log, test send, retry, do-not-send list), passkey change notices, support and Ideas notices through the mail queue, and GoHighLevel bounce checks (#139).
- Announcements with push: company admins message their people (admin app,
  Announcements) and Soteria Forge messages every company or chosen ones
  (console). The iPhone/iPad app gets a Messages tab with an unread badge, a
  "new message" card on Home, and opens the message from a tapped
  notification. The app also checks `GET /api/app/ios` for an "update
  available" card or a required update (`FORGE_IOS_*` settings), and the VPS
  now retries unsent pushes every minute. (#143)
- Forge iPad app: sidebar layout on iPad (tab bar on iPhone, Command-1 to 4 to
  switch), a Home screen with the course to resume, streak, level and due
  training, an Account screen, and every sign-in path: Face ID / Touch ID
  passkeys (add and remove them in Account), email code, password with
  "forgot password" and two-step codes, and shared-iPad PIN. Passkeys need
  `FORGE_APPLE_APP_IDS` on the storefront once the Apple Team ID exists. (#133)
- Forge iPad app plays every lesson type itself: slide decks with recorded
  narration (auto-play toggle and read-along script), pictures, video clips and
  on-slide questions; video lessons (uploaded files and Vimeo/YouTube);
  check-mode and graded quizzes (all six question types); the five card games;
  SCORM, cmi5 and Unity as before. Adds the award sheet, seat time, key points
  and transcript, "Next lesson", training programs (course folders) on My
  training, and saves pictures, narration and uploaded videos for offline use. (#133)
- iPad and iPhone app: My progress (level, streak, crew leaderboard, certificate PDFs,
  badges with shareable signed credentials), the Arcade (daily challenge, cabinets,
  season standings, joining the public boards) and profile pictures (the 18 preset
  avatars or a photo). The wallet card follows once PR 108 lands. (#133)
- iPad and iPhone app: Help & support (open and follow support tickets, reply or close
  them, the help center in an in-app Safari sheet), a first-login tour in English and
  Spanish (replay with "Take the tour"), and the Trainovations intro before the app opens
  (Skip intro, a still logo with Reduce Motion), brought over from PR 69. (#133)
- iPad and iPhone app polish: more than one app window on iPad (Split View, Stage
  Manager), section titles announced as headings in VoiceOver, and Command-N for a new
  support ticket. (#133)
- HazCom Phase 3, two 3D Unity games in real-looking rooms (Poly Haven CC0 models, real
  GHS labels and signs, Coach Ray voice, a Trainovations banner on the wall): the
  Chemical Storeroom hazard hunt (10 spots, 2 life-safety) and the Glove Locker (6 jobs, 9
  glove bins, "no gloves" at the drill press is life-safety). Both added to HazCom
  Lesson 7 as Unity lessons. Rooms are built on the Mac from layout files
  (Soteria Forge > HazCom 3D). The Glove Chooser drill-press feedback no longer says
  "the right glove for one job is the wrong one for the next" (it read as a glove swap).

- HazCom Phase 2 activities: Marco's Shift (a branching story with photos), SDS Explorer
  (find answers in a full 16-section SDS), Label Bench (build a shipping label and a
  spray-bottle label), and Pictogram Blitz (timed match with real GHS pictograms). Quizzes
  can now mark must-know questions (a miss fails the attempt at any score) and draw a fresh
  set of questions from a bank on each attempt ("Questions per attempt" in the quiz editor).
- Learner Courses page groups courses into three program folders (Forklift Operator, Forge Manufacturing, Hazard Communication), each with a captioned preview video; a folder page lists its courses in teaching order with progress, time, assigned/due tags and one Continue button. Load with `manage.py seed_course_folders --tenant <id>` (the course loaders also run it). New API `GET /api/course-folders`, tables `learning_coursefolder` / `learning_coursefolderentry` (RLS). (#132)
- Course folders: shorter card summaries, "Before you start" notes shown as one point per line, and folder pages now called "Training program" everywhere, after a joint adult-learning and safety review (#132)
- This changelog. Every pull request now adds a line here.
- Standalone course "Hazard Communication: Your Right to Know" (10 short lessons,
  10 games, Coach Ray narration, eyewash video, 15-question final check) and a
  California add-on (Cal/OSHA 5194, Prop 65 at work). Draft, for trainer review.
  New site profile field: where the written HazCom program is kept. (#130)
- HazCom "Right to Know" is more hands-on: 12 questions answered on the slides
  with Coach Ray's coaching, a site scavenger hunt (filled from the site
  profile), Danger-or-Warning and NFPA-vs-GHS flip cards, a pictogram picture
  sort, dust and nitrogen-room photo hunts, Glove Chooser (read SDS section 8),
  Senses check, and a scenario-based final with an eyewash-steps ordering
  question. Content only, no code changes.
- Ideas board for learners (Ideas in the learner menu): post ideas about safety
  at your site, training, the workplace or the app, vote, comment, and follow
  the status (New, Under review, Planned, Done, Not now). Anonymous posts hide
  the name from everyone, admins included. Safety ideas remind people that a
  hazard right now goes to a supervisor, not the board. Admins answer, set the
  status, join duplicates and hide posts under Ideas board; the console sees
  app feedback from every company. A named idea marked Done earns 100 XP.
  Step-by-step guide with screenshots (EN/ES) at /ideas/guide and
  `docs/ideas-board.md`. (#135)

### Changed

- iPhone/iPad app: shared-iPad, MDM, API-address and cached-profile code moved from the app into ForgeKit (`ForgeAuth/DeviceSettings.swift`) so it has unit tests; removed the unused camera permission text (#172)
- `rust/forge-apple` is now `rust/forge-native` (library `forge_native`): the same UniFFI crate now generates Kotlin bindings for Android as well as Swift. Its error type is a flat error so Kotlin's `message` works (#171)
- The Unity project `games/forge-unity` (all the Forge 3D sims) now opens and
  builds with Unity 6.7 (6000.7.1f1): URP 17.7, Cinemachine and Input System
  6.7.0, glTFast 6.21. Ambient occlusion moved from the PC renderer into the
  default volume profile with the same settings. Open branches pick it up when
  they merge `main`. (#169)
- Forge web builds ask for WebGPU first and fall back to WebGL 2, with code
  built for the smallest download (`Assets/Editor/WebGraphics.cs`). They also
  switch Unity to the WebGL target before building: built from a Mac-target
  editor, URP stripped the lit shaders and the 3D rooms drew as an empty sky.
  Tank Watch looked the same on WebGPU as on WebGL 2; its wasm went from
  9.3 MB to 8.4 MB, while the data file (103 MB) is nearly all textures. (#169)
- Public website: the languages card and FAQ now say "Spanish" instead of "Mexican
  Spanish", and list Portuguese and Arabic as coming soon.
- HazCom (Your Right to Know + California): safety reviewer fixes. Nitrogen lesson now says the
  cylinder label does warn in words ("May displace oxygen..."); the training degreaser is a
  fictional brand with 555 numbers (no real company or emergency line); California says
  retaliation is illegal instead of promising "nobody can punish you"; one rule for spills near
  a drain (call it in, cover it only if trained and safe) across the slide, quiz and floor check;
  15-minute flush now comes from SDS section 4, not an assumed site rule; 911 first for a
  swallowed chemical with serious symptoms; fixed a keyed answer that was also right (first aid
  is on the label too), the CAUTION and tank questions, frost wording and the (f)(7) citation.
  Six Coach Ray clips re-recorded. (#141)
- iPhone app: the sign-in screen no longer offers "Set up a shared iPad" on phones
  (shared mode is for site iPads; MDM-managed phones still work). (#143)
- iPad and iPhone app: Unity games and other cmi5 lessons fill the screen on iPad with
  touch controls, play sound with the silent switch on, keep their downloaded files
  between runs on personal devices, don't bounce or pop the text magnifier under a
  drag, and show "Try again" instead of a blank screen if iOS stops a game that ran out
  of memory. (#143)
- Old planning documents (Railway go-live, Capacitor app, native parity, Rust
  rewrite, platform plan) moved to `docs/archive/`; `docs/deployment.md` now
  describes the VPS only. (#126)

### Removed

- Railway and AWS leftovers: `.railway/`, `infra/aws/`, the Railway MCP tools and
  `RAILWAY_*` settings. `FORGE_PUBLIC_URL` sets the API's public address. (#126)
- The old Capacitor iPhone/iPad shell (`mobile/`, `apps/learner/ios`, the native
  build and Keychain vault in `libs/auth`). Forge Immersive replaces it; the web
  apps are unchanged. (#126)

### Security

- `games` and `firetrainer` are reserved tenant ids and get no credentialed CORS access to the API, since they serve Unity builds; the lesson frame now also allows pointer lock for 3D mouse look (#170)
- The superadmin password no longer works on a company's own sign-in page; use
  the console or `/door`. The assistant (MCP) sign-in keeps its organization box.
  (#127)
- HSTS now tells browsers to use HTTPS for the API for a year instead of an hour.
  (#127)
- The OpenAPI schema at `/api/schema` needs a signed-in superadmin. (#127)

### Fixed

- iPhone/iPad app: opening the app with no signal no longer signs the learner out (it opens on the saved profile so offline lessons stay reachable); a session ended by the server now goes straight back to sign-in with the reason instead of leaving every screen failing; a blank or non-https `forgeAPI` setting no longer crashes the app at launch; Tenant IDs, PINs and emailed codes typed on an Arabic or Persian number pad are accepted; answers the app can't read now ask for an update; Home says "offline" or "couldn't load" instead of "no training assigned" (#172)
- iPhone/iPad app: Home's Continue card was squeezed beside the score card on an unfolded iPhone Duo and in half of a 13-inch iPad Split View; Home now picks one or two columns by its real width (#172)
- Questions written on a slide now tick. Every click inside a learner's slide was being
  cancelled, so the answers to a slide question (one answer or "choose all that apply")
  and the "I understand" box never ticked, on computers and phones, and Enter on "Check
  my answer" did nothing. Broken since 2026-12-09. (#156)
- "Submit quiz" works again on graded quizzes and final exams in the web app. The
  submission carries an Idempotency-Key header that the API's CORS settings didn't
  allow, so the browser blocked it before it left the device (since 2026-12-10). (#156)
- Learner Home: the Continue button says "Start" on a course the learner hasn't begun, instead of "Resume" (#150)
- The header and the access review page show plain role names ("Company admin", "Instructor") instead of codes like "Tenant_admin" (#150)
- Browser tests: the e2e check on main is green again (the sign-in button is matched by its exact name now that a passkey button sits beside it; the offline media test opens the Forklift folder; the console test signs in at app.localhost) (#150)
- Loading the HazCom course without `--games-url` no longer reports its 3D games
  as "Left out": they wait for the games build with a plain note, and the
  backend seed check is green again. (#142)
- Forge iPhone/iPad app: answers and completions saved offline are no longer
  lost when someone signs out of a shared iPad without a connection; each
  person's queue is kept separately and sent at their next sign-in. A brief
  server outage during sign-in refresh no longer signs the learner out. The
  app now talks to `api.soteriaforge.online` by default. (#133)
- Forge Manufacturing Lesson 6 (Hazard Communication): eye splashes go to the
  eyewash before the SDS, spill PPE comes from SDS section 6, the chemical-area
  scan counts the unlabeled jugs, and the quiz has real distractors (CSP
  review, signed off by Jay). Spanish copy still to update. (#128)
- Offline sync works on the server: the API image now installs the `forge_sync` Rust module, so lessons finished offline reach the server instead of waiting on the device (#129)
- People in a suspended or archived company now see "This organization isn't active" at sign-in instead of being signed in to a screen of errors (#129)
- Training matrix: hover a course column to see its full name when two names start the same way (#129)

## 2026-12-15

### Changed

- Server speed: gzip in nginx, year-long caching only for hashed build files,
  Docker log size limits, tuned Postgres settings, faster uvicorn parser.
  Tenant isolation now takes 6 database queries per request instead of 11.
  Sim files are streamed with ETag and 304 replies. (#123)

## 2026-12-12

### Added

- Google Search Console verification file for www.soteriaforge.online. Keep
  this file; removing it un-verifies the site. (#122)

## 2026-12-11

### Added

- Sign in with fingerprint or face (passkeys: Face ID, Touch ID, Samsung,
  Windows Hello). (#120)
- Front page: SEO and AI-search content, structured data, looping screens for
  Forge Manufacturing, the fire extinguisher trainer, the arcade and
  certificates. (#118, #121)
- Public site: one-pager and business case PDFs to download. (#117)
- Forge games: Hazard Hunt and Procedure Bench screens in Unity, launched with
  their screens, Rust wheels pinned at v0.2.0. (#114, #115)
- One shared content library for Forge Manufacturing lessons and games. (#113)
- Seat time, game milestone XP and the Forge games foundations. (#103)
- Superadmin can invite people to any tenant, a Demo tester role, and Reset
  demo. (#105)
- Admin and console wiki with step-by-step guides, screenshots and FAQs in
  English and Spanish. (#107, #112)
- Arcade game carousel and 14 new achievement badges. (#104)
- Forge Manufacturing course: all 14 lessons, final exam, load-all command,
  site profile. (#100, #102)
- Error log per tenant: server errors and app crashes. (#98)

### Fixed

- Forge games: launch and loader edge cases. (#116)
- Forge Manufacturing: fixes from the CSP safety content review. (#106)

## 2026-12-10

### Added

- Support tickets in the learner portal; support removed from the public
  site. (#95)
- Forklift sim export kept in the repo so the server can load the
  courses. (#97)
- Merge pass that landed the finished Phase 2 work on main (#96), including:
  - Send training records to a tenant's own LRS over xAPI.
  - Certificates: QR check code, public /verify page, validity period and
    90/60/30-day expiry reminders; listed in data export, withdrawn on erasure.
  - Offline course media: courses saved on the device, clips and narration
    play with no signal.
  - Help center (English and Spanish) on the public site and a first-login
    tour in the learner and admin apps.
  - Animated learner avatars.
  - iPhone Duo layouts for the learner, admin and console apps.
  - Private superadmin sign-in page at /door.
  - VPS: encrypted off-server backups to B2, restore test, uptime heartbeats,
    Sentry for the public site.
- Arcade: shared boards show names like "J. Lee"; forklift sim lessons and the
  fire check can be arcade cabinets. (#93, #94)
- Run Forge on a single VPS, built and hosted on the server. (#63)

### Fixed

- Close database connections after each request (connection pile-up on the
  VPS). (#99)
- Forklift demo: grade activities without the 0.2.0 wheel; inspection spots
  sit on the right parts. (#92)
- Training matrix: edge-case review and fixes.

## 2026-12-09

### Added

- Transactional email: queued, branded, throttled for Bluehost, with bounce
  handling; GoHighLevel LC Email as an option with SMTP as fallback.
- Enforced Content Security Policy in the web apps.
- Seat invites in the learner app, repeat GoHighLevel purchases, password
  change that works on phones, Mark as complete through the sync queue.
- Public website: storefront with Otis, Student login, GoHighLevel demo form,
  Support page, explainer video, services section. (#65, #68, #71 to #76)
- GoHighLevel payments and invoices. (#55, #71)
- Trainovations intro splash in the web apps. (#67)
- Go-live debug pass and iPhone Duo layouts. (#59)

### Changed

- `main` became the Django platform branch. (#57)

### Fixed

- CodeQL findings that blocked the release to main. (#56)

## 2026-12-04 to 2026-12-07

### Added

- Quizzes graded in Rust: one grader for the server and the apps. (#53)
- Media processing in Rust: upload checks, pictures, video worker. (#50)
- Training matrix: positions, auto-enrollment, scheduling, due
  reminders. (#35)
- Course builder: questions on slides with XP. (#39)
- Otis tutor: Vercel AI Gateway, forklift knowledge base, lesson dock and
  voice. (#42)
- Learner profile avatars and photo upload. (#43)
- GoHighLevel CRM sync, lead form, payments that unlock academy access. (#33)
- Slide video upload and playback. (#41)
- Full-screen simulator lessons and simulator course cards. (#44, #46)
- iPhone and iPad Capacitor shell with work email sign-in. (#45)
- PIN sign-in hardening and field-worker admin screens. (#28, #29)
- Offline outbox for Mark as complete. (#26)
- Privacy policy and terms pages; browser errors to Sentry.

### Fixed

- Password reset errors; 8-character minimum; superadmin master
  login. (#52)

### Security

- Rate limits on PIN sign-in and public sign-up.
- RUSTSEC-2026-0649 and RUSTSEC-2026-0650 (serde_json 1.0.157).

## 2026-11-28

### Added

- CI scanning gates, pinned supply chain, hardened images.
- MCP admin write tools (#21) and arcade content (#20).

## 2026-06-10 to 2026-06-20

### Added

- Phase 0 and 1: Nx workspace, app shells, identity, tenancy and data-access
  spine, Forge Studio course builder, Safety Arcade. (#2)
- Offline video, PWA install, sync hardening. (#4)
- Zoom live sessions. (#5)
- Brand restyle and Certificate of Completion. (#6)
