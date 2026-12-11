# Forge Engage on Zoom: setup

Forge Engage live classes can use Zoom for video instead of LiveKit. The Zoom meeting
is embedded in the Forge class page (Zoom Meeting SDK, Component View). The instructor
who starts the session joins as the **Zoom host**, so admitting from the waiting room,
muting, removing, spotlighting, screen sharing and recording are Zoom's own host
controls. Forge keeps its class controls as they are: blocks and stages, polls and
Threat Hunts, hand raise, huddle notes, attendance, removal and the debrief heat map.

The provider is chosen by one API setting, `ENGAGE_VIDEO_PROVIDER`: `livekit` (the
default) or `zoom`. LiveKit stays in place and works as before when it is selected.

You need two Zoom apps on the **same Zoom account that hosts the classes**. Both are
for this account only; neither is published to the Zoom App Marketplace.

| App                              | What Forge uses it for                                                                                                                                  |
| -------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Server-to-Server OAuth app       | Creates a meeting when a session starts, ends it when the session ends, and reads the host's ZAK so the instructor's browser starts the meeting as host |
| General app with the Meeting SDK | Its client secret signs the short-lived JWT each browser joins the meeting with                                                                         |

## Before you start

- A Zoom account on a paid plan (Pro or higher) with permission to build apps
  (account owner or admin, or a role with the "Server-to-Server OAuth app" privilege).
- The Zoom user(s) who will host the class meetings. Instructors do not need Zoom
  accounts: Forge starts each meeting as one of these host users. Zoom lets a user host
  one meeting at a time, so each host user runs one live class at a time. Use dedicated
  licensed users such as `classes1@yourdomain`, `classes2@yourdomain`, one per class you
  want to run at the same moment (see "Limits").
- In each host user's Zoom settings (web portal, Settings > Meeting), make sure these are
  **off**, or learners (who join with their Forge name, not a Zoom account) are refused:
  - "Only authenticated users can join meetings"
  - "Only authenticated users can join meetings from Web client"

## 1. Create the Server-to-Server OAuth app

1. Go to <https://marketplace.zoom.us/>, sign in, and choose **Develop > Build App**.
2. Choose **Server to Server OAuth App**, then **Create**. Name it "Soteria Forge
   Engage (server)".
3. **App credentials** page: copy the **Account ID**, **Client ID** and **Client
   Secret**. Keep the secret in your password manager; do not paste it into chat, email
   or tickets.
4. **Information** page: fill in the company name and the developer contact (required
   before activation).
5. **Scopes** page: **Add Scopes** and add exactly these three granular scopes:

   | Scope                         | Why                                                                           |
   | ----------------------------- | ----------------------------------------------------------------------------- |
   | `meeting:write:meeting:admin` | Create a meeting for the host user (`POST /v2/users/{userId}/meetings`)       |
   | `meeting:update:status:admin` | End the meeting when the session ends (`PUT /v2/meetings/{meetingId}/status`) |
   | `user:read:zak:admin`         | Read the host user's ZAK (`GET /v2/users/{userId}/token?type=zak`)            |

   Zoom names scopes in its scope picker by product ("Meeting", "User"); search for the
   exact names above. A missing scope shows up as a 503 from Forge and an
   `HTTP 400`/`HTTP 401` line in the API logs (Forge logs status codes, never tokens).

6. **Activation** page: **Activate your app**. Forge cannot get a token until the app is
   activated.

## 2. Create the General app with the Meeting SDK

1. In the Marketplace, **Develop > Build App** again, choose **General App**, then
   **Create**. Name it "Soteria Forge Engage (meetings)".
2. **Basic Information**:
   - How will the app be managed: **User-managed** is fine. It is used only for its
     Meeting SDK credentials and is never installed by users.
   - Copy the **Client ID** and **Client Secret** shown under **App Credentials**. (On
     older apps these are labelled "SDK Key" and "SDK Secret"; they are the same thing.)
   - OAuth redirect URL: Zoom requires one; enter your Forge site, for example
     `https://app.soteriaforge.online/engage`. Forge never uses it.
3. **Features > Embed**: turn on **Meeting SDK**. Leave the other features off.
4. **Scopes**: none are needed for the Meeting SDK join itself.
5. Do **not** submit the app for publishing. An unpublished Meeting SDK app can join
   meetings hosted on its own account, which is all Forge does. (Joining meetings on
   other accounts would need publishing and, from March 2026, an app privilege token.)

