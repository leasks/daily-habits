#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/common.sh"
if $dry; then echo 'Plan: install managed units and reload systemd; enable separately.'; exit; fi
root
managed
for file in systemd/aurora*; do
 dest=/etc/systemd/system/${file##*/}
 if [[ -e $dest || -L $dest ]]; then
   if [[ -L $dest ]] || ! grep -qx '# Aurora managed' "$dest"; then fail "Unit conflict $dest"; fi
 fi
 install -m 0644 "$file" "$dest"
done
systemctl daemon-reload
