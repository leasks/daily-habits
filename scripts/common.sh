#!/usr/bin/env bash
# shellcheck disable=SC2034 # variables exported to calling scripts via source
set -euo pipefail
unset PGHOSTADDR PGSERVICE PGSERVICEFILE PGOPTIONS PGPASSWORD PGPASSFILE
cd "$(dirname "${BASH_SOURCE[0]}")/.."
dry=false
if [[ ${1:-} == --dry-run ]]; then dry=true; shift; fi
fail(){ echo "FAIL $*" >&2; exit 1; }
root(){ ((EUID==0)) || fail 'Run this command through sudo'; }
managed(){ [[ -f /etc/aurora/.managed ]] || fail 'Run setup_ubuntu first'; }
units=(aurora.service aurora-jobs.timer aurora-calendar-sync.timer aurora-backup.timer)
