QUICK START FOR STEPHEN
=======================

**Aurora 0.5.1 · Telegram polling · schema 12.** The production cause remains open. This release separates polling from outbound traffic, fixes a scheduling gap and captures the next failure safely. No change has been made to your Mac mini. Use a private Ubuntu SSH session. Run these blocks separately in one Bash shell and stop on errors.

### 1–3. Check the installed release, fetch and review

```bash
cd ~/aurora-source
git status --short --branch
sudo cat /opt/aurora/DEPLOYED
sudo systemctl is-active aurora.service
sudo systemctl list-timers --all 'aurora*' --no-pager
sudo -u postgres psql -X -h /var/run/postgresql -p 5432 -d aurora -Atc 'SELECT max(version) FROM aurora_versions'
git fetch origin refs/heads/feature/aurora-day-five:refs/remotes/origin/feature/aurora-day-five
base=16dfcdeb2ec79713e0600ecaa8253c2fa94ae545
candidate=fd93ec2861058521456e7935d3cc0f84177c4fe5
git merge-base --is-ancestor "$base" "$candidate" && git merge-base --is-ancestor "$candidate" origin/feature/aurora-day-five && echo 'Verified ancestry'
git log --oneline "$base"..origin/feature/aurora-day-five
git diff --stat "$base" "$candidate"
git diff "$base" "$candidate" -- app scripts tests Makefile .env.example requirements.txt sql systemd
git diff --stat "$candidate" origin/feature/aurora-day-five
```

