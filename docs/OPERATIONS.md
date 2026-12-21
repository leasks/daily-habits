# Operating Aurora

Use [one-time migration](MIGRATE_TO_GIT.md), then [Git upgrades](GIT_DEPLOYMENT.md). Keep /etc/aurora/aurora.env owned by root:aurora with mode 0640. Use sudoedit and restart aurora.service for worker settings. Scheduled jobs read settings at next invocation. Never source the file into a shell.

## Routine checks

```bash
cd ~/aurora-source
make version
make health
```

Health uses sudo locally. It checks the marked database, server version, schema, owner binding, configuration and backup capacity. It reports queue size, latest dump filename, service and timer states, and checks the active Day 2 worker’s advisory lock. Confirm the expected timers yourself. A filename cannot establish recoverability. Use [backup and recovery](BACKUP_AND_RECOVERY.md) for a rehearsal.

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
