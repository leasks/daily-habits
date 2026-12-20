#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ${1:-} == --dry-run ]]; then
 echo 'Plan: use make upgrade-plan from ~/aurora-source to fetch and test the pinned Git candidate.'
 exit 0
fi
if ((EUID==0)) || (($#)); then
 echo 'Run make upgrade from ~/aurora-source as your ordinary user. No sudo Git operations.' >&2
 exit 1
fi
exec make upgrade
