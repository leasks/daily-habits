#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/common.sh"
if $dry; then echo 'Plan: stop running Aurora units, backup, deploy reviewed checkout, check binding and restore active units.'; exit; fi
root
managed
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
