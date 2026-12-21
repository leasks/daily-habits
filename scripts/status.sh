#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/common.sh"
if $dry; then echo 'Plan: status Aurora worker and timers'; exit; fi
managed
systemctl --no-pager status "${units[@]}"
