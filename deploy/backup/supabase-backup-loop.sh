#!/usr/bin/env bash
set -euo pipefail
umask 077

interval_seconds="${TRAFFIC_RAG_BACKUP_LOOP_INTERVAL_SECONDS:-86400}"
while true; do
  "$(dirname "$0")/supabase-backup.sh"
  sleep "$interval_seconds"
done
