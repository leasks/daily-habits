QUICK START FOR STEPHEN
=======================

**Aurora 0.5.0 · schema 12 · review candidate.** Nothing has been installed on the Mac mini. Start in a private SSH session on Ubuntu. Run each block separately in the same Bash shell and stop on an unexpected result. The first check is read-only.

```bash
cd ~/aurora-source && make version
```

Read the deployed marker separately from the source version. If this checkout is missing, inspect the installation below before following the [one-time Git transition](docs/MIGRATE_TO_GIT.md). Do not initialise or rebind an existing database.

### 1. Inspect the host and the baseline

Administrator checks only. The managed installation should have both identity markers, its usual worker and timers, and a private configuration owned by root:aurora with mode 640.

```bash
sudo cat /opt/aurora/DEPLOYED
sudo test -f /etc/aurora/.managed && sudo test -s /etc/aurora/.database && echo 'Markers present'
sudo stat -c '%U:%G %a %n' /etc/aurora/aurora.env
sudo -u postgres psql -X -h /var/run/postgresql -p 5432 -d aurora -Atc 'SELECT max(version) FROM aurora_versions'
sudo systemctl status aurora.service --no-pager
sudo systemctl list-timers --all 'aurora*' --no-pager
```

Day 4.1, 4.2 and 4.3 all use schema 11. The Day 5 driver accepts managed schemas 8–12 with identical required dependencies. For 8–10, review the [Day 3](DAY_THREE_HANDOVER.md), [Day 4](DAY_FOUR_HANDOVER.md) and [Day 4.1](DAY_FOUR_ONE_HANDOVER.md) changes and rehearse the complete sequence in staging. A Week 1 installation on schema 7 needs the Day 2 transition first. A new host uses [Ubuntu setup](docs/UBUNTU_SERVER_SETUP.md). Do not bypass identity, dependency or schema failures.

### 2. Fetch and inspect the candidate as your login user

