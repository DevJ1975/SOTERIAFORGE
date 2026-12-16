# Fingerprint and face sign-in (passkeys)

Forge members can sign in with their fingerprint or face instead of typing a password.
This works through **passkeys**, the industry standard (WebAuthn) that Apple, Google,
Samsung and Microsoft all support:

| Device                                                      | What the person sees                                   | Where the passkey is saved                                |
| ----------------------------------------------------------- | ------------------------------------------------------ | --------------------------------------------------------- |
| Mac (Safari or Chrome)                                      | Touch ID on the keyboard, or the Mac password          | iCloud Keychain (or Chrome's password manager)            |
| iPhone / iPad                                               | Face ID or Touch ID                                    | iCloud Keychain, so it appears on all their Apple devices |
| Samsung Galaxy phone or tablet (Chrome or Samsung Internet) | Fingerprint or face unlock                             | Google Password Manager or Samsung Pass                   |
| Other Android phones                                        | Fingerprint or face unlock                             | Google Password Manager                                   |
| Windows PC                                                  | Windows Hello (face, fingerprint or PIN)               | Windows, or the person's phone                            |
| Any computer without a reader                               | "Use a phone or tablet": scan a QR code with the phone | The phone                                                 |

The fingerprint or face never leaves the device. Forge only stores a public key.

## How to use it (for Jay and for customers)

### Turn it on for yourself

**Important: a passkey has to be saved on a device before you can use it.** Clicking
"Sign in with fingerprint or face" on a Mac that has no Forge passkey yet only shows
Apple's "You don't have any passkeys saved for this website" box. Close it (Cancel) and
sign in with your password first.

**The quick way (since 2026-12-16).** On a Mac with Touch ID, an iPhone or iPad, a
Windows PC with Windows Hello, or a Samsung or other Android phone:

1. Sign in with your email and password (plus your authenticator code if asked).
2. Forge asks **"Sign in with your fingerprint or face next time?"**
3. Click **Turn it on**, then touch Touch ID (or look at the phone for Face ID, or use
   your fingerprint or Windows Hello).
4. Done. Next time, click **Sign in with fingerprint or face** instead of typing your
   password.

Forge asks once per device. If you click **Not now**, it won't ask again on that device;
use the Security page below instead. It doesn't ask on the PIN tab, on shared
computers with no fingerprint or face reader, or for PIN-only and demo accounts.

**The Security page way** (any time, or on a device where you clicked Not now):

1. Sign in the normal way (email and password, plus your authenticator code if asked).
2. Open **Security**. In the admin app and the platform console it is the "Security"
   link at the top right. In the learner portal it is under your profile menu.
3. Find **Fingerprint and face sign-in (passkeys)**.
4. Type your current password (Forge asks so that someone who borrows a signed-in
   computer can't add their own fingerprint to your account).
5. Optional: give it a name, like "Work MacBook" or "Galaxy S26". If you leave it
   blank, Forge names it after the device.
6. Click **Add a passkey for this device**.
7. Your device asks for Touch ID, Face ID, your fingerprint or Windows Hello. Do it.
8. You'll see "Passkey added" and the new passkey in the list.

Repeat on each device you use. On Apple devices with iCloud Keychain turned on, one
passkey shows up on all of your Apple devices automatically. Samsung and Android work
the same way with Google Password Manager.

### Sign in with it

1. Go to your normal Forge sign-in page (your company's site, the admin site, or
   app.soteriaforge.online for the platform console).
2. Click **Sign in with fingerprint or face** (under the normal Sign in button).
3. Pick your account if your device asks, then use your face or finger.
4. You're in. There is no authenticator code step: the passkey already counts as two
   factors (your device plus your face or finger).

Your password keeps working. Use it on any device that doesn't have your passkey.

If you close the device's box, or the device has no Forge passkey yet, the sign-in page
says so and explains how to set one up (sign in with your password, then click **Turn it
on**). Browsers report "no passkey here" and "you pressed Cancel" the same way on
purpose, so Forge can't tell which one happened and mentions both.

### Rename or remove one

On **Security**, each passkey has **Rename** and **Remove**. Remove one when you sell,
lose or replace a device. Removing it from Forge does not delete it from the device;
you can also delete it there (iPhone: Settings > Passwords; Samsung: Settings >
Google > Passwords, or Samsung Pass; Mac: System Settings > Passwords).

### A worker lost their phone

A tenant admin opens **People** in the admin app, finds the person and clicks
**Reset sign-in**. That removes their authenticator app and all of their passkeys and
signs them out everywhere. They then sign in with their password and set things up
again. (Only a platform admin can reset another tenant admin. Nobody can reset
themselves this way: use your own Security page.)

## Rules Forge follows (the plan, decided 2026-12-12)

- **One passkey for every Forge site.** Passkeys belong to `soteriaforge.online` (the
  `FORGE_PASSKEY_RP_ID` setting, which defaults to `FORGE_ROOT_DOMAIN`). So a passkey made
  on `acme.soteriaforge.online` also works on `acme.admin.soteriaforge.online`, and a
  platform admin's passkey works in the console and in any tenant. (The platform
  _password_ stopped working on company sign-in pages on 2026-12-15; a passkey was kept
  because it can't be typed into a fake page or reused from a leak.) The API only accepts passkey answers from the Forge app sites
  (the same list that may call the API). Pages on `content.`, `files.`, `api.` and
  similar hosts can't use them, so an uploaded SCORM package can't fake a sign-in.
- **A passkey from another company is refused** with a clear message: a learner at
  Acme can't sign in on Lakewood's site with their Acme passkey.
- **Face or finger is always required** ("user verification"), so a passkey counts as
  two-step sign-in. Admins still need their authenticator app set up, because password
  sign-in still asks for its code. A passkey just skips that step.
- **Not on shared tablets.** The "Username & PIN" tab never shows the passkey button,
  and PIN-only accounts (no email) can't add passkeys. A passkey saved on a shared iPad
  would open for anyone who knows that iPad's passcode. Demo logins (shared by
  prospects) can't add passkeys either.
- **Password stays** as the fallback everywhere.
- **Lost device:** the admin app's People page has **Reset sign-in** (new): it clears the
  authenticator app and passkeys and signs the person out everywhere.
- **Audit log** records every passkey added, renamed, removed and failed, and each
  sign-in shows `via: passkey`. Controls matrix row AC-16.
- Up to 10 passkeys per person (`FORGE_PASSKEYS_PER_MEMBER`).

## Settings (server)

None are needed on the VPS: the defaults work for `soteriaforge.online`.

| Setting                      | Default             | What it does                                                                                                                        |
| ---------------------------- | ------------------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| `FORGE_PASSKEYS_ENABLED`     | `true`              | `false` hides nothing in the apps but makes the API refuse passkey sign-in (password still works)                                   |
| `FORGE_PASSKEY_RP_ID`        | `FORGE_ROOT_DOMAIN` | The domain passkeys belong to. **Never change it after people add passkeys**: changing it makes every existing passkey stop working |
| `FORGE_PASSKEY_RP_NAME`      | `Soteria Forge`     | The name the device shows in its prompt                                                                                             |
| `FORGE_PASSKEY_SIGN_IN_RATE` | `30/min`            | Passkey sign-in attempts per IP address                                                                                             |
| `FORGE_PASSKEYS_PER_MEMBER`  | `10`                | Most passkeys one person can add                                                                                                    |

Old one-time challenges are deleted by the daily `purge_expired` job.

## How to ship it to the server

1. Merge the pull request into `main`.
2. In the Coolify terminal: `cd /opt/soteriaforge/deploy/vps && bash deploy.sh`.
   The deploy runs the database migration (`accounts 0014_passkeys`) and installs the
   new Python package (`webauthn`) automatically.
3. Check: open your admin site, go to **Security**, add a passkey on your Mac, sign out,
   and sign back in with **Sign in with fingerprint or face**.

## Not built yet

- **Forge Immersive Apple apps** (PR 58, not merged). The web passkeys above already work
  in Safari on iPhone, iPad and Mac. For the native apps, once PR 58 lands: add Face ID /
  Touch ID with `AuthenticationServices` (`ASAuthorizationPlatformPublicKeyCredentialProvider`)
  against the same API endpoints, plus the "Associated Domains" entitlement
  `webcredentials:soteriaforge.online`. That needs an `apple-app-site-association` file
  served at `https://soteriaforge.online/.well-known/apple-app-site-association` with
  **no redirect** (today the apex redirects to www in Traefik, so that one path needs an
  exception), and the native app's origin added to the passkey allow-list.
- Passkey suggestions inside the email field (browser "autofill" mode). Today it is a
  button.
- Company sign-in (PR 88, not merged): when a company requires SSO, passkeys should
  follow the same rule. Revisit when PR 88 merges.

## API (for developers)

| Method and path                            | Who       | What                                                                                                                                              |
| ------------------------------------------ | --------- | ------------------------------------------------------------------------------------------------------------------------------------------------- |
| `POST /api/auth/passkeys/sign-in/options`  | anyone    | A one-time challenge (`challengeId`, `publicKey` options JSON)                                                                                    |
| `POST /api/auth/passkeys/sign-in`          | anyone    | `challengeId`, `credential` (browser answer JSON), `tenant`, `client`; returns the normal tokens. 401 bad passkey, 403 `code: other_organization` |
| `GET /api/auth/passkeys`                   | signed in | `passkeys`, `canAdd`, `reason`, `needsPassword`                                                                                                   |
| `POST /api/auth/passkeys/register/options` | signed in | `password` (when the account has one); returns options                                                                                            |
| `POST /api/auth/passkeys/register`         | signed in | `challengeId`, `credential`, optional `name`                                                                                                      |
| `PATCH /api/auth/passkeys/<id>`            | owner     | `name`                                                                                                                                            |
| `DELETE /api/auth/passkeys/<id>`           | owner     | removes it                                                                                                                                        |

Code: `backend/apps/accounts/passkeys.py`, `libs/auth/src/lib/passkeys.ts`,
`AuthService.signInWithPasskey/addPasskey`, `libs/auth-ui` login and security pages.
Tests: `backend/tests/test_passkeys.py` (a software authenticator builds real signed
answers), `libs/auth/src/lib/passkeys.spec.ts`, `libs/auth-ui/src/lib/login-passkey.spec.ts`.
