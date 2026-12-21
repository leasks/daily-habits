#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/common.sh"
if $dry; then echo 'Plan: stop running Aurora units, backup, deploy reviewed checkout, check binding and restore active units.'; exit; fi
root
managed
(cd /opt/aurora && verify_managed_database)
for job in aurora-jobs.service aurora-calendar-sync.service aurora-backup.service; do
 if systemctl is-active --quiet "$job"; then fail "Wait for $job to finish"; fi
done
active=()
for u in "${units[@]}"; do
 if systemctl is-active --quiet "$u"; then active+=("$u"); fi
done
scripts/stop.sh
runuser -u postgres -- /opt/aurora/scripts/backup.sh
scripts/deploy.sh
scripts/bind.sh
scripts/install_systemd.sh
if ((${#active[@]})); then systemctl start "${active[@]}"; fi
