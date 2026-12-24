QUICK START FOR STEPHEN
=======================

> Historical 0.6.0 instructions only. The API requirement below applied to that gateway implementation. Use [Day 6.1](DAY_SIX_ONE_HANDOVER.md) for current installation, ChatGPT login and billing. Do not mix release commands.

**Aurora 0.6.0 · schema 13 · [PR #23](https://github.com/leasks/daily-habits/pull/23) into main.** The core upgrade includes Holiday Mode and private commissioning. The builder stays off unless you install it separately and enable both switches. No change was made to the Mac mini. Start in a private Ubuntu SSH session as your ordinary login user.

~~~bash
cd ~/aurora-source && make version
~~~

**Recommendation** — complete A and B first. Stop there if you only need leave and the core application. Stages C–F add an optional paid API path. No need to change polling, calendars, Mailopoly or the conversational AI budget. Run blocks separately in one Bash shell. Stop on errors, unexpected owners or unexpected versions. Commands beginning with sudo require host administration.

## Stage A — Core application upgrade

### Confirm the existing host

~~~bash
git status --short --branch
sudo cat /opt/aurora/DEPLOYED
sudo test -f /etc/aurora/.managed && sudo test -s /etc/aurora/.database && echo 'Markers present'
sudo stat -c '%U:%G %a %n' /etc/aurora/aurora.env
sudo -u postgres psql -X -h /var/run/postgresql -p 5432 -d aurora -Atc 'SELECT max(version) FROM aurora_versions'
sudo systemctl is-active aurora.service
sudo systemctl list-timers --all 'aurora*' --no-pager
~~~

Expect a clean checkout, managed 0.5.1, schema 12, root:aurora 640, one active worker and your usual timers. Keep edits. If the installation is manual follow [the transition](docs/MIGRATE_TO_GIT.md) first. Do not rebind an existing database.

### Fetch and pin the tested implementation

The release commit on feature/aurora-day-six is **60f5fea8c4aab61d050f30672a3f34e78780507a**. This handover follows the tested commit. Review the branch tip too. The tested base includes PRs 19–21 and the Day 5.1 polling changes.

~~~bash
cd ~/aurora-source
git fetch origin refs/heads/feature/aurora-day-six:refs/remotes/origin/feature/aurora-day-six
base=5ec758807195fdbc7bb1a96b4647da2a9b6ac860
candidate=60f5fea8c4aab61d050f30672a3f34e78780507a
tip=$(git rev-parse origin/feature/aurora-day-six)
git merge-base --is-ancestor "$base" "$candidate" && git merge-base --is-ancestor "$candidate" "$tip" && echo 'Verified ancestry'
git log --oneline "$base..$tip"
git diff --stat "$candidate" "$tip"
git diff "$base" "$candidate" -- app scripts builder sql tests systemd Makefile .env.example
~~~

Require verified ancestry. Compare any installed SHA differing from the base as well. Use the reviewed tip only when subsequent changes are documentation. Keep this handover open. Use the release commit for the plan and installation.

~~~bash
test -z "$(git status --porcelain)" && git switch --detach "$tip"
test "$(git rev-parse HEAD)" = "$tip" && make version
.venv/bin/python -m pip check
make check-update TARGET="$candidate"
make upgrade-plan TARGET="$candidate"
~~~

Use the existing developer venv or [README prerequisites](README.md#offline-development). The plan runs trusted candidate tests with disposable PostgreSQL. Expect 0.6.0, schema 13 and a completed dry run. No additional runtime dependency for the core app.

### Verify a trusted backup

~~~bash
sudo -u postgres env RETENTION_DAYS=9999 /opt/aurora/scripts/backup.sh
latest=$(sudo find /var/backups/aurora -maxdepth 1 -name 'aurora-*.dump' -type f | sort | tail -1)
printf '%s\n' "$latest"
~~~

Check the path and freshness. Copy only a trusted archive. Use a private temporary directory and your ordinary account for the restore rehearsal.

~~~bash
umask 077
rehearsal=$(mktemp -d)
test -n "$latest" && sudo cat "$latest" > "$rehearsal/backup.dump"
scripts/restore.sh --trust-dump "$rehearsal/backup.dump"
~~~

Require PASS and sensible historical counts. The two new tables start empty. Keep a protected off-machine copy and dispose of the temporary copy securely. Check [recovery](docs/BACKUP_AND_RECOVERY.md). Drain pending responses and avoid a running timed job.

### Deploy only after review

~~~bash
cd ~/aurora-source
test "$(git rev-parse HEAD)" = "$tip" && make upgrade TARGET="$candidate"
make version
make health
sudo -u aurora make -s -C /opt/aurora polling-status
sudo systemctl list-timers --all 'aurora*' --no-pager
sudo journalctl -u aurora.service -u aurora-jobs.service --since '15 minutes ago' --no-pager
~~~

The driver asks for TEST and the first twelve candidate characters before privileged work. It snapshots code, takes a fresh backup, applies 013 and resumes previously active services. Verify installed SHA, schema 13, worker lock and a successful polling session. Check /version, /status, /ai, /menu, /today and /builder privately. Confirm a familiar calendar plan and your normal settings. Do not register a new bot menu or reset the poll cursor.

## Stage B — Holiday Mode

In your private Telegram chat try

~~~text
I'm on holiday until 4 January.
~~~

Choose whether 4 January is the return or last day away. Review the year. Choose **Pause Workday only**, **Full Holiday Mode** or **Adjust settings**. Full mode frees work hours for personal planning, lightens scheduled summaries and pauses new engineering starts. Adjust settings offers mornings from 09:00 with or without that pause. Existing reminders and planned events remain. No calendar title can activate leave.

~~~text
/holiday status
/builder
~~~

Verify the interval and builder state. For a changed return cancel just the shown ID, then enter new start and return dates. Substitute your actual dates and ID.

~~~text
/holiday cancel 1
/holiday 24/12/2026 05/01/2027
~~~

After choosing the replacement mode use /holiday status. “I'm back at work” ends active periods. /holiday cancel removes all active and future periods. Check /holiday status and /worksettings afterwards. Normal schedules resume automatically on the return date, subject to existing manual exclusions. [Overlap and scheduling details](docs/HOLIDAY_MODE.md).

## Stage C — Optional builder installation

### Inspect first

~~~bash
cd ~/aurora-source
make builder-install-plan
uname -m
free -h
df -h /opt /var
/usr/bin/python3 --version
command -v git curl bwrap systemd-run
make builder-doctor
~~~

A missing account or CLI before installation is expected. Require x86_64 or aarch64, systemd, Python 3.11+ at /usr/bin/python3, and sufficient headroom for the existing workload. Prefer 8 GB RAM and at least 2 GB free for staging plus retained results. For missing tools on a compatible Ubuntu release review the proposed package changes first.

~~~bash
sudo apt-get install --no-install-recommends git curl bubblewrap
~~~

### Download and verify as your login user

~~~bash
cd ~/aurora-source
umask 077
pkg=$(mktemp -d)
scripts/setup_builder.sh --download "$pkg/codex.tgz"
scripts/setup_builder.sh --stage "$pkg/codex.tgz" "$pkg/stage"
"$pkg/stage/codex" --version
"$pkg/stage/codex" exec --help
~~~

Require codex-cli 0.180.0. [Check package sources and flags](docs/CODEX_CLI_INSTALLATION.md). The pinned package contains a native Linux executable. No Node.js installation or remote script run as root is required.

### Install the inactive units and verify isolation

~~~bash
sudo scripts/setup_builder.sh --install "$pkg/codex.tgz"
id aurora-builder
sudo stat -c '%U:%G %a %n' /opt/aurora-builder /var/lib/aurora-builder /var/lib/aurora-builder/results
sudo systemd-analyze verify /etc/systemd/system/aurora-commission.{service,timer} /etc/systemd/system/aurora-engineering.{socket,@.service}
make builder-version
cd /opt/aurora-builder
sudo -u aurora-builder /usr/bin/python3 -B -m app.builder_admin doctor
cd ~/aurora-source
~~~

Require an unprivileged aurora-builder with its own group only, root-owned code, mode 700 private state and results, and PASS for the nested sandbox. Ubuntu user namespace restrictions can prevent this. If it fails, leave the units disabled. Do not disable AppArmor or grant broader privileges. [Review the boundary](docs/BUILDER_SECURITY.md).

## Stage D — Authentication

This unattended integration supports **a dedicated, restricted OpenAI API project key only**. Establish model access, usage alerts and acceptable exposure first. ChatGPT device login is available for eligible manual sessions via `codex login --device-auth`. [Authentication guide](docs/BUILDER_AUTHENTICATION.md) covers manual login, status, logout and revocation. The service never imports a ChatGPT session or Aurora’s own API key. API usage is billed separately from subscriptions.

~~~bash
sudo test -e /etc/aurora-builder/api-key || sudo install -o root -g root -m600 /dev/null /etc/aurora-builder/api-key
sudoedit /etc/aurora-builder/api-key
sudo stat -c '%U:%G %a' /etc/aurora-builder/api-key
make builder-auth-status
~~~

Enter the dedicated key alone on one line in the editor. Require root:root 600. This verifies local readiness only. On expiry pause and stop work, rotate the file, revoke the old key and repeat the check. Never send it in Telegram or place it in a repository or shell command.

## Stage E — First assignment

### Offline rehearsal and synthetic project

~~~bash
cd ~/aurora-source
make builder-demo
~~~

This uses an ordinary development venv and a disposable database. It does not use the installed key. Expect an investigation brief, edited prototype, duplicate refusal, two changed files, a real synthetic unittest, revision, adoption, trial and negative cases. The simulated estimate is 10 min/week. No actual time returned was inferred.

Prepare the **first** synthetic registration locally. Choose a model identifier actually available to your dedicated API project that supports structured Responses. The following creates a local repository and policy candidate only.

~~~bash
cd ~/aurora-source
read -rp 'Verified builder model ID: ' model
example=$(mktemp -d)
/usr/bin/python3 - "$example" "$model" <<'PY'
import json, sys
from pathlib import Path
from app.builder_demo import project
from app.builder_policy import validate
root = Path(sys.argv[1])
entry = validate({**project(root), "model":sys.argv[2]})
(root / "projects.json").write_text(json.dumps([entry], indent=2))
PY
git clone --bare --no-local "$example/planner.git" "$example/mirror.git"
git --git-dir="$example/mirror.git" remote remove origin
git --git-dir="$example/mirror.git" rev-parse refs/heads/main
cat "$example/projects.json"
~~~

### Optional paid smoke test

**Only on your explicit decision to spend.** This separate test creates its own synthetic repository, asks for a one-sentence investigation and discards the result after reporting status. It uses no external repository and has a two-minute execution limit. It can consume API budget even when unsuccessful. The time limit is not a cash cap.

~~~bash
read -rp 'Type CONFIRM-PAID to spend on one smoke test: ' consent
if [ "$consent" = CONFIRM-PAID ]; then
  sudo systemd-run --wait --pipe --collect -p User=aurora-builder -p WorkingDirectory=/opt/aurora-builder \
    -p LoadCredential=builder-key:/etc/aurora-builder/api-key -p NoNewPrivileges=yes -p ProtectHome=yes \
    -p MemoryMax=1536M -p CPUQuota=100% -p TasksMax=128 -p RuntimeMaxSec=150 -p PrivateTmp=yes \
    /usr/bin/python3 -B -m app.builder_admin smoke CONFIRM-PAID "$model"
fi
~~~

Require complete and an empty file list. This investigation uses inspect, so tests should be reported as not run. Compare provider charges before continuing. On any failure stay disabled.

### Register the reviewed synthetic project and opt in

Verify the displayed base SHA matches the JSON. The guards below require an empty first registry and absent mirror. For subsequent projects use [the registry procedure](docs/PROJECT_REGISTRY.md) and preserve existing entries.

~~~bash
mirror=/opt/aurora-builder/sources/planner.git
test "$(cat /etc/aurora-builder/projects.json)" = '[]' &&
sudo test ! -e "$mirror" &&
sudo cp -R "$example/mirror.git" "$mirror" &&
sudo chown -R root:aurora-builder "$mirror" &&
sudo chmod -R u=rwX,g=rX,o= "$mirror" &&
sudo install -m644 -o root -g root "$example/projects.json" /etc/aurora-builder/projects.json
sudo -u aurora-builder git -c safe.directory="$mirror" --git-dir="$mirror" rev-parse refs/heads/main
~~~

Require the same commit. Check /builder projects. If satisfied, edit only these settings in the existing Aurora environment. Leave the rest intact.

~~~bash
sudoedit /etc/aurora/aurora.env
~~~

~~~dotenv
BUILDER_ENABLED=true
BUILDER_EXECUTION_ENABLED=true
BUILDER_MAX_JOBS_PER_NIGHT=1
BUILDER_MONTHLY_JOBS=1
BUILDER_WINDOW_START=00:00
BUILDER_WINDOW_END=05:00
BUILDER_MAX_RUNTIME_MINUTES=3
~~~

~~~bash
sudo systemctl restart aurora.service
sudo systemctl enable --now aurora-engineering.socket aurora-commission.timer
make builder-status
~~~

### Commission one job in private Telegram

~~~text
/commission planner PROTOTYPE Implement missing(team, replies) to return non-responders in team order. No messages or reminders.
~~~

Inspect the entire brief. Choose Edit brief to replace the objective. Select **Schedule tonight**, review the exact files, branch base, model, minutes and expiry, then **Approve once**. Verify /builder scheduled. No typed yes executes work. If full leave pauses the job, wait or adjust leave explicitly. Check the morning briefing or /builder completed.

### Inspect before accepting

Use the actual ID and revision from /builder view ID. Escape potentially hostile control characters for display. No test or script from the patch should run on the server.

~~~bash
read -rp 'Result folder such as 3-v2: ' run
if [[ "$run" =~ ^[0-9]+-v[0-9]+$ ]]; then
  result="/var/lib/aurora-builder/results/$run"
  sudo cat "$result/result.json" | LC_ALL=C cat -v
  sudo cat "$result/changes.patch" | LC_ALL=C cat -v
fi
~~~

Compare scope, tests, assumptions and changes. Request revision, Accept result or Reject result. A revision starts clean and needs new approval. **Accept result** records review only. Publication is [a separate manual operation](docs/BUILDER_OPERATIONS.md). Only choose Adopt & measure after actual use. The experiment is due after 14 days.

## Stage F — Controls, recovery and rollback

Use /builder running, /builder usage, /builder failed, /builder pause, /builder resume or /builder cancel 3 with the correct ID. Pause prevents starts. **/builder stop** pauses and revokes queued approvals and requests cancellation of running work. A call already forwarded may still be billed.

~~~bash
cd ~/aurora-source
make builder-status
sudo systemctl list-timers --all 'aurora*' --no-pager
sudo journalctl -u aurora-commission.service -u 'aurora-engineering@*' -n 40 --no-pager
sudo systemd-cgtop -b -n 1
~~~

To disable after /builder stop, or before changing releases

~~~bash
sudo systemctl disable --now aurora-commission.timer
sudo systemctl stop aurora-commission.service
sudo systemctl disable --now aurora-engineering.socket
sudo systemctl stop 'aurora-engineering@*.service'
sudoedit /etc/aurora/aurora.env
~~~

Set both builder switches false. Restart the core worker. Leave the key revoked if retiring the service. Review any interrupted assignment and actual spend before commissioning a new revision. Reinstall optional code from the newly reviewed checkout after future changes. The core upgrade never automatically updates the runner.

~~~bash
sudo systemctl restart aurora.service
make health
previous=$(sudo cat /opt/aurora-releases/previous)
sudo cat "/opt/aurora-releases/$previous/DEPLOYED"
~~~

For rollback only, verify the snapshot is the desired 0.5.1 deployment. Drain the outbox and use WORKDAY_EXCLUDE for essential leave on the older application. Keep the Day 6 source driver and answer ROLLBACK only after verification.

~~~bash
make rollback
make version
make health
~~~

Rollback keeps schema 13 and all data. Older code ignores leave and commissioning. Never restore an old database to reverse a code upgrade. Follow [recovery notes](docs/ROLLBACK.md) for a failed rotation.

## Evidence, limits and next work

- Verified remote baseline 5ec7588. With the optional Mailopoly SDK installed, 543 baseline tests passed. The candidate passed **596 tests**, including disposable PostgreSQL, transfer, migration replay, RLS, callbacks, DST, leasing, refusal paths, reports and patch inspection. The fetched release passed make upgrade-plan with **596 passed in 102.83 seconds**. Development had no live installation for privileged checks.
- Ruff, format, Bash syntax, ShellCheck, pip check and user-mode systemd verification passed. All eight demo/simulation targets plus Telegram menu and Workday previews passed. The pinned x86_64 package staged locally, its CLI help and nested sandbox probe worked, and a mock executable produced a tested two-file patch inside an actual disconnected Linux jail.
- The real paid smoke test, production Ubuntu account, service activation, arm64 binary, Telegram delivery and provider billing remain unverified. Hosted OpenAI guides returned HTTP 403. See [evidence and references](docs/CODEX_CLI_INSTALLATION.md). No live login or deployment was attempted.
- Limits include whole-day leave, constrained English, a fixed file allowlist, operator-refreshed mirrors, inspect or standard-library unittest validation, manual publishing and API-only unattended execution. The CLI pin can age. Invalid runs can lack usage or artifacts. No assertion of verified savings, financial ceiling or guaranteed provider compatibility.
- Defaults are disabled, one concurrent job, two attempts per night, ten per month, 60 minutes maximum and no automatic push or deploy. Verify project restrictions and [costs](docs/AI_COSTS.md). [Day 7](docs/DAY_SEVEN.md) should prioritise target validation, measured usefulness and read-only Ledger views.
