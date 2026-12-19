# Recovering Daily Habits

No Render calls are made by Aurora. Inventory first, with the original service still inactive.

1. In the Render dashboard check every relevant workspace and region for the old web service, linked PostgreSQL instance, expiration status, snapshots, exports, environment groups and cron jobs. Record last successful deployment and schedule times. Do not restart anything.
2. Inventory names only. Look for DATABASE_URL, TELEGRAM_BOT_TOKEN, OPENAI_API_KEY, JOB_SECRET, LLM_MODEL and TEST_MODE. Recover the bot through BotFather. Rotate credentials of uncertain provenance. Keep secrets out of screenshots, history and source. The old webhook hostname can be checked via make telegram-status after configuration.
3. Prefer an existing trusted custom-format PostgreSQL backup. If the original DB remains available, use a pg_dump version at least as new as the server. Configure a private libpq service named render_recovery in ~/.pg_service.conf using an editor and certificate-verified TLS. Put the password in ~/.pgpass with mode 0600. Do not supply a URL or password on a command line. Confirm that access is read-only and authorised. Use a new directory.

```bash
umask 077
mkdir "$HOME/aurora-recovery"
PGSERVICE=render_recovery pg_dump -Fc --no-owner --no-privileges -f "$HOME/aurora-recovery/render.dump"
PGSERVICE=render_recovery psql -XAt -c 'SELECT (SELECT count(*) FROM users),(SELECT count(*) FROM daily_checkins),(SELECT count(*) FROM daily_reflections),(SELECT count(*) FROM memories)'
```

If no data is recoverable, use the clean installation in the handover. Never create fictitious history. Otherwise follow the staging steps below. A dump can execute code with the privileges of the account restoring it. A new cluster isolates data but is **not a security sandbox**. Review provenance and archive contents privately. For uncertain files use a disposable offline VM without any personal credentials. Do not pass --trust-dump until trusted. Plain SQL, tar and directory archives are refused. Request a custom dump or have a DBA review and convert elsewhere.

## Rehearsal and transfer

Run as a normal user in the reviewed checkout with compatible native PostgreSQL binaries. Keep the directory private.

```bash
archive="$HOME/aurora-recovery/render.dump"
scripts/restore.sh --trust-dump "$archive"
scripts/restore.sh --trust-dump "$archive" --export-data "$HOME/aurora-recovery/transfer.dump"
```

The utility starts a separate private Unix-socket cluster, restores only into aurora_stage, checks historical row counts before and after migration, and discards the cluster. The optional export selects application tables and owned sequences only, excluding version records, old privileges, executable schema and outbox. It rehearses the transfer into a second fresh schema before publishing the new file. Compare counts to source or independent records. Stops on missing core tables, incompatible schema or role dependencies. Resolve these in staging.

**Only on a new installation after deploy and before bind**, with no running workers, use the following guarded manual transfer. Do not run against an existing populated database. Verify target identity first. Do not transfer unreviewed data. The script never performs this production step automatically.

```bash
(
  set -eu
  cd /opt/aurora
  expected=$(sudo cat /etc/aurora/.database)
  actual=$(sudo -u postgres psql -XAt -h /var/run/postgresql -p 5432 -d postgres -c "SELECT system_identifier||':'||oid FROM pg_control_system(),pg_database WHERE datname='aurora'")
  test -n "$expected" && test "$actual" = "$expected" || exit 1
  count=$(sudo -u postgres psql -XAt -h /var/run/postgresql -p 5432 -d aurora -c 'SELECT (SELECT count(*) FROM users)+(SELECT count(*) FROM activities)+(SELECT count(*) FROM aurora_owner)')
  test "$count" = 0 || exit 1
  sudo -u postgres pg_restore -h /var/run/postgresql -p 5432 -d aurora --data-only --single-transaction --exit-on-error < "$HOME/aurora-recovery/transfer.dump"
  sudo -u postgres psql -XAt -d aurora -c 'SELECT (SELECT count(*) FROM users),(SELECT count(*) FROM daily_checkins),(SELECT count(*) FROM daily_reflections),(SELECT count(*) FROM memories),(SELECT count(*) FROM activities)'
)
```

Confirm counts and the original Telegram owner. Bind, preview and back up locally. Old rows stay in their original tables. Aurora does not convert them into measured activities. Confirm the old service, workers and cron jobs remain inactive before removing the webhook and starting polling. Rollback means stopping the new workers and timers, preserving both datasets and reconciling intervening messages. Only restore an earlier trusted endpoint and its secret if reviewed and intentionally reactivated. Never run both consumers. Keep the original backup.
