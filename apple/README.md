# Forge Immersive for Mac, iPhone and iPad

Native Swift apps on the Forge API (plan and format: `docs/forge-immersive.md`).

| Path                                    | What                                                                                                                                                                                                                                                                                |
| --------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `ForgeKit/`                             | Swift package both apps share: `ForgeCore` (the Rust core: lessons, plans, edit ops, grading, sync), `ForgeAPI` (API client: bearer, `X-Forge-Tenant`, refresh on 401), `ForgeAuth` (Keychain tokens; staff email + password + MFA; learner email code; shared-iPad username + PIN) |
| `Apps/project.yml`                      | XcodeGen spec for **ForgeImmersiveMac** (studio and presenter, macOS 14+) and **ForgeImmersive** (learner, iOS / iPadOS 17+, bundle `com.soteriaforge.learner`)                                                                                                                     |
| `../rust/forge-native/`                  | UniFFI bindings of `forge-deck` and `forge-sync`                                                                                                                                                                                                                                    |
| `../scripts/build-apple-xcframework.sh` | Builds `ForgeCoreFFI.xcframework` and the generated Swift bindings                                                                                                                                                                                                                  |

## Build on a Mac

```bash
# once: Xcode 16+, Rust (rustup), XcodeGen
brew install xcodegen
scripts/build-apple-xcframework.sh          # Rust core for iOS, simulator and macOS
swift test --package-path apple/ForgeKit    # ForgeKit tests on macOS
xcodegen --spec apple/Apps/project.yml
open apple/Apps/ForgeImmersive.xcodeproj
```

Run the script again after any change under `rust/forge-deck`, `rust/forge-sync` or
`rust/forge-native`. The XCFramework, the generated bindings and the `.xcodeproj` are
build outputs and are not committed.

The apps talk to `https://api.soteriaforge.com`. To point them elsewhere (staging):
`defaults write com.soteriaforge.immersive.mac forgeAPI https://api-staging-12cc.up.railway.app`
(Mac) or set `forgeAPI` in the iOS app's user defaults from a debug build.

## CI

`.github/workflows/apple.yml` (macOS runner) checks the test fixtures match the Rust
ones, builds the core, runs ForgeKit tests on macOS and an iPad simulator, and builds
both apps unsigned.

## Not set up yet (needs Jay)

- **Apple Developer Program, organization enrollment** (needs the company's D-U-N-S
  number). Then: the team id goes in `Apps/project.yml` (`DEVELOPMENT_TEAM`), bundle ids
  `com.soteriaforge.immersive.mac` and `com.soteriaforge.learner` are registered, and an
  App Store Connect API key is added as repository secrets for a TestFlight lane.
- The Mac app ships as a Developer ID signed, notarized download (decided default); the
  learner app through the App Store plus Apple Business Manager / MDM.

## Status

Phase 0: the package, the two app shells (sign-in, and a screen listing the sample
lesson's scenes through the Rust core) and CI. Nothing here has been compiled yet: the
cloud workspace these were written in has no Swift toolchain, so the first macOS CI run
is the first build.
