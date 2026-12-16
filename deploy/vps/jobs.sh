#!/bin/sh
# Background jobs for the single-server deploy (replaces Railway cron services).
# Every minute: outgoing email queue (send_queued_email) and app push notifications
# (send_push: anything the send-on-commit thread missed, and retries with back-off).
# Every 5 minutes: SCORM imports, video/media processing, GoHighLevel and xAPI forwarding.
# Every 15 minutes: email bounces (process_email_bounces: asks GoHighLevel, or reads IMAP).
# Daily at 09:00 UTC: training matrix, certificate reminders, then retention purge (SOC 2 C1.2 evidence in the log).
# A command this code version does not have yet is skipped.
# Every 5 minutes it also pings JOBS_HEARTBEAT_URL (when set), so an alarm goes off if
# this loop stops (container down, stuck job, server off).
set -u
has() { python manage.py help "$1" >/dev/null 2>&1; }
run() { has "$1" && { python manage.py "$@" || echo "[jobs] $1 failed"; }; }
heartbeat() {
  [ -n "${JOBS_HEARTBEAT_URL:-}" ] || return 0
  python -c 'import os, urllib.request; urllib.request.urlopen(os.environ["JOBS_HEARTBEAT_URL"], timeout=10)' \
    >/dev/null 2>&1 || echo "[jobs] heartbeat ping failed"
}
tick=0
last_daily=""
while true; do
  run send_queued_email
  run send_push
  if [ $((tick % 5)) -eq 0 ]; then
    echo "[jobs] $(date -u +%FT%TZ) 5-minute run"
    run process_scorm
    run process_media
    run forward_crm
    run forward_xapi
    heartbeat
  fi
  if [ $((tick % 15)) -eq 0 ]; then
    run process_email_bounces
  fi
  today=$(date -u +%F)
  if [ "$(date -u +%H)" -ge 9 ] && [ "$last_daily" != "$today" ]; then
    echo "[jobs] $(date -u +%FT%TZ) daily run"
    run run_training_matrix
    run send_certificate_reminders
    run purge_expired
    last_daily="$today"
  fi
  tick=$((tick + 1))
  sleep 60
done
