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
  training answers and scores, push token. UserDefaults reason `CA92.1`.
- `ITSAppUsesNonExemptEncryption = NO` in both Info.plists (HTTPS and Apple's crypto
  only), so uploads skip the export question.
- Camera usage text (QR join codes). No microphone, location, contacts or photos.
- Accessibility: Dynamic Type text styles (ForgeBrand), VoiceOver labels, a list
  alternative to every hazard hunt, Reduce Motion (no camera glides or pulsing),
  every orientation, iPhone Duo folded / unfolded / half-open layouts.
- Push entitlement (`aps-environment`); Xcode sets production for App Store builds.

## App Privacy answers (App Store Connect)

Use the same list as the privacy manifest: Contact info (name, email), User content
(other: training answers), Identifiers (device ID: push token). All "linked to you",
none "used to track you", purpose "App functionality".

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

Needed sizes: 6.9" iPhone, 13" iPad. Take them in the simulator on the demo tenant: My
training, a lesson with a hunt, a live class answer, a crew game, the shared-iPad
sign-in.
