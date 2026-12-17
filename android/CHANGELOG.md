# Forge Immersive for Android: changelog

Each Play upload raises `versionCode` and `versionName` in `app/build.gradle.kts`
and gets an entry here. The repository-wide log is the root `CHANGELOG.md`.

## 0.1.0 (versionCode 1), unreleased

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
