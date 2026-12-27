#!/bin/sh
# Copy the database and the uploaded files. Runs inside the `backup` service of compose.yaml.
#
#   backup.sh             back up now, then every BACKUP_EVERY_HOURS hours
#   backup.sh once        back up now
#   backup.sh restore X   put back the backup in the folder backups/X
#
# The search index is not copied, because it can be rebuilt from the database.
set -eu
umask 077 # Backups hold everyone's documents, so only the owner may read them.
export PGHOST="${PGHOST:-postgres}" PGUSER="${PGUSER:-postgres}"
BACKUPS="${BACKUPS:-/backups}" STORAGE="${STORAGE:-/srv/storage}"

backup() {
  name=$(date -u +%Y-%m-%dT%H%M%SZ)
  # Under a temporary name until it is complete, so half a backup never looks like a whole one.
  rm -rf "${BACKUPS:?}"/20*Z.partial
  mkdir "$BACKUPS/$name.partial"
  pg_dump --format=custom --file="$BACKUPS/$name.partial/database.dump" postgres
  tar -czf "$BACKUPS/$name.partial/files.tar.gz" -C "$STORAGE" .
  mv "$BACKUPS/$name.partial" "$BACKUPS/$name"
  echo "Saved backup $name"
  # Delete the oldest ones. Names are dates, so they sort by age.
  ls -1 "$BACKUPS" | grep '^20.*Z$' | sort -r | tail -n +$((${BACKUPS_KEPT:-7} + 1)) |
    while read -r old; do
      rm -rf "${BACKUPS:?}/${old:?}"
    done
}

restore() {
  from="$BACKUPS/$1"
  # Load into a new database first. If that fails, the current one has not been touched.
  psql -q -d template1 -c 'drop database if exists restoring' -c 'create database restoring'
  pg_restore --exit-on-error --dbname=restoring "$from/database.dump"
  tar -tzf "$from/files.tar.gz" >/dev/null
  before="before_restore_$(date -u +%Y%m%d%H%M%S)"
  psql -q -d template1 -v ON_ERROR_STOP=1 --single-transaction \
    -c "alter database postgres rename to $before" \
    -c 'alter database restoring rename to postgres'
  tar -xzf "$from/files.tar.gz" -C "$STORAGE"
  echo "Restored $1. The database from before is still there, as $before."
}

case "${1:-loop}" in
  once) backup ;;
  restore) restore "${2:?Which backup? See the backups folder.}" ;;
  loop)
    while true; do
      # In a new shell, because "set -e" does not work inside "a || b".
      "$0" once || echo "BACKUP FAILED, will try again later" >&2
      sleep $((${BACKUP_EVERY_HOURS:-24} * 3600))
    done
    ;;
  *) echo "Unknown command: $1" >&2 && exit 1 ;;
esac
