# Services

Run from a reviewed checkout after deploy and bind. Stop the foreground worker first.

```bash
sudo systemd-analyze verify systemd/aurora*.service systemd/aurora*.timer
sudo scripts/install_systemd.sh
sudo systemctl enable --now aurora.service aurora-jobs.timer aurora-backup.timer
# With calendar credentials and an explicit selection only
# sudo systemctl enable --now aurora-calendar-sync.timer
sudo systemctl list-timers 'aurora*' --all
sudo systemctl status aurora.service --no-pager
sudo journalctl -u aurora.service -u aurora-jobs.service -u aurora-backup.service -n 60 --no-pager
```

Installation copies marked units and reloads systemd. Enablement is separate. The main worker uses a session lock, reconnect backoff and systemd restart on failure. Timers persist across outages. A single minute timer checks all three local briefing times, avoiding unit edits when preferences change. A job/day uniqueness constraint and transactional outbox prevent duplicate scheduling. Catch-up is limited to two local hours on the same date. Delivery also checks expiry. A 30-minute calendar timer does nothing when both the include list and subscription URL are blank. Backup uses the postgres user and a separate restricted directory.

```bash
sudo systemctl restart aurora.service
sudo systemctl stop aurora.service aurora-jobs.timer
sudo systemctl start aurora.service aurora-jobs.timer
sudo scripts/status.sh
```

The convenience scripts start, stop, restart and status address **all** four units, including the optional calendar timer. Status can exit nonzero for disabled units. Use systemctl for selected units. Preview without enqueueing using sudo -u aurora make -C /opt/aurora preview MODE=weekly. Running the jobs service outside preview can send a due briefing.

For updates inspect the new source, run tests, ensure no backup or sync is currently running, then run sudo scripts/update.sh from that checkout. This stops the worker and timers, backs up, installs, migrates, checks the binding, reloads units and starts those previously active. A failure leaves stopped units for inspection. Restore a compatible reviewed source revision or recover onto a fresh host if necessary. This is an in-place deployment. No git fetch, automatic downgrade or destructive migration runs.

To remove managed units, use sudo scripts/uninstall_systemd.sh. State, config, backups and database remain. Always verify on the actual target. User-mode unit verification in a container cannot validate system accounts or boot.
