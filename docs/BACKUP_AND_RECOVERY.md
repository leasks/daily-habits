# Backup and recovery

In 0.15.2 run `make test-storage` before an isolated restore. Allow for the expanded archive, indexes and WAL. A data export rehearsal creates a second database and an operator-selected transfer file. The [workspace supervisor](TEST_WORKSPACE.md) covers the temporary cluster. Keep input archives and durable exports outside the workspace.

The postgres account runs a nightly custom-format pg_dump at 03:10 Europe/London. Only this service has direct access to /var/backups/aurora. A lock prevents concurrent backups. Full archive decoding precedes atomic rename. Matching timestamped files older than the retention interval are pruned only after success, keeping at least the new and previous archive. The default is 14 days. Adjust RETENTION_DAYS in a systemd service override if needed. Check failures via journald. Archive readability alone cannot prove a successful restore.

## Exercise a backup

From the reviewed checkout, create a private copy under an ordinary trusted account on an isolated machine. No root restore. Use native PostgreSQL tools matching the dump version or later. The verification utility never targets a running cluster.

```bash
sudo -u postgres /opt/aurora/scripts/backup.sh
sudo ls -lt /var/backups/aurora
umask 077
rehearsal=$(mktemp -d "$HOME/aurora-recovery.XXXXXXXX")
latest=$(sudo find /var/backups/aurora -maxdepth 1 -type f -name 'aurora-*.dump' | sort | tail -1)
sudo cat "$latest" > "$rehearsal/backup.dump"
scripts/restore.sh --trust-dump "$rehearsal/backup.dump"
```

Verify counts. Remove the private copy after review. Keep at least one **independently verified** recovery point outside local retention. An on-machine backup cannot survive disk loss, theft or compromise. For example, encrypt a copy using age with a separately held recovery key, transfer the ciphertext to independent storage and test decryption and restoration regularly. Back up restricted configuration separately in a password manager. Dumps contain sensitive text.

## Replacement Ubuntu machine

1. Stop the old consumer. Recover reviewed source at the matching revision, encrypted archive and bot identity. Verify the backup's authenticity. Recreate Ubuntu prerequisites and run setup and deploy for an empty managed database.
2. Store the decrypted archive privately under ~/aurora-recovery. Follow [the staging and transfer procedure](RENDER_MIGRATION.md#rehearsal-and-transfer), changing the archive variable to the recovered filename. Never overwrite an operational database. Keep the previous installation for rollback.
3. Restore credentials through sudoedit, bind the **same** Telegram owner and compare counts. Preview summaries and inspect outstanding interpretation work. Queued replies are intentionally excluded. Consider the gap since backup and the possibility of replay. Start with AI disabled.
4. Confirm webhook status, run one manual worker, test a new observation, re-enable timers and create a verified backup. Rotate compromised credentials. Review drift with the old machine offline.

For schema 13 stop builder services first. Data-only transfer rehearsals cancel scheduled and running approvals and retire execution offers. A raw archive retains them. Never enable the builder on a restored installation before invalidating pending approvals and old keyboards. Verify the owner mapping and result directory ID collisions. Registry, bare mirrors, dedicated credentials and local patches are separate from the PostgreSQL backup.
