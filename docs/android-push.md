# Android notifications (Firebase Cloud Messaging)

The Forge Immersive Android app gets the same notifications as the iPhone app: class
invites, training that is due, and messages ("announcements") from a company admin or
from Soteria Forge. The server sends them through Google's Firebase Cloud Messaging
(FCM), because that is the only way to wake an Android app that isn't open.

We use Firebase for delivery and nothing else: no Analytics, no Crashlytics, no
Firebase sign-in. The app turns Firebase Analytics collection off in its manifest.

Until the steps below are done, everything else works and Android phones simply get no
notifications (the server skips them the same way it skips iPhones without an APNs key).

## What you need to do (once)

### 1. Make a Firebase project

1. Go to <https://console.firebase.google.com> and sign in with the Google account
   that will own the Play listing (it can be changed later).
2. **Create a project**. Name it `Soteria Forge`. Turn **Google Analytics off** when
   asked; we don't use it.
3. In the project, click the Android icon (**Add app**):
   - Package name: `com.soteriaforge.learner` (exactly this)
   - Nickname: `Forge Immersive`
   - Skip the SHA-1 step and the `google-services.json` download. We don't commit that
     file; the four values the app needs go in as build settings (step 3 below).
4. Open **Project settings** (gear icon) > **General** and note, under "Your apps":
   - **App ID** (looks like `1:123456789012:android:abc123...`)
   - **Project ID** (looks like `soteria-forge-1a2b3`)
   - **Web API Key** (starts `AIza...`)
   - On the **Cloud Messaging** tab: **Sender ID** (a 12-digit number)

### 2. Give the server a key that can send

1. **Project settings** > **Service accounts** > **Generate new private key**. A JSON
   file downloads. Treat it like a password.
2. Squash it onto one line (the server's `.env` holds one line per setting):

   ```sh
   jq -c . ~/Downloads/soteria-forge-*.json | pbcopy     # Mac: copies it
   ```

3. On the server:

   ```sh
   cd /opt/forge && deploy/vps/set-secret.sh FCM_SERVICE_ACCOUNT    # paste, Enter
   deploy/vps/deploy.sh
   ```

4. Delete the downloaded file from your computer once it works.

The key only needs the role **Firebase Cloud Messaging API Admin**. The one Firebase
generates has more; if your IT people prefer, make a separate service account in
Google Cloud IAM with just that role and use its key instead.

### 3. Build the app with the Firebase values

These are not secrets (they ship inside every copy of the app), but they belong to the
Firebase project, so they live outside git. Put them in `~/.gradle/gradle.properties`
on the machine that builds releases (or as CI variables):

```properties
forge.fcm.appId=1:123456789012:android:abc123...
forge.fcm.projectId=soteria-forge-1a2b3
forge.fcm.apiKey=AIza...
forge.fcm.senderId=123456789012
```

A build without them works and simply never asks for a notification token, which is
how CI and most developer builds run.

## How it works

1. After sign-in the app asks Android for a notification token (Android 13 and up also
   show the "Allow notifications?" prompt once) and sends it to `POST /api/notify/devices`
   with `platform: "android"`. A new token (Google rotates them) is sent again.
2. Sign-out deletes the token on the server first, so a shared tablet stops getting the
   last person's notifications.
3. The `send_push` job (every minute, `jobs.sh`) sends each waiting notification to the
   person's devices: Apple ones through APNs, Android ones through FCM
   (`backend/apps/notify/fcm.py`). A token Google says is gone (`UNREGISTERED`) is
   deleted; a busy or failing Google is tried again next run.
4. A notification carries a `link` such as `forgeimmersive://messages?id=...` or
   `forgeimmersive://training?course=...`. Tapping it opens the app on that page.
5. Messages (the bell on Home) are read from `GET /api/announcements`. Which ones were
   opened is kept on the phone per person; the server doesn't track reads.

## Checking it

- On the server: `docker compose exec api python manage.py send_push` sends whatever is
  waiting and prints `push: N sent, N to retry, N skipped`. "Skipped" with nothing sent
  usually means neither `APNS_KEY` nor `FCM_SERVICE_ACCOUNT` is set.
- On a phone: sign in, then send yourself an announcement from the admin app's
  Announcements page. It should arrive within a minute, even with the app closed.
- Android **Settings > Apps > Forge Immersive > Notifications** shows the "Training and
  messages" channel. If a learner turned it off there, nothing shows, by design.
