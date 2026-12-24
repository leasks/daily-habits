QUICK START FOR STEPHEN
=======================

**Aurora Ledger 0.7.0 · optional private dashboard · schema 13 unchanged**

Open Today to see what needs attention. Use Time to check where the day went and Opportunities to choose one change. Progress shows whether it actually returned time after setup, review and maintenance. System shows local operating evidence and estimated API costs. **Keep capturing in Telegram and leave the builder disabled.**

[Desktop preview](docs/ledger/today-1440.png) · [Phone preview](docs/ledger/today-390.png) · [Five-minute tour](docs/LEDGER.md) · [Security](docs/LEDGER_SECURITY.md)

**Recommendation.** Try the synthetic week views first. Upgrade the existing managed core only after review and a verified backup. Confirm normal Telegram and calendar behaviour before deciding whether to start Ledger. No deployment has taken place. The dashboard needs no new subscription, AI requests, Node runtime, public port or Codex installation. It uses a little local CPU and memory for a two-minute report and the web server.

The instructions assume the existing 0.6.1, 0.6.1.1 or 0.6.1.2 Mac mini installation with schema 13. Keep this document open on GitHub. It follows the pinned executable commit. Run one block at a time in the same private Bash session as your ordinary Ubuntu login unless a client terminal is specified. Stop on failed checks, unexpected state or unreviewed changes. Do not rerun setup, deploy, bind or migrations by hand.

**Codex patch included.** Use the updated pin in step 3. The earlier ff1cb3a build predates the fix. You can go directly to this 0.7.0 build without an intermediate 0.6.1.2 installation. The builder remains disabled. See step 16 for the separate runtime.

## 1. Confirm the existing installation

~~~bash
cd ~/aurora-source
make version
sudo cat /opt/aurora/DEPLOYED
sudo test -f /etc/aurora/.managed && sudo test -s /etc/aurora/.database && echo 'Markers present'
sudo stat -c '%U:%G %a %n' /etc/aurora/aurora.env
sudo -u postgres psql -X -h /var/run/postgresql -p 5432 -d aurora -Atc 'SELECT max(version) FROM aurora_versions'
sudo systemctl is-active aurora.service
sudo systemctl list-timers --all 'aurora*' --no-pager
~~~

