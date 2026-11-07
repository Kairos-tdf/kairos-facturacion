#!/bin/sh
set -eu
umask 077
mkdir -p /backups
backup_once() {
  suffix=$(cut -c1-8 /proc/sys/kernel/random/uuid)
  name="kairos-$(date -u +%Y%m%dT%H%M%SZ)-${suffix}.dump"
  pg_dump --format=custom --file="/backups/${name}.part"
  pg_restore --list "/backups/${name}.part" >/dev/null
  mv "/backups/${name}.part" "/backups/${name}"
  printf '%s\n' "$name" > /backups/last-success.txt
  printf 'Backup OK: %s\n' "$name"
}
if [ "${1:-}" = "--once" ]; then
  backup_once
else
  while true; do
    if ! backup_once; then printf 'ERROR de backup; revisar el servicio.\n' >&2; fi
    sleep "${BACKUP_INTERVAL_SECONDS:-86400}"
  done
fi
