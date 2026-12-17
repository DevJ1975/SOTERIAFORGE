#!/usr/bin/env bash
# Sets up Forge's live class media server (LiveKit) on THIS server, beside the Forge app.
# Safe to run again: every step checks what is already there first.
#
#   cd /opt/soteriaforge && sudo bash deploy/livekit/setup-same-host.sh
#
# What it does, in order (docs/forge-live-classroom.md has the why):
#   1. Finds this server's public IP (from the api.<root> DNS record) and the Coolify
#      proxy's Docker network.
#   2. Makes sure no other program already uses the media ports.
#   3. Opens the media ports in ufw: 7881/tcp, 7882/udp, 3478/udp for everyone;
#      7880 and 5349 only for the Coolify proxy's network (never the internet).
#   4. Writes the private settings in deploy/livekit/runtime/ (once; never overwritten).
#   5. Gives the Coolify proxy the video.<root> and turn.<root> routes.
#   6. Starts LiveKit and waits for it.
#   7. Puts the four LIVEKIT_* values in deploy/vps/.env and restarts the API.
#   8. Checks video.<root> and turn.<root> from outside the containers.
#
# Undo: docker compose -f deploy/livekit/compose.same-host.yaml down
#       rm /data/coolify/proxy/dynamic/forge-media.yaml
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
ENV_FILE="$REPO/deploy/vps/.env"
DYNAMIC=/data/coolify/proxy/dynamic
RUNTIME="$HERE/runtime"

say() { printf '\n== %s\n' "$*"; }
fail() { printf '\n!! %s\n' "$*" >&2; exit 1; }

[ "$(id -u)" = 0 ] || fail "Run this as root (sudo bash deploy/livekit/setup-same-host.sh)."
[ -f "$ENV_FILE" ] || fail "No $ENV_FILE. This must run on the Forge server, in /opt/soteriaforge."
[ -d "$DYNAMIC" ] || fail "No Coolify proxy folder at $DYNAMIC."

ROOT="$(grep -E '^ROOT_DOMAIN=' "$ENV_FILE" | cut -d= -f2-)"
[ -n "$ROOT" ] || fail "ROOT_DOMAIN is not set in deploy/vps/.env."
MEDIA="video.$ROOT"
TURN="turn.$ROOT"

say "1. Finding this server's addresses"
# The public IP the world uses for this box, read from DNS (no outside service asked).
# Pass it as the first argument to override.
PUBLIC_IP="${1:-$(getent ahostsv4 "api.$ROOT" | awk 'NR==1 {print $1}')}"
[ -n "$PUBLIC_IP" ] || fail "Could not look up api.$ROOT. Run again with the public IP: bash $0 1.2.3.4"
GATEWAY="$(docker network inspect coolify -f '{{range .IPAM.Config}}{{.Gateway}}{{end}}')"
SUBNET="$(docker network inspect coolify -f '{{range .IPAM.Config}}{{.Subnet}}{{end}}')"
[ -n "$GATEWAY" ] && [ -n "$SUBNET" ] || fail "Could not read the coolify Docker network."
echo "public IP $PUBLIC_IP, proxy network $SUBNET (gateway $GATEWAY)"
for name in "$MEDIA" "$TURN"; do
  resolved="$(getent ahostsv4 "$name" | awk 'NR==1 {print $1}')"
  [ "$resolved" = "$PUBLIC_IP" ] || fail "$name resolves to '${resolved:-nothing}', not $PUBLIC_IP. Check the DNS records."
done
echo "$MEDIA and $TURN point here"

say "2. Checking the media ports are free"
running_livekit="$(docker ps -q --filter name=forge-media-livekit)"
if [ -z "$running_livekit" ]; then
  busy="$(ss -Hlntu | awk '{print $5}' | grep -E ':(7880|7881|7882|3478|5349)$' || true)"
  [ -z "$busy" ] || fail "Something already listens on: $busy"
fi
echo "ok"

