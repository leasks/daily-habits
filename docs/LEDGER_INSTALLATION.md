# Optional Ledger installation on Ubuntu

**Working 0.7.1.1 or 0.8.0 → 0.8.1** Use the [complete Day 8 operator procedure](../DAY_EIGHT_HANDOVER.md) for upgrade and recovery. The Day 8 source driver understands schema 14. Pause active optional units before either rotation. Keep keys, binding, environment and enablement. Resume a fresh Ledger and only previously authorised supervised sockets after verification. Leave autonomous commissioning off. A rollback restores compatible files while retaining schema 14. Never rerun setup or bind.

## Earlier paths only

**Existing 0.7.0 or 0.7.1 → 0.7.1.1** Follow [the pinned upgrade and rollback procedure](../DAY_SEVEN_ONE_HANDOVER.md). Stop the refresh timer, web service and refresh service before either rotation. Leave enablement untouched. Keep both environment files, the authentication digest, owner and port. Refresh before restoring previously active units. No installation, key generation, database restore or builder activation is required. Use the 0.7.1.1 source driver for rollback. The older instructions below concern other installation paths.

Use [the handover](../DAY_SEVEN_HANDOVER.md) first. These steps assume a healthy, managed 0.7.0 core, schema 13, an existing owner binding and a supported systemd host. Leave the builder off. No new database user, grants, migration, host package, frontend build or Node service is required. Existing FastAPI, Uvicorn and psycopg pins suffice. The release manifest carries the Python modules, CSS, SVG, scripts and inactive templates. The separate ledger/ directory is outside the automatically managed systemd/ set.

## Development only

Use the checkout venv with requirements-dev.txt, disposable PostgreSQL tools and the optional Mailopoly SDK for full regression coverage. Run make ledger-test or make ledger-demo as your normal login. No production settings are needed. The demo uses port 8787. Stop it with Ctrl-C before starting the installed service. scripts/ledger_install.sh --dry-run prints a plan without privileged inspection.

## Administrator setup

Check the current installed marker and an unused port. Stop on unexpected existing accounts, group members, custom units or configuration. Only run the installer from the reviewed core release.

~~~bash
cd ~/aurora-source
make version
sudo ss -ltnp 'sport = :8787'
make ledger-install
sudo systemd-analyze verify /etc/systemd/system/aurora-ledger{.service,-refresh.service,-refresh.timer}
sudo stat -c '%U:%G %a %n' /etc/aurora-ledger /etc/aurora-ledger/ledger.env
sudo /usr/bin/python3 -I /opt/aurora/scripts/ledger_key.py
sudoedit /etc/aurora-ledger/ledger.env
~~~

The installer requests sudo, checks the managed database identity, creates the dedicated aurora-report group, installs three inactive units and preserves configuration on rerun. The directory is root-only 0700. Settings and digest must be root-only 0600. Save the key in a password manager. Initial LEDGER_ENABLED is false. In the separate file use exactly these settings when ready.

~~~dotenv
LEDGER_ENABLED=true
LEDGER_HOST=127.0.0.1
LEDGER_PORT=8787
~~~

If another service already owns this port, choose a free unprivileged port and substitute it everywhere, including both ends of the tunnel. Never add a key to this file. The host cannot be changed to a public address. Only the refresh unit uses core settings via the existing owner account. The web unit runs as a dynamic user and receives a digest through LoadCredential. [Review these boundaries](LEDGER_SECURITY.md).

~~~bash
sudo systemctl start aurora-ledger-refresh.service
sudo stat -c '%U:%G %a %n' /run/aurora-ledger /run/aurora-ledger/report.json
sudo systemctl start aurora-ledger-refresh.timer aurora-ledger.service
make ledger-status
sudo ss -ltnp 'sport = :8787'
curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8787/
~~~

Expect aurora:aurora-report 750 and 640 respectively, only 127.0.0.1 and HTTP 401. The refresh service normally exits between ticks. Verify the timer and web unit are active. Confirm a fresh authenticated report before enabling across reboots.

## SSH access from another computer

Use your existing SSH destination. Run on the client where the browser will be opened. Leave the command running while using Ledger.

~~~bash
read -rp 'Existing SSH destination (user@host or alias) ' mini
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8787:127.0.0.1:8787 "$mini"
~~~

Open **http://127.0.0.1:8787/** in a private, current Chromium browser. Use the generated key on the sign-in page. Test navigation, refresh after a timer tick, sign out and verify that reloading requires sign-in. Stop forwarding with Ctrl-C. Avoid shared devices. An optional future phone route is an explicitly configured private overlay such as Tailscale carrying SSH with local forwarding and device-specific access rules. Keep the loopback listener and existing firewall intact. No overlay or proxy is installed here.

After acceptance, optionally enable on the server.

~~~bash
sudo systemctl enable aurora-ledger-refresh.timer aurora-ledger.service
~~~

## Maintenance and recovery

To rotate a key, stop the web service, rerun the private key generator and restart it. Preserve the timer. Existing sessions then expire immediately. The report is reproducible. PostgreSQL backups and the separate core environment backup remain unchanged. Regenerate the digest after a rebuild. Never include runtime reports in backups.

If installation fails, leave the core running. Check the managed identity with make health, look for group collisions and inspect only local unit errors. Never bypass a failed owner check. A 503 can indicate stale data. Check the refresh timer, clock and owner configuration. A 401 after login can indicate the wrong local host or port, blocked Secure cookies, an expired session or a rotated key. A 403 indicates failed host or origin checks. Restart the refresh only after addressing the cause.

~~~bash
sudo systemctl status aurora-ledger-refresh.service --no-pager
sudo journalctl -u aurora-ledger-refresh.service -u aurora-ledger.service -n 25 --no-pager
sudo systemctl start aurora-ledger-refresh.service
sudo systemctl restart aurora-ledger.service
~~~

For removal, restore or an owner change disable optional units first. For a compatible 0.7.1.1 upgrade or rollback only stop the units. To leave Ledger disabled set LEDGER_ENABLED=false and remove the runtime copy. Run only for an installed Ledger.

~~~bash
sudo systemctl disable --now aurora-ledger.service aurora-ledger-refresh.timer
sudo systemctl stop aurora-ledger-refresh.service
sudoedit /etc/aurora-ledger/ledger.env
sudo rm -f /run/aurora-ledger/report.json
make health
~~~

For a full uninstall first check that the three installed files match the reviewed templates. Stop on any difference. After disabling as above, remove just those definitions, the digest and managed settings. Remove the private group only after confirming it has no other uses. No database changes. Packaged code stays dormant until rotated out.

~~~bash
for name in aurora-ledger.service aurora-ledger-refresh.service aurora-ledger-refresh.timer; do
  sudo cmp "/opt/aurora/ledger/$name" "/etc/systemd/system/$name" || break
done
~~~

~~~bash
sudo rm /etc/systemd/system/aurora-ledger{.service,-refresh.service,-refresh.timer}
sudo systemctl daemon-reload
sudo rm /etc/aurora-ledger/{ledger.env,ledger.digest,.managed}
sudo rmdir /etc/aurora-ledger
sudo groupdel aurora-report
~~~

If a future release changes optional unit definitions, follow its reviewed procedure. The 0.7.1.1 unit definitions are unchanged. Reuse the existing key if still trusted. Only start Ledger after explicit review. For 0.7.1.1 use the [current recovery steps](../DAY_SEVEN_ONE_HANDOVER.md) and restore the prior Ledger state.
