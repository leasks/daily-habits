#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/common.sh"
if $dry; then echo 'Plan: bind configured owner to the local Aurora database'; exit; fi
root
managed
cd /opt/aurora
verify_managed_database
owner=$(runuser -u aurora -- .venv/bin/python -c 'from app.config import Settings;print(Settings.load().telegram_user_id)' 2>/dev/null) || fail 'Check restricted configuration'
[[ $owner =~ ^[1-9][0-9]{0,17}$ ]] || fail 'Check Telegram user ID'
runuser -u postgres -- psql -X -h /var/run/postgresql -p 5432 -d aurora -v owner_id="$owner" -f sql/bind.sql
runuser -u aurora -- .venv/bin/python -m app.cli check