say "3. Opening the media ports in the firewall"
ufw allow 7881/tcp comment 'Forge live video over TCP' >/dev/null
ufw allow 7882/udp comment 'Forge live video over UDP' >/dev/null
ufw allow 3478/udp comment 'Forge TURN relay over UDP' >/dev/null
ufw allow from "$SUBNET" to any port 7880 proto tcp comment 'Forge media API from the proxy' >/dev/null
ufw allow from "$SUBNET" to any port 5349 proto tcp comment 'Forge TURN from the proxy' >/dev/null
ufw status | grep -E '7880|7881|7882|3478|5349'

say "4. Private media settings"
if [ -d "$RUNTIME" ]; then
  [ -f "$RUNTIME/traefik-forge-media.yaml" ] || fail "$RUNTIME exists but is not a same-host setup. Move it aside first."
  echo "keeping the existing $RUNTIME (never overwritten)"
else
  python3 "$HERE/configure.py" --layout same-host \
    --media-domain "$MEDIA" --turn-domain "$TURN" \
    --public-ip "$PUBLIC_IP" --proxy-gateway "$GATEWAY"
fi

say "5. Proxy routes for $MEDIA and $TURN"
install -m 644 "$RUNTIME/traefik-forge-media.yaml" "$DYNAMIC/forge-media.yaml"
echo "wrote $DYNAMIC/forge-media.yaml"

say "6. Starting LiveKit"
docker compose -f "$HERE/compose.same-host.yaml" up -d
for _ in $(seq 1 30); do
  curl -fsS http://127.0.0.1:7880/ >/dev/null 2>&1 && break
  sleep 1
done
curl -fsS http://127.0.0.1:7880/ >/dev/null || fail "LiveKit did not start: docker compose -f $HERE/compose.same-host.yaml logs"
echo "LiveKit is up"
# The proxy container reaches LiveKit through the Docker network's gateway. A warning,
# not a stop, in case this proxy image has no wget: step 8 checks the same thing.
if docker exec coolify-proxy wget -qO- "http://$GATEWAY:7880/" >/dev/null 2>&1; then
  echo "the Coolify proxy can reach it"
else
  echo "warning: could not confirm the proxy reaches $GATEWAY:7880 (step 8 will tell)"
fi

say "7. Telling the Forge API"
python3 - "$ENV_FILE" "$RUNTIME/forge-api.env" <<'PY'
import re, sys
env_path, values_path = sys.argv[1:]
values = dict(line.split("=", 1) for line in open(values_path).read().splitlines() if "=" in line)
lines = open(env_path).read().splitlines()
seen = set()
for i, line in enumerate(lines):
    key = line.split("=", 1)[0]
    if key in values and re.match(r"^[A-Z_]+=", line):
        lines[i] = f"{key}={values[key]}"
        seen.add(key)
lines += [f"{k}={v}" for k, v in values.items() if k not in seen]
open(env_path, "w").write("\n".join(lines) + "\n")
print("saved " + ", ".join(values))  # names only, never the values
PY
docker compose -f "$REPO/deploy/vps/compose.yaml" up -d api
echo "API restarted with the media settings"

say "8. Checking the proxy routes and certificates"
# Through this server's own port 443 (some hosts can't reach their own public IP from
# inside). That proves the routes and certificates; "Check this device" on a phone
# proves the outside world can reach them.
ok=0
for _ in $(seq 1 24); do  # certificates can take a minute the first time
  if curl -fsS --resolve "$MEDIA:443:127.0.0.1" "https://$MEDIA/" >/dev/null 2>&1 \
    && echo | openssl s_client -connect 127.0.0.1:443 -servername "$TURN" -verify_return_error >/dev/null 2>&1; then
    ok=1
    break
  fi
  sleep 5
done
[ "$ok" = 1 ] || fail "https://$MEDIA or $TURN:443 is not answering with a valid certificate yet. Try 'docker restart coolify-proxy', wait a minute, and run this again."
echo "https://$MEDIA answers and $TURN:443 has a valid certificate"

say "Done. Next: open Engage > Check this device on your phone and your Mac."