[PR #21](https://github.com/leasks/daily-habits/pull/21) proposes feature/aurora-day-five against feature/aurora-day-four. The base is 16895710843feace10e4cbe89e7e47f4c9914484. It includes Day 4.1 at 8afc4f7 and two later Mailopoly fixes. Main was still Day 2 during development. The reviewed remote release commit is **bfa2770d3202adbb0de9468f91acd544d942d385**. This handover follows it. Verify any later commits before using them. The commands deliberately detach at the inspected SHA to keep local branches unchanged.

```bash
cd ~/aurora-source
git status --short --branch
git fetch origin refs/heads/feature/aurora-day-four:refs/remotes/origin/feature/aurora-day-four refs/heads/feature/aurora-day-five:refs/remotes/origin/feature/aurora-day-five
base=16895710843feace10e4cbe89e7e47f4c9914484
reviewed=bfa2770d3202adbb0de9468f91acd544d942d385
candidate=$(git rev-parse origin/feature/aurora-day-five)
git show "$base:app/version.py"
git merge-base --is-ancestor 8afc4f7 "$base" && git merge-base --is-ancestor "$base" "$reviewed" && git merge-base --is-ancestor "$reviewed" "$candidate" && echo 'Verified ancestry'
git log --oneline "$base..$candidate"
git diff --stat "$base" "$candidate"
git diff "$reviewed" "$candidate"
git diff "$base" "$candidate" -- scripts sql app systemd Makefile requirements.txt
```

Expect verified ancestry, a clean working tree, and only the handover after the reviewed release. Preserve any local work. Continue only after reviewing trusted code. If the base branch has since disappeared, verify the pinned ancestor in the fetched Day 5 history before proceeding.

```bash
test -z "$(git status --porcelain)" && git switch --detach "$candidate"
git rev-parse HEAD
cat app/version.py
test -x .venv/bin/python || python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pip check
make proactive-demo
make intelligence-demo
make telegram-menu-preview
make check-update TARGET="$candidate"
make upgrade-plan TARGET="$candidate"
```

Expect 0.5.0, schema 12 and a successful dry run. This uses the development venv and disposable PostgreSQL, with no production changes. See [developer prerequisites](README.md#offline-development) for missing binaries. The optional mocked SDK tests also use `.venv/bin/python -m pip install -r requirements-mailopoly.txt` in this checkout. Mailopoly is unnecessary for the application or the simulation. Compare the [week transcript](docs/PROACTIVE_WEEK.md). Monday consolidates two deadlines, suppresses the next extra interruption to reserve the final slot, and moves a project into Tuesday. Saturday has no additional intervention.

### 3. Verify a trusted backup before deployment

Use the managed backup command with extended retention. Inspect the selected archive path. Keep a separately verified off-machine copy. Use native PostgreSQL binaries at least as new as the server. The restore utility creates a disposable cluster as the ordinary user. Only pass an archive you trust. Its contents can execute code.

```bash
sudo -u postgres env RETENTION_DAYS=9999 /opt/aurora/scripts/backup.sh
sudo ls -lt /var/backups/aurora
latest=$(sudo find /var/backups/aurora -maxdepth 1 -type f -name 'aurora-*.dump' | sort | tail -1)
printf '%s\n' "$latest"
```

```bash
umask 077
rehearsal=$(mktemp -d)
test -n "$latest" && sudo cat "$latest" > "$rehearsal/backup.dump"
scripts/restore.sh --trust-dump "$rehearsal/backup.dump"
```

Require PASS and plausible historical counts. A pre-upgrade backup will have empty new tables. Protect the temporary copy and dispose of it after verification. [Backup and recovery](docs/BACKUP_AND_RECOVERY.md) covers replacement machines. Make sure the normal timers, worker state, configuration and database identity are recorded privately. Drain pending replies before changing versions.

### 4. Upgrade only when ready

This is the first deployment step. Run as the ordinary user. The driver requests sudo internally. Review the SHA, type TEST, wait for tests, then type the requested twelve characters only if they match. It backs up again, takes a code snapshot, preserves active service states, applies additive migrations, reuses the live venv and checks health. Do not run setup, deploy, menu installation or webhook removal.

```bash
cd ~/aurora-source
test "$(git rev-parse HEAD)" = "$candidate" && make upgrade TARGET="$candidate"
make version
make health
```

Confirm the deployed SHA, schema 12, the original timer states and exactly one worker session lock. Health expects a running worker. If a step fails, inspect the resulting state before retrying.

```bash
sudo systemctl list-timers --all 'aurora*' --no-pager
sudo journalctl -u aurora.service -u aurora-jobs.service -u aurora-calendar-sync.service -u aurora-backup.service -n 50 --no-pager
sudo -u aurora make -C /opt/aurora intelligence PERIOD=today
sudo -u aurora make -C /opt/aurora email-verify STAGE=local
sudo -u aurora make -C /opt/aurora preview MODE=morning
sudo -u aurora make -C /opt/aurora preview MODE=evening
```

Previews can display private records. They do not send messages or request synthesis. Look for successful calendar timer runs and compare a known event with the private Telegram calendar. For a deliberate live, read-only iCloud discovery check, use `sudo -u aurora make -C /opt/aurora calendar-status`. It may display private calendar names. No employer connection is needed. Email disabled is a healthy state. Leave scheduled mail off unless separately approved under [Mailopoly setup](docs/MAILOPOLY.md).

### 5. Choose how much initiative to allow

These are recommendations for initial acceptance, independent of the actual deployed values. Keep lower limits, working model IDs, verified prices and existing privacy choices. The upgrade does not edit your environment. Telegram choices override corresponding mode defaults.

| Control | Suggested starting point |
|---|---|
| Proactive mode | BRIEFINGS_ONLY, with a local check every 15 minutes. No additional notifications. |
| Briefings | 06:45 and 20:30 London time, Sunday review 18:00. Optional Workday prompt at 17:30. |
| Working hours | Monday–Friday 09:00–17:00 unavailable for personal suggestions. Enter holidays in WORKDAY_EXCLUDE. |
| Notifications | At most four scheduled jobs daily, or your lower current limit. Quiet from 21:30 to 06:30. Extra alert cooldown three hours. |
| AI | Local for initial checks, then SMART only after consent and price checks. Keep proactive AI at zero. Preserve your daily and monthly ceilings. |

Optional administrator edits use the existing file. Edit selected lines in place. Never replace credentials with sample values.

```bash
sudoedit /etc/aurora/aurora.env
```

```dotenv
PROACTIVE_MODE=briefings_only
PROACTIVE_INTERVAL_MINUTES=15
PROACTIVE_COOLDOWN_MINUTES=180
PROACTIVE_DAILY_CAP=0
MORNING=06:45
EVENING=20:30
WORKDAY_START=09:00
WORKDAY_END=17:00
WORKDAY_DAYS=0,1,2,3,4
DAILY_NOTIFICATION_LIMIT=4
QUIET_START=21:30
QUIET_END=06:30
```

After edits, restart the previously active worker and verify health. Jobs read settings on their next run.

```bash
sudo systemctl restart aurora.service
make health
```

### 6. Owner acceptance in private Telegram

1. Send /version, /status, /menu, /ai and /intelligence today. Check your usual identity, style and AI permissions. Try /today and /timeline. No command registration is required.
2. Send /proactive briefings_only. Check /calendar and “Do I have any clashes tomorrow?”. Confirm that the calendar shows plans only. Ask “Find me an hour to work on Aurora” and check the suggested time against actual commitments.
3. Use a genuine outcome in “My main priority today is Aurora”. Review **Today's plan**, then **Accept plan**. Adjust with “Replace that with football planning” if appropriate. Use /plan partial 1 or “I finished the first one” only when accurate.
4. Open /attention, /prepare and /commitments. Check that an undated promise is not overdue. Acknowledge a relevant item, or leave an empty queue alone. Reopen the queue after correcting a deadline. Try **Remind later** or **Not relevant** on a suitable event.
5. For a real decision, say “I've decided to focus on Aurora for the next month”. Confirm **Save decision** or cancel. Say “Remind me to revisit this in a month”. Check /decisions, /review and **Tomorrow's plan**. Acceptance stays internal.
6. When comfortable, /proactive balanced permits selective exact-deadline alerts. /proactive proactive also considers near-term clashes. Use /proactive briefings_only to stop extra messages or /proactive off to disable added background behaviour. Original briefings and requested reminders remain. Set individual schedules to off or DAILY_NOTIFICATION_LIMIT=0 to stop scheduled sends. /ai local and VOICE_ENABLED=false separately control external processing.

### 7. Recover the prior application if needed

A failed plan alone needs no rollback. An unsuccessful installation might already have restored the previous files. Check the marker, pointer, service status and logs first.

```bash
cd ~/aurora-source
make version
sudo cat /opt/aurora-releases/previous
sudo ls -la /opt/aurora-releases
sudo journalctl -u aurora.service -n 40 --no-pager
```

For a completed upgrade, verify the previous snapshot is the one wanted. Set /proactive off and /ai local. Drain pending interactions. Before returning to older permission handling, record previous settings securely and use sudoedit to set DAILY_BUDGET=0, COACHING=false, BRIEFING_AI_ENABLED=false, VOICE_ENABLED=false, MAILOPOLY_ENABLED=false and MAILOPOLY_SCHEDULED=false. Restart the active worker after edits. Use the Day 5 source driver, review the displayed version and type ROLLBACK only for the intended recovery.

```bash
sudoedit /etc/aurora/aurora.env
sudo systemctl restart aurora.service
make rollback
make version
make health
```

Code rollback leaves schema 12 and the data intact. Older code cannot interpret new keyboards, journal entries, corrected deadlines or Day 5 commitment edits. Avoid /undo against those edits on older code. Restore reviewed settings only after checking the earlier privacy behaviour. Keep the Day 5 checkout available. Never overwrite current data with the pre-upgrade dump. See [rollback](docs/ROLLBACK.md) for interrupted installation.

## Engineering handover

**Implemented.** The attention queue, deadline precision, read-only calendar capacity and preparation, private daily outcomes and reviewable decisions share the existing owner transaction, minute tick and outbox. New tables have forced owner RLS. The migration is additive and registered in restore checks. No new daemon, required package, AI model, mailbox or increased notification budget. The [audit](docs/DAY_FIVE_AUDIT.md) and [user guide](docs/USER_GUIDE.md) describe the behaviour and controls.

**Verification.** Development used Python 3.12.14 and disposable PostgreSQL 16.2 with the optional MCP SDK. The fetched baseline passed 464 tests. The completed suite passed **505 tests**. The unprivileged upgrade planner fetched remote bfa2770, passed the same 505 tests in 38.97 seconds and verified the managed manifest without sudo. Ruff checks and formatting, Bash syntax, ShellCheck, pip check and user-mode systemd verification passed. All five earlier demos, two previews, proactive-demo and simulate-week succeeded. Both week commands produced identical output. The [transcript](docs/PROACTIVE_WEEK.md) includes a 25-minute estimated net improvement from five synthetic reporting observations. It establishes no actual saving for Stephen. The tests include a populated backup restore and data-only transfer. An additional smoke run switched from real 0.4.1 code to 0.5.0, back to 0.4.1 on schema 12 for a read and write, and forward again.

**AI and cost.** The mocked comparison delivered seven generated responses across 29 turns. The rates and usage were synthetic. No live evaluation was run. The default incremental proactive model cost is USD 0. Regular scheduled synthesis remains separately optional. A positive proactive cap can permit a single extra synthesis for multiple eligible promises within the shared budgets. The [official SDK review](docs/AI_CONFIGURATION.md) found announced shutdowns for the example text and transcription IDs on 14 January and 26 February 2027 respectively. Check actual availability, strict response support and pricing before a paid evaluation. Public documentation and pricing pages returned HTTP 403 here. The separate make intelligence-live-eval uses synthetic data and asks for a ceiling, rates and LIVE confirmation. Use only a restricted test project.

**Limits and next steps.** The development computer had no managed /opt/aurora. Privileged deployment, real timers, Telegram delivery, calendar completeness, Mailopoly scope and unread state, pricing, latency and real model quality remain unverified. A stale scheduled batch can be dropped. A Telegram timeout can repeat a displayed reply. Natural language and protected-time matching are rule-based. Preparation is selective, calendar cancellation needs evidence, and the system cannot infer employer meetings, travel or genuine free time. Decision links are descriptive. There is no automatic external execution. [Day 6](docs/DAY_SIX.md) prioritises feedback, provider validation, stronger evidence links and a staging rehearsal.