Expect the managed Day 5 deployment, schema 12, one active worker, a clean checkout and verified ancestry. The release SHA above pins the code. This handover follows it on [open PR #21](https://github.com/leasks/daily-habits/pull/21), targeting feature/aurora-day-four. If the installed SHA differs from the Day 5 tip, also review its diff to the candidate. Preserve local edits. Investigate unexpected changes before proceeding.

### 4. Run the unprivileged plan

```bash
test -z "$(git status --porcelain)" && git switch --detach "$candidate"
test "$(git rev-parse HEAD)" = "$candidate" && make version
.venv/bin/python -m pip check
make check-update TARGET="$candidate"
make upgrade-plan TARGET="$candidate"
```

Use the existing development venv. If missing, follow the offline prerequisites in README.md. Require 0.5.1, schema 12 and a successful dry run. The new source driver is necessary because the previous driver expects 0.5.0. Check a recent trusted backup, restore rehearsal and off-machine copy using [Day 5 step 3](DAY_FIVE_HANDOVER.md#3-verify-a-trusted-backup-before-deployment). Drain pending replies. Avoid a running scheduled job.

### 5–7. Upgrade when ready and check locally

```bash
cd ~/aurora-source
test "$(git rev-parse HEAD)" = "$candidate" && make upgrade TARGET="$candidate"
make version
make health
sudo systemctl list-timers --all 'aurora*' --no-pager
sudo -u aurora make -s -C /opt/aurora polling-status
sudo journalctl -u aurora.service --since '15 minutes ago' -o cat --no-pager |
  grep -E '^(WARNING|INFO):aurora:(Telegram |Worker |AI request|Reply deferred)'
```

Type TEST and then the first twelve SHA characters only after checking the prompts. The existing driver requests sudo, takes a backup and application snapshot, verifies the deployment and resumes previously active units. Do not run setup or register the bot again. Check the installed marker, worker lock and timers. STARTING is normal until a poll completes. A quiet grep can mean no failures or messages. The status command reads PostgreSQL only. Use /status privately when delivery works.

### 8. Baseline A with reuse enabled

Keep all current settings. The new default is true. Check with sudoedit and remember if the line was absent. If necessary set exactly one TELEGRAM_POLL_KEEPALIVE=true line. Do not copy the example environment over your file. Run the observation function from this shell. Each arm deliberately restarts the existing worker once to start fresh counters. During each 15-minute wait send the same few private /version probes, for example at minutes 2, 6 and 10. Avoid changing traffic or other settings.

```bash
sudoedit /etc/aurora/aurora.env
umask 077
observations=$(mktemp -d)
observe_aurora_polling() {
    date -u
    sudo systemctl restart aurora.service || return 1
    sudo systemctl is-active aurora.service || return 1
    sleep 900 || return 1
    sudo -u aurora make -s -C /opt/aurora polling-status > "$observations/$1.txt" || return 1
    cat "$observations/$1.txt"
}
observe_aurora_polling A
```

### 9–12. Disable only polling reuse, restart, observe B and compare

```bash
sudoedit /etc/aurora/aurora.env
```

Set exactly one line to `TELEGRAM_POLL_KEEPALIVE=false`. Save, then run the same function. It includes the restart. No second worker is needed.

```bash
observe_aurora_polling B
printf 'A then B in %s\n' "$observations"
cat "$observations/A.txt" "$observations/B.txt"
```

Require keepalive True for A and False for B. The session start must match the restart for each arm. Check actual snapshot times because writes are batched. Compare failures by category, successful attempts, percentage, mean request time, recoveries per minute and mean external receipt lag with sample count. A worker restart midway invalidates that arm. If B improves, repeat over longer comparable periods before drawing conclusions. A fresh connection changes DNS, TLS and routing opportunities too. If both fail, follow the category guidance below. Avoid drawing conclusions from a quiet window.

### 13. Restore the original configuration

```bash
sudoedit /etc/aurora/aurora.env
```

Restore the exact original line or remove the new line if originally absent. Save before restarting.

```bash
sudo systemctl restart aurora.service
sleep 30
sudo -u aurora make -s -C /opt/aurora polling-status
make health
```

### 14. Roll back the application only if needed

A plan does not change the installation. A failed upgrade may already have recovered the previous files. Verify that the pointer names your intended Day 5 snapshot. Restore your environment first and drain replies.

```bash
cd ~/aurora-source
make version
previous=$(sudo cat /opt/aurora-releases/previous)
printf '%s\n' "$previous"
sudo cat "/opt/aurora-releases/$previous/DEPLOYED"
```

Only if the previous release is the intended 0.5.0, use the 0.5.1 checkout and type ROLLBACK when prompted.

```bash
make rollback
make version
make health
sudo systemctl is-active aurora.service
```

The old worker resumes its original polling behaviour. The snapshot value is inert on 0.5.0. Schema 12, history and polling offsets remain in place. Never overwrite the current database with an older dump for a code rollback. See [rollback recovery](docs/ROLLBACK.md) for an interrupted installation.

## Engineering findings

The shared HTTPX client, 25-second Telegram long poll, scalar 40-second HTTPX phase limits, 1–60 second backoff and session lock 481053 were confirmed. An empty success resets backoff. Both simulated sequences produce the observed 66-second spacing. The alternating sequence reports elapsed 40, one intervening success and retry 1. A continuous six-second failure reaches retry 60 and reports zero successes. Neither sequence identifies the live cause. A stale socket, network or DNS fault, competitor, rate limit, API error or local stall remains possible.

The dedicated client keeps at most one idle polling socket, closes on cancellation and leaves outbound pooling alone. The worker yields during local backlogs and reports loop stalls. It validates responses before committing, honours retry_after, keeps the single-worker lock and preserves deduplication, sender checks and durable offsets. Diagnostics cover receipt, ingestion, processing, existing AI work, queue age, delivery and approximate end-to-end time. Session health uses one owner-scoped aggregate. No package, schema, timer, credential, model or budget change.

| Optional environment key | Default | Meaning |
|---|---|---|
| TELEGRAM_POLL_TIMEOUT | 25 | Telegram seconds, 1–50 |
| TELEGRAM_POLL_READ_TIMEOUT | 40 | Read inactivity, 6–180 seconds and at least five above the poll |
| TELEGRAM_POLL_CONNECT_TIMEOUT | 40 | Connection setup, 1–120 seconds. Retains the existing limit |
| TELEGRAM_POLL_KEEPALIVE | true | Allow reuse for polling only |
| TELEGRAM_POLL_DIAGNOSTICS | true | Message and AI timings plus loop monitoring. Failure, recovery and aggregate health remain on |

Illustrative journal extracts with selected fields follow.

```text
WARNING:aurora:Telegram polling failed category=read_timeout exception=ReadTimeout stage=request http_status=- telegram_code=- elapsed_seconds=40.00 attempt_seconds=40.01 telegram_timeout=25 http_read_timeout=40 http_connect_timeout=40 http_write_timeout=40 http_pool_timeout=40 consecutive_failures=1 retry_seconds=1 since_success_seconds=40.01 successful_polls_since_failure=1 keepalive=true
INFO:aurora:Telegram polling recovered failures=1 interruption_seconds=66.01 recovered_at=2026-12-23T09:17:48+00:00 previous_failure=read_timeout
```

Read timeouts warrant the A/B test. Connect failures warrant DNS, TLS and route checks. Write and protocol errors suggest peer or path investigation. Pool timeouts suggest local contention. Check 400 request fields, 401/403 access, 409 other pollers or webhook, 429 server wait and 5xx service availability. Invalid JSON, missing fields and invalid responses warrant API or intermediary checks. For local exceptions inspect the stage, loop delays and database health. The [full category table and timing guide](docs/TELEGRAM_TROUBLESHOOTING.md) covers every category. The [investigation](docs/TELEGRAM_POLLING_INVESTIGATION.md) records sources and limits.

## Verification and remaining work

Baseline 505 tests passed. The hotfix passed 543 tests with disposable PostgreSQL, including 38 new checks. Loopback socket reuse reproduced a synthetic peer disconnect and recovered. Disabling reuse avoided that simulated failure. Ruff, formatting, shell checks, user-mode unit verification, pip check and the proactive demo passed. A temporary installation switched 0.5.0 → 0.5.1 → 0.5.0 → 0.5.1 with identical managed manifests at each step and mocked systemd commands. The fetched release passed the unprivileged upgrade plan and its test suite.

No privileged deployment, production A/B test, real bot call or paid AI request was made. Verify real Ubuntu service behaviour, failure categories and user-visible latency before declaring resolution.
