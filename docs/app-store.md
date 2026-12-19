# Shipping Forge Immersive (App Store and Mac)

Two apps from `apple/Apps/project.yml` (XcodeGen):

| App                     | Bundle id                        | Where it ships                                   |
| ----------------------- | -------------------------------- | ------------------------------------------------ |
| Forge Immersive (iOS)   | `com.soteriaforge.learner`       | App Store (iPhone, iPad, iPhone Duo), TestFlight |
| Forge Immersive for Mac | `com.soteriaforge.immersive.mac` | Developer ID, notarized download (recommended)   |

## What Jay needs first (one time)

1. **Apple Developer Program as an organization** (needs a D-U-N-S number). Put the team
   id in `DEVELOPMENT_TEAM` in `apple/Apps/project.yml`.
2. **App Store Connect:** create the iOS app record with the bundle id above.
3. **APNs key** (see "Phase 8" in `docs/forge-immersive.md`) on the API server.
4. **Developer ID Application certificate** for the Mac app, and an App Store Connect
   API key for notarization.

## Already done in the code

- Privacy manifests: `apple/Apps/iOS/PrivacyInfo.xcprivacy` and
  `apple/Apps/Mac/PrivacyInfo.xcprivacy`. No tracking, no third-party SDKs. Data
  collected, all linked to the account and only for app functionality: name, email,
  training answers and scores, push token, profile picture, support tickets and problem
  reports, the device/app details attached to them, arcade scores. UserDefaults reason
  `CA92.1`. No file-date or disk-space APIs (the saved-media size reads file sizes only).
- Privacy policy and terms links under the sign-in card and in Account (Apple wants the
  policy reachable inside the app). They open `/privacy` and `/terms` on the website.
- "Delete my account" in Account (guideline 5.1.1(v)). Accounts belong to the employer,
  so it opens a support ticket to the company's Forge admins, who carry it out with the
  data-erasure tools; the learner gets the ticket number.
- Version 1.0.0 (build 1) in `project.yml`.
- `ITSAppUsesNonExemptEncryption = NO` in both Info.plists (HTTPS and Apple's crypto
  only), so uploads skip the export question.
- No permission prompts at all: no camera, microphone, location, contacts or photo
  library. Join codes are scanned with the Camera app (it opens `forgeimmersive://`),
  and profile pictures come through the system photo picker, which needs no permission.
  The old camera usage text was removed because no code used the camera; App Review
  rejects permission strings for features that aren't there.
- Accessibility: Dynamic Type text styles (ForgeBrand), VoiceOver labels, a list
  alternative to every hazard hunt, Reduce Motion (no camera glides or pulsing),
  every orientation, iPhone Duo folded / unfolded / half-open layouts.
- Push entitlement (`aps-environment`); Xcode sets production for App Store builds.

## App Privacy answers (App Store Connect)

Use the same list as the privacy manifest: Contact info (name, email), User content
(photos: profile picture; customer support: tickets and problem reports; other: training
answers; gameplay content: arcade scores), Identifiers (device ID: push token),
Diagnostics (other diagnostic data: device and app version on a ticket). All "linked to
you", none "used to track you", purpose "App functionality".

## Before you press Submit

- [x] Apple Developer Program account; team id `8V5XV2A6KE` in `DEVELOPMENT_TEAM`.
- [ ] `FORGE_APPLE_APP_IDS=8V5XV2A6KE.com.soteriaforge.learner` on the storefront, so
      `/.well-known/apple-app-site-association` lists the app (Face ID sign-in).
- [x] APNs key on the API server (`APNS_KEY_ID`, `APNS_TEAM_ID`, `APNS_KEY`), set 2026-12-16.
- [ ] Privacy policy and terms pages live (they are drafts for counsel, see
      `docs/legal-pages.md`), and the same privacy URL in App Store Connect.
- [ ] Support URL in App Store Connect: `https://www.soteriaforge.online/support/help`.
- [ ] A review demo login on the demo tenant (below), checked the day you submit.
- [ ] Age rating questionnaire: no objectionable content; the arcade has no gambling.
- [ ] Screenshots (below), app icon is already in the asset catalog (1024 px, no alpha).
- [ ] After the first build is live: set `FORGE_IOS_LATEST_VERSION` and
      `FORGE_IOS_STORE_URL` on the server so the "update available" card works.

## Tests

- `swift test --package-path apple/ForgeKit` (after `scripts/build-apple-xcframework.sh`):
  the shared code, including session restore with no signal, ended sessions, MDM
  settings and Tenant ID / PIN entry from any number pad.
- UI tests in `apple/Apps/UITests` run the real app against a pretend server built into
  debug builds (`apple/Apps/iOS/UITestServer.swift`, launch argument `-ForgeUITest`).
  In Xcode: pick an iPhone or iPad simulator and press Cmd-U. CI runs them on both.

## Review notes to paste

> Forge Immersive is a workplace safety-training app. Accounts are created by the
> employer; there is no public sign-up. Demo account: <username / PIN and Tenant ID
> from a demo tenant>. To see a live class, open the join link in the notes or enter
> the join code shown on <demo URL>.

Create the demo tenant and keep its credentials out of git.

## Build and upload

```sh
scripts/build-apple-xcframework.sh
brew install xcodegen && xcodegen --spec apple/Apps/project.yml
open apple/Apps/ForgeImmersive.xcodeproj   # Product > Archive, then Distribute
```

Raise `MARKETING_VERSION` / `CURRENT_PROJECT_VERSION` in `project.yml` per upload.
Build with Xcode 27.1 or later and add `FORGE_DUO_SDK` to _Active Compilation
Conditions_ so the fold-aware layout is in the release (CI job `forgekit-duo` does).

## Screenshots

Needed sizes: 6.9" iPhone, 13" iPad. The app is laid out for every iPad (mini to
13-inch, portrait and landscape, Split View and Stage Manager windows): a sidebar when
the window is wide, a tab bar when it's narrow, and Home switches between one and two
columns by the window's real width. Take them in the simulator on the demo tenant: My
training, a lesson with a hunt, a live class answer, a crew game, the shared-iPad
sign-in.
