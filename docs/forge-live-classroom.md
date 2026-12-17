# Forge Live Classroom

Forge's own live virtual classroom: the trainer runs the room (lobby, lock, mic and
share rights, spotlight, hand queue), sends crews to breakout rooms, runs picture polls
and the Forge class games, shares slides, videos or a screen, and signs people off for
a real training record and certificate at the end.

- **Plan and spec** (approved by Jay 2026-12-17, "Proceed"):
  [Forge Live Classroom: plan and spec](https://claude.ai/artifact/9oUWdFu8DYdpQd7WURjWAD).
- **Today's classroom** (what already works): [video-classrooms.md](video-classrooms.md).

## How it is built

Two halves, on purpose:

| Part                   | Does                                                                                                                     | Lives in                                            |
| ---------------------- | ------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------- |
| Media server (LiveKit) | Moves audio and video. Enforces who may publish what. Knows nothing about crews, games or credit.                        | Forge VPS in beta, own VPS later: `deploy/livekit/` |
| Media contract         | The few calls Forge makes to the media server: tokens, publish rights, mute, remove, ping, connection check.             | `backend/apps/engage/media.py`                      |
| Classroom rules (Rust) | Who may talk or share right now, how breakout rooms are filled, what the sign-off suggests. Same answer on every device. | `rust/forge-live`                                   |
| Everything else        | Rooms, sessions, activities, games, attendance, scores, credit, certificates.                                            | `backend/apps/engage/`, Postgres                    |

A future Forge-built Rust media server would only have to provide the calls listed at
the top of `media.py`. Until then LiveKit does the hard part (smooth video on bad Wi-Fi,
the phone SDKs, recording, the TURN relay).

## Phase 0: what this phase adds

| What                                   | Where                                                                                                                                                          |
| -------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `forge-live` Rust crate                | `rust/forge-live`: media policy, breakout planning, credit suggestion. 21 tests.                                                                               |
| Live publish rights                    | `media.set_publish_rights(room, identity, sources)`: used by "mute all" in Phase 1.                                                                            |
| Connection check API                   | `POST /api/engage/connection-check`: a private throwaway room of one, 2-minute token.                                                                          |
| "Check this device" page               | Learner app `/engage/check`, linked from Engage. Green / yellow / red, Listen, copy for IT.                                                                    |
| Media server on the current VPS (beta) | `deploy/livekit/setup-same-host.sh` + `compose.same-host.yaml` (`configure.py --layout same-host`); `video`/`turn` reserved. Own-server layout kept for later. |

Not in this phase: the host-rule change (only instructors and superadmins host) is in
PR 160, the trainer portal. Nothing on the trainer's or learner's class screen changes
yet; that starts in Phase 1.

## Setting up the media server (Jay)

**During the beta the media server runs on the current Forge VPS**, beside the app
(Jay, 2026-12-17: "build it and I'll upgrade to the second server later"). It is set up
so moving it to its own server later is a config change, not a code change (see
[Moving to its own server](#moving-to-its-own-server-later)).

How it fits on one box: LiveKit runs with host networking (WebRTC needs the real public
IP and UDP ports). The Coolify proxy (Traefik), which already owns port 443, gets two
extra routes: `video.soteriaforge.online` (HTTPS) and `turn.soteriaforge.online` (a TCP
route picked by TLS name, for the backup relay on 443). No DNS change is needed: the
Bluehost wildcard already points both names at this server. `video` and `turn` are
reserved so no company can take them as its address.

About 15 minutes. Every step is safe to run again.

### 1. Deploy this code

Merge PR 164, then on the server (Coolify > Servers > localhost > Terminal):

```bash
cd /opt/soteriaforge
bash deploy/vps/deploy.sh
```

### 2. Run the setup script

```bash
cd /opt/soteriaforge
sudo bash deploy/livekit/setup-same-host.sh
```

It prints each step. In order, it:

1. Finds the server's public IP and the Coolify proxy's network.
2. Checks the media ports are free.
3. Opens the media ports in ufw. 7881/tcp, 7882/udp and 3478/udp are open to everyone. 7880 and 5349 are open only to the proxy's network, never the internet.
4. Writes the private keys to `deploy/livekit/runtime/`. It never overwrites them.
5. Adds the two proxy routes.
6. Starts LiveKit.
7. Puts the four `LIVEKIT_*` values into `deploy/vps/.env` and restarts the API.
8. Checks that both names answer with a valid certificate.

You never see or paste a secret.

If step 8 says the certificate isn't ready, run `docker restart coolify-proxy`, wait a
minute and run the script again. Keep a copy of `deploy/livekit/runtime/` somewhere
safe: it holds the media keys.

To undo it all:

```bash
docker compose -f deploy/livekit/compose.same-host.yaml down
rm /data/coolify/proxy/dynamic/forge-media.yaml
```

### 3. Check a device

Sign in to the learner app, open **Engage**, and tap **Check this device**
(`/engage/check`). It joins a private room of one, tries each route and shows:

- ✅ **Ready**: everything works.
- ⚠️ **Works, needs a fix**: classes will run, but something needs attention: the camera, the fast route or the backup route. Locked-down plant Wi-Fi usually shows yellow on "Connect live video" and green on "Backup route (port 443)". That is fine: it means the relay is doing its job.
- ⛔ **Blocked**: classes will not work on this network. **Copy results for IT** gives the site's IT person a plain-text report to paste into a ticket.

Try it on your Mac on home Wi-Fi, your iPhone on cellular, and an iPad.

### 4. The locked-down Wi-Fi test (port 443 only)

This proves the backup route works when a company firewall blocks everything except
normal web traffic. It blocks your Mac from reaching **only the Forge server**
(162.214.173.240) on anything but TCP 443. The rest of your Mac keeps working, and
the Forge app itself only uses 443 anyway.

```bash
printf 'block drop out quick proto udp from any to 162.214.173.240\nblock drop out quick proto tcp from any to 162.214.173.240 port != 443\n' \
  | sudo pfctl -ef -
```

Now run **Check this device** in Chrome. Expected results:

- "Connect live video": yellow or green.
- "Backup route (port 443)": **green**.
- Overall: **not** blocked.

Then join a test class from that Mac and from your phone (on cellular, which is not blocked) and talk for a minute.

Put your Mac back to normal afterwards. This restores Apple's own firewall rules:

```bash
sudo pfctl -f /etc/pf.conf && sudo pfctl -d
```

### 5. A small load test

With the media server on the app's own box, run the load test from **your Mac**, not
the server: on the server it would fight the app for CPU and measure nothing real. A
home connection can't upload 21 cameras, so this sends 4 cameras and has 17 people
watching, which is roughly a trainer plus a few learners with cameras on. Install the
LiveKit tool once (`brew install livekit-cli`). Then in Terminal, from a copy of
`deploy/livekit/runtime/forge-api.env` (copy the four lines from the server with
`cat deploy/livekit/runtime/forge-api.env`, keep them private, and delete the file
after):

```bash
set -a; source forge-api.env; set +a
lk perf load-test --url "$LIVEKIT_URL" --api-key "$LIVEKIT_API_KEY" --api-secret "$LIVEKIT_API_SECRET" \
  --room forge-load-test \
  --video-publishers 4 --audio-publishers 4 --subscribers 17 \
  --simulate-speakers --duration 5m
```

Run it when nobody is using Forge. While it runs, watch the server with `htop` in the
Coolify terminal. Send the peak CPU and the packet loss the tool prints back in the
thread.

### Is the current server big enough?

For the beta, yes: one class at a time on the current 4 vCPU / 8 GB box. A 21-person
class with simulcast should use about one core and about 40 to 80 Mbps of upload from
the server at peak. Postgres, the API and the web apps share the rest.

Upgrade **before** any of these:

- Two classes at the same time.
- Paying customers relying on live classes.
- Turning on recording or live captions in Phase 7 (recording runs a headless browser
  per class).

The upgrade is the Bluehost NVMe 16 plan (8 vCPU, 16 GB), or a second small media
server, which is cheaper and keeps a busy class from slowing the app down.

### Moving to its own server later

1. Get the media VPS (4 vCPU / 8 GB, Ubuntu, Docker). Copy `deploy/livekit` to it.
2. Run `python3 configure.py --layout own-server --media-domain video.soteriaforge.online --turn-domain turn.soteriaforge.online --public-ip NEW_IP`. Then follow `deploy/livekit/README.md` sections 1 to 3 (ports, Caddy, `docker compose up -d`).
3. In Bluehost, add **A records** for `video` and `turn` pointing at the new server. An explicit record overrides the wildcard.
4. On the Forge server, put the new four values in `.env` with `deploy/vps/set-secret.sh` and run `bash deploy/vps/deploy.sh`.
5. Stop the old one: `docker compose -f deploy/livekit/compose.same-host.yaml down` and `rm /data/coolify/proxy/dynamic/forge-media.yaml`.

## Checked, and not

- `cargo test -p forge-live` (21 tests), the new backend tests
  (`backend/tests/test_engage_media_contract.py`, 11), the existing Engage tests, and
  the learner Engage specs (including `connection-check.component.spec.ts`, 10) pass.
- `deploy/livekit` unit tests (14), including the same-host layout's LiveKit config and
  proxy routes. The setup script was syntax-checked but has not run on the server.
- **Not done** (needs the server, so it is Jay's steps 2 to 5 above): running the setup
  script, a real device check, the port-443-only test, and the load test.

## Next phase

Phase 1, room control: lobby, lock, co-host and observer, mic / camera / share rights
(using `set_publish_rights` and `forge-live`'s policy), mute all that sticks, spotlight,
call-on hand queue, class timer, eyes up on web, the new trainer panel and the TV view.
