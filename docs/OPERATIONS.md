# Operating Aurora

For 0.11.0 use the [Day 11 guide](../DAY_ELEVEN_HANDOVER.md) and [Chief of Staff changes and limits](CHIEF_OF_STAFF.md). Earlier release instructions below remain historical.

Use [one-time migration](MIGRATE_TO_GIT.md), then [Git upgrades](GIT_DEPLOYMENT.md). Keep /etc/aurora/aurora.env owned by root:aurora with mode 0640. Use sudoedit and restart aurora.service for worker settings. Scheduled jobs read settings at next invocation. Never source the file into a shell.

## Routine checks

```bash
cd ~/aurora-source
make version
make health
```

Health uses sudo locally. It checks the marked database, server version, schema, owner binding, configuration and backup capacity. It reports queue size, latest dump filename, service and timer states, and checks the active worker’s advisory lock. Confirm the expected timers yourself. A filename cannot establish recoverability. Use [backup and recovery](BACKUP_AND_RECOVERY.md) for a rehearsal.

```bash
sudo systemctl list-timers --all 'aurora*'
sudo journalctl -u aurora.service -u aurora-jobs.service -u aurora-calendar-sync.service -u aurora-backup.service -n 60 --no-pager
```

Use /status privately for AI reservations, processing metrics and queue state. A growing queue can mean unavailable credentials, exhausted budget or provider failures. Check the log error class before retrying. An active service says nothing about remote API availability. The next timed calendar import should report counts. Previously each calendar insert attempt could consume an activity ID even on conflict. Repeat imports now update existing occurrences in place. New calendar occurrences and explicit cancellation records still share the activity sequence with manual logs. PostgreSQL bigserial is a 64-bit identifier. Rollbacks and crashes can leave gaps. Never reset or renumber IDs. Check source counts to measure actual records.

## Optional external diagnostics

Only with operator approval, these commands make live requests. The calendar command can display private calendar names.
```bash
cd /opt/aurora
sudo -u aurora .venv/bin/python -m app.cli telegram-status
sudo -u aurora .venv/bin/python -m app.cli calendar-status
```

Do not launch a second worker. Avoid sharing logs, feeds or configuration. Review [privacy](PRIVACY.md), [calendar selection](CALENDAR_SETUP.md) and [rollback](ROLLBACK.md).

## Optional Day 3 checks

From the checkout run make passive-capture-demo and make workday-preview offline. Health reports local switches, SDK presence and selected count without contacting Mailopoly. The installed commands below contact Mailopoly when configured. Review [operator gates](MAILOPOLY.md) first. Only run accounts in a private session.

```bash
sudo -u aurora make -C /opt/aurora email-status
sudo -u aurora make -C /opt/aurora email-accounts
sudo -u aurora make -C /opt/aurora email-preview
sudo -u aurora make -C /opt/aurora email-sync
sudo journalctl -u aurora-jobs.service -n 30 --no-pager
```

With addresses selected, email-status checks two example pages against the discovered input schema locally. It lists mailbox health counts without running a message search. Keep search verification false until the independent read-state test passes.

The existing jobs timer handles workday prompts and optional sync. Preview reports counts and writes no progress. Manual sync bypasses the schedule and retry delay. A tick logs counts or failure class only. Investigate incomplete counts, stale /emailstatus, repeated failures or a missing SDK before trusting any summary. The usual calendar and backup timers are unchanged.

## Day 4 diagnostics

Use sudo -u aurora make -C /opt/aurora intelligence PERIOD=today for local route, usage and delivery counts. See [interpretation](INTELLIGENCE.md). Run sudo -u aurora make -C /opt/aurora email-verify for local configuration only. Follow the [staged operator guide](MAILOPOLY.md) before any discovery or search. The verifier never persists a search approval.

## Telegram polling from 0.5.1

Run `sudo -u aurora make -s -C /opt/aurora polling-status` for a read-only worker snapshot. It also appears in make health and /status. Compare the latest state with the whole session and check snapshot age. See [categories, latency and the controlled comparison](TELEGRAM_TROUBLESHOOTING.md).

The optional TELEGRAM_POLL_TIMEOUT defaults to 25 seconds (1–50), TELEGRAM_POLL_READ_TIMEOUT to 40 (6–180, at least five above the poll) and TELEGRAM_POLL_CONNECT_TIMEOUT to 40 (1–120). Pool and write retain 40 seconds. TELEGRAM_POLL_KEEPALIVE defaults to true. False disables idle connections for getUpdates only. TELEGRAM_POLL_DIAGNOSTICS defaults to true. False suppresses per-message and AI informational timings and loop monitoring. Safe failure, recovery, aggregate status and delivery errors remain available. Configuration changes require a worker restart.
