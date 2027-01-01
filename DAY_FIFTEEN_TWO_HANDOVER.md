QUICK START FOR STEPHEN
=======================

**Aurora 0.15.2 · schema 22** fixes a reproducible scheduled-processing failure and moves offline tests, release candidates and isolated restore clusters out of the default system temporary directory. No goal, activity or idea needs recreating. No new database migration, external service, credential, provider permission or AI cost is required.

**Executable pin** `126f977d26e7702f7ac565765fa325b63ee3c434` on [feature/aurora-day-fifteen](https://github.com/leasks/daily-habits/tree/feature/aurora-day-fifteen), [draft PR #36](https://github.com/leasks/daily-habits/pull/36) targeting main. The 177 managed files have digest `20e8fe2f84a50665bbab6f3c511f13c0bfaaaa6c2333dd62e15082ab2561ee1c` and [individual hashes](docs/0.15.2-managed.sha256). The later handover commit is documentation only.

PR #36 was open and unmerged when work began. Its head `3fb5a6571e8970514b66e3d6c9949b0b60db57f0` included the reviewed 0.15.1 executable `0cd18efddbc4db4f00881532bb6c12d62b5de60d`. The scheduler changes are in `e976a92`, storage and release tooling in `f0ffa5a`, and the final recovery and rehearsal changes in `e7d06fd`. This work did not merge, deploy or access production.

## Ubuntu cleanup fix and quicker installation

Use the updated source checkout even if an earlier 0.15.2 rehearsal failed. Ubuntu can deny access to another process's /proc/PID/cwd under the same account. That optional check used to abort cleanup. A retained pg-restore directory could then block the next restore. This is a plausible explanation for the truncated legacy transfer error. The other reported failures showed the permission issue directly or during cleanup.

The fix tolerates denied access and disappearing processes only in the supplementary working-directory scan. It passes a shared workspace lock to the disposable server. Owner, marker, active-run, process, PID file, socket and tree safety checks remain in place. Use the new checkout's cleanup preview for old marked runs. Do not change /proc permissions or run tests under sudo.

**Run the full suite once during installation.** Follow the commands below. The quick upgrade-preview checks the fetched candidate, managed manifest and dependencies. It cannot install. After backup and restore verification, upgrade runs the mandatory full suite and checks the manifest again before asking for deployment approval. Use upgrade-plan only for a separate full rehearsal. Running upgrade-plan before upgrade deliberately runs the suite twice.

The updated pin passed the quick preview and the separate remote upgrade-plan. All 1,799 tests passed in 545.20 seconds with no skips and one existing Starlette deprecation warning. The sampled peak was 143,392 KiB and cleanup left zero run bytes. Two additional regressions cover successive real restores under simulated procfs denial and blocking removal when a visible process still uses the run. These timings are from development. The saving on Ubuntu comes from avoiding the second run.

## Why scheduled work could stop

On disposable PostgreSQL, a real captured idea, portfolio attention and a proactive evaluation at 08:45 London time on 31 December 2026 reproduced `KeyError: 'revision'` from jobs.tick. The ideas projection omitted the revision used to build attention evidence. The query now supplies the stored revision. The test deliberately sets it to seven. Populated project, goal, commitment, incident and scheduled projections were also reviewed. No second missing-field cause was established.

In the reproduction the failed tick rolled back its provisional proactive slot along with unrelated reservations, reminders and heartbeat. The next invocation could retry the same bad record immediately. It could also prevent the later scheduled mail sync. This explains how a running timer and healthy worker can coexist with an old heartbeat and empty job table. The actual production exception and precise trigger remain unverified.

The owner transaction, RLS and advisory lock now contain separate savepoints for scheduled stages. Optional errors leave the essential heartbeat eligible. Essential errors roll back the affected stage, withhold the heartbeat and produce a failed service result. A total connection or transaction failure still prevents a commit. Scheduled email sync remains independently eligible after optional errors. No paid calls were added.

The scheduler can queue a reduced, fingerprinted local briefing when enrichment fails. It still validates the current schedule and content before delivery. Stale or unverifiable content is rejected. An incomplete scan no longer resets prior delivery or snooze decisions. The worker checks for a sustained outage independently. See [the diagnostic guide](docs/SCHEDULER_HEALTH.md) for backoff, notification limits, log fields and receipt history.

## Storage findings

The former default mktemp and release extraction paths could place the entire run on /tmp. Clusters, repeated table resets, retained migration databases and pytest release snapshots grew together. Empty files pending checkpoint consumed many inodes. The old cleanup trap began after initdb and returned immediately on a failed stop. These are observed risks. The host's actual mount layout, old abandoned runs and reason for exhaustion were not inspected.

The new supervisor sets a private run root before candidate extraction, redirects child temporary paths, uses short sockets and waits for the exact PostgreSQL process to stop. It checks blocks and inodes before admission and during supervised work. Synthetic tests keep native commits, rollback, concurrency, owner isolation and identity resets. Smaller WAL segments and limits apply only to synthetic clusters. A checkpoint every 32 resets releases deferred files. Migration databases and successful pytest paths are reclaimed as the suite runs. Isolated restore uses standard PostgreSQL durability settings. The full suite runs independently in both upgrade-plan and upgrade.

### Original e7d06fd measurements on the development machine

The development filesystem was an overlay shared with /tmp and root. Initial available capacity was about 7,120 MiB and 484,559 free inodes in the baseline. No production filesystem figures were assumed. Values are sampled allocated KiB, except where labelled.

| Measurement | Unmodified 0.15.1 archive | 0.15.2 test-profile | 0.15.2 remote upgrade-plan |
|---|---:|---:|---:|
| Tests passed | 1,740 | 1,797 | 1,797 |
| Errors / skipped | 9 / 0 | 0 / 0 | 0 / 0 |
| Pytest seconds | 766.58 | 629.52 | 551.38 |
| Observed wrapper seconds | 795 | 638.0 | 561.2 for nested runner |
| Peak workspace | 793,880 | 141,200 | 153,172 |
| PostgreSQL including restore | 399,376 | 140,436 | 139,820 |
| WAL including restore | 213,000 | 61,456 | 61,456 |
| PostgreSQL temporary files observed | none sampled | 0 | 0 |
| Pytest | 381,708 | 9,148 | 9,140 |
| Candidate trees | 12,452 | 2,148 | 14,908 |
| Nested restore cluster | 57,808 | 58,984 | 59,160 |
| Dumps / archives | 380 dumps | 364 | 364 |
| Sampled run entries | no direct count | 8,832 | 9,399 |
| Remaining run storage after shutdown | 0 | 0 | 0 |

The baseline extracted the reviewed executable into a private test directory and redirected TMPDIR there. All nine errors were long AF_UNIX paths in synthetic Builder tests. That explains the difference from the earlier successful 1,749-test report. Short socket fixtures now handle deep paths. A separate long path containing spaces exposed an unquoted synthetic installation assignment, also corrected. A trial was interrupted after it found a Board regression test expecting the old whole-tick exception. The revised test checks scoped rollback, failed status, withheld heartbeat and one successful retry. The interrupted supervisor returned 143 and cleared the run.

The baseline sample used du and filesystem statistics. Host free inodes dipped to 300,813, with some concurrent development activity. A direct count during the run found over 52,000 entries in the cluster before checkpoint. The largest byte consumers were PostgreSQL and retained pytest release fixtures. WAL is part of PostgreSQL. Categories overlap and maxima can occur at different times. The new profile samples run entries and allocated blocks roughly once per second. Short-lived files and memory buffers can escape observation. The pinned plan peak was 149.6 MiB, about 81% below the sampled old archive run. Differences in workload timing and sampling conditions do not support a production speed guarantee.

The two runs in this table were consecutive on the original e7d06fd executable, before the Ubuntu cleanup patch. They began and ended with 7,126 MiB free on the development filesystem. Checks found no leftover disposable workspace. Both included the optional mock handshake and one existing Starlette TestClient deprecation warning. The remote planner fetched the exact pin, checked dependencies, ran the complete suite, confirmed the manifest again and stopped before privileged execution. No test results were reused.

Additional disposable rehearsals used the actual Day 14, Day 15 and Day 15.1 source pins on populated schemas 20, 21 and 22. Each older application recorded an activity, the current migration ran twice, a captured idea reached attention, and the earlier application recorded another activity on schema 22. A custom backup, isolated restore and data-only transfer check preserved both activities and the idea in all three cases. The release tests also exercised synthetic rotation and rollback, owner isolation and real concurrent database connections.

The focused development target passed 102 tests. The offline demo, conversation-demo, passive-capture-demo and proactive-demo targets completed and cleaned their workspaces. Storage and cleanup checks found no remaining runs.

Ruff lint and formatting, Bash syntax, ShellCheck, pip check, user-mode systemd verification and all managed hashes passed. The user-mode check adapts paths and removes DynamicUser for its temporary verification units. Verify the original units on Ubuntu. Host service rotation tests use simulated system boundaries.

## Installation prerequisites and immediate relief for /tmp

Use the ordinary deployment account, a private source venv, Python 3.11 or newer, PostgreSQL 14 or newer with matching client and server tools, Git, Make, systemd, Ruff, ShellCheck and the existing dependencies. Include the optional Mailopoly SDK for the offline mock handshake. Keep both existing venvs. Use a Bash session and stop on unexpected output. These are instructions for a separate supervised maintenance window.

**If the old release plan fills /tmp, first switch the source checkout to the pin.** This step needs no tests, sudo or deployment. It leaves /opt/aurora untouched. For an old foreground rehearsal use Ctrl-C and allow shutdown. Do not remove temporary files during a run. Unknown old /tmp directories require individual owner and process checks. If no filesystem has adequate capacity, stop and arrange safe capacity before proceeding.

~~~bash
cd "$HOME/aurora-source"
umask 077
pin=126f977d26e7702f7ac565765fa325b63ee3c434
prior_pin=0cd18efddbc4db4f00881532bb6c12d62b5de60d
git status --short --branch
git remote get-url origin
df -h / /tmp "$HOME" /opt /var/backups
df -i / /tmp "$HOME" /opt /var/backups
findmnt -T /tmp
findmnt -T "$HOME"
~~~

Require the expected leasks/daily-habits origin and no uncommitted work. Review the diff before switching.

~~~bash
test -z "$(git status --porcelain)" &&
git fetch --no-tags origin feature/aurora-day-fifteen &&
git merge-base --is-ancestor "$pin" FETCH_HEAD &&
git merge-base --is-ancestor "$prior_pin" "$pin" &&
git diff "$prior_pin" "$pin"
~~~

~~~bash
git switch --detach "$pin" &&
test "$(git rev-parse HEAD)" = "$pin" &&
export AURORA_TEST_ROOT="$HOME/.local/share/aurora/test-runs" &&
make test-storage
make test-cleanup-preview
~~~

Use the default when suitable. To choose another filesystem, set AURORA_TEST_ROOT to a new absolute directory on a private writable local mount before checking again. The supervisor creates a missing root privately. Avoid group-writable parents, symlinks, managed paths, source and backups. Never change the global TMPDIR. The conventional PostgreSQL path in the report is only an indication. Verify the actual host volume.

~~~bash
pgdata=$(sudo -u postgres psql -XAt -d aurora -c 'SHOW data_directory') &&
sudo findmnt -T "$pgdata" &&
sudo df -h "$pgdata" && sudo df -i "$pgdata"
make test-storage
make test-cleanup-preview
~~~

If preview lists verified abandoned runs, use the following while no verification is active.

~~~bash
make test-cleanup && make test-storage
~~~

This cannot reclaim unmarked old /tmp directories. If a PID file, live process, ownership problem or unknown entry is reported, preserve it and follow [safe inspection](docs/TEST_WORKSPACE.md#interruption-and-recovery).

The ordinary-user shell defaults are AURORA_TEST_REQUIRED_MB=320, AURORA_TEST_RESERVE_MB=512, AURORA_TEST_REQUIRED_INODES=24000, AURORA_TEST_RESERVE_INODES=10000 and AURORA_TEST_TIMEOUT_SECONDS=3600. AURORA_TEST_PROFILE=1 enables sampling. Leave the defaults initially unless the production filesystem needs a larger safety margin. Real backup restores need their own capacity estimate. These variables belong only to the source verification session. There are no new service settings.

## Check the installation and rehearse

~~~bash
installed() { sudo -u aurora make -s -C /opt/aurora "$@"; }
sudo test -f /etc/aurora/.managed && sudo test -s /etc/aurora/.database
sudo cat /opt/aurora/DEPLOYED
sudo -u postgres psql -XAt -d aurora -c 'SHOW server_version_num' -c 'SELECT max(version) FROM aurora_versions' -c 'SELECT pg_size_pretty(pg_database_size(current_database()))'
systemctl is-active aurora.service aurora-jobs.timer
systemctl show aurora-jobs.service -p Result -p ExecMainExitTimestamp
systemctl list-timers --all 'aurora*' --no-pager
installed polling-status
make health
~~~

This runbook targets the managed 0.15.1 installation on schema 22 with the expected worker, database identity and timer. The jobs service itself can be in the reported failed state. Investigate unexpected worker, dependency, identity, unit or schema differences before continuing. Do not rerun setup, bind or restore into the installed database.

~~~bash
test "$(sudo awk 'NR==1 {print $1}' /opt/aurora/DEPLOYED)" = "$prior_pin" &&
.venv/bin/python -m pip check && make lint &&
scripts/verify_units.sh &&
make upgrade-preview TARGET="$pin" &&
make test-storage
sudo systemd-analyze --man=no verify systemd/aurora.service systemd/aurora-jobs.service systemd/aurora-jobs.timer
~~~

Require the reviewed manifest, the preview-only message and clean storage. The shorter make test-fast is useful only in development. The service must have no active assignment or diagnostic capture. Finish or cancel pending approvals. Preserve optional unit state.

## Backup and isolated restore

~~~bash
work=$(mktemp -d "$HOME/aurora-maintenance.XXXXXXXX")
units() { /usr/bin/python3 -I scripts/maintenance.py "$1" "$work/units.json"; }
units record &&
sudo sha256sum /etc/aurora/aurora.env > "$work/settings" &&
sudo -u postgres env RETENTION_DAYS=9999 /opt/aurora/scripts/backup.sh > "$work/backup.log" &&
cat "$work/backup.log" &&
archive=$(awk '/^PASS backup / {print $3}' "$work/backup.log")
echo "$work" "$archive"
~~~

Verify the new trusted archive. Keep a separate protected recovery copy. A dump can run code. Reserve space on the workspace volume for expanded data, indexes and WAL, and on the home volume for the protected input copy. The following estimate uses the larger of the default test requirement and three times the current database size in MiB. Increase it for large or unusual installations.

~~~bash
db_mb=$(sudo -u postgres psql -XAt -d aurora -c 'SELECT 1+pg_database_size(current_database())/1048576') &&
restore_mb=$((3 * db_mb)) &&
restore_mb=$((restore_mb > 320 ? restore_mb : 320)) &&
AURORA_TEST_REQUIRED_MB="$restore_mb" make test-storage &&
[[ "$archive" =~ ^/var/backups/aurora/aurora-[0-9]+T[0-9]+Z.dump$ ]] &&
sudo cat "$archive" > "$work/backup.dump" &&
AURORA_TEST_REQUIRED_MB="$restore_mb" scripts/restore.sh --trust-dump "$work/backup.dump"
~~~

Check the counts and require isolated restore PASS. Protect the operator-held copy outside disposable cleanup. Retire it securely after review under your backup policy. Keep the private maintenance directory and shell variables until the work is complete. The optional unit snapshot expires after 24 hours.

## Supervised installation

After approval, review the TEST prompt and then the exact prefix `126f977d26e7`. At the second prompt, confirm the full suite passed with no skips and the pin matches before continuing. The driver then backs up and rotates managed files. Keep Builder sockets paused. Do not start commissions or enable additional timers.

~~~bash
test "$(git rev-parse HEAD)" = "$pin" &&
test -z "$(git status --porcelain)" &&
test -s "$work/backup.dump" &&
units pause && make upgrade TARGET="$pin" &&
make version && make health && sudo sha256sum -c "$work/settings" &&
installed polling-status && units ledger
sudo -u postgres psql -XAt -d aurora -c 'SELECT max(version) FROM aurora_versions'
~~~

## Check scheduled execution

~~~bash
systemctl is-active aurora.service aurora-jobs.timer
systemctl list-timers --all aurora-jobs.timer --no-pager
installed jobs-report
sleep 130
installed jobs-report
systemctl show aurora-jobs.service -p Result -p ExecMainStatus -p ExecMainExitTimestamp
sudo journalctl -u aurora-jobs.service --since '10 minutes ago' --no-pager
~~~

Expect schema 22 and an advancing essential heartbeat. Check the next proactive interval and, if configured, the next eligible scheduled email sync. Review the next morning and evening receipts and verify actual private delivery. Check the worker and timer separately. Do not force a replay of expired briefings. Treat a repeated fingerprint, missing heartbeat or unintended duplicate as a reason to investigate.

**Portfolio attention.** If already enabled, leave it enabled. If previously disabled as a workaround, first verify ordinary ticks, then use the following to set the existing entry to `PORTFOLIO_ATTENTION=true`. Keep the current proactive mode, interval, cooldown, caps, monitoring, mail, Board and AI budget settings. No new grants are needed.

~~~bash
sudoedit /etc/aurora/aurora.env
sudo systemctl restart aurora.service &&
installed polling-status && installed jobs-report
~~~

The one-shot jobs service reads the file on its next timer invocation. Recheck after a full 15-minute slot if that is your configured interval. For renewed trouble set only PORTFOLIO_ATTENTION=false and restart the worker again. After intentional changes update the private settings checksum. Leave optional Builder execution disabled. Resume previously active optional sockets only with separate authorisation and configuration review using `units sockets`.

## Rollback

Check version, health and the previous snapshot first. The upgrade driver may already have recovered. Stay on the pinned 0.15.2 source driver. For a fresh session repeat the state capture and backup with a new private directory. Keep the worker idle and Builder stopped. Disable portfolio attention before returning to the affected 0.15.1 executable, restart the worker and record the deliberate settings change.

~~~bash
sudoedit /etc/aurora/aurora.env
sudo systemctl restart aurora.service
sudo sha256sum /etc/aurora/aurora.env > "$work/settings"
prior=$(sudo cat /opt/aurora-releases/previous)
if [[ "$prior" =~ ^[0-9]+T[0-9]+Z-previous$ ]]; then
  sudo cat "/opt/aurora-releases/$prior/DEPLOYED"
fi
~~~

Verify the previous snapshot is the intended Day 15.1 pin. Type ROLLBACK only after approval.

~~~bash
test "$(git rev-parse HEAD)" = "$pin" &&
[[ "$prior" =~ ^[0-9]+T[0-9]+Z-previous$ ]] &&
test "$(sudo awk 'NR==1 {print $1}' "/opt/aurora-releases/$prior/DEPLOYED")" = "$prior_pin" &&
units pause && make rollback &&
make version && make health && installed polling-status && units ledger &&
sudo sha256sum -c "$work/settings"
sudo journalctl -u aurora-jobs.service --since '10 minutes ago' --no-pager
~~~

Code rollback keeps schema 22 and owner data. Older code ignores the new diagnostic preferences and lacks jobs-report and failure isolation. Recheck timer results in the journal. Keep the new source checkout for safe future verification. A database restore is a separate [disaster recovery procedure](docs/BACKUP_AND_RECOVERY.md).

## Remaining risks and recommendation

**Ready for a supervised Ubuntu installation after the host preflight and trusted restore pass.** Verify the next schedule and private deliveries before relying on it unattended. A full disk, inaccessible database, stopped worker or stopped timer still needs local intervention. Standard cleanup does not remove an ambiguous cluster, a retained operator backup or an old unmarked temporary directory. Sampling cannot guarantee capacity on a shared host. The worker warning requires a prior heartbeat and eligible notification policy. A crash after Telegram accepts a message can still make delivery ambiguous.

No real Telegram message, mailbox, calendar, paid model, server setting or production database was used. The production root cause remains an evidence-based diagnosis. Verify the service result, heartbeat and delivery outcomes on the actual host.
