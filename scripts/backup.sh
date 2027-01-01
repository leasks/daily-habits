#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/common.sh"
if $dry; then echo 'Plan: custom dump, full archive read, atomic publish, prune old matching files.'; exit; fi
if [[ $# != 0 && ${1:-} != --fixture ]]; then fail "Invalid backup flag"; fi
umask 077
dir=/var/backups/aurora
db=aurora
if [[ ${1:-} == --fixture ]]; then
 [[ -n ${AURORA_FIXTURE:-} && $PGHOST == /tmp/aurora-s-* && $PGDATABASE == aurora_test && $PGPORT == 55741 && $(psql -XAt -c "SHOW data_directory") == "$AURORA_FIXTURE/cluster" ]] || fail 'No fixture'
 dir="$AURORA_FIXTURE"
 db=aurora_test
else
 export PGHOST=/var/run/postgresql PGPORT=5432 PGUSER=postgres
 [[ $(id -un) == postgres ]] || fail 'Run as postgres'
fi
days=${RETENTION_DAYS:-14}
[[ $days =~ ^[1-9][0-9]{0,3}$ ]] || fail 'Invalid retention'
exec 9>"$dir/.backup.lock"
flock -n 9 || fail 'Backup already running'
dest="$dir/aurora-$(date -u +%Y%m%dT%H%M%S%NZ).dump"
tmp=$(mktemp "$dir/.incomplete.XXXXXX")
trap 'rm -f -- "$tmp"' EXIT
pg_dump -Fc --no-owner -d "$db" -f "$tmp" 2>/dev/null || fail 'pg_dump failed. Check server version and disk.'
pg_restore -f /dev/null "$tmp" 2>/dev/null || fail 'Archive unreadable'
mv "$tmp" "$dest"
echo "PASS backup $dest"
# Retain the newest two even after a long gap.
previous=$(find "$dir" -maxdepth 1 -type f -name 'aurora-*.dump' ! -path "$dest" -printf '%f\n' | sort -r | head -n 1)
find "$dir" -maxdepth 1 -regextype posix-extended -type f -regex '.*/aurora-[0-9]{8}T[0-9]{15}Z\.dump' ! -path "$dest" ! -name "$previous" -mtime "+$days" -delete
