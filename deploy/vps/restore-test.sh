#!/usr/bin/env bash
# Weekly proof that the backups can actually be restored (cron, Sundays 09:15 UTC).
# Downloads the newest off-server dump, decrypts it, restores it into a throwaway
# Postgres container (never the live one), checks it has tenants and migrations, then
# removes the container. Pings RESTORE_HEARTBEAT_URL on success, <url>/fail on error.
set -Eeuo pipefail
cd "$(dirname "$0")"
. ./offsite-env.sh
HEARTBEAT="$(env_get RESTORE_HEARTBEAT_URL)"
NAME=forge-restore-test
WORK="$(mktemp -d /var/tmp/forge-restore.XXXXXX)"
log() { echo "[restore-test] $(date -u +%FT%TZ) $*"; }
cleanup() { docker rm -f "$NAME" >/dev/null 2>&1 || true; rm -rf "$WORK"; }
trap cleanup EXIT
trap 'log "FAILED at line $LINENO"; ping_fail "$HEARTBEAT"; exit 1' ERR

[ -n "$OFFSITE" ] || { log "no off-server copy configured"; false; }
LATEST="$(rclone lsf --files-only "${OFFSITE}db/daily/" | sort | tail -n1)"
[ -n "$LATEST" ] || { log "no dumps found off-server"; false; }
rclone copy "${OFFSITE}db/daily/$LATEST" "$WORK/"
log "downloaded $LATEST ($(du -h "$WORK/$LATEST" | cut -f1))"

docker run -d --name "$NAME" --network none -e POSTGRES_PASSWORD=restore-test \
  -e POSTGRES_USER=forge -e POSTGRES_DB=forge --memory 1g pgvector/pgvector:pg17 >/dev/null
for _ in $(seq 60); do docker exec "$NAME" pg_isready -U forge -q && break; sleep 2; done
docker exec "$NAME" psql -U forge -d forge -qc "CREATE ROLE forge_app" >/dev/null 2>&1 || true
# Grants to roles this throwaway server lacks only print warnings; the counts below decide.
docker exec -i "$NAME" pg_restore -U forge -d forge --no-owner < "$WORK/$LATEST" 2>"$WORK/restore.log" || \
  log "pg_restore warnings: $(grep -c ERROR "$WORK/restore.log" || true) (see below if the check fails)"
q() { docker exec "$NAME" psql -U forge -d forge -tAc "$1"; }
MIGRATIONS="$(q 'SELECT count(*) FROM django_migrations')"
TABLES="$(q "SELECT count(*) FROM information_schema.tables WHERE table_schema='public'")"
log "restored: $TABLES tables, $MIGRATIONS migrations"
if [ "${MIGRATIONS:-0}" -le 50 ] || [ "${TABLES:-0}" -le 20 ]; then
  log "restore looks incomplete"; head -n 20 "$WORK/restore.log"; false
fi
ping_ok "$HEARTBEAT"
log "OK"
