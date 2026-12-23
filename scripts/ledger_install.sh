#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/common.sh"
if $dry; then
  echo 'Plan: check managed release, create isolated report group, private configuration and inactive units.'
  exit
fi
root
managed
verify_managed_database
[[ $PWD == /opt/aurora && -f app/ledger.css && -f app/landscape.svg ]] || fail 'Upgrade the core first'
umask 077
config=/etc/aurora-ledger
for unit in ledger/aurora-ledger*; do
  name=${unit##*/}
  dest=/etc/systemd/system/$name
  [[ ! -L $dest ]] || fail "Unexpected link $dest"
  if [[ -e $dest ]]; then
    grep -qx '# Aurora Ledger optional' "$dest" || fail "Review existing $dest"
  fi
  if systemctl is-active --quiet "$name"; then fail "Stop $name before installing"; fi
done
if getent passwd aurora-view >/dev/null; then fail "Unexpected existing account aurora-view"; fi
if [[ -L $config || ( -e $config && ! -f $config/.managed ) ]]; then fail 'Review existing Ledger configuration'; fi
if getent group aurora-report >/dev/null; then
  [[ -f $config/.managed ]] || fail 'Report group already exists'
  [[ -z $(getent group aurora-report | cut -d: -f4) ]] || fail 'Unexpected report group members'
else
  groupadd --system aurora-report
fi
install -d -o root -g root -m 0700 "$config"
touch "$config/.managed"
if [[ ! -e $config/ledger.env ]]; then
  printf '%s\n' LEDGER_ENABLED=false LEDGER_HOST=127.0.0.1 LEDGER_PORT=8787 > "$config/ledger.env"
fi
for unit in ledger/aurora-ledger*; do
  install -m 0644 -o root -g root "$unit" /etc/systemd/system/
done
systemctl daemon-reload
echo 'Installed inactive Ledger units. Configure a key and review the explicit enable switch before starting.'
