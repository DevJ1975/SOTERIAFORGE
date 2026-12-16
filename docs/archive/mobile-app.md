# Soteria Forge for iPhone and iPad (retired Capacitor shell)

> **Retired (2026-12-09).** The iPhone / iPad app is now the native Swift
> **Forge Immersive** app in `apple/` (see `docs/forge-immersive.md`, `docs/app-store.md`
> and `docs/apple-mdm.md`). The Capacitor shell (`apps/learner/ios`,
> `capacitor.config.ts`, `learner:build:native`, `cap-sync`) and the older `mobile/`
> SwiftUI / Compose slice were removed. The backend parts below still serve the Swift
> app: email-code sign-in, `client: "mobile"` refresh in the body, the device tenant,
> and `/api/sync/batch`. The tables describing the web-view build are history.

## How it works

|                | Web learner portal                 | iPhone / iPad app                                                                                                |
| -------------- | ---------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| Build          | `nx run learner:build`             | `nx run learner:build:native` (`environment.native.ts`)                                                          |
| Served from    | `<tenant>.soteriaforge.com`        | `capacitor://localhost`, files inside the app                                                                    |
| Tenant         | From the subdomain                 | From who signs in; remembered on the device (`TenantService.setDeviceTenant`)                                    |
| Sign-in        | Email + password (+ MFA for staff) | Work email + emailed 6-digit code (`/api/auth/email/*`)                                                          |
| Refresh token  | HttpOnly cookie                    | iOS Keychain (`NATIVE_TOKEN_VAULT`, `capacitor-secure-storage-plugin`), sent in the body with `client: "mobile"` |
| Service worker | Yes                                | No (the app bundle already works offline)                                                                        |

### Email-code sign-in (backend: `apps/accounts/email_code.py`)

1. `POST /api/auth/email/start {email}` always answers 202 with the same body. If the
   email belongs to an active learner in an active tenant, it emails a 6-digit code
   (10 minutes, 5 tries, a new code replaces the old one, at most one every 30 s).
   Staff accounts get an email telling them to use their password instead.
2. `POST /api/auth/email/verify {email, code, client}` returns tokens, or, when the
   email is a learner in several tenants, `{chooseTenant, ticket, tenants}`.
3. `POST /api/auth/email/choose {ticket, tenant, client}` finishes in the picked tenant
   (the ticket works once, for 5 minutes).

Only a keyed hash of the code is stored (`EmailSignInCode`). Rates:
`FORGE_EMAIL_CODE_START_RATE` (10/hour per IP), `FORGE_EMAIL_CODE_VERIFY_RATE`
(30/min). Audit events: `auth.email_code.sent`, `auth.login` with `via=email_code`.

The API allows the app's origin `capacitor://localhost` in CORS.

## Build and run on a Mac

Needs Xcode 26+, and Node 24+ for the Capacitor CLI.

```bash
npm ci
npx nx run learner:cap-sync          # native build, then copies it into apps/learner/ios
cd apps/learner && npx cap open ios  # opens Xcode
```

In Xcode pick an iPhone or iPad simulator and press Run. For a real device, set your
team under Signing & Capabilities (bundle id `com.soteriaforge.learner`).

To point the app at staging, change `apiBaseUrl` in
`apps/learner/src/environments/environment.native.ts` before `cap-sync`.

Try the flow in a desktop browser without Xcode: `npx nx serve learner -c native`
(the refresh token is then kept in memory only).

## Offline sync queue

`SyncQueue` (`apps/learner/src/app/sync/`) records completions, progress and bookmarks
made offline, sealed in IndexedDB, and sends them to `POST /api/sync/batch` when a
connection is back. Its rules are the Rust crate `rust/forge-sync`, compiled to
WebAssembly for the app and to a Python wheel for the API, so both sides decide the
same way (see `rust/README.md`). The endpoint answers 503 until the API image ships
the `forge_sync` wheel; the queue then just waits. "Mark as complete" still uses
`CompletionOutbox` until that wheel is live, then moves to `SyncQueue`.

## Not done yet (next phases)

- Face ID unlock of the saved session; iPad two-column layout and iPhone tab bar.
- Tenant branding loads at app start, so a first sign-in shows Forge colours until
  the next launch.
- Shared-device mode (Tenant ID setup, admin approval, crew PIN lock screen, auto
  sign-out) — needs PR 29.
- Offline downloads, offline quizzes, moving `CompletionOutbox` onto `SyncQueue`; push reminders; App Store
  submission (needs the Apple Developer account and final privacy and terms pages).
