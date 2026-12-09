#!/usr/bin/env bash
# Nightly Postgres backup: a compressed dump kept 7 days on the box, copied off the box
# with rclone when BACKUP_REMOTE is set (e.g. r2:forge-backups). Run from root's crontab:
#   30 7 * * * /opt/soteriaforge/deploy/vps/backup.sh >> /var/log/forge-backup.log 2>&1
set -euo pipefail
cd "$(dirname "$0")"
BACKUP_REMOTE="$(grep -E '^BACKUP_REMOTE=' .env | cut -d= -f2- || true)"
DIR=/var/backups/forge
mkdir -p "$DIR"; chmod 700 "$DIR"
FILE="$DIR/forge-$(date -u +%Y%m%dT%H%MZ).dump"
docker compose exec -T db pg_dump -U forge -Fc forge > "$FILE"
echo "[backup] $(date -u +%FT%TZ) wrote $FILE ($(du -h "$FILE" | cut -f1))"
find "$DIR" -name 'forge-*.dump' -mtime +7 -delete
# Media files: one rolling copy (rsync only copies what changed).
mkdir -p "$DIR/files" && rsync -a --delete /srv/forge-files/ "$DIR/files/"
echo "[backup] media synced to $DIR/files"
if [ -n "$BACKUP_REMOTE" ]; then
  rclone copy "$FILE" "$BACKUP_REMOTE/" && echo "[backup] copied to $BACKUP_REMOTE"
  rclone delete --min-age 30d "$BACKUP_REMOTE/" || true
else
  echo "[backup] WARNING: BACKUP_REMOTE not set, backup is on this box only"
fi
