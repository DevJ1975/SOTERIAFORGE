#!/usr/bin/env bash
# Disaster recovery: pull the newest off-server backup onto a (new) server.
# Downloads only, into /var/restore/forge; it never touches a running database.
# On a brand-new server first make deploy/vps/.env with just these five lines, taken
# from the password manager, then run this script:
#   BACKUP_B2_KEY_ID=  BACKUP_B2_APP_KEY=  BACKUP_B2_BUCKET=
#   BACKUP_CRYPT_PASSWORD=  BACKUP_CRYPT_SALT=
# Then follow README.md "Restore after losing the server".
set -euo pipefail
cd "$(dirname "$0")"
command -v rclone >/dev/null || { apt-get update -qq && apt-get install -y -qq rclone; }
. ./offsite-env.sh
[ -n "$OFFSITE" ] || { echo "Backblaze settings missing from .env"; exit 1; }
OUT=/var/restore/forge
mkdir -p "$OUT"; chmod 700 "$OUT"
DUMP="$(rclone lsf --files-only "${OFFSITE}db/daily/" | sort | tail -n1)"
CONF="$(rclone lsf --files-only "${OFFSITE}config/" | sort | tail -n1)"
echo "[fetch] newest database dump: $DUMP"; rclone copy "${OFFSITE}db/daily/$DUMP" "$OUT/"
echo "[fetch] newest settings: $CONF"; rclone copy "${OFFSITE}config/$CONF" "$OUT/"
echo "[fetch] media (this can take a while)"
rclone copy "${OFFSITE}media/" "$OUT/files/" --transfers 8 --fast-list --stats 1m
echo "[fetch] done: $OUT"
