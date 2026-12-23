QUICK START FOR STEPHEN
=======================

> For Ubuntu 26.04 use the [0.6.1.1 compatibility update](DAY_SIX_ONE_ONE_HANDOVER.md). Its separate client socket must be active during verification and ChatGPT execution. The installation and rollback commands below describe the older release.

**Aurora 0.6.1 · schema 13 · Codex CLI 0.180.0 · [PR #23](https://github.com/leasks/daily-habits/pull/23)**

Yes, Aurora can now start approved assignments on a schedule using the official CLI's saved ChatGPT login. **Leave scheduling off until you verify the Mac mini and your account.** No account was accessed and no model call was made in development. Use a private SSH session as your normal Ubuntu administrator. Run each block separately in the same Bash shell and stop on errors or unexpected results.

## WILL THIS USE MY EXISTING SUBSCRIPTION?

| Activity | Authentication and billing |
|---|---|
| Interactive Codex CLI | Yes on an eligible plan when that CLI is logged in with ChatGPT. Your personal desktop login is independent of the server. API-key login incurs API charges. |
| Owner-initiated non-interactive assignment | Yes, subject to eligibility, when the approved route is chatgpt. SSH starts the approved ID. Official codex exec uses the builder's saved ChatGPT login. |
| Automatically scheduled assignment | Same ChatGPT route when selected and verified. The timer changes who starts the job. Account policies, refresh, model access and capacity can still block it. |
| Existing gateway assignments | No. Explicit api_key mode requires a dedicated systemd credential and bills the separate API project. Old approvals must be revised. |
| Aurora conversational AI | No. Enabled provider calls use Aurora's application API key and budgets. Local deterministic replies need no provider call. |
| Voice transcription | No. Enabled audio transcription uses Aurora's application key and separate API pricing. |

**No automatic API fallback.** A plan can share limits across Codex sessions. Purchased credits, automatic top-ups or other additional usage arrangements could cost money even with ChatGPT login. Review the plan, workspace policy, credits, top-ups and API usage before and after testing. Disable unwanted extra spending in account settings. Local status and token counts cannot establish remaining allowance or the final bill. See [official plan guidance](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan), [evidence](docs/BUILDER_AUTH_REVIEW.md) and [costs](docs/AI_COSTS.md).

## 1. Inspect the existing core and pin the release

Start here for the existing managed Mac mini. A manual installation needs the [transition procedure](docs/MIGRATE_TO_GIT.md). For a new host see the fresh installation section below.

~~~bash
cd ~/aurora-source
git status --short --branch
make version
git fetch origin refs/heads/feature/aurora-day-six:refs/remotes/origin/feature/aurora-day-six
candidate=8e6f4c09905589fad558918f2882ac5a04065d1d
tip=$(git rev-parse origin/feature/aurora-day-six)
git merge-base --is-ancestor 96f7e10be7f70d3475b008e33bbafd3c43cab2da "$candidate" &&
git merge-base --is-ancestor "$candidate" "$tip" && echo 'Verified Day 6 ancestry'
git diff --stat "$candidate" "$tip"
git diff 96f7e10 "$candidate" -- app builder scripts tests Makefile .env.example
~~~

Require a clean checkout and verified ancestry. The handover follows the tested implementation in a documentation commit. Review differences against your installed SHA too, especially if upgrading directly from 0.5.1. Keep local work. Keep this handover and the current guides open in the PR. The commands pin the reviewed implementation for both installations.

~~~bash
test -z "$(git status --porcelain)" && git switch --detach "$candidate"
test "$(git rev-parse HEAD)" = "$candidate" && make version
sudo cat /opt/aurora/DEPLOYED
sudo -u postgres psql -X -h /var/run/postgresql -p 5432 -d aurora -Atc 'SELECT max(version) FROM aurora_versions'
sudo systemctl list-timers --all 'aurora*' --no-pager
.venv/bin/python -m pip check
make check-update TARGET="$candidate"
make upgrade-plan TARGET="$candidate"
~~~

Expect an existing managed 0.6.0 / schema 13 or 0.5.1 / schema 12, and a proposed 0.6.1 / schema 13. See [development prerequisites](README.md#offline-development) if the checkout lacks a development venv. The plan tests the candidate in disposable PostgreSQL without deployment.

## 2. Back up and upgrade the managed core

If the optional builder exists, send **/builder stop** privately first. Check /assignments, wait for cancellation and leave execution disabled in the existing configuration. Stop installed optional units only.

~~~bash
if test -e /etc/systemd/system/aurora-engineering.socket; then
  sudo systemctl disable --now aurora-commission.timer
  sudo systemctl stop aurora-commission.service
  sudo systemctl disable --now aurora-engineering.socket
  sudo systemctl list-units 'aurora-engineering@*.service' --state=active
fi
sudo -u postgres env RETENTION_DAYS=9999 /opt/aurora/scripts/backup.sh
sudo find /var/backups/aurora -maxdepth 1 -name 'aurora-*.dump' -type f | sort | tail -1
~~~

Require no active instances. Verify freshness and [rehearse recovery](docs/BACKUP_AND_RECOVERY.md). Keep a protected off-host copy. Drain pending responses. The upgrade takes a further backup and snapshots code. Enter TEST and the first twelve candidate characters only after review.

~~~bash
test "$(git rev-parse HEAD)" = "$candidate" && make upgrade TARGET="$candidate"
make version
make health
sudo -u aurora make -s -C /opt/aurora polling-status
sudo systemctl is-active aurora.service
~~~

Check /version, /today and /builder in private Telegram. The upgrade preserves configuration and schema 13. A schema 12 host receives the additive Day 6 migration. Core upgrade never installs the optional builder. Missing authentication mode now blocks execution even if older switches are true.

### Fresh installation only

Skip this section on an existing host. On a clean supported Ubuntu server use the [Ubuntu guide](docs/UBUNTU_SERVER_SETUP.md) and the same reviewed SHA. Configure your own Telegram user ID and token privately in the editor. Leave builder and AI spending off. Never bind an existing database again.

~~~bash
git clone --branch feature/aurora-day-six https://github.com/leasks/daily-habits.git ~/aurora-source
cd ~/aurora-source
git switch --detach 8e6f4c09905589fad558918f2882ac5a04065d1d
scripts/setup_ubuntu.sh --dry-run
scripts/deploy.sh --dry-run
sudo scripts/setup_ubuntu.sh
pg_lsclusters
sudo scripts/deploy.sh
sudoedit /etc/aurora/aurora.env
sudo scripts/bind.sh
sudo make doctor
sudo scripts/install_systemd.sh
sudo systemctl enable --now aurora.service aurora-jobs.timer aurora-backup.timer
sudo systemctl status aurora.service --no-pager
~~~

## 3. Install the optional CLI and dedicated identity

Use the ordinary reviewed checkout, not /opt/aurora. Check x86_64 or aarch64, Python 3.11+, systemd, nested user namespaces and headroom for the application and PostgreSQL. Prefer 8 GB RAM and at least 2 GB free plus retained results.

~~~bash
cd ~/aurora-source
make builder-install-plan
uname -m
/usr/bin/python3 --version
free -h
df -h /opt /var
command -v git curl bwrap systemd-run
~~~

If missing, review the proposed packages before accepting `sudo apt-get install --no-install-recommends git curl bubblewrap`. Keep the optional services stopped. The installer downloads as your user, checks the pinned official package digest, creates aurora-builder with a private group and no login shell and installs the inactive units. No API credential or Node installation is needed.

~~~bash
if test -f /etc/aurora-builder/.managed; then
  make builder-upgrade
else
  make builder-install
fi
id aurora-builder
sudo stat -c '%U:%G %a %n' /opt/aurora-builder /var/lib/aurora-builder/{codex-home,results}
sudo systemd-analyze verify /etc/systemd/system/aurora-commission.{service,timer} /etc/systemd/system/aurora-engineering.{socket,@.service}
make builder-version
make builder-check-update
make builder-doctor
make builder-verify
~~~

Require root-owned runtime, private aurora-builder directories at 700, no additional groups, Codex 0.180.0 and matching 0.6.1 modules. Missing login before sign-in is expected. Require both isolation probes to pass. If namespace policy, AppArmor or systemd blocks them, leave execution off. Do not grant extra privileges. [Installation details](docs/CODEX_CLI_INSTALLATION.md) explain the pin and checks.

## 4. Choose ChatGPT and complete headless login

Check for an old API override. Only file paths are displayed. Inspect any overrides privately and follow [mode switching](docs/BUILDER_AUTHENTICATION.md) to remove a paid credential drop-in from the active configuration. An unused key file alone never selects the paid route.

~~~bash
sudo systemctl show aurora-engineering@check.service -p FragmentPath -p DropInPaths
sudoedit /etc/aurora/aurora.env
~~~

Edit existing entries in place. Keep unrelated settings intact. Use one entry per key.

~~~dotenv
BUILDER_ENABLED=true
BUILDER_EXECUTION_ENABLED=false
BUILDER_AUTH_MODE=chatgpt
BUILDER_ALLOW_API_FALLBACK=false
BUILDER_SCHEDULED_ENABLED=false
BUILDER_MAX_CONCURRENT=1
BUILDER_MAX_JOBS_PER_NIGHT=1
BUILDER_MONTHLY_JOBS=10
BUILDER_MAX_RUNTIME_MINUTES=30
BUILDER_WINDOW_START=00:00
BUILDER_WINDOW_END=05:00
~~~

~~~bash
sudo systemctl restart aurora.service
make builder-status
make builder-auth-status
~~~

Expect ChatGPT configured, execution false, no API fallback and no scheduled approvals. Missing credentials returns a failing exit before first login. If already authenticated as intended, skip login. An unexpected method or insecure file is a stop condition. No shell tracing, recording, shared terminal or screenshots.

~~~bash
make builder-login
~~~

This starts official `codex login --device-auth` under aurora-builder. Open the displayed official link on a trusted device and enter the one-time code there. Confirm your intended account and workspace. Device authentication may need enabling first. Never send a code or token to Aurora. Do not run as root or copy a login from your laptop.

~~~bash
make builder-auth-status
make builder-status
make builder-verify
~~~

Require the exact ChatGPT method recognised via `codex login status`, private storage and passing isolation. This is a local check. The CLI manages refresh. If reauthentication becomes necessary, stop work, log out explicitly and repeat this section.

## 5. Owner-only synthetic subscription acceptance

**This step makes a real request and can consume allowance or credits.** It was not run in development. Check plan terms, sharing, extra usage settings and API billing first. Keep the socket and timer stopped. Use a ChatGPT Codex model ID available to your account with structured output. This test is separate from assignment caps and has a two-minute runner deadline.

~~~bash
read -rp 'Eligible Codex model ID: ' model
read -rp 'Type CONFIRM-SUBSCRIPTION to authorise a real synthetic run: ' consent
if test "$consent" = CONFIRM-SUBSCRIPTION; then
  make builder-smoke MODEL="$model" CONFIRM="$consent"
fi
~~~

The transient unit uses the reviewed service restrictions without an API credential. It checks the CLI, login method, environment, hidden synthetic identity marker, blocked child writes and sockets, then asks for a small fix in a disposable synthetic planner. The trusted client sees data only. Aurora verifies the patch, requires exactly planner.py and runs a disconnected unittest. Expect complete, tests passed, one changed file, elapsed seconds and tokens when returned. The temporary artifacts are discarded. No remote, publication or deployment is involved.

Compare account usage, credits and API dashboards again, allowing for posting delays. Local routing evidence alone cannot prove how the provider charged the turn. If anything is unclear, keep execution disabled. No automatic retry. A successful test still leaves future token refresh and overnight reliability to monitor.

## 6. Register the first project

Use this restricted synthetic investigation first. The following creates only temporary candidates. Keep the same verified model ID. Evaluate a real project separately using [project registration](docs/PROJECT_REGISTRY.md).

~~~bash
cd ~/aurora-source
umask 077
example=$(mktemp -d)
/usr/bin/python3 - "$example" "$model" <<'PY'
import json, sys
from pathlib import Path
from app.builder_demo import project
from app.builder_policy import validate
root = Path(sys.argv[1])
entry = validate({**project(root), "model": sys.argv[2], "profile": "inspect",
                  "files": ["planner.py", "test_planner.py"], "write": [],
                  "types": ["INVESTIGATION"]})
(root / "projects.json").write_text(json.dumps([entry], indent=2))
PY
git clone --bare --no-local "$example/planner.git" "$example/mirror.git"
git --git-dir="$example/mirror.git" remote remove origin
git --git-dir="$example/mirror.git" rev-parse refs/heads/main
cat "$example/projects.json"
cat "$example/planner.git"/{planner,test_planner}.py
~~~

Verify the SHA and all file contents. Install only into an empty first registry with no planner mirror. If either exists, preserve it and follow the registry guide.

~~~bash
mirror=/opt/aurora-builder/sources/planner.git
test "$(cat /etc/aurora-builder/projects.json)" = '[]' &&
sudo test ! -e "$mirror" &&
sudo cp -R "$example/mirror.git" "$mirror" &&
sudo chown -R root:aurora-builder "$mirror" &&
sudo chmod -R u=rwX,g=rX,o= "$mirror" &&
sudo install -m644 -o root -g root "$example/projects.json" /etc/aurora-builder/projects.json
sudo -u aurora-builder git -c safe.directory="$mirror" --git-dir="$mirror" rev-parse refs/heads/main
make builder-doctor
~~~

## 7. Approve and run one investigation under supervision

After all checks, set only BUILDER_EXECUTION_ENABLED=true and retain BUILDER_SCHEDULED_ENABLED=false. Activate just the socket.

~~~bash
sudoedit /etc/aurora/aurora.env
sudo systemctl restart aurora.service
sudo systemctl start aurora-engineering.socket
make builder-status
~~~

In private Telegram review /builder, /builder projects and /assignments. Send /builder resume if paused and there are no unintended pending approvals. Then send

~~~text
/commission planner INVESTIGATION Explain why missing replies are not reported and suggest one test. No changes.
~~~

Tap **Run once**, review the approved sources, base, billing, model, duration, supervised launch and 15-minute start window. Tap **Approve once** only if correct. Use the returned ID. Keep SSH connected.

~~~bash
read -rp 'Approved assignment ID: ' job
make builder-run-approved JOB="$job"
make builder-status
~~~

The command cannot run a different queued job or bypass a missing approval, holiday, cap or expiry. The timer cannot start supervised assignments.

## 8. Review and check usage

Use /assignments, /builder view 1 with the actual ID, /builder usage and /builder failed. Review the report as untrusted text. For revision 1 use the following, changing the revision when needed.

~~~bash
revision=1
if [[ "$job" =~ ^[1-9][0-9]{0,17}$ && "$revision" =~ ^[1-9][0-9]*$ ]]; then
  result="/var/lib/aurora-builder/results/$job-v$revision"
  sudo -u aurora-builder /usr/bin/python3 -I -m json.tool "$result/result.json"
  sudo -u aurora-builder /usr/bin/sed -n '1,160l' "$result/changes.patch"
fi
make builder-status
~~~

This investigation should have an empty patch and tests marked not run. Accept, reject or request revision privately. Never execute output or copy it straight into production. [Manual publication](docs/BUILDER_OPERATIONS.md) requires a separate owner decision. The ledger groups started jobs by authentication, model and outcome. Missing tokens and charges remain unknown.

## 9. Optional first overnight job

Only after confirming the supervised result, billing, model access and permitted unattended use, revoke existing approvals with /builder stop. Set BUILDER_SCHEDULED_ENABLED=true in the editor. Both other switches must be true. Leave chatgpt and no fallback unchanged.

~~~bash
sudoedit /etc/aurora/aurora.env
sudo systemctl restart aurora.service
make builder-status
sudo systemctl enable --now aurora-engineering.socket aurora-commission.timer
sudo systemctl list-timers --all aurora-commission.timer
~~~

Check /builder, resume with /builder resume and create a **new** investigation. Choose **Schedule tonight**, review the London window and approve once. The timer checks every minute. A scheduled Run once can also start automatically. The default midnight boundary resets the one-attempt nightly cap. Use a later date if the cap is already spent. Review /builder overnight, /builder usage and the protected result the next morning. A failed job needs a new revision. Resolve any pause before reapproval. See [overnight rules](docs/OVERNIGHT_WORK.md).

## Disable, revoke and roll back

- /builder pause blocks new starts but retains approvals. /builder cancel 1 cancels the specified ID. /builder stop pauses, revokes pending runs and requests running cancellation.
- After /builder stop wait for active jobs to end. Disable automatic starts and set BUILDER_ENABLED=false, BUILDER_EXECUTION_ENABLED=false, BUILDER_SCHEDULED_ENABLED=false and BUILDER_AUTH_MODE=disabled. Keep fallback false.

~~~bash
sudo systemctl disable --now aurora-commission.timer
sudo systemctl stop aurora-commission.service
sudo systemctl disable --now aurora-engineering.socket
sudo systemctl list-units 'aurora-engineering@*.service' --state=active
sudoedit /etc/aurora/aurora.env
sudo systemctl restart aurora.service
make builder-status
~~~

For full local sign-out or reauthentication when idle

~~~bash
make builder-logout
make builder-auth-status
~~~

Expect missing credentials. Revoke sessions or applicable API keys separately at the provider. For rollback on a managed upgrade, first verify the previous pointer, version, trusted backup and unchanged requirements. Keep the new source driver. Type ROLLBACK only for the intended compatible snapshot.

~~~bash
cd ~/aurora-source
sudo cat /opt/aurora-releases/previous
make rollback
make version
make health
~~~

Code rollback preserves schema 13 and current data. Earlier code can ignore newer privacy or holiday controls. Keep the optional runtime stopped, especially on 0.6.0 which used a dedicated API key. The optional runtime and its authentication directory are outside the core snapshot. For its separate rollback follow [installation](docs/CODEX_CLI_INSTALLATION.md). On a fresh install without a previous snapshot use [recovery](docs/BACKUP_AND_RECOVERY.md).

## Engineering evidence

The Day 6 baseline passed 596 tests. The 0.6.1 candidate adds 28 offline tests. The remote Git upgrade dry run passed 624 tests and dependency checks with no sudo or service changes. Lint, unit-file checks, all ten offline demonstrations and previews, pinned Linux x64 staging and offline nested sandbox probes passed. See [research](docs/BUILDER_AUTH_REVIEW.md) for the upstream sources and inaccessible hosted guidance. The tests use synthetic data and mocked model output. No production access, account login, live API usage, deployment, publication of generated work or merge occurred.