## 3. Which value goes where

| Environment variable     | Value                                                           | Secret               |
| ------------------------ | --------------------------------------------------------------- | -------------------- |
| `ENGAGE_VIDEO_PROVIDER`  | `zoom`                                                          | no                   |
| `ZOOM_ACCOUNT_ID`        | Server-to-Server app: Account ID                                | no, but keep private |
| `ZOOM_S2S_CLIENT_ID`     | Server-to-Server app: Client ID                                 | no, but keep private |
| `ZOOM_S2S_CLIENT_SECRET` | Server-to-Server app: Client Secret                             | **yes**              |
| `ZOOM_SDK_CLIENT_ID`     | General app: Client ID (SDK key). Sent to browsers as `sdkKey`. | no                   |
| `ZOOM_SDK_CLIENT_SECRET` | General app: Client Secret (SDK secret)                         | **yes**              |
| `ZOOM_HOST_USER`         | Email(s) of the host user(s), comma separated for several       | no                   |

`ZOOM_HOST_USER` defaults to `me`. For a Server-to-Server app `me` means the user who
created the app, which is often not the user you want hosting classes, so set it. List
several hosts comma separated (`classes1@yourdomain,classes2@yourdomain`): each new class
gets the first host that is not already running one, across every organisation on the
platform. When all are busy, the instructor is told to end another class first.

All of these go on the **`api` service** (Django). The learner web app needs nothing:
it gets everything it needs from the API at join time. Never put any of these in the
learner or admin app's environment.

## 4. Set the variables

Production runs on `soteriaforge.online`. Set the values wherever the API runs; never
paste them into chat, email or tickets.

**On your own server (VPS, `deploy/vps`).** SSH in, then for each name run the helper,
which asks for the value without showing it or keeping it in shell history:

```sh
cd /opt/soteriaforge
for name in ENGAGE_VIDEO_PROVIDER ZOOM_ACCOUNT_ID ZOOM_S2S_CLIENT_ID ZOOM_S2S_CLIENT_SECRET \
            ZOOM_SDK_CLIENT_ID ZOOM_SDK_CLIENT_SECRET ZOOM_HOST_USER; do
  deploy/vps/set-secret.sh "$name"
done
deploy/vps/deploy.sh
```

**On Railway.** Open the project, the environment (`production` uses the `api-prod`
service, `staging` the `api` service), **Variables**, and add each name and value with
**New Variable**; then deploy the service. Or with the Railway CLI:

Run these from a machine where the Railway CLI is logged in and linked to the project.
Each value is read from standard input, so it does not land in your shell history or
the process list. `--skip-deploys` stages them without a redeploy; deploy once at the
end.

Non-secret values (type the value after the command, or pipe it in):

```sh
printf 'zoom' | railway variable set ENGAGE_VIDEO_PROVIDER --stdin --service api --environment staging --skip-deploys
printf '%s' 'PASTE_ACCOUNT_ID' | railway variable set ZOOM_ACCOUNT_ID --stdin --service api --environment staging --skip-deploys
printf '%s' 'PASTE_S2S_CLIENT_ID' | railway variable set ZOOM_S2S_CLIENT_ID --stdin --service api --environment staging --skip-deploys
printf '%s' 'PASTE_SDK_CLIENT_ID' | railway variable set ZOOM_SDK_CLIENT_ID --stdin --service api --environment staging --skip-deploys
printf '%s' 'classes@yourdomain' | railway variable set ZOOM_HOST_USER --stdin --service api --environment staging --skip-deploys
```

Secrets: copy the secret to the clipboard from your password manager, then (macOS):

```sh
pbpaste | railway variable set ZOOM_S2S_CLIENT_SECRET --stdin --service api --environment staging --skip-deploys
pbpaste | railway variable set ZOOM_SDK_CLIENT_SECRET --stdin --service api --environment staging --skip-deploys
```

(Copy the second secret before running the second line.) Clear the clipboard after.
On Linux use `xclip -o -selection clipboard` or `wl-paste` in place of `pbpaste`.

Then deploy the `api` service once (for example from the Railway dashboard) so it picks
the variables up. `ENGAGE_VIDEO_PROVIDER` is validated at startup: any value other than
`livekit` or `zoom` stops the API from booting, so a typo is caught by the health check
instead of silently picking a provider.

