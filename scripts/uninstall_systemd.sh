#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/common.sh"
if $dry; then echo 'Plan: disable and remove only managed units; keep application and data.'; exit; fi
root
managed
for file in systemd/aurora*; do
 dest=/etc/systemd/system/${file##*/}
 if [[ -f $dest && ! -L $dest ]] && grep -qx '# Aurora managed' "$dest"; then
  systemctl disable --now "${file##*/}"
  rm -- "$dest"
 fi
done
systemctl daemon-reload
