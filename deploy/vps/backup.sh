#!/usr/bin/env bash
# Nightly backup. Installed by backup-setup.sh as /etc/cron.d/forge-backup (07:30 UTC).
#
# On this server (/var/backups/forge):  database dump, 7 days; media, one rolling copy.
# Off this server (encrypted, Backblaze B2 via rclone crypt, when configured):
#   db/daily/      database dump every night, kept 35 days
#   db/monthly/    the dump from the 1st of each month, kept 13 months
#   config/        deploy/vps/.env + proxy routes, kept 35 days (without the .env's
#                  keys a restored database cannot read MFA seeds or sessions)
#   media/         mirror of /srv/forge-files; changed or deleted files move to
#                  media-removed/<date>/ and are kept 30 days
# Pings BACKUP_HEARTBEAT_URL on success and <url>/fail on any error, so a missed or
# broken night reaches Jay. Also fails when the disk is over 85% full.
set -Eeuo pipefail
cd "$(dirname "$0")"
. ./offsite-env.sh
HEARTBEAT="$(env_get BACKUP_HEARTBEAT_URL)"
log() { echo "[backup] $(date -u +%FT%TZ) $*"; }
trap 'log "FAILED at line $LINENO"; ping_fail "$HEARTBEAT"; exit 1' ERR

DIR=/var/backups/forge
STAMP="$(date -u +%Y%m%dT%H%MZ)"
mkdir -p "$DIR"; chmod 700 "$DIR"

# 1. Database
FILE="$DIR/forge-$STAMP.dump"
docker compose exec -T db pg_dump -U forge -Fc forge > "$FILE"
[ "$(stat -c %s "$FILE")" -gt 10000 ] || { log "dump is suspiciously small"; false; }
docker compose exec -T db pg_restore --list < "$FILE" > /dev/null  # readable archive?
log "wrote $FILE ($(du -h "$FILE" | cut -f1))"
find "$DIR" -name 'forge-*.dump' -mtime +7 -delete

# 2. Settings and proxy routes (secrets: only ever stored encrypted off the box)
CONF="$DIR/config-$STAMP.tar.gz"
PARTS=("${ENV_FILE#/}")
[ -d /data/coolify/proxy/dynamic ] && PARTS+=(data/coolify/proxy/dynamic)
tar -czf "$CONF" -C / "${PARTS[@]}"
chmod 600 "$CONF"
find "$DIR" -name 'config-*.tar.gz' -mtime +7 -delete

# 3. Media: one rolling local copy
mkdir -p "$DIR/files" && rsync -a --delete /srv/forge-files/ "$DIR/files/"
log "media synced to $DIR/files"

# 4. Off the server
if [ -n "$OFFSITE" ]; then
  RC="rclone --retries 5 --low-level-retries 20 --stats 0 --fast-list"
  $RC copy "$FILE" "${OFFSITE}db/daily/"
  if [ "$(date -u +%d)" = "01" ]; then $RC copy "$FILE" "${OFFSITE}db/monthly/"; fi
  $RC copy "$CONF" "${OFFSITE}config/"
  $RC sync /srv/forge-files/ "${OFFSITE}media/" --backup-dir "${OFFSITE}media-removed/$STAMP" \
    --transfers 4 --bwlimit 20M
  $RC delete --min-age 35d "${OFFSITE}db/daily/"
  $RC delete --min-age 400d "${OFFSITE}db/monthly/"
  $RC delete --min-age 35d "${OFFSITE}config/"
  $RC delete --min-age 30d "${OFFSITE}media-removed/" && $RC rmdirs --leave-root "${OFFSITE}media-removed/" || true
  log "off-server copy done ($OFFSITE)"
else
  log "WARNING: no off-server copy configured (see deploy/vps/README.md, Backups)"
fi

# 5. Disk space
USED="$(df --output=pcent / | tail -1 | tr -dc 0-9)"
log "disk ${USED}% used"
if [ "$USED" -ge 85 ]; then log "disk over 85% full"; ping_fail "$HEARTBEAT"; exit 1; fi

if [ -z "$OFFSITE" ]; then ping_fail "$HEARTBEAT"; exit 1; fi
ping_ok "$HEARTBEAT"
log "done"
