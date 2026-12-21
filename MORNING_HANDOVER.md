# Aurora · morning handover

**Ready for a supervised Ubuntu installation. No production changes have been made.** Start with the offline demo. Keep AI and calendar sync disabled for the first private text exchange. If historical data exists, decide on recovery **before binding the Telegram account**.

The local branch is `feature/aurora-week-one`, based on Daily Habits `ae062fd`. Nothing was pushed or merged. No public endpoint, Docker, Redis, cloud hosting or local model is required. Aurora Ledger is untouched.

## What works in development

- A private Telegram long poller, transactional inbox and outbox, single-worker lock, bounded retries, optional secret-checked FastAPI webhook, voice conversion and optional OpenAI transcription.
- Natural text capture, multiple observations, start and finish, projects, category preferences, promises, corrections, undo and daily/weekly summaries. Timed overlaps count once. Durations without timestamps appear separately.
- Optional briefing timers, planned ICS and CalDAV events, recurring-task suggestions and protected activities. Estimates have explicit assumptions. Approval executes nothing.
- Native Ubuntu scripts, local peer authentication, additive migrations, owner-scoped row security, backup retention, trusted staging imports and a data-only transfer rehearsal.

**Tested on Debian 13 x86-64, Python 3.12.14, disposable PostgreSQL 16.2.** Baseline discovery found no tests. The new suite passed **69 tests, 0 failed, 0 skipped**. It covers synthetic Telegram delivery and replay, user isolation, migrations, voice including real FFmpeg conversion, AI failures and estimates, BST, calendar exceptions, corrections, reports, scheduling, backups and restores. Ruff checks and formatting, Bash syntax, ShellCheck, dependency checks, make doctor, make demo and staged user-mode systemd verification passed. Diagnostics correctly warned about missing Ubuntu, native cluster, service manager, clock verification, configuration and backups in this container.

