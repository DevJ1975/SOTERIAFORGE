# shellcheck shell=bash
# Sourced by backup.sh, restore-test.sh and offsite-fetch.sh. Not run on its own.
# Reads deploy/vps/.env and points rclone at the encrypted off-server copy:
#   forgeoffsite:  = rclone "crypt" (file contents AND names encrypted on this server)
#                    layered over Backblaze B2 bucket $BACKUP_B2_BUCKET, folder forge/.
# No rclone.conf is written: rclone reads its remotes from RCLONE_CONFIG_* variables.
# Older setups that set BACKUP_REMOTE (any rclone remote) keep working.

ENV_FILE="${ENV_FILE:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/.env}"

env_get() { # env_get KEY -> value from .env (empty when missing)
  { grep -E "^$1=" "$ENV_FILE" 2>/dev/null || true; } | tail -n1 | cut -d= -f2- | sed -e 's/^"//' -e 's/"$//'
}

# Heartbeat pings (Better Stack, Healthchecks.io or any URL that takes GET and /fail).
ping_ok() { [ -n "${1:-}" ] && curl -fsS -m 10 --retry 3 -o /dev/null "$1" || true; }
ping_fail() { [ -n "${1:-}" ] && curl -fsS -m 10 --retry 3 -o /dev/null "${1%/}/fail" || true; }

OFFSITE=""
B2_KEY_ID="$(env_get BACKUP_B2_KEY_ID)"
B2_APP_KEY="$(env_get BACKUP_B2_APP_KEY)"
B2_BUCKET="$(env_get BACKUP_B2_BUCKET)"
CRYPT_PASSWORD="$(env_get BACKUP_CRYPT_PASSWORD)"
CRYPT_SALT="$(env_get BACKUP_CRYPT_SALT)"

if [ -n "$B2_KEY_ID" ] && [ -n "$B2_APP_KEY" ] && [ -n "$B2_BUCKET" ]; then
  if [ -z "$CRYPT_PASSWORD" ] || [ -z "$CRYPT_SALT" ]; then
    echo "[offsite] BACKUP_CRYPT_PASSWORD/BACKUP_CRYPT_SALT missing: run deploy/vps/backup-setup.sh" >&2
    return 1 2>/dev/null || exit 1
  fi
  command -v rclone >/dev/null || { echo "[offsite] rclone not installed: run deploy/vps/backup-setup.sh" >&2; return 1 2>/dev/null || exit 1; }
  export RCLONE_CONFIG_FORGEB2_TYPE=b2
  export RCLONE_CONFIG_FORGEB2_ACCOUNT="$B2_KEY_ID"
  export RCLONE_CONFIG_FORGEB2_KEY="$B2_APP_KEY"
  # Deletes only HIDE files; the bucket's lifecycle rule removes them 30 days later, so a
  # bad sync (or someone on this box) cannot wipe the history at once.
  export RCLONE_CONFIG_FORGEB2_HARD_DELETE=false
  export RCLONE_CONFIG_FORGEOFFSITE_TYPE=crypt
  export RCLONE_CONFIG_FORGEOFFSITE_REMOTE="forgeb2:${B2_BUCKET}/forge"
  export RCLONE_CONFIG_FORGEOFFSITE_FILENAME_ENCRYPTION=standard
  RCLONE_CONFIG_FORGEOFFSITE_PASSWORD="$(rclone obscure "$CRYPT_PASSWORD")"
  RCLONE_CONFIG_FORGEOFFSITE_PASSWORD2="$(rclone obscure "$CRYPT_SALT")"
  export RCLONE_CONFIG_FORGEOFFSITE_PASSWORD RCLONE_CONFIG_FORGEOFFSITE_PASSWORD2
  OFFSITE="forgeoffsite:"
elif [ -n "$(env_get BACKUP_REMOTE)" ]; then
  OFFSITE="$(env_get BACKUP_REMOTE)"
  OFFSITE="${OFFSITE%/}/"
fi
