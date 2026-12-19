#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/common.sh"
if $dry; then echo 'Plan: start Aurora worker and timers'; exit; fi
managed
systemctl --no-pager start "${units[@]}"
