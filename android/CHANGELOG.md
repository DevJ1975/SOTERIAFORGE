# Forge Immersive for Android: changelog

Each Play upload raises `versionCode` and `versionName` in `app/build.gradle.kts`
and gets an entry here. The repository-wide log is the root `CHANGELOG.md`.

## 0.1.0 (versionCode 1), unreleased

Phase 0: the foundations. Not on Google Play yet.

- The app opens on phones, tablets and foldables with the Forge brand colors and a
  welcome screen in English and Spanish.
- The Rust lesson engine runs on the phone through Kotlin bindings (the welcome
  screen shows its lesson format).
- ForgeKit for Android: API client, every sign-in path (password, authenticator
  code, email code, tablet PIN), Keystore-encrypted sign-in storage, brand tokens.
- Tests on every pull request: 34 ForgeKit tests on the real Rust core, Compose
  screen tests at phone and open-Fold sizes, Android lint.
