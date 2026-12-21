#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/common.sh"
if $dry; then echo 'Plan: inspect Ubuntu, install missing packages, create dedicated aurora account and directories. No database or services configured.'; exit; fi
root
grep -q '^ID=ubuntu$' /etc/os-release || fail 'Expected Ubuntu Server'
if [[ ! -f /etc/aurora/.managed ]]; then
 for dir in /etc/aurora /opt/aurora /var/lib/aurora /var/backups/aurora; do
   [[ ! -e $dir && ! -L $dir ]] || fail "Review existing path $dir"
 done
 if getent passwd aurora >/dev/null || getent group aurora >/dev/null; then fail 'Existing aurora user or group'; fi
 if systemctl list-unit-files --no-legend 'aurora*' | grep aurora >/dev/null; then fail 'Existing Aurora units'; fi
fi
packages=()
for pkg in python3 python3-venv ffmpeg make; do
 [[ $(dpkg-query -W -f='${Status}' "$pkg" 2>/dev/null || true) == 'install ok installed' ]] || packages+=("$pkg")
done
if ! command -v pg_lsclusters >/dev/null; then
 if command -v psql >/dev/null || ss -ltnH 'sport = :5432' | grep . >/dev/null; then fail "Review existing PostgreSQL installation"; fi
 packages+=(postgresql)
elif ! pg_lsclusters -h | grep . >/dev/null; then fail 'Review PostgreSQL clusters'; fi
if ((${#packages[@]} > 0)); then
 apt-get update
 DEBIAN_FRONTEND=noninteractive apt-get install -y --no-upgrade --no-remove "${packages[@]}"
fi
python3 -c 'import sys;sys.exit(sys.version_info<(3,11))' || fail 'Use Ubuntu 24.04+ with Python 3.11+'
pg_lsclusters -h | awk '$3==5432 && $4=="online" && $1>=14 {ok=1} END {exit !ok}' || fail 'Expected a local online PostgreSQL 14+ cluster on 5432'
if [[ ! -f /etc/aurora/.managed ]]; then
 useradd --system --user-group --home-dir /var/lib/aurora --shell /usr/sbin/nologin aurora
 install -d -m 0750 -o root -g aurora /etc/aurora
 install -d -m 0755 /opt/aurora
 install -d -m 0700 -o aurora -g aurora /var/lib/aurora
 install -d -m 0700 -o postgres -g postgres /var/backups/aurora
 install -m 0640 -o root -g aurora .env.example /etc/aurora/aurora.env
 touch /etc/aurora/.managed
fi
