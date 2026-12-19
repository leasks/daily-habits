#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
echo "PASS OS $(grep '^PRETTY_NAME=' /etc/os-release | cut -d= -f2-) · $(uname -m)"
grep -q '^ID=ubuntu$' /etc/os-release || echo 'WARN Production scripts target Ubuntu Server'
echo "PASS CPU $(nproc) cores $(awk -F: '/model name/{print $2; exit}' /proc/cpuinfo)"
echo "PASS Available memory $(awk '/MemAvailable/{print $2}' /proc/meminfo) KiB · free disk $(df -h . | awk 'NR==2{print $4}')"
echo "PASS Timezone $(date +%Z%z)"
if [[ $(timedatectl show -p NTPSynchronized --value 2>/dev/null || true) == yes ]]; then echo 'PASS Clock synced'; else echo 'WARN Check timedatectl and NTP on host'; fi
if python3 -c 'import sys;sys.exit(sys.version_info<(3,11))' 2>/dev/null; then echo "PASS $(python3 -V)"; else echo 'FAIL Need Python 3.11+'; fi
if [[ -x .venv/bin/python ]]; then echo 'PASS Checkout venv'; else echo 'WARN Create .venv for development'; fi
if [[ -x /opt/aurora/.venv/bin/python ]]; then echo 'PASS Aurora deployed'; else echo 'WARN No deployment yet. See scripts/deploy.sh'; fi
if command -v psql >/dev/null; then echo "PASS $(psql --version)"; else echo 'WARN Install native PostgreSQL'; fi
if pg_isready -q -h /var/run/postgresql -p 5432 -d aurora 2>/dev/null; then echo 'PASS Local PostgreSQL responding'; else echo 'WARN Check pg_lsclusters and port 5432'; fi
if [[ -d /run/systemd/system ]]; then
 for u in postgresql.service aurora.service aurora-{jobs,calendar-sync,backup}.timer; do
   if systemctl is-active --quiet "$u"; then echo "PASS $u active"; else echo "WARN Inspect $u via systemctl status"; fi
 done
 systemctl list-timers 'aurora*' --no-pager || echo 'WARN Check systemd'
else echo 'WARN No running systemd. Check services on target.'; fi
if [[ -f /etc/aurora/aurora.env && -r /etc/aurora/aurora.env ]]; then
 file=/etc/aurora/aurora.env
 if grep -Eq '^TELEGRAM_USER_ID=[1-9][0-9]*$' "$file" && grep -q '^TELEGRAM_BOT_TOKEN=.' "$file"; then echo 'PASS Required fields present'; else echo 'FAIL Configure Telegram ID and token'; fi
 if grep -q '^TRANSPORT=webhook$' "$file"; then echo 'WARN Webhook configured. Check secret'; else echo 'PASS Polling default'; fi
 if ((EUID==0)); then
  (cd /opt/aurora && runuser -u aurora -- .venv/bin/python -m app.cli check) && echo 'PASS Owner DB access' || echo 'FAIL Check binding and DB'
 fi
else echo 'WARN Configuration absent or inaccessible. Run sudo make doctor on deployed host'; fi
if [[ ! -f /etc/aurora/.managed ]] && { id aurora &>/dev/null || [[ -e /opt/aurora ]]; }; then echo 'WARN Possible account/path conflict. Review before setup'; fi
if command -v ss >/dev/null && [[ -n $(ss -ltnH 'sport = :5432') ]]; then echo 'WARN Port 5432 in use. Confirm expected local cluster and interface'; fi
latest=$(find /var/backups/aurora -maxdepth 1 -type f -name 'aurora-*.dump' -printf '%TY-%Tm-%Td %TH:%TM\n' 2>/dev/null | sort | tail -1 || true)
if [[ -n $latest ]]; then echo "PASS Last completed backup $latest"; else echo 'WARN No visible backup. Check permissions and timer'; fi
if [[ ${1:-} == --network ]]; then
 for host in api.telegram.org api.openai.com caldav.icloud.com; do
 if curl --max-time 8 -sS -o /dev/null "https://$host/" 2>/dev/null; then echo "PASS HTTPS response $host"; else echo "WARN Check HTTPS $host"; fi
 done
fi
