#!/usr/bin/env bash
# Limited user-mode check for development containers without systemd as PID 1.
# User managers reject DynamicUser. Verify the original Ledger units in system mode separately.
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
mkdir -p "$work"/{runtime/systemd,units,opt/aurora/.venv/bin,opt/aurora/scripts}
cp .venv/bin/python "$work/opt/aurora/.venv/bin/"
cp scripts/backup.sh "$work/opt/aurora/scripts/"
for unit in systemd/aurora* builder/aurora* ledger/aurora*; do
 sed -e "/^DynamicUser=yes/d" -e "s|/opt/aurora|$work/opt/aurora|g" "$unit" >"$work/units/${unit##*/}"
done
XDG_RUNTIME_DIR="$work/runtime" SYSTEMD_UNIT_PATH="$work/units:/usr/lib/systemd/user" systemd-analyze --user --man=no verify "$work"/units/aurora*
