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

| Part                   | Does                                                                                                                     | Lives in                         |
| ---------------------- | ------------------------------------------------------------------------------------------------------------------------ | -------------------------------- |
| Media server (LiveKit) | Moves audio and video. Enforces who may publish what. Knows nothing about crews, games or credit.                        | Its own VPS, `deploy/livekit/`   |
| Media contract         | The few calls Forge makes to the media server: tokens, publish rights, mute, remove, ping, connection check.             | `backend/apps/engage/media.py`   |
| Classroom rules (Rust) | Who may talk or share right now, how breakout rooms are filled, what the sign-off suggests. Same answer on every device. | `rust/forge-live`                |
| Everything else        | Rooms, sessions, activities, games, attendance, scores, credit, certificates.                                            | `backend/apps/engage/`, Postgres |

A future Forge-built Rust media server would only have to provide the calls listed at
the top of `media.py`. Until then LiveKit does the hard part (smooth video on bad Wi-Fi,
the phone SDKs, recording, the TURN relay).

## Phase 0: what this phase adds

| What                                        | Where                                                                                       |
| ------------------------------------------- | ------------------------------------------------------------------------------------------- |
| `forge-live` Rust crate                     | `rust/forge-live`: media policy, breakout planning, credit suggestion. 21 tests.            |
| Live publish rights                         | `media.set_publish_rights(room, identity, sources)`: used by "mute all" in Phase 1.         |
| Connection check API                        | `POST /api/engage/connection-check`: a private throwaway room of one, 2-minute token.       |
| "Check this device" page                    | Learner app `/engage/check`, linked from Engage. Green / yellow / red, Listen, copy for IT. |
| Media server deploy for soteriaforge.online | `deploy/livekit/README.md` (now for the media VPS + Forge VPS, not Railway).                |

Not in this phase: the host-rule change (only instructors and superadmins host) is in
PR 160, the trainer portal. Nothing on the trainer's or learner's class screen changes
yet; that starts in Phase 1.

## Setting up the media server (Jay)

About an hour of hands-on time, plus waiting for DNS. Every step is safe to stop and
come back to.

### 1. Get a small VPS for media

- A second Bluehost VPS (or any Linux VPS with a fixed public IPv4): **4 vCPU, 8 GB
  RAM** to start, Ubuntu, with Docker Engine and Docker Compose v2 installed.
- Do **not** use the main Forge VPS: its Traefik owns port 443, and LiveKit needs host
  networking. (The plan covers a same-server option if cost matters more later.)
- Lock SSH down the same way as the main VPS (key-only, fail2ban, ufw).

### 2. Two DNS names in Bluehost

Bluehost's wildcard sends every name to the main Forge VPS, so these two need their own
**A records** (an explicit record overrides the wildcard). No AAAA records.

| Name                        | Type | Points to             |
| --------------------------- | ---- | --------------------- |
| `video.soteriaforge.online` | A    | the media VPS's IPv4  |
| `turn.soteriaforge.online`  | A    | the same media VPS IP |

Check they resolve before going on: `dig +short video.soteriaforge.online` should print
the media VPS IP, not 162.214.173.240.

### 3. Open the media ports on the media VPS

```bash
sudo ufw allow 80/tcp      # certificates (Let's Encrypt)
sudo ufw allow 443/tcp     # video API + TURN relay over TLS (the locked-down Wi-Fi route)
sudo ufw allow 7881/tcp    # WebRTC over TCP fallback
sudo ufw allow 7882/udp    # WebRTC over UDP (the fast route)
sudo ufw allow 3478/udp    # TURN over UDP
sudo ufw status
```

Nothing else: 7880, 5349, 6379 and 2019 stay closed (they are local only).

### 4. Make the private settings and start the server

On the media VPS, with a copy of the repo's `deploy/livekit` folder in `/opt/forge-media`:

```bash
cd /opt/forge-media
python3 configure.py \
  --media-domain video.soteriaforge.online \
  --turn-domain turn.soteriaforge.online \
  --public-ip MEDIA_VPS_IPV4
docker compose config --quiet
docker compose pull
docker compose run --rm --no-deps caddy validate --config /etc/caddy.json
docker compose up -d
docker compose ps
curl --fail http://127.0.0.1:7880/     # prints OK
```

