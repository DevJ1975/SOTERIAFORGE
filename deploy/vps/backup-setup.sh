#!/usr/bin/env bash
# One-time (and safe to re-run) setup for off-server backups and the backup alarms.
#   deploy/vps/set-secret.sh BACKUP_B2_KEY_ID      (from Backblaze, see README "Backups")
#   deploy/vps/set-secret.sh BACKUP_B2_APP_KEY
#   deploy/vps/backup-setup.sh <bucket-name>
# It installs rclone, generates the encryption password and salt (once), checks the
# bucket answers, installs the cron jobs and prints the two encryption values ONE TIME
# so they can go into a password manager. Without them the off-server copy cannot be
# read if this server is lost.
set -euo pipefail
cd "$(dirname "$0")"
ENV_FILE="$(pwd)/.env"
[ -f "$ENV_FILE" ] || { echo "No $ENV_FILE yet: run deploy.sh first."; exit 1; }

put() { # put KEY VALUE (add or replace in .env)
  python3 - "$ENV_FILE" "$1" "$2" <<'PY'
import sys, re
path, key, value = sys.argv[1:]
lines = open(path).read().splitlines()
out, done = [], False
for line in lines:
    if re.match(rf"^{re.escape(key)}=", line):
        out.append(f"{key}={value}"); done = True
    else:
        out.append(line)
if not done:
    out.append(f"{key}={value}")
open(path, "w").write("\n".join(out) + "\n")
PY
}
get() { grep -E "^$1=" "$ENV_FILE" | tail -n1 | cut -d= -f2- || true; }

if [ -n "${1:-}" ]; then put BACKUP_B2_BUCKET "$1"; fi
[ -n "$(get BACKUP_B2_BUCKET)" ] || { echo "Give the bucket name: backup-setup.sh <bucket>"; exit 1; }
for k in BACKUP_B2_KEY_ID BACKUP_B2_APP_KEY; do
  [ -n "$(get $k)" ] || { echo "Set $k first: deploy/vps/set-secret.sh $k"; exit 1; }
done

if ! command -v rclone >/dev/null; then
  echo "[setup] installing rclone (Ubuntu package)"
  apt-get update -qq && apt-get install -y -qq rclone
fi
echo "[setup] $(rclone version | head -1)"

NEW_KEYS=0
if [ -z "$(get BACKUP_CRYPT_PASSWORD)" ]; then put BACKUP_CRYPT_PASSWORD "$(openssl rand -hex 32)"; NEW_KEYS=1; fi
if [ -z "$(get BACKUP_CRYPT_SALT)" ]; then put BACKUP_CRYPT_SALT "$(openssl rand -hex 32)"; NEW_KEYS=1; fi
chmod 600 "$ENV_FILE"

. ./offsite-env.sh
echo "[setup] checking the bucket answers"
rclone lsf --max-depth 1 "forgeb2:$(get BACKUP_B2_BUCKET)" >/dev/null
echo "probe $(date -u +%FT%TZ)" | rclone rcat "${OFFSITE}probe.txt"
[ "$(rclone cat "${OFFSITE}probe.txt" | cut -d' ' -f1)" = probe ] && echo "[setup] encrypted write and read back: OK"

DIR="$(pwd)"
cat > /etc/cron.d/forge-backup <<CRON
# Soteria Forge backups (written by deploy/vps/backup-setup.sh)
SHELL=/bin/bash
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
30 7 * * * root $DIR/backup.sh >> /var/log/forge-backup.log 2>&1
15 9 * * 0 root $DIR/restore-test.sh >> /var/log/forge-backup.log 2>&1
CRON
chmod 644 /etc/cron.d/forge-backup
# The old root crontab line (if any) would run backup.sh twice.
if crontab -l 2>/dev/null | grep -q 'deploy/vps/backup.sh'; then
  crontab -l | grep -v 'deploy/vps/backup.sh' | crontab -
  echo "[setup] removed the old backup line from root's crontab"
fi
cat > /etc/logrotate.d/forge-backup <<'ROT'
/var/log/forge-backup.log {
  monthly
  rotate 12
  compress
  missingok
  notifempty
}
ROT
echo "[setup] cron: backup daily 07:30 UTC, restore test Sundays 09:15 UTC"

if [ "$NEW_KEYS" = 1 ] || [ "${2:-}" = "--show-keys" ]; then
  cat <<MSG

================================================================================
 SAVE THESE TWO VALUES IN YOUR PASSWORD MANAGER NOW (item: "Forge backup keys").
 They unlock the off-server backups. If this server is lost they are the ONLY way
 to read them. They are not shown again (re-run with: backup-setup.sh "" --show-keys).

   BACKUP_CRYPT_PASSWORD=$(get BACKUP_CRYPT_PASSWORD)
   BACKUP_CRYPT_SALT=$(get BACKUP_CRYPT_SALT)

 Save the Backblaze key ID, application key and bucket name in the same item.
================================================================================
MSG
fi
echo "[setup] done. First run now with: $DIR/backup.sh"
