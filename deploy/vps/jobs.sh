#!/bin/sh
# Background jobs for the single-server deploy (replaces Railway cron services).
# Every 5 minutes: SCORM imports, video/media processing, GoHighLevel sync.
# Daily at 09:00 UTC: training matrix, then retention purge (SOC 2 C1.2 evidence in the log).
set -u
last_daily=""
while true; do
  echo "[jobs] $(date -u +%FT%TZ) 5-minute run"
  python manage.py process_scorm || echo "[jobs] process_scorm failed"
  python manage.py process_media || echo "[jobs] process_media failed"
  python manage.py forward_crm || echo "[jobs] forward_crm failed"
  today=$(date -u +%F)
  if [ "$(date -u +%H)" -ge 9 ] && [ "$last_daily" != "$today" ]; then
    echo "[jobs] $(date -u +%FT%TZ) daily run"
    python manage.py run_training_matrix || echo "[jobs] run_training_matrix failed"
    python manage.py purge_expired || echo "[jobs] purge_expired failed"
    last_daily="$today"
  fi
  sleep 300
done
