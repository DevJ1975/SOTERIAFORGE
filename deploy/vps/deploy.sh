#!/usr/bin/env bash
# Build and (re)start Soteria Forge on this server. Safe to run again at any time.
#   cd /opt/soteriaforge && deploy/vps/deploy.sh [git-ref]   (default: origin/main)
# Builds one image at a time so the box stays responsive; the old containers keep
# serving until the new images are ready.
set -euo pipefail
cd "$(dirname "$0")/../.."
REF="${1:-origin/main}"
ENV_FILE=deploy/vps/.env

git fetch --quiet origin
git checkout --quiet --detach "$REF"
echo "[deploy] at $(git log -1 --format='%h %s')"

# First run: create the env file with fresh secrets.
if [ ! -f "$ENV_FILE" ]; then
  cp deploy/vps/.env.example "$ENV_FILE"
  chmod 600 "$ENV_FILE"
fi
fill() { # fill KEY with a generated value if it is empty
  local key="$1" value="$2"
  if grep -qE "^${key}=$" "$ENV_FILE"; then
    sed -i "s|^${key}=$|${key}=${value}|" "$ENV_FILE"
    echo "[deploy] generated ${key}"
  elif ! grep -qE "^${key}=" "$ENV_FILE"; then
    # Settings added after the env file was first written.
    echo "${key}=${value}" >> "$ENV_FILE"
    echo "[deploy] generated ${key}"
  fi
}
fill POSTGRES_PASSWORD "$(openssl rand -hex 24)"
fill DB_APP_PASSWORD "$(openssl rand -hex 24)"
fill DJANGO_SECRET_KEY "$(openssl rand -hex 48)"
fill FILES_ACCESS_KEY "forge$(openssl rand -hex 8)"
fill FILES_SECRET_KEY "$(openssl rand -hex 24)"
mkdir -p /srv/forge-files/forge-media
fill FORGE_FIELD_ENCRYPTION_KEY "$(openssl rand 32 | base64 | tr "+/" "-_")"
# Private superadmin sign-in page: https://app.<root>/door#<this key> (apps/accounts/door.py).
fill FORGE_SUPERADMIN_DOOR_KEY "$(openssl rand -hex 24)"

cd deploy/vps
export DOCKER_BUILDKIT=1
# Backend first (api, content and jobs share its image), then the shared Angular build.
nice -n 10 docker compose build api
for svc in learner admin superadmin storefront; do
  nice -n 10 docker compose build "$svc"
done
docker compose up -d --remove-orphans
docker image prune -f >/dev/null
docker compose ps --format 'table {{.Service}}\t{{.Status}}'