To go back to LiveKit, set `ENGAGE_VIDEO_PROVIDER` to `livekit` (the Zoom values can
stay). Sessions already running on Zoom keep running on Zoom until they end.

## 5. Check it works

First check the settings from the API's shell. It prints which values are set (never
the values), whether Zoom accepts the Server-to-Server credentials, and whether each host
user's ZAK can be read; `--test-meeting` also creates a meeting and ends it:

```sh
python manage.py zoom_check --test-meeting
# VPS:     docker compose -f deploy/vps/compose.yaml exec api python manage.py zoom_check --test-meeting
# Railway: railway ssh --service api-prod -- python manage.py zoom_check --test-meeting
```

Then try a class:

1. As an instructor, open **Engage**, join a classroom and **Start session**. The API
   creates the Zoom meeting; the video area loads Zoom and you join as host (the Zoom
   toolbar shows host options such as **Security**, **Participants > Admit**, **Record**).
2. As a learner in the classroom's cohort, join the same classroom. You land in the Zoom
   waiting room; admit yourself from the host's Participants panel.
3. Run a poll from Forge: the learner answers it beside the Zoom video.
4. **End session** in Forge: the Zoom meeting ends for everyone.

If the embedded meeting cannot start (blocked third-party cookies, an old browser, a
Zoom outage), the page shows the reason and an **Open in Zoom** link to the same meeting.
For the host, that link only keeps host controls when opened while signed in to Zoom as
`ZOOM_HOST_USER`.

## How it behaves

- **Meeting lifecycle.** One Zoom meeting per Forge session: created when the session
  starts (waiting room on, join before host off, mute on entry, a random 10 character
  passcode, no registration, no Zoom sign-in required, no auto-recording) and ended when
  the session ends. If Zoom cannot create the meeting, the session is not started and the
  instructor sees "Zoom classrooms are unavailable right now". If Zoom cannot end it, the
  Forge session still ends and Zoom closes the empty meeting on its own.
- **Who gets what.** `GET /api/engage/sessions/<id>/zoom` returns the join payload
  (signed JWT, meeting number, passcode, join URL, name, email) only to members who may
  join the classroom under the same rules as LiveKit: same tenant, in the classroom's
  cohort (or staff), and not removed from the session. The instructor who started the
  session also gets the host's ZAK and role 1 (host). Everyone else, other staff
  included, joins as a participant; the host can make them co-host in Zoom. It answers
  404 when the session is not a Zoom session (or the provider is not `zoom`) and 409 once
  the session has ended. Passcodes and ZAKs are never put in the shared session state,
  logs or audit entries, and the responses are `Cache-Control: no-store`.
- **Signatures.** HS256 JWTs signed with `ZOOM_SDK_CLIENT_SECRET`, claims `appKey`,
  `sdkKey` (both the SDK client id), `mn`, `role`, `iat` (30 s in the past), `exp` and
  `tokenExp` (2 hours later).
- **Forge controls on Zoom.** Hand raise, activities, huddle notes, attendance
  heartbeats and the heat map work exactly as on LiveKit. **Remove** in Forge marks the
  learner removed: their page leaves the Zoom meeting and the zoom endpoint refuses them
  for the rest of the session; remove them in Zoom too if they joined another way.
  **Mute** is a Zoom host control, so Forge hides its own Mute button on Zoom sessions.
  State updates reach browsers by the 5 second poll (there is no LiveKit data channel).

## Limits and trade-offs

- **One class per host user.** Zoom allows a user to host one meeting at a time, so the
  number of Zoom classes that can run at once (platform-wide) is the number of host users
  in `ZOOM_HOST_USER`. Each host user needs a Zoom license.
- **No cross-origin isolation.** The page is served without COOP/COEP headers (see
  `docker/nginx.conf`): they would break LMS framing and cross-origin assets. The Zoom web
  SDK then runs without SharedArrayBuffer: no 720p sending, a smaller gallery view, no
  virtual backgrounds. Turning them on would need a dedicated, isolated page.
- **Download size.** The Zoom SDK (about 3.5 MB, React included) is loaded only when a
  Zoom class is joined, never in the initial bundle, and is left out of the service
  worker's prefetch.
- **Network.** Browsers reach `*.zoom.us` and `source.zoom.us` directly; nothing is
  proxied. There is no CSP today; if one is added, allow those origins (see
  `docker/nginx.conf`).
- **Data.** Learner display names and email addresses are given to Zoom when they join.
