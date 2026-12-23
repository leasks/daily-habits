#!/usr/bin/env bash
# Reuse reviewed unit confinement without the socket or any credential drop-in.
set -euo pipefail
cd "$(dirname "$0")/.."
args=(verify)
case ${1:-} in
  verify) ;;
  smoke)
    [[ ${CONFIRM:-} == CONFIRM-SUBSCRIPTION && ${MODEL:-} =~ ^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}$ ]] ||
      { echo 'Explicit CONFIRM=CONFIRM-SUBSCRIPTION and MODEL required'; exit 1; }
    args=(smoke CONFIRM-SUBSCRIPTION "$MODEL") ;;
  *) exit 1 ;;
esac
scripts/setup_builder.sh --check
properties=()
while IFS= read -r line; do
  case "$line" in
    User=*|Group=*|WorkingDirectory=*|RuntimeMaxSec=*|TimeoutStopSec=*|KillMode=*|NoNewPrivileges=*|UMask=*|Protect*=*|PrivateDevices=*|TemporaryFileSystem=*|ReadWritePaths=*|InaccessiblePaths=*|RestrictSUIDSGID=*|CapabilityBoundingSet=*|Limit*=*|MemoryMax=*|CPUQuota=*|TasksMax=*|Nice=*)
      properties+=(-p "$line") ;;
  esac
done <builder/aurora-engineering@.service
sudo systemd-run --quiet --pipe --wait --collect "${properties[@]}" /usr/bin/python3 -B -m app.builder_admin "${args[@]}"
