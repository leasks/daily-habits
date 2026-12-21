# Aurora 0.2.0 · Day 2 handover

**Review candidate, not deployed.** [PR #17](https://github.com/leasks/daily-habits/pull/17) targets feature/aurora-week-one. The [Day 2 branch](https://github.com/leasks/daily-habits/tree/feature/aurora-day-two) adds natural acknowledgements, conversational memory, editable priorities, grounded questions, investigation follow-ups and a Git upgrade path. No change to main, production, Aurora Ledger or email. Keep your working installation running during review.

## QUICK START FOR STEPHEN

Run each block separately in one private SSH session. Stop on a failed check, unexpected file, missing marker or unexplained difference. [Migrate to Git](docs/MIGRATE_TO_GIT.md) has the full steps, including key provisioning, backup checks and a private manual recovery snapshot.

### 1. Inspect the working server with sudo

```bash
sudo systemctl status aurora.service --no-pager
sudo systemctl list-timers --all 'aurora*' --no-pager
sudo test -f /etc/aurora/.managed && sudo test -s /etc/aurora/.database && echo 'Markers present'
sudo stat -c '%U:%G %a %n' /etc/aurora/aurora.env
sudo -u postgres psql -X -h /var/run/postgresql -p 5432 -d aurora -c 'SELECT max(version) FROM aurora_versions' -c "SELECT count(*), count(*) FILTER (WHERE source_type='calendar') FROM activities"
```

Expect the active worker, your existing timers, both markers, root:aurora 640 and schema 7. Keep a private note of both counts. Never print the environment file.

### 2. One-time Git setup as your login user

Use a read-only repository deploy key. If you do not have one at ~/.ssh/aurora_readonly, complete [step 2 of the transition](docs/MIGRATE_TO_GIT.md#2-configure-ordinary-user-git-access-once) through key registration first. Verify GitHub’s SSH fingerprint. Never clone over an existing directory.

```bash
export GIT_SSH_COMMAND="ssh -i $HOME/.ssh/aurora_readonly -o IdentitiesOnly=yes"
git ls-remote git@github.com:leasks/daily-habits.git refs/heads/feature/aurora-week-one refs/heads/feature/aurora-day-two
git clone --branch feature/aurora-day-two git@github.com:leasks/daily-habits.git "$HOME/aurora-source"
cd "$HOME/aurora-source"
git config core.sshCommand "$GIT_SSH_COMMAND"
unset GIT_SSH_COMMAND
git fetch origin
git status --short --branch
git log --oneline b9e8757..HEAD
git diff --stat b9e8757 HEAD
baseline=$(mktemp -d)
git archive b9e8757 app sql scripts systemd Makefile requirements.txt | tar -x -C "$baseline"
for path in app sql scripts systemd Makefile requirements.txt; do
  diff -qr --exclude=__pycache__ "$baseline/$path" "/opt/aurora/$path"
done
```

Compare the active files to Week 1 before accepting replacement. Investigate every difference. If the source differs, [preserve server fixes privately](docs/MIGRATE_TO_GIT.md#3-identify-any-server-only-fixes-as-the-ordinary-user) before proceeding. I could verify GitHub, but could not compare your live files from the cloud. Keep the existing environment, database and Telegram binding. Skip initial setup, deploy, binding and webhook removal.

### 3. Day 2 validation as your login user

Review the PR, especially scripts, Makefile, dependencies and SQL, before executing code. Health requests sudo internally for local diagnostics. The plan runs tests as your user without stopping services.

```bash
cd "$HOME/aurora-source"
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
make version
make health
make test
make conversation-demo
pin=$(git rev-parse HEAD)
make upgrade-plan TARGET="$pin"
```

The original installation can legitimately show a manual unknown commit. Verify the full proposed SHA against PR #17. Review the changed paths. Check that there is space for backups and snapshots. Verify one protected backup with sudo and wait for PASS.

```bash
sudo -u postgres env RETENTION_DAYS=9999 /opt/aurora/scripts/backup.sh
```

### 4. Install Day 2 as your login user

Allow a short maintenance window outside scheduled jobs. Keep SSH open. Type TEST to validate the selected release again. Enter the displayed 12-character SHA prefix only if it matches the reviewed commit. The driver calls sudo after approval.

```bash
cd "$HOME/aurora-source"
make upgrade TARGET="${pin:?Repeat the reviewed plan first}"
make version
make health
```

Expect 0.2.0, schema 8, your reviewed SHA, the worker session lock and previously active timers. Verify with sudo.

```bash
sudo systemctl status aurora.service --no-pager
sudo systemctl list-timers --all 'aurora*' --no-pager
sudo journalctl -u aurora.service -u aurora-calendar-sync.service -u aurora-jobs.service -n 50 --no-pager
sudo -u postgres psql -X -h /var/run/postgresql -p 5432 -d aurora -c 'SELECT max(version) FROM aurora_versions' -c "SELECT count(*), count(*) FILTER (WHERE source_type='calendar') FROM activities"
```

Compare counts allowing for new entries. Check the next calendar run and try /version, /status, /today and /week in the existing private Telegram chat. Configured means credentials or selections are present. It does not verify remote availability.

### 5. Routine future upgrades

```bash
cd ~/aurora-source
make check-update
make upgrade
make health
```

The current branch selects the remote target. Review the proposal each time. Prefer approved main commits or explicit release tags after review and merge. No tag has been published. See [Git deployment](docs/GIT_DEPLOYMENT.md) for commit pinning, updating the driver and compatibility limits.

### 6. Recovery

First check make version, make health and the logs. A failed install may already have recovered. For a completed release with a verified previous snapshot, follow [rollback](docs/ROLLBACK.md). As the ordinary user run the following and type ROLLBACK only after checking the intended snapshot.

```bash
cd ~/aurora-source
make rollback
make version
make health
```

Rollback restores compatible code, leaves schema 8 and retains new data. Never restore a stale dump over live records. An unexpected schema, missing pointer or interrupted file copy requires manual investigation.

## What changed and why

Week 1 had working polling, local PostgreSQL, calendar sync, AI access and capture according to your deployment report. The insert path acknowledged row numbers immediately. Later classification updated labels silently and explicit /coach used its own prompts. A working OpenAI key alone could never make “Saved #222” conversational.

Day 2 uses the saved observation to compose an immediate response. The private inbox and offset commit before processing. Owner-scoped subjects connect follow-ups to a record, opportunity or pending clarification. Most replies are deterministic. Narrow advice questions can use validated model choices, while explicit coaching produces free text. Slow provider work happens outside database transactions. Delayed labelling respects intervening edits. Long replies retain the Week 1 split-and-resume mechanism.

Migration 008 adds RLS-protected conversation_turns and knowledge, outbox reply references, opportunity investigation and scheduling fields and AI completion and retry metadata. It preserves the Week 1 tables, mapping and sync cursor. UTC storage and local-day scheduling continue. [Architecture](docs/ARCHITECTURE.md) and [decisions](docs/DECISIONS.md) describe the boundaries.

## Try it

The following examples use synthetic data. Run make conversation-demo for all 17 turns without writing production entries. Use genuine activities if trying this on Telegram.

- “Just spent 45 minutes walking the dog.” → “Logged a dog walk of 45 minutes under health and energy.” Follow immediately with “Actually it was only 30 minutes.” Confirm one updated entry in /today.
- Try /mode, /mode quiet, /mode chief and /mode balanced. “Just log things for the rest of today” expires at local midnight. Permanent choices survive restarts.
- “My main priority this week is getting Aurora working.” Check /priorities. Try /remember followed by a preference, /memory, then /forget with its number. Reply yes to remove that fact. Earlier logs and backups have independent retention.
- In balanced mode, with a fresh reporting topic, “Spent an hour preparing the weekly report.” can prompt a gathering versus writing question. “Gathering it. About 80%.” yields 48 and 12 minutes. Try “What would that involve?” and /opportunities. /dismiss reporting suppresses it and /revisit reporting brings it back. /delegate lists handover candidates. Approval never executes work.
- Implicit context lasts two hours. Telegram replies can target a specific turn for twelve hours. Use /correct with the activity number and duration for older or ambiguous edits. The morning briefing considers recorded gaps and overlaps. Evening distinguishes plans from confirmed work. Consecutive identical empty daily summaries are suppressed on the following day.

## Optional configuration and AI cost

No new settings are required. Existing settings remain in /etc/aurora/aurora.env. Only if changing them, use sudoedit and restart the worker.

```bash
sudoedit /etc/aurora/aurora.env
sudo systemctl restart aurora.service
```

| New key | Default | Purpose |
|---|---|---|
| PREFERRED_NAME | Stephen | Coaching context |
| RESPONSE_MODE | balanced | Initial mode until overridden |
| CONVERSATIONAL_MODEL | empty | Falls back to LLM_MODEL |
| CLASSIFICATION_MODEL | empty | Falls back to LLM_MODEL |
| CONTEXT_CHARS | 1800 | Bounded evidence for advice |
| RESPONSE_TOKENS | 4096 | Coaching and advice output ceiling |
| AI_TIMEOUT | 35 | HTTP timeout in seconds |
| MONTHLY_BUDGET | 0 | No additional monthly cap unless positive |

The existing LLM_MODEL default is gpt-4.1-mini. A key and positive DAILY_BUDGET enable paid requests. COACHING=true enables /coach and selected advice. Simple logs need no call. Context can increase input costs and advice can generate additional calls. Each attempt reserves at least REQUEST_RESERVE (default USD 0.05). A zero daily budget disables paid work. Prices are operator-supplied estimates. Use provider spending controls and [privacy guidance](docs/PRIVACY.md). /status reports UTC reservations, incomplete attempts, fallbacks, processing latency excluding network time and queue counts.

## Verification and Git record

- Verified the clean Week 1 branch and remote at b9e875756eb61b0adffb3b4fd0b9614fc58a1da3, including Telegram splitting 581fc72 and subscription diagnostics b9e8757. No outstanding local Week 1 fixes. The seven required application and deployment paths were present. Baseline 77 tests passed.
- Pushed feature/aurora-day-two to leasks/daily-habits and opened [PR #17](https://github.com/leasks/daily-habits/pull/17). Key commits include 32e9c43 (conversation), b70eaa5 (release planner), ffd1087 (AI and migration), c7ce379 (coaching isolation), 9b213a9 (retention), fc087a9 (guides), a98b5ab (coaching and digests) and 783f561 (schema guard). The handover follows the code commits. Use git rev-parse HEAD and git ls-remote origin refs/heads/feature/aurora-day-two to compare the full review tip.
- **137 tests passed** with disposable PostgreSQL, including 45 synthetic single-message evaluations, multi-turn recovery, corrections, provider failures, concurrency, backup and restore, schema 7 to 8 replay, local Git fetching and simulated deployment failures. make lint passed Ruff checks, formatting, bash syntax and ShellCheck. Both offline demos and user-mode systemd unit validation passed. Remote archive planning succeeded in the development environment without sudo.
- No production database, paid OpenAI calls, live Telegram delivery, personal calendars, Ubuntu boot or privileged host upgrade were exercised. Provider documentation was blocked by HTTP 403 in this environment. Responses API behaviour was tested with fixtures only. Optional make live-eval is a separately authorised, paid synthetic request with a local reservation limit. It was not run.
- Language coverage is rule-based. Unknown wording may need rephrasing. Topic matching and priority matches are indicative. Opportunity savings are hypothetical. Free-text coaching may err. A network failure after Telegram accepts a message can duplicate delivery. The release driver requires unchanged runtime dependencies, managed service templates and a compatible schema. File replacement is not power-loss atomic. [Operations](docs/OPERATIONS.md) covers additional diagnostics.
- Day 3 should start with server validation, a separate restore rehearsal and feedback on real interactions. Agree read-only Gmail scope, selective capture and retention before any integration. See [Day 3](docs/DAY_THREE.md), [roadmap](docs/ROADMAP.md) and [engineering memory](AGENTS.md).

### Follow-up patch · Activity IDs

The earlier 137-test run predates the sequence fix. The updated suite passes 139 tests. Repeated calendar imports, updates and duplicate message processing now check for an existing source before allocating an activity ID. Overlapping calendar writers are serialised. The regression fixture previously assigned 20 and 22 after three calendar records and repeated syncs. It now assigns 4 and 5. Existing IDs and the current sequence position stay intact. No extra migration is required. For an installed Day 2 server use the routine upgrade steps above on feature/aurora-day-two.
