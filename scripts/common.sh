#!/usr/bin/env bash
# shellcheck disable=SC2034 # variables exported to calling scripts via source
set -euo pipefail
unset PGHOSTADDR PGSERVICE PGSERVICEFILE PGOPTIONS PGPASSWORD PGPASSFILE
cd "$(dirname "${BASH_SOURCE[0]}")/.."
dry=false
if [[ ${1:-} == --dry-run ]]; then dry=true; shift; fi
fail(){ echo "FAIL $*" >&2; exit 1; }
root(){ ((EUID==0)) || fail 'Run this command through sudo'; }
if [[ ${0##*/} != restore.sh && ${0##*/} != backup.sh && $# != 0 ]]; then fail "Only --dry-run is supported"; fi
managed(){ [[ -f /etc/aurora/.managed ]] || fail 'Run setup_ubuntu first'; }
units=(aurora.service aurora-jobs.timer aurora-calendar-sync.timer aurora-backup.timer)

verify_managed_database(){
 local current
 current=$(runuser -u postgres -- psql -XqAt -v ON_ERROR_STOP=1 -h /var/run/postgresql -p 5432 -d postgres -c "SELECT system_identifier||':'||oid FROM pg_control_system(),pg_database WHERE datname='aurora'") || fail 'Cannot inspect local cluster'
 [[ -n $current && $current == "$(cat /etc/aurora/.database)" ]] || fail 'Managed database identity mismatch'
}