**Still unverified** on the Mac mini are package provisioning, socket peer configuration, system-mode unit verification, boot, live services and actual data recovery. System-mode verification here could not write /run/systemd. No Render access, bot calls, paid API requests, live calendars or real personal data were used. Apple's support page returned 403. Verify [Apple's instructions](https://support.apple.com/en-us/102654) before enabling iCloud.

## 1 · Inspect and prepare the server

Use a reviewed source archive or local branch. No upstream branch was published. If using the supplied archive, copy it to your Ubuntu home directory over SSH and extract as your normal user.

```bash
cd "$HOME"
tar -xzf aurora-week-one.tar.gz
cd "$HOME/aurora-week-one"
scripts/doctor.sh
scripts/setup_ubuntu.sh --dry-run
scripts/deploy.sh --dry-run
```

The rest assumes this source directory. Use a new empty directory for extraction. Target Ubuntu 24.04 LTS or newer, Python 3.11+ and PostgreSQL 14+ on the standard local socket, port 5432. Investigate existing users, directories, ports and unit conflicts before installation. No SSH, firewall or router adjustments are required.

**Administrator** · install missing native prerequisites and create the restricted account and directories. This can install and start a new PostgreSQL cluster if absent. Existing clusters need local peer authentication. No host-wide upgrade.

```bash
sudo scripts/setup_ubuntu.sh
```

**Normal user** · check the cluster, then try the synthetic week. Development dependencies are optional for production. They go in the checkout venv, separate from the deployed one.

```bash
pg_lsclusters
make doctor
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
make demo
make test
```

See [sample output](docs/DEMO.md). Optional linting needs ShellCheck on PATH. If missing, install shellcheck-py into the development venv and run make lint. In this cloud checkout the demo and tests already have private PostgreSQL binaries via pgserver.

## 2 · Install the application and choose the data source

**Administrator** · create a dedicated local aurora database, restricted aurora_app group and peer login aurora. The application never uses the postgres administrator for regular work.

```bash
sudo scripts/deploy.sh
```

- **Fresh install** · proceed to step 3. Do not run legacy sql/schema.sql or migrations individually.
- **Render recovery** · keep all old consumers stopped. Find the database, export a trusted custom-format archive, validate historical counts, rehearse the export and follow the guarded empty-database transfer in [Render migration](docs/RENDER_MIGRATION.md). Stop here until complete. The rehearsal below is disposable and cannot populate production by itself.

```bash
scripts/restore.sh --trust-dump "$HOME/aurora-recovery/render.dump"
```

## 3 · Configure and bind

**Administrator** · use an editor. Never put secrets in shell arguments, Git or chat.

```bash
sudoedit /etc/aurora/aurora.env
```

Set TELEGRAM_USER_ID to your verified numeric user ID and TELEGRAM_BOT_TOKEN to your existing BotFather token. Keep TRANSPORT=polling, DAILY_BUDGET=0 and CALENDAR_INCLUDE blank. Leave the file root:aurora 0640. For later changes, edit this file and restart the worker. [Telegram setup](docs/TELEGRAM_SETUP.md) covers account recovery, commands and iPhone capture.

```bash
sudo scripts/bind.sh
sudo make doctor
sudo -u aurora make -C /opt/aurora preview MODE=morning
sudo -u aurora make -C /opt/aurora preview MODE=evening
sudo -u aurora make -C /opt/aurora preview MODE=weekly
```

Previews print private content to the terminal and do not send. Stop on owner mismatch or connection failure.

## 4 · Inspect and cut over Telegram

**Administrator running as aurora** · the next command contacts the bot and reports only safe status.

```bash
sudo -u aurora make -C /opt/aurora telegram-status
```

If active, record the previous hostname and preserve the original secret configuration securely for rollback. Verify the old Render service, cron jobs and any other bot workers are inactive. **Only when ready to cut over**, remove the webhook with pending updates preserved. Skip removal if already inactive.

```bash
sudo -u aurora make -C /opt/aurora remove-webhook
sudo -u aurora make -C /opt/aurora telegram-status
```

Start the worker in the foreground. This can respond to pending authorised messages.

```bash
sudo -u aurora make -C /opt/aurora worker
```

In the private bot chat send `Spent 40 minutes chasing weekly reports. Really frustrating.` Then send `/today`, `Actually that only lasted 30 minutes` and `/undo`. Confirm the duration changed and was restored. Stop the foreground worker with Ctrl-C before installing services.

## 5 · Enable background operation

**Administrator** · verify the real system units before enabling. Do not proceed if verification reports a unit error.

```bash
sudo systemd-analyze verify systemd/aurora*.service systemd/aurora*.timer
sudo scripts/install_systemd.sh
sudo systemctl enable --now aurora.service aurora-jobs.timer aurora-backup.timer
sudo systemctl status aurora.service --no-pager
sudo systemctl list-timers 'aurora*' --all
sudo journalctl -u aurora.service -u aurora-jobs.service -n 40 --no-pager
```

The minute timer checks London time for morning 06:45, evening 20:30 and Sunday 18:00. Set MORNING, EVENING or WEEKLY independently to off or HH:MM. WEEKLY_DAY uses Monday 0 through Sunday 6. A two-hour grace window limits catch-up. Inspect the next timer, logs and first delivery. [Systemd guide](docs/SYSTEMD.md) includes removal and updates.

## 6 · Verify recovery

**Administrator** · make a backup and list archives.

```bash
sudo -u postgres /opt/aurora/scripts/backup.sh
sudo ls -lt /var/backups/aurora
```

**Normal user with sudo read access** · verify only a backup you trust in a separate throwaway cluster.

```bash
umask 077
rehearsal=$(mktemp -d)
latest=$(sudo find /var/backups/aurora -maxdepth 1 -type f -name 'aurora-*.dump' | sort | tail -1)
sudo cat "$latest" > "$rehearsal/backup.dump"
scripts/restore.sh --trust-dump "$rehearsal/backup.dump"
```

Check counts, remove the sensitive rehearsal copy after verification and keep an encrypted off-machine copy. Nightly backups run at 03:10 London with 14-day retention. See [disaster recovery](docs/BACKUP_AND_RECOVERY.md).

## 7 · Optional integrations and costs

- Text capture, local summaries and ICS need no paid API. Hardware, power and connectivity still cost money. For optional voice and classification configure OPENAI_API_KEY, models and a positive DAILY_BUDGET in the restricted file. Check [pricing](https://openai.com/api/pricing/) and set appropriate reserves and optional unit prices. At a USD 0.05 reservation and USD 0.50 daily budget, at most ten minimum-size reservations fit per UTC day. This is a local reservation policy, not an invoice cap. Monitor /status and provider usage. Enabling AI can process earlier queued notes. COACHING=true enables explicit /coach requests.
- For [calendar setup](docs/CALENDAR_SETUP.md), try ICS first. For iCloud, verify authentication guidance, then configure ICLOUD_USERNAME, ICLOUD_PASSWORD with a dedicated app-specific password, and CALENDAR_INCLUDE. Use CALENDAR_EXCLUDE to override. Only after choosing to contact iCloud run the calendar commands.

```bash
sudoedit /etc/aurora/aurora.env
sudo systemctl restart aurora.service
sudo -u aurora /bin/sh -c 'cd /opt/aurora && .venv/bin/python -m app.cli calendar'
sudo -u aurora make -C /opt/aurora preview MODE=morning
sudo systemctl enable --now aurora-calendar-sync.timer
```

## 8 · Updates and limitations

From a new reviewed checkout with its development venv prepared, run `make test` and `scripts/update.sh --dry-run`. Then, as administrator, run `sudo scripts/update.sh` and `sudo make doctor`. The updater backs up before migrating and restores previously active units. It does not fetch code or automatically roll back.

- Natural language and topic matching use rules plus optional inferred labels. Expect ambiguous dates and unusual phrasing to need an explicit ID or correction. Only timed intervals can be deduplicated reliably. Historical rows remain available but are not automatically reinterpreted. Original coaching prompts are opt-in. The old questionnaire and weekly memory-writing pipeline have been retired.
- Delivery retries can duplicate a Telegram reply after an ambiguous network failure. Long provider calls can delay processing. Failed voice messages eventually require resending. RAW_DAYS clears temporary data, not permanent activity titles or audit history. See [privacy](docs/PRIVACY.md).
- CalDAV deletion by disappearance needs manual reconciliation. Full lifecycle measurement, verified savings, richer personalisation and dead-letter administration remain [week two](docs/WEEK_TWO.md). Prioritise an actual reboot and off-machine restore drill before relying on unattended operation.
