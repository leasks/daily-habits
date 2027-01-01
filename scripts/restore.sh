#!/usr/bin/env bash
# Verification ONLY. Trusted custom archives can run arbitrary code.
set -euo pipefail
source "$(dirname "$0")/common.sh"
if $dry; then echo 'Plan: verify trusted custom dump in a throwaway PostgreSQL cluster; report counts and discard.'; exit; fi
if [[ $# != 2 && $# != 4 ]]; then fail "Expected --trust-dump FILE [--export-data DEST]"; fi
if [[ $# == 4 && $3 != --export-data ]]; then fail "Expected --export-data"; fi
((EUID!=0)) || fail 'Use a disposable non-root account'
[[ ${1:-} == --trust-dump && -f ${2:-} ]] || fail 'Expected --trust-dump /absolute/file.dump'
archive=$(realpath "$2")
[[ $(head -c 5 "$archive") == PGDMP ]] || fail 'Only PostgreSQL custom archives supported. Plain SQL must be reviewed separately.'
if ! command -v initdb >/dev/null; then
  for bin in /usr/lib/postgresql/*/bin; do
    if [[ -x $bin/initdb ]]; then PATH="$bin:$PATH"; fi
  done
fi
umask 077
if [[ ${AURORA_RESTORE_READY:-} != "$PPID" ]]; then
  export AURORA_RESTORE_READY=$$
  exec /usr/bin/python3 -I scripts/test_workspace.py restore scripts/restore.sh "$@"
fi
[[ -n ${AURORA_PG_AREA:-} && $PGDATABASE == aurora_stage && $PGPORT == 55369 && $PGHOST == /tmp/aurora-s-* &&
   $(psql -XAt -d postgres -c 'SHOW data_directory') == "$AURORA_PG_AREA/cluster" ]] || fail 'No staging cluster'
createdb aurora_stage
psql -Xq -v ON_ERROR_STOP=1 -c 'CREATE ROLE app; CREATE ROLE aurora_app; CREATE ROLE aurora LOGIN IN ROLE aurora_app'
pg_restore --exit-on-error --no-owner --no-privileges -d aurora_stage "$archive" 2>/dev/null || fail 'Restore failed. Check dump and client versions.'
counts(){
 psql -XAt -v ON_ERROR_STOP=1 -c "SELECT 'users',count(*) FROM users UNION ALL SELECT 'checkins',count(*) FROM daily_checkins UNION ALL SELECT 'reflections',count(*) FROM daily_reflections UNION ALL SELECT 'memories',count(*) FROM memories;"
}
before=$(counts)
psql -Xq -v ON_ERROR_STOP=1 -f sql/migrate.sql >/dev/null 2>&1 || fail 'Staging migration failed'
[[ $(counts) == "$before" ]] || fail 'Row counts changed'
passive_counts(){
 psql -XAt -v ON_ERROR_STOP=1 -c "SELECT 'email_runs',count(*) FROM email_runs UNION ALL SELECT 'email_seen',count(*) FROM email_seen UNION ALL SELECT 'follow_ups',count(*) FROM follow_ups UNION ALL SELECT 'work_checkins',count(*) FROM work_checkins UNION ALL SELECT 'email_sources',count(*) FROM email_sources UNION ALL SELECT 'email_progress',count(*) FROM email_progress UNION ALL SELECT 'experiments',count(*) FROM experiments UNION ALL SELECT 'reply_metrics',count(*) FROM reply_metrics UNION ALL SELECT 'attention',count(*) FROM attention UNION ALL SELECT 'proactive_runs',count(*) FROM proactive_runs UNION ALL SELECT 'daily_plans',count(*) FROM daily_plans UNION ALL SELECT 'decisions',count(*) FROM decisions UNION ALL SELECT 'holidays',count(*) FROM holidays UNION ALL SELECT 'engineering_jobs',count(*) FROM engineering_jobs UNION ALL SELECT 'ideas',count(*) FROM ideas UNION ALL SELECT 'incidents',count(*) FROM incidents UNION ALL SELECT 'weekly_outcomes',count(*) FROM weekly_outcomes UNION ALL SELECT 'objective_rules',count(*) FROM objective_rules UNION ALL SELECT 'objective_links',count(*) FROM objective_links"
}
passive=$(passive_counts)
echo "$passive"
echo "$before"
psql -XAt -v ON_ERROR_STOP=1 -c "SELECT 'activities',count(*) FROM activities"
echo 'PASS isolated restore and migration. Staging cluster will be discarded.'
# A separate, opt-in export for operator-reviewed transfer to a NEW database.
if [[ ${3:-} == --export-data ]]; then
 [[ ${4:-} == /* && ! -e $4 && ! -L $4 ]] || fail 'Supply a new absolute destination'
 # A restored database must never replay a paid approval or a delivered button.
 psql -Xq -v ON_ERROR_STOP=1 -c "UPDATE email_progress SET alert_after=NULL; UPDATE email_seen SET alert='suppressed',detail='restored' WHERE alert IN ('pending','deferred','queued'); UPDATE engineering_jobs SET status='cancelled' WHERE status IN ('scheduled','running'); UPDATE conversation_turns SET subject=subject-'ui'-'offer' WHERE subject ? 'offer'; UPDATE conversation_turns SET subject=subject-'objective_pending'-'ui'-'keyboard' WHERE subject ? 'objective_pending';" >/dev/null
 export_tmp=$(mktemp "$(dirname "$4")/.transfer.XXXXXXXX")
 trap 'rm -f -- "$export_tmp"' EXIT
 tables=(users daily_checkins daily_reflections memories coach_outputs activities projects activity_events personal_logs commitments automation_opportunities user_preferences integration_sync_state scheduled_job_runs ai_usage interpretation_queue aurora_owner knowledge conversation_turns work_checkins email_progress email_runs email_seen email_sources follow_ups experiments reply_metrics attention proactive_runs daily_plans decisions holidays engineering_jobs ideas incidents weekly_outcomes objective_rules objective_links)
 args=()
 for t in "${tables[@]}"; do args+=(-t "public.$t"); done
 pg_dump -Fc --data-only --no-privileges "${args[@]}" -d aurora_stage -f "$export_tmp" 2>/dev/null || fail 'Data export failed'
 createdb aurora_verify
 psql -Xq -d aurora_verify -v ON_ERROR_STOP=1 -f sql/migrate.sql >/dev/null 2>&1 || fail 'Fresh schema failed'
 pg_restore -e --single-transaction -d aurora_verify "$export_tmp" 2>/dev/null || fail 'Transfer rehearsal failed'
 [[ $(PGDATABASE=aurora_verify counts) == "$before" ]] || fail 'Transfer changed historical counts'
 [[ $(PGDATABASE=aurora_verify passive_counts) == "$passive" ]] || fail 'Transfer changed passive record counts'
 ln -- "$export_tmp" "$4"
 echo 'PASS data-only export rehearsed against a new schema'
fi
