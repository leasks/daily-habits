# Aurora Day 4.1 · 0.4.1 · schema 11

**Start with “Show me my options”.** After the upgrade you can use the inline menu before registering Telegram’s native commands. For the complete conversation guide see [Using Aurora](docs/USER_GUIDE.md).

This candidate continues [PR #20](https://github.com/leasks/daily-habits/pull/20) from verified Day 4 commit 60d5f502dadbb045b909ddddea9a6cfbbec16a1d on feature/aurora-day-four. The PR remains stacked on feature/aurora-day-three. No merge, production deployment or live Telegram registration was performed.

The old “unplaced” label meant a duration was saved without enough evidence to deduplicate it against other activities. The [timing guide](docs/ACTIVITY_RECONCILIATION.md) explains why. No old entry is automatically assigned a time. Changing times updates the same record and can be undone. Existing Workday, calendar, mail and AI permissions remain independent.

## 1. Inspect the existing Ubuntu installation

Use a private SSH session and your ordinary deployment login. These blocks assume the existing managed installation in /opt/aurora, a clean source checkout in ~/aurora-source and a working development venv. Run each block separately. Stop on failure, unexpected changes, a different origin, missing database markers or a mismatched target. Keep the same shell for the pin. Never rerun setup, bind or initial deployment on the existing database.

```bash
cd ~/aurora-source
git status --short --branch
git remote get-url origin
make version
make health
sudo systemctl list-timers --all 'aurora*' --no-pager
sudo -u postgres psql -X -h /var/run/postgresql -p 5432 -d aurora -c 'SELECT max(version) FROM aurora_versions' -c 'SELECT count(*) FROM activities' -c 'SELECT count(*) FROM activity_events' -c 'SELECT count(*) FROM knowledge'
```

Expect leasks/daily-habits and a healthy managed release. Record counts privately. The ordinary Day 4 starting point is 0.4.0 on schema 10. The new driver also accepts schemas 8 and 9. Review [Day 3](DAY_THREE_HANDOVER.md) and [Day 4](DAY_FOUR_HANDOVER.md) before crossing earlier releases. For a manual installation follow [the Git transition](docs/MIGRATE_TO_GIT.md) first.

## 2. Review and fast-forward the source checkout

```bash
cd ~/aurora-source
git fetch origin refs/heads/feature/aurora-day-four:refs/remotes/origin/feature/aurora-day-four
pin=$(git rev-parse origin/feature/aurora-day-four)
printf '%s\n' "$pin"
git log --oneline HEAD.."$pin"
git diff --stat HEAD "$pin"
git diff HEAD "$pin" -- Makefile scripts sql systemd requirements.txt requirements-mailopoly.txt app tests
```

Compare the full SHA with the reviewed head of #20. Inspect the code before executing it. With an existing local Day 4 branch run the following. For a first checkout substitute `git switch --create feature/aurora-day-four --track origin/feature/aurora-day-four` for the switch line. A fast-forward updates only this local development checkout. If Git reports divergence, preserve local work and investigate.

```bash
git switch feature/aurora-day-four
git merge --ff-only "${pin:?Review the fetched commit}"
test "$(git rev-parse HEAD)" = "$pin"
git status --short --branch
make version
```

The source should now report 0.4.1. The deployed marker should still be unchanged. If your development venv is incomplete, run the following in the source checkout only. Ubuntu needs Python 3.11+ with venv, make, Git and PostgreSQL 14+ server and client tools. No new mandatory dependency or Mailopoly SDK installation is required.

```bash
test -x .venv/bin/python || python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pip check
```

## 3. Try the offline journey and plan the upgrade

```bash
cd ~/aurora-source
make telegram-menu-preview
make usability-demo
make upgrade-plan TARGET="${pin:?Repeat the reviewed fetch}"
```

The preview lists ten commands without loading credentials. The demo creates a disposable PostgreSQL cluster and simulates Telegram delivery, menu edits, review, corrections, undo, estimates and button preferences. In an interactive terminal, type a message or a greater-than sign followed by a displayed button label, such as `>Review activities`. Press Enter on an empty line to exit. Use `make usability-demo </dev/null` for the scripted journey only. No requirements-mailopoly.txt step is needed.

Check the installed and proposed commits, changed files, manifest and test result. The plan runs tests from a clean Git archive and needs no sudo. The earlier bad-object regression in test_real_git_dry_run remains covered. Its local Git fixture cannot inherit the host’s deployed SHA. A genuine missing installed commit in the operator checkout still warrants investigation.

## 4. Back up, rehearse and install only after review

```bash
sudo -u postgres env RETENTION_DAYS=9999 /opt/aurora/scripts/backup.sh
sudo ls -lt /var/backups/aurora
umask 077
rehearsal=$(mktemp -d)
latest=$(sudo find /var/backups/aurora -maxdepth 1 -type f -name 'aurora-*.dump' | sort | tail -1)
sudo cat "${latest:?No backup found}" > "$rehearsal/backup.dump"
scripts/restore.sh --trust-dump "$rehearsal/backup.dump"
```

Use only a trusted dump. Require a successful isolated restore, expected counts and a separate encrypted copy. Secure the temporary copy under your login. Choose a maintenance window between scheduled runs. The following block changes production. Enter TEST and then the first twelve characters of the matching reviewed SHA only when ready. The driver checks database identity and compatible dependencies, snapshots files, preserves service states, takes another backup and applies the additive migration.

```bash
cd ~/aurora-source
make upgrade TARGET="${pin:?Repeat the reviewed plan}"
make version
make health
sudo systemctl status aurora.service --no-pager
sudo systemctl list-timers --all 'aurora*' --no-pager
sudo -u postgres psql -X -h /var/run/postgresql -p 5432 -d aurora -c 'SELECT max(version) FROM aurora_versions' -c 'SELECT count(*) FROM activities' -c 'SELECT count(*) FROM activity_events' -c 'SELECT count(*) FROM knowledge'
```

Expect deployed 0.4.1 with the reviewed SHA, schema 11, original data counts allowing for intervening activity, and the previous service and timer states. In the private bot chat send **Version** or **/version**. If health fails, inspect the driver’s recovery result before taking any further action.

## 5. Register the private Telegram menu

This step is optional and contacts Telegram. Confirm that the configured bot and owner are correct. Preserve any existing custom owner menu externally before replacing it. The following commands operate only on this owner’s private chat scope.

```bash
sudo -u aurora make -C /opt/aurora telegram-menu-status
sudo -u aurora make -C /opt/aurora telegram-menu-install
sudo -u aurora make -C /opt/aurora telegram-menu-status
```

Expect ten commands, commands button True and matches preview True. Reopen the chat and check Telegram’s menu. See [API scope, language overrides and removal](docs/TELEGRAM_MENU.md). If using a managed webhook, ensure its allowed updates include callback_query as well as message.

## 6. Verify real journeys

Use real observations for the live checks and the offline demo for synthetic data.

1. Say **Show me my options**. Open **Timeline → Today → Back → Home**. Check that navigation edits the existing menu.
2. Say **What haven’t I assigned a time to?** to find previous logs. Tap **Review activities**. Pick a known duration, **Enter exact time**, then the actual start, such as **14:00**. Check the finish and original ID. If the interval differs, confirm only when the suggested duration is correct.
3. Say **Show my timeline**. Check that timed overlaps count once. Say **Undo that** to reverse the edit if desired. Use **Timeline yesterday** to inspect a previous day. Try **Morning**, **Just finished → Change time**, **Skip** or **Stop**. Review later leaves the entries alone.
4. Try **What have I done today?**, **How’s my week looking?**, **What are my priorities?** and **How much AI have I used?**. The local shortcuts need no paid model.
5. Open **Settings → Button preferences**. Select **Minimal**, **Balanced** or **Interactive**. Say **Use balanced buttons** to return to the default. Try **Be less chatty** and **Switch on Chief mode** only if you want to change response style. AI processing has a separate setting.

## 7. Roll back only if required

If the plan alone failed, no rollback is needed. If automatic recovery already restored the previous code, verify it first. For a completed upgrade inspect the previous pointer and release marker from the 0.4.1 source checkout. Remove the owner command override before reverting if installed. Restore any prior custom owner menu separately.

```bash
cd ~/aurora-source
make version
make health
sudo cat /opt/aurora-releases/previous
sudo ls -la /opt/aurora-releases
sudo -u aurora make -C /opt/aurora telegram-menu-remove
```

Confirm the pointer matches the intended snapshot. Drain pending work. Before reverting to earlier privacy behaviour, set DAILY_BUDGET=0 and COACHING=false with `sudoedit /etc/aurora/aurora.env`, then run `sudo systemctl restart aurora.service` if it was active. Review the recorded service state. Type ROLLBACK only for the intended compatible code snapshot.

```bash
cd ~/aurora-source
make rollback
make version
make health
sudo systemctl list-timers --all 'aurora*' --no-pager
```

Rollback restores code and managed service files. The database stays on schema 11 with its history intact. Continue to use the 0.4.1 checkout for health checks. Older releases ignore new relationships, estimates, reminders and button actions. Avoid editing linked entries from an older version. Never restore an older database over newer activity. See [recovery](docs/ROLLBACK.md) for stopped services or a missing pointer.

## Development checks and limitations

397 tests passed on disposable PostgreSQL, including upgrades from populated earlier schemas, London daylight saving, callback ownership, expiry, replay and cancellation. Lint, user-mode systemd validation, the menu preview and five offline demos passed. The optional Mailopoly test dependencies were present in development. An installation without them may skip optional tests.

Telegram’s public reference returned HTTP 403. The official Bot API server and pinned TDLib documentation were checked instead. No real bot registration, device rendering, production upgrade, paid model call or live integration check was performed. The parser handles documented phrases and asks about ambiguous times. It cannot reconstruct historical timing without your evidence. Menus expire, delivery retries can repeat a visible reply, and unavailable integrations still require separate operator configuration.