`configure.py` writes `runtime/` with the API key and secret. It never prints them and
refuses to overwrite an existing `runtime/`. Keep a copy of `runtime/` somewhere safe
(it is the only copy of the secret).

From your Mac, after a minute for certificates:

```bash
curl --fail https://video.soteriaforge.online/          # prints OK
openssl s_client -connect turn.soteriaforge.online:443 \
  -servername turn.soteriaforge.online -verify_return_error </dev/null | head -5
```

### 5. Tell the Forge API about it

On the **main** Forge VPS (Coolify > Servers > localhost > Terminal):

```bash
cd /opt/soteriaforge
deploy/vps/set-secret.sh LIVEKIT_URL          # paste: wss://video.soteriaforge.online
deploy/vps/set-secret.sh LIVEKIT_API_URL      # paste: https://video.soteriaforge.online
deploy/vps/set-secret.sh LIVEKIT_API_KEY      # paste from runtime/forge-api.env
deploy/vps/set-secret.sh LIVEKIT_API_SECRET   # paste from runtime/forge-api.env
bash deploy/vps/deploy.sh
```

### 6. Check a device

Sign in to the learner app, open **Engage**, and tap **Check this device**
(`/engage/check`). It joins a private room of one, tries each route and shows:

- ✅ **Ready**: everything works.
- ⚠️ **Works, needs a fix**: classes will run, but something (camera, the fast route,
  the backup route) needs attention. Locked-down plant Wi-Fi usually shows yellow on
  "Connect live video" and green on "Backup route (port 443)". That is fine: it means
  the relay is doing its job.
- ⛔ **Blocked**: classes will not work on this network. **Copy results for IT** gives
  the site's IT person a plain-text report to paste into a ticket.

Try it on: your Mac on home Wi-Fi, your iPhone on cellular, and an iPad.

### 7. The locked-down Wi-Fi test (port 443 only)

This proves the backup route works when a company firewall blocks everything except
normal web traffic. It only affects traffic **to the media server**, so the rest of your
Mac keeps working. On your Mac, with the media VPS IP in place of `MEDIA_IP`:

```bash
# Block every route to the media server except TCP 443.
printf 'block drop out quick proto udp from any to MEDIA_IP\nblock drop out quick proto tcp from any to MEDIA_IP port != 443\n' \
  | sudo pfctl -ef -
```

Now run **Check this device** in Chrome. Expected: "Connect live video" yellow or green,
"Backup route (port 443)" **green**, overall **not** blocked. Then join a test class from
that Mac and from your phone (on cellular, unblocked) and talk for a minute.

Put your Mac back to normal afterwards (this restores Apple's own firewall rules):

```bash
sudo pfctl -f /etc/pf.conf && sudo pfctl -d
```

### 8. The 21-person load test

Run it from the **main Forge VPS**, not your Mac: 21 fake video senders need far more
upload than a home connection has. The LiveKit tool reads the four `LIVEKIT_` values
from step 5, so they never appear on screen:

```bash
cd /opt/soteriaforge
grep '^LIVEKIT_' deploy/vps/.env > /tmp/lk.env
docker run --rm --env-file /tmp/lk.env livekit/livekit-cli perf load-test \
  --room forge-load-test \
  --video-publishers 21 --audio-publishers 21 --subscribers 21 \
  --layout 5x5 --simulate-speakers --duration 10m
rm /tmp/lk.env
```

While it runs, watch the media VPS with `htop` (CPU) and `docker stats`. Note the peak
CPU and the packet loss the tool prints at the end, and send them back in the thread.
Rule of thumb: if CPU stays under about 60% for one full class, we can promise one class
at a time on this server and measure again before promising two.

## Checked, and not

- `cargo test -p forge-live` (21 tests), the new backend tests
  (`backend/tests/test_engage_media_contract.py`, 11), the existing Engage tests, and
  the learner Engage specs (including `connection-check.component.spec.ts`, 10) pass.
- **Not done** (needs the real media server, so it is Jay's steps 6 to 8 above): a real
  device check, the port-443-only test, and the 21-person load test.

## Next phase

Phase 1, room control: lobby, lock, co-host and observer, mic / camera / share rights
(using `set_publish_rights` and `forge-live`'s policy), mute all that sticks, spotlight,
call-on hand queue, class timer, eyes up on web, the new trainer panel and the TV view.
