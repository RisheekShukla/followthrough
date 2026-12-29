#!/bin/sh
# Daily database backup. Runs inside the `backup` service of docker-compose.prod.yml.
#
# Restore a backup (stop the api first):
#   docker compose -f docker-compose.prod.yml exec backup \
#     pg_restore --clean --if-exists -d "$PGDATABASE" /backups/<file>.dump
set -eu

while true; do
  file="/backups/$(date -u +%Y%m%d-%H%M%S).dump"
  if pg_dump --format=custom --file="$file.partial"; then
    mv "$file.partial" "$file"
    echo "backup written: $file ($(du -h "$file" | cut -f1))"
    find /backups -name '*.dump' -mtime "+${BACKUP_KEEP_DAYS}" -delete
  else
    echo "BACKUP FAILED" >&2
    rm -f "$file.partial"
  fi
  sleep 86400
done
