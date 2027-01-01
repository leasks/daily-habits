#!/usr/bin/env bash
# Non-root, private socket, no listeners. Used only with throwaway synthetic data.
set -euo pipefail
unset PGHOSTADDR PGSERVICE PGSERVICEFILE PGOPTIONS PGPASSWORD PGPASSFILE
cd "$(dirname "$0")/.."
if ((EUID==0)); then echo 'Run as an ordinary user' >&2; exit 1; fi
for bin in .venv/lib/python*/site-packages/pgserver/pginstall/bin /usr/lib/postgresql/*/bin; do
  if [[ -x $bin/initdb ]]; then PATH="$(realpath "$bin"):$PATH"; break; fi
done
command -v initdb >/dev/null || { echo 'Install PostgreSQL or development pgserver' >&2; exit 1; }
umask 077
if [[ ${1:-} != --prepared ]]; then
  exec /usr/bin/python3 -I scripts/test_workspace.py test scripts/disposable.sh --prepared "$@"
fi
shift
[[ -n ${AURORA_FIXTURE:-} && $PGDATABASE == aurora_test && $PGPORT == 55741 && $PGHOST == /tmp/aurora-s-* &&
   $(psql -XAt -d postgres -c 'SHOW data_directory') == "$AURORA_FIXTURE/cluster" ]] || exit 1
createdb aurora_test
psql -XqAt -v ON_ERROR_STOP=1 -d postgres -c "SELECT system_identifier||':'||oid FROM pg_control_system(),pg_database WHERE datname='aurora_test'" | grep -Ex "[0-9]+:[0-9]+" >/dev/null
psql -Xq -v ON_ERROR_STOP=1 -c 'CREATE ROLE aurora_app; CREATE ROLE aurora LOGIN IN ROLE aurora_app'

if [[ ${1:-} == chief_demo || ${1:-} == time_demo || ${1:-} == ledger_demo || ${1:-} == builder_demo || ${1:-} == proactive_demo || ${1:-} == usability_demo || ${1:-} == demo || ${1:-} == passive_demo || ${1:-} == conversation_demo || ${1:-} == intelligence_demo || ${1:-} == intelligence_live_eval || ${1:-} == live_eval ]]; then
  PGOPTIONS='-c client_min_messages=warning' psql -Xq -v owner_id=1001 -f sql/migrate.sql -f sql/bind.sql >/dev/null
  .venv/bin/python -m "app.$1"
else
  exec .venv/bin/python -m pytest -q --basetemp="$AURORA_TEST_RUN/pytest" "$@"
fi
