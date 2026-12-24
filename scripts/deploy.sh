#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/common.sh"
if $dry; then echo 'Plan: deploy application, approved public templates and a private venv to /opt/aurora. Migrate only the managed aurora database.'; exit; fi
root
umask 022
managed
[[ ! -e /etc/aurora/.database ]] || fail "Existing managed database. Use make upgrade as your ordinary user."
target=/opt/aurora
[[ $PWD != "$target" ]] || fail 'Deploy from reviewed checkout'
if systemctl is-active --quiet aurora.service; then fail 'Stop Aurora first or use update.sh'; fi
install -d "$target"/{app,scripts,sql/migrations,systemd}
install -d "$target/ledger"
install -m 0644 ledger/aurora-ledger* "$target/ledger/"
install -m 0644 app/landscape.svg app/ledger.css app/*.py "$target/app/"
install -m 0644 sql/*.sql "$target/sql/"
install -m 0644 sql/migrations/*.sql "$target/sql/migrations/"
install -m 0755 scripts/*.sh "$target/scripts/"
install -m 0644 scripts/release.py scripts/ledger_key.py "$target/scripts/"
install -m 0644 systemd/aurora* "$target/systemd/"
install -m 0644 requirements.txt Makefile "$target/"
cd "$target"
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
export PGHOST=/var/run/postgresql PGPORT=5432
admin(){ runuser -u postgres -- psql -XqAt -v ON_ERROR_STOP=1 -d postgres "$@"; }
if [[ ! -f /etc/aurora/.database ]]; then
 [[ $(admin -c "select count(*) from pg_roles where rolname in ('aurora','aurora_app')") == 0 ]] || fail 'Database role conflict'
 [[ $(admin -c "select count(*) from pg_database where datname='aurora'") == 0 ]] || fail 'Database name conflict'
 admin -c 'CREATE ROLE aurora_app NOLOGIN; CREATE ROLE aurora LOGIN IN ROLE aurora_app'
 admin -c 'CREATE DATABASE aurora'
 admin -c 'REVOKE ALL ON DATABASE aurora FROM PUBLIC; GRANT CONNECT ON DATABASE aurora TO aurora_app'
 admin -c "SELECT system_identifier||':'||oid FROM pg_control_system(),pg_database WHERE datname='aurora'" >/etc/aurora/.database
fi
verify_managed_database
runuser -u postgres -- psql -X -d aurora -v ON_ERROR_STOP=1 -f sql/migrate.sql