Require the normal active worker, both markers, root:aurora 640 and schema 13. Record the previous release, timers and configuration privately. Check the disabled settings in step 16 now. If any optional builder process is active, pause here and use the [Day 6 stop procedure](DAY_SIX_ONE_ONE_HANDOVER.md#stop-and-roll-back). Do not start or authenticate the builder.

## 2. Check repository state

~~~bash
git status --short --branch
git log -3 --oneline
git remote get-url origin | grep -Eq '^(https://github.com/|git@github.com:|ssh://git@github.com/)leasks/daily-habits(\.git)?$' && echo 'Expected origin'
test -z "$(git status --porcelain)" && echo 'Clean checkout'
~~~

Preserve any local edits. Require both confirmation lines.

## 3. Fetch and inspect the proposed branch

~~~bash
git fetch origin refs/heads/feature/aurora-day-seven:refs/remotes/origin/feature/aurora-day-seven
base=3d8eda45e6c21877a3a8b2146a697eaaf1e05abc
candidate=e1d2499091ced48d556144cc0f81c14625564509
tip=$(git rev-parse origin/feature/aurora-day-seven)
git log --oneline "$base..$tip"
git diff 9153ba4 "$base" -- app builder scripts tests
git diff --stat "$base" "$candidate"
git diff "$base" "$candidate" -- app scripts ledger tests Makefile
git diff --stat "$candidate" "$tip"
~~~

Expect only documentation after the candidate. If coming from 0.6.1, review the [intervening 0.6.1.1 changes](DAY_SIX_ONE_ONE_HANDOVER.md) as well. Skip its optional builder installation.

## 4. Verify the candidate

~~~bash
git merge-base --is-ancestor e73b7c075f4708810959872d4a42c25ed03e615f "$base" &&
git merge-base --is-ancestor 8316403f05f0e3ebcda010e29165ab53a32a6de3 "$base" &&
git merge-base --is-ancestor "$base" "$candidate" &&
git merge-base --is-ancestor "$candidate" "$tip" &&
git diff --quiet "$candidate" "$tip" -- app ledger scripts systemd builder sql tests Makefile 'requirements*.txt' &&
test -z "$(git status --porcelain)" && git switch --detach "$candidate"
test "$(git rev-parse HEAD)" = "$candidate" && make check-update TARGET="$candidate"
~~~

Expect e1d2499091ce and 0.7.0. Keep the reviewed checkout available for rollback.

## 5. Try the synthetic demonstration

Use your existing source venv. Complete step 6 first if dependencies are missing. Check that 8787 is free on both machines. In a second terminal on your computer use the tunnel in step 14. Run on Ubuntu as your ordinary user.

~~~bash
cd ~/aurora-source
make ledger-demo
~~~

Open http://127.0.0.1:8787/ and require **Synthetic demo**. It deliberately needs no key. Expect Friday 26 June, 4h 15m confirmed, reporting as a possible improvement, a −5m trial and 1h 15m total verified net in the fictional history. Stop the demo with Ctrl-C and close the tunnel. Do not use it for personal data.

## 6. Prepare dependencies and test

The production requirements are unchanged. The source checkout uses Python 3.11+, a private venv, PostgreSQL tools including initdb, FFmpeg and ShellCheck. Install the optional SDK here to include 23 mocked tests. No mailbox access is required.

~~~bash
test -x .venv/bin/python || python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt -r requirements-mailopoly.txt
.venv/bin/python -m pip check
make ledger-test
make lint
scripts/verify_units.sh
scripts/ledger_install.sh --dry-run
~~~

Use the existing native PostgreSQL binaries on Ubuntu. No production venv installation or asset compilation is necessary.

## 7. Review the pinned upgrade plan

~~~bash
test "$(git rev-parse HEAD)" = "$candidate" && make upgrade-plan TARGET="$candidate"
~~~

Require **Dry run complete**, dependency checks and the expected worker and service changes only. The reviewed installed-file manifest is `d998ed59f67e382ea49abb5705df93761c1e005e2fd00d1d6e7838b3ac73f884`. A missing file, identity mismatch or dependency change needs investigation.

## 8. Make and verify a trusted backup

Administrator commands create and locate the archive.

~~~bash
sudo -u postgres env RETENTION_DAYS=9999 /opt/aurora/scripts/backup.sh
latest=$(sudo find /var/backups/aurora -maxdepth 1 -type f -name 'aurora-*.dump' | sort | tail -1)
printf '%s\n' "$latest"
~~~

Confirm the archive just produced. As your ordinary user copy it privately and verify it in a disposable cluster. Trusted dumps can execute code.

~~~bash
umask 077
rehearsal=$(mktemp -d)
test -n "$latest" && sudo cat "$latest" > "$rehearsal/backup.dump" &&
scripts/restore.sh --trust-dump "$rehearsal/backup.dump"
~~~

Require PASS and plausible counts. Protect a verified off-machine copy. After success remove only the temporary copy.

~~~bash
rm -- "$rehearsal/backup.dump" && rmdir "$rehearsal"
~~~

## 9. Upgrade the core

Drain pending messages. Confirm the optional units are stopped. For a previous Ledger install, run step 17 before rotating. This is the first core deployment step. The driver requests sudo, backs up again and takes a snapshot. Enter TEST and the requested twelve SHA characters only after checking the target.

~~~bash
test "$(git rev-parse HEAD)" = "$candidate" && make upgrade TARGET="$candidate"
make version
make health
~~~

## 10. Verify the original services

~~~bash
sudo systemctl is-active aurora.service
sudo -u aurora make -s -C /opt/aurora polling-status
sudo systemctl list-timers --all 'aurora*' --no-pager
sudo journalctl -u aurora.service -u aurora-calendar-sync.service -n 25 --no-pager
~~~

Check one worker lock, the same enabled timers and no repeated failures. An empty successful long poll is normal. In your private Telegram chat try /version, /status, /holiday status, /today, /timeline and /calendar. Check a known event and your actual return date. Do not change your holiday to test the dashboard. Keep journals private. You can stop here with Ledger uninstalled.

## 11. Install Ledger separately

~~~bash
sudo ss -ltnp 'sport = :8787'
make ledger-install
sudo systemd-analyze verify /etc/systemd/system/aurora-ledger{.service,-refresh.service,-refresh.timer}
~~~

The port should be unused. The make target calls the installed root-owned script with sudo. Units remain inactive. No new SQL grants. Only the report producer uses the existing owner connection.

## 12. Configure authentication

Use a private terminal without session recording. Save the newly generated key directly in a password manager. It is displayed once. No key in a command, URL or settings file.

~~~bash
sudo /usr/bin/python3 -I /opt/aurora/scripts/ledger_key.py
sudoedit /etc/aurora-ledger/ledger.env
~~~

Set these three lines in the separate Ledger settings file.

~~~dotenv
LEDGER_ENABLED=true
LEDGER_HOST=127.0.0.1
LEDGER_PORT=8787
~~~

~~~bash
sudo stat -c '%U:%G %a %n' /etc/aurora-ledger /etc/aurora-ledger/{ledger.env,ledger.digest}
~~~

Require root:root 700 for the directory and 600 for both files.

## 13. Start Ledger

~~~bash
sudo systemctl start aurora-ledger-refresh.service
sudo stat -c '%U:%G %a %n' /run/aurora-ledger /run/aurora-ledger/report.json
sudo systemctl start aurora-ledger-refresh.timer aurora-ledger.service
make ledger-status
sudo ss -ltnp 'sport = :8787'
curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8787/
~~~

Expect aurora:aurora-report 750 and 640, loopback only and HTTP 401. On failure follow [installation recovery](docs/LEDGER_INSTALLATION.md#maintenance-and-recovery). Leave the core running.

## 14. Connect from another computer

Run in a second terminal on the browser computer. Enter your normal SSH alias or user@host. Keep the tunnel open.

~~~bash
read -rp 'Existing SSH destination ' mini
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8787:127.0.0.1:8787 "$mini"
~~~

## 15. Verify the dashboard

Open **http://127.0.0.1:8787/** in Chromium. Require the key prompt, then Private after login. Confirm all five pages, the correct owner and leave status. Compare /timeline against the confirmed ring and unplaced subtotal separately. Check System, then refresh after two minutes. Verify sign-out rejects a reload. Close the tunnel with Ctrl-C. Only after acceptance, optionally enable on Ubuntu across reboots.

~~~bash
sudo systemctl enable aurora-ledger-refresh.timer aurora-ledger.service
~~~

## 16. Confirm the builder stays disabled

Review these settings privately via sudoedit if necessary. Absent settings inherit the shown defaults. Do not replace the rest of the environment. If correcting a live setting, follow the Day 6 stop procedure and restart the active worker after the change.

~~~dotenv
BUILDER_ENABLED=false
BUILDER_EXECUTION_ENABLED=false
BUILDER_AUTH_MODE=disabled
BUILDER_ALLOW_API_FALLBACK=false
BUILDER_SCHEDULED_ENABLED=false
~~~

~~~bash
sudo systemctl list-units --state=active 'aurora-commission*' 'aurora-engineering*' 'aurora-codex*' --no-pager
(
  cd /opt/aurora && sudo -u aurora .venv/bin/python -B - 2>/dev/null <<'PYTHON'
from app.config import Settings
c = Settings.load()
print(c.builder_auth_mode == "disabled" and not any((
    c.builder_enabled, c.builder_execution_enabled,
    c.builder_scheduled_enabled, c.builder_allow_api_fallback,
)))
PYTHON
)
~~~

Require zero active instances and True. System should show Builder disabled. No builder upgrade, sign-in or usage is required for Ledger.

### Separate Codex runtime

The [0.6.1.2 patch](DAY_SIX_ONE_TWO_HANDOVER.md#why-these-changes-are-separate) mounts a read-only CA bundle, validates with an empty /proc and checks login inside the private client before transferring source. The core upgrade does not replace /opt/aurora-builder or its systemd units. While the builder is disabled, leave it stopped. There is no need to log out or change AppArmor.

Only if you later decide to update an **existing** builder, first confirm all its units are stopped, systemd is at least 257 and the host trust check in section 1 of the patch guide passes. Use the same pinned 0.7.0 checkout as the installed core. The separate upgrade downloads the pinned CLI and updates inactive units. It preserves the existing login. Do not start a mismatched client and runner.

~~~bash
cd ~/aurora-source
test "$(git rev-parse HEAD)" = "$candidate" &&
test "$(cut -d' ' -f1 /opt/aurora/DEPLOYED)" = "$candidate" &&
make builder-upgrade &&
make builder-check-update &&
make builder-version
sudo systemd-analyze verify /etc/systemd/system/aurora-{codex,engineering}.{socket,@.service}
~~~

Keep the sockets, timer, authentication and execution off. Core rollback does not roll back this separate installation.

## 17. Disable Ledger independently

If installed, run on the Mac mini. Set LEDGER_ENABLED=false during the edit.

~~~bash
sudo systemctl disable --now aurora-ledger.service aurora-ledger-refresh.timer
sudo systemctl stop aurora-ledger-refresh.service
sudoedit /etc/aurora-ledger/ledger.env
sudo rm -f /run/aurora-ledger/report.json
make health
~~~

The core remains available. [Removal and key rotation](docs/LEDGER_INSTALLATION.md#maintenance-and-recovery) are independent of database recovery.

## 18. Recover the earlier core only if needed

The driver attempts recovery on installation or health failure. Check first to avoid rolling back twice. Keep all optional units stopped, particularly across reboots. Inspect the snapshot as administrator.

~~~bash
cd ~/aurora-source
make version
previous=$(sudo cat /opt/aurora-releases/previous)
sudo cat "/opt/aurora-releases/$previous/DEPLOYED"
~~~

Only if the previous marker matches your trusted 0.6.1, 0.6.1.1 or 0.6.1.2 snapshot, use the Day 7 driver as your normal login. Type ROLLBACK after confirming the displayed version.

~~~bash
test "$(git rev-parse HEAD)" = "$candidate" && make rollback
make version
make health
~~~

This restores application files and prior service state. Schema and data stay on 13. Do not restore over the live database. Repeat step 10. For missing pointers or interrupted installation see [rollback](docs/ROLLBACK.md). Ledger's optional definitions remain inactive until removed separately.

## Technical review record

| Check | Development result |
|---|---|
| Base | [PR 23](https://github.com/leasks/daily-habits/pull/23), feature/aurora-day-six at 3d8eda45e6c21877a3a8b2146a697eaaf1e05abc, 0.6.1.2 / schema 13. Includes the requested e73b7c0. Main was still 5ec7588. |
| Executable candidate | e1d2499091ced48d556144cc0f81c14625564509 · Aurora and Ledger 0.7.0 · schema 13. Only documentation follows it. No migrations or dependency changes. |
| Baseline | 606 passed and 23 skipped without the optional Mailopoly SDK. After installing the existing optional requirement, 629 passed with none skipped. |
| Final archive | The pinned remote upgrade planner fetched the candidate, staged the allowlisted assets, checked dependencies and ran **658 passed, 0 skipped** including four additional 0.6.1.2 tests and 25 Ledger tests on Python 3.12.14 and disposable PostgreSQL 16.2. One Starlette warning about future TestClient HTTPX support. No change to the production pin. |
| Offline checks | Ruff lint and format, shell syntax, ShellCheck, package check, existing demos and menu preview passed. The limited user-mode verifier omits DynamicUser on temporary copies. System-mode verification of Ledger units also passed in an isolated namespace with a temporary /run and substituted Python executable path. |
| Browser | Headless Chromium tested all five screens at 1440×1000, 1024×768, 390×844 and 375×812, navigation, period changes, evidence expansion, viewport widths and dark Today. Separate synthetic key login and logout succeeded on both loopback hostnames. No external page requests observed. |
| Installation rehearsal | Temporary directory test with mocked host administration installed the optional files twice, preserved custom settings and refused an unmanaged unit. Staged actual 0.6.1.1, 0.6.1.2 and 0.7.0 release files in a separate tree. The release installer restored the previous exact manifest and preserved a venv sentinel. Systemctl calls were mocked. No real upgrade, service activation or production rollback. |

**Limits.** This is a deterministic snapshot, refreshed by timer and reloaded manually. Raw generated briefings can contain sensitive mail or work content, so Today uses local structured evidence. Only manual promises are projected. Calendar changes and scheduled entries cannot prove successful sync or delivery. Backup verification stays with the operator. The schema label is the expected version. AI cost is an estimate. Trial recovery is cumulative and requires comparable, owner-verified samples. There is no dated verification series. [Metric details](docs/LEDGER_METRICS.md) explain uncertainty. Keep sensitive material out of titles and use trusted devices. No live services, mailbox, calendar, bot, Codex or paid APIs were tested. The real dynamic user, peer connection, SSH forwarding, backups, calendar accuracy and live service continuity still need local acceptance.

After PR 23 merges, compare the merged tree with 3d8eda4. If equivalent, retarget the Day 7 PR to main using GitHub’s base selector and verify only Day 7 changes remain. For a squash or divergent merge, reconcile against the actual merged code in a separate review branch and rerun the pinned checks before release. Do not force-push or merge automatically.

[Day 8 recommendations](docs/DAY_EIGHT.md) start with evidence from a week of actual use. Keep the builder off.
