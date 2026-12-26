QUICK START FOR STEPHEN
=======================

Open **/inbox**. Start with the last successful check, then read the urgent items. If nothing looks important, **/emailreport 24h** tells you how much Aurora actually assessed, how much was repeat scanning and how much was bulk. An incomplete window is a reason to check the original mailbox. The last successful check can belong to just one account.

For an item you want to understand, tap **More detail** or say “Tell me more about the second one.” Ask “Why was that marked important?” or “Is that booking in my calendar?” Aurora can suggest a conflict, track a promise or bring an item back tomorrow. You still send the reply and make any calendar change. Review the source before acting.

**My recommendation** is to keep your existing calendar, quiet hours, holiday, AI limits and supervised builder settings. Install after review, watch a successful indexed cycle with new alerts off, then opt into a 15-minute search and two ordinary personal digests per day with urgent overflow off initially. Keep generic private notices only if you want them on your phone. Check your shared notification allowance first. During leave you can keep personal alerts without bringing back professional prompts.

### What you will notice

- Telegram shows why a message matters, the suggested next step, a tentative date if supported, and an E number. Start with /waiting and /followups for outstanding items. The morning holiday briefing can include a short count even when separate alerts are off.
- Ledger gains a read-only Inbox and a more informative System page. An activity with a decimal range stays a range. A clear objection to automation is respected. Ask “Which routine should I simplify?” for one experiment.
- **Off by default** are extra mail digests, external advice on mail counts and external opportunity assessment. Existing enabled model paths can still incur charges, including short questions newly recognised as requests for reasoning. /aiusage week shows the split. There is no new subscription. ChatGPT or Codex coverage does not pay for Aurora API calls.
- Filtering, classification, comparisons, opportunity arithmetic and alerts run locally. The existing Mailopoly connection searches the selected index. Optional snippets stay local. Private bot messages and voice use Telegram infrastructure. Voice transcription can also use the API. Enabled chat or briefing synthesis can send selected personal evidence. Only a separate explicit /emailinsight opt-in permits aggregate mail counts. Individual imported messages stay out of model packets. Never put employer details or secrets into a personal message.
- Aurora cannot recover discarded history, certify a sender, see an entire mailbox from an index, guarantee an instant alert or know that you attended a booking. No automatic replies, new calendar events or engineering jobs. A browser refresh cannot call AI. Generated briefing prose stays in Telegram.
- **Still to verify on your Mac mini** are the installed version and services, backup, unchanged authentication, selected personal accounts and unread behaviour, next real check, private delivery, calendar freshness and any actual model usage. This release has only been exercised in development.

### Before and after

| Situation | Earlier experience | Day 8 example from synthetic evidence |
|---|---|---|
| One retained arrangement | “E1 · arrangement · information” gave little indication of the search | “52 newly assessed · 52 repeat scans” and “3 urgent · 7 important · 7 informational · 30 bulk · 5 private” with the checkpoint |
| Football request | A request could wait for a review | An opted-in digest identifies a request for Saturday. /inbox also flags a possible calendar date conflict |
| A low API bill | Hard to tell whether routing or the budget explained it | /aiusage distinguishes local, privacy, cache and budget decisions from provider attempts |
| “1.5 to 2 hours” | Decimal ranges could be misread | 90–120 minutes, outside confirmed effort. A trial scenario still counts as zero verified savings |

## INDEPENDENT REVIEW CORRECTIONS

Aurora **0.8.1** corrects the following examples using local rules. Urgent means eligible for consideration. All delivery and privacy controls still apply.

| Example | 0.8.0 | 0.8.1 |
|---|---|---|
| Please send me your availability by tomorrow | Unsafe | Urgent request |
| Please send your availability by tomorrow | Unsafe | Urgent request |
| No action required | Important | Informational |
| No response required | Important | Informational |
| Flight cancelled tomorrow — discount voucher enclosed | Background | Urgent travel change |
| School newsletter - please confirm by tomorrow | Background | Urgent request |
| Your train has been delayed today | Uncertain | Urgent travel change |
| Your appointment has changed tomorrow | Informational | Urgent appointment change |
| School closure tomorrow | Informational | Urgent school change |
| Your parcel could not be delivered today | Informational | Urgent delivery problem |
| Your flight has been cancelled on 26 December, received 25 December 2026 | Important | Urgent for 26 December |

A separate positive action can survive a negative clause. Ordinary sales urgency stays in the background. Owner preferences can elevate ordinary newsletters without authenticating them. Dates use the original local receipt time. A conflicting weekday or several dates generally leaves the date unknown. A single stored date cannot capture an exact hour, both ends of a reschedule or a separate response deadline. Review the original message.

## One in-place upgrade to 0.8.1 from managed 0.7.1.1 or 0.8.0

[PR #27](https://github.com/leasks/daily-habits/pull/27) targets main. Keep this guide open separately while checking out the executable commit. **No merge or deployment has been performed.** Allow a quiet maintenance window, defer assignments and keep one private Bash login open as the ordinary deployment account. Run the numbered blocks one at a time. Read each expected result before continuing. Stop on any error, missing confirmation, unexplained difference or uncertain identity. Do not paste the whole guide into a shell. Do not use setup, deploy, bind, ledger-install, builder-install, a live evaluation, a new credential or a database reset.

### 1. Confirm the existing installation

~~~bash
cd "$HOME/aurora-source" && pwd
umask 077
sudo cat /opt/aurora/DEPLOYED
sudo grep -E '^(VERSION|SCHEMA) =' /opt/aurora/app/version.py
sudo test -f /etc/aurora/.managed && sudo test -s /etc/aurora/.database && echo Managed
aurora_sql() {
  sudo -u postgres psql -X -v ON_ERROR_STOP=1 -h /var/run/postgresql -p 5432 -d aurora -Atc "$1"
}
aurora_sql 'SELECT max(version) FROM aurora_versions'
~~~

Require managed 0.7.1.1 on schema 13 or 0.8.0 on schema 14 and the expected deployment marker. Record the installed SHA privately. Confirm it against your release records. The checkout can be at a different commit. Stop for a different baseline.

### 2. Verify the working services

~~~bash
installed_aurora() { sudo -u aurora make -s -C /opt/aurora "$@"; }
sudo systemctl is-active aurora.service
sudo systemctl list-timers --all 'aurora*' --no-pager
installed_aurora polling-status
sudo systemctl show aurora-calendar-sync.service aurora-jobs.service aurora-backup.service -p Id -p Result -p ExecMainStatus
sudo ss -ltnp 'sport = :8787'
settings_fingerprint() {
  sudo sha256sum /etc/aurora/aurora.env || return 1
  if sudo test -f /etc/aurora-ledger/ledger.env; then
    sudo sha256sum /etc/aurora-ledger/{ledger.env,ledger.digest} || return 1
  fi
}
before_settings=$(settings_fingerprint) && echo 'Private fingerprints captured'
~~~

Require a single working bot, expected timers, successful recent runs and intact settings. Empty successful polls are fine. For an active Ledger expect loopback only and a working authenticated page using your current tunnel. Stop if a unit is failed or a previously working component is missing. Keep fingerprints private.

### 3. Record timer, socket and service states

~~~bash
maintenance=$(mktemp -d "$HOME/aurora-maintenance.XXXXXXXX")
printf 'Keep this private path for recovery %s\n' "$maintenance"
state="$maintenance/units.json"
record_units() {
  for unit in aurora.service aurora-{jobs,calendar-sync,backup}.{service,timer} \
    aurora-ledger.service aurora-ledger-refresh.{service,timer} \
    aurora-{codex,engineering}.socket aurora-commission.{timer,service}; do
    printf '%s\n' "$unit"
    systemctl show "$unit" -p LoadState -p UnitFileState -p ActiveState
  done
}
record_units | tee "$maintenance/before"
systemctl list-units --state=active,activating,deactivating 'aurora-*@*.service' --no-pager
builder_files() {
  if sudo test -d /opt/aurora-builder; then
    sudo sha256sum /opt/aurora-builder/app/{builder_*,version}.py /opt/aurora-builder/codex \
      /etc/systemd/system/aurora-{codex*,engineering*,commission*}
  fi
}
builder_files > "$maintenance/builder.before"
sudo grep -E '^BUILDER_(AUTH_MODE|ALLOW_API_FALLBACK|SCHEDULED_ENABLED)=' /etc/aurora/aurora.env
~~~

Require inactive commission service and timer, timer disabled or absent, scheduling false or absent, no live assignment and unchanged approved authentication and fallback policy. Absent optional units are fine. Wait for one-shots to finish. Inspect any fingerprint errors. The private machine-readable snapshot in step 6 is the recovery input. The text copy here provides an independent comparison.

### 4. Review the checkout and branch state

~~~bash
git status --short --branch
git log -4 --oneline
git remote get-url origin | grep -Eq '^(https://github.com/|git@github.com:|ssh://git@github.com/)leasks/daily-habits(\.git)?$' && echo 'Expected origin'
test -z "$(git status --porcelain)" && echo 'Clean checkout'
git ls-remote origin refs/heads/main refs/heads/feature/aurora-day-eight
~~~

Require both confirmations and the intended repository. Preserve local edits. If the branch has been removed or main has changed, review the new state before selecting a release.

### 5. Fetch and pin the Day 8 release

~~~bash
base=c9d2591bbed56b2bb490bebd72007f1210ab69f5
candidate=16abd07a4bee274470d23ae3d1f5b1799753d3e3
git fetch --no-tags origin refs/heads/main:refs/remotes/origin/main \
  refs/heads/feature/aurora-day-eight:refs/remotes/origin/feature/aurora-day-eight &&
tip=$(git rev-parse origin/feature/aurora-day-eight) &&
git merge-base --is-ancestor "$base" origin/main &&
git merge-base --is-ancestor "$base" "$candidate" &&
git merge-base --is-ancestor "$candidate" "$tip" &&
git diff --quiet "$candidate" "$tip" -- app scripts ledger systemd builder sql tests Makefile .env.example 'requirements*.txt' &&
test -z "$(git status --porcelain)" && git switch --detach "$candidate" &&
test "$(git rev-parse HEAD)" = "$candidate" && echo 'Pin verified'
~~~

Require Pin verified. Only documentation should follow the pin. Never substitute a moving branch head for a reviewed SHA.

### 6. Review changes and seal the service record

~~~bash
git log --oneline "$base..$tip"
git diff --stat "$base" "$candidate"
git diff "$base" "$candidate" -- app scripts tests sql Makefile .env.example ledger systemd builder 'requirements*.txt'
git diff --name-only "$candidate" "$tip"
make check-update TARGET="$candidate"
optional_services() { /usr/bin/python3 -I scripts/maintenance.py "$1" "$state"; }
optional_services record
stat -c '%U %a %n' "$state"
~~~

Review changes before executing the new driver or helper. Expect proposed 0.8.1, schema 14, additive 014 only from schema 13 and no new migration on 14, unchanged requirements and unit files, and a new private 600 snapshot owned by you. Compare installed, enabled and active values with step 3. Resolve any drift before continuing. The helper rejects active assignments and enabled autonomous scheduling. The snapshot expires after 24 hours.

### 7. Run the synthetic demonstrations

~~~bash
make chief-of-staff-demo && make intelligence-demo && make time-demo
~~~

Use the existing development venv. If unavailable, complete step 8 first and repeat step 7. Expect simulated deliveries, 88 new assessments in seven days and 225 minutes of reporting with a 56-minute unverified scenario. No real messages or billed calls. The alias make email-intelligence-demo runs the same week. Do not start a demo on the occupied Ledger port.

### 8. Check development dependencies

~~~bash
.venv/bin/python -m pip check &&
.venv/bin/python -c 'import mcp, psycopg, pytest; print("Test imports OK")' &&
make lint && scripts/verify_units.sh && make ledger-test
~~~

Expect passing checks. This uses Python 3.11+, PostgreSQL tools, FFmpeg, ShellCheck and a private source venv. If source packages are missing, use `.venv/bin/python -m pip install -r requirements-dev.txt -r requirements-mailopoly.txt` in ~/aurora-source only and repeat both steps. Leave the installed environment alone. Stop for unresolved skips or errors.

### 9. Run the pinned upgrade plan

~~~bash
test "$(git rev-parse HEAD)" = "$candidate" && make upgrade-plan TARGET="$candidate" && make health
~~~

Require **Dry run complete**, all tests passing, healthy current installation and manifest `0fff06a4c8b2274e1fc424aa981335759984cda3dc1e0472b5cb107b4300b1b1`. The planner fetches the exact commit, checks its archive and uses a disposable database. Stop for a changed manifest, database identity warning, extra managed file or dependency mismatch.

### 10. Create and verify a trusted backup

~~~bash
sudo -u postgres env RETENTION_DAYS=9999 /opt/aurora/scripts/backup.sh &&
latest=$(sudo find /var/backups/aurora -maxdepth 1 -type f -name 'aurora-*.dump' | sort | tail -1) &&
printf 'Verify this NEW archive %s\n' "$latest"
~~~

Confirm that the filename corresponds to the newly created trusted archive before running the next block. Treat dumps as executable, sensitive material.

~~~bash
test -n "$latest" && sudo cat "$latest" > "$maintenance/backup.dump" &&
scripts/restore.sh --trust-dump "$maintenance/backup.dump" &&
rm -- "$maintenance/backup.dump"
~~~

Require PASS isolated restore and migration, plausible historical counts and empty Day 8 tables from 13 or retained Day 8 counts from 14. Keep the actual backup and a protected off-machine copy. Only the temporary verification copy is removed. Stop on any discrepancy.

### 11. Pause the relevant optional services

~~~bash
test "$(git rev-parse HEAD)" = "$candidate" && optional_services pause
systemctl show aurora-ledger.service aurora-ledger-refresh.{timer,service} \
  aurora-{codex,engineering}.socket aurora-commission.{timer,service} -p Id -p ActiveState
~~~

Expect optional units idle, no enablement changes. Wait and repeat if refresh is busy. Stop for an unexpected activation. Core worker and previously active core timers remain up during testing. Leave optional units paused through step 14.

### 12. Upgrade the core

~~~bash
test "$(git rev-parse HEAD)" = "$candidate" &&
test -z "$(git status --porcelain)" &&
make upgrade TARGET="$candidate"
~~~

Check the manifest again. At the first prompt type **TEST**. After passing tests, enter **16abd07a4bee** at the deployment prompt only. The driver takes a second backup, captures a previous snapshot, stops active core units for rotation, migrates, installs and checks recovery. Require **Verified** with the candidate and 0.8.1. On failure go to step 28. Do not repeatedly retry a partial rotation.

### 13. Verify the migration and configuration

~~~bash
make version && make health
aurora_sql 'SELECT max(version) FROM aurora_versions'
aurora_sql "SELECT relname,relrowsecurity,relforcerowsecurity FROM pg_class WHERE relname IN ('email_runs','email_seen') ORDER BY 1"
aurora_sql 'SELECT (SELECT count(*) FROM activities),(SELECT count(*) FROM email_progress),(SELECT count(*) FROM follow_ups),(SELECT count(*) FROM ai_usage)'
test "$before_settings" = "$(settings_fingerprint)" && echo 'Settings and Ledger credentials unchanged'
~~~

Require deployed SHA, schema 14, two rows with t and t, healthy worker and unchanged files. Compare counts with the pre-upgrade evidence allowing for new arrivals and normal retention. Stop if identity, authentication or prior data is in doubt.

### 14. Verify Telegram and calendar functionality

The calendar status command can contact the already configured personal iCloud account and show calendar names. Use a private terminal with the approved personal connection only. If that permission has changed, omit discovery and stop for review.

~~~bash
installed_aurora polling-status
installed_aurora calendar-status
systemctl show aurora-calendar-sync.service aurora-jobs.service -p Id -p Result -p ExecMainStatus
systemctl list-timers --all 'aurora*' --no-pager
~~~

In your **existing private bot chat** send these one at a time.

~~~text
/version
/status
/calendar
/today
~~~

Require the right release, one response per command, a plausible familiar plan and original active core timer states. An unchanged calendar can have an old row timestamp. Check the next successful feed separately. Stop if the bot is silent, calendar selection is unfamiliar or the worker is restarting. No manual delivery or sync is required.

### 15. Restore previously authorised Ledger services

~~~bash
stamp=$(date +%s)
optional_services ledger
systemctl show aurora-ledger.service aurora-ledger-refresh.timer -p Id -p UnitFileState -p ActiveState
if systemctl is-active --quiet aurora-ledger.service || systemctl is-active --quiet aurora-ledger-refresh.timer; then
  sudo systemctl show aurora-ledger-refresh.service -p Result -p ExecMainStatus
  sudo stat -c '%U:%G %a %y %n' /run/aurora-ledger /run/aurora-ledger/report.json
  test "$(sudo stat -c %Y /run/aurora-ledger/report.json)" -ge "$stamp" && echo 'Fresh report'
fi
~~~

The helper refreshes if the web service or timer was active and resumes only those previously active. Expect success, exit zero, Fresh report, aurora:aurora-report, directory 750 and report 640. A skipped condition can look successful. If freshness or permissions fail, stop the previously active web/timer again with `optional_services pause` and investigate. If absent or intentionally inactive, leave it that way.

### 16. Restore previously authorised supervised builder sockets

~~~bash
builder_files > "$maintenance/builder.after" &&
cmp "$maintenance/builder.before" "$maintenance/builder.after" &&
test "$before_settings" = "$(settings_fingerprint)" &&
echo 'Optional runtime and application settings unchanged'
systemctl show aurora-{codex,engineering}.socket aurora-commission.timer -p Id -p LoadState -p UnitFileState -p ActiveState
~~~

Continue only on a match and if previously active sockets still have your explicit supervised approval. If that approval has changed leave the sockets inactive. Never start a dispatcher or commission timer. For absent or originally inactive sockets the restore is a no-op.

~~~bash
optional_services sockets
systemctl show aurora-{codex,engineering}.socket -p Id -p ActiveState -p SubState
systemctl list-units --state=active,activating 'aurora-codex@*.service' 'aurora-engineering@*.service' --no-pager
~~~

Expect only previously active sockets listening, no running instance. This does not exercise authentication or validate credits. The independent package can have an older version file. Do not install, refresh a login or change API fallback to match a core version.

### 17. Verify existing Ledger authentication and SSH

For an originally active web service, on the mini run the following.

~~~bash
make ledger-status
sudo ss -ltnp 'sport = :8787'
curl --retry 6 --retry-connrefused --retry-delay 1 -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8787/
~~~

Expect 127.0.0.1 only and HTTP 401 before authentication. Compare the timer with its recorded state even if inactive. Reuse the existing tunnel. If disconnected, in a **separate terminal on your own computer** use the same SSH destination.

~~~bash
read -r -p 'Existing SSH destination ' mini
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8787:127.0.0.1:8787 "$mini"
~~~

Open http://127.0.0.1:8787/ and use the saved key in the login form. A new session is normal. Require a fresh authenticated Today, Inbox, Time, Opportunities, Progress and System. Stop for public binding, missing authentication, stale reports or changed credentials. Never paste the key into a URL, command or chat.

### 18. Confirm Mailopoly connectivity and scheduling

Return to the original shell. Only check existing approved **personal** accounts. The following prints no key or account list.

~~~bash
installed_aurora email-verify STAGE=local
sudo grep -E '^(MAILOPOLY_(ENABLED|SEARCH_VERIFIED|SCHEDULED|SYNC_INTERVAL_MINUTES|CONTENT_MODE)|EMAIL_ALERTS_ENABLED)=' /etc/aurora/aurora.env
systemctl is-active aurora-jobs.timer
~~~

Require the expected positive selection, SDK, allowlist, header and official endpoint. Privately confirm an unchanged read-only key, exact personal selection and current read-state attestation. Only then run the live account discovery below. It checks advertised search inputs without fetching a message page.

~~~bash
installed_aurora email-status
~~~

Require discovery, advertised indexed search, matching active accounts, existing verification and intended scheduling. The owner's earlier observation of one account and a 60-minute interval is historical. If access, identity, schema or unread preservation is uncertain, keep alerts and scheduling off and repeat the isolated synthetic read-only checks in [Mailopoly verification](docs/MAILOPOLY.md) before live use. Never assert verification by guesswork.

### 19. Review email processing statistics

~~~bash
installed_aurora email-report
~~~

This local aggregate check has no provider call. Compare /emailstatus, /emailreport latest and /emailreport 24h. Wait through the next normal scheduled search. Check for a successful new indexed window, plausible repeat counts and no outstanding failed or partial accounts. Zero new assessments with repeat scans can be normal. An old checkpoint with no Day 8 attempts proves nothing about the new worker.

### 20. Preview notifications without sending

~~~bash
installed_aurora email-alert-preview
~~~

Require Dry run and No delivery. Review examples privately. On first activation expect disabled. On an existing 0.8.0 setup compare with the prior gate. The preview uses existing open items to demonstrate wording. It cannot predict exactly which future messages will qualify. It sends nothing, advances no cursor and establishes no baseline.

### 21. Establish a silent notification baseline

**Existing 0.8.0 with alerts already active** — keep the switch and original baseline intact. Verify the established count, checkpoint and active settings. Skip staging and use step 22 only for deliberate changes. No message history is rescanned specifically for this patch. Already assessed items keep their decisions. Previously queued eligible items can still be delivered.

**First activation** — skip 21–22 to leave alerts off. Read the consolidated settings below first. Edit existing names in place, one assignment per name. Keep all unrelated settings. Change the interval to 15 minutes only if you approve the extra read frequency. Stage **EMAIL_ALERTS_ENABLED=true** with **EMAIL_ALERTS_MAX_PER_DAY=0** and **EMAIL_ALERTS_URGENT_MAX_PER_DAY=0**. Use important mode, grouping 15, holiday true if desired and sensitive mode generic or off. Leave both new AI switches false. Use the existing verified scheduled account selection.

~~~bash
reload_aurora() {
  installed_aurora email-report >/dev/null &&
  sudo systemctl restart aurora.service && make health
}
sudoedit /etc/aurora/aurora.env && reload_aurora
installed_aurora email-report
~~~

The next successfully completed window establishes the baseline for each account. A previously scheduled next attempt can still be an hour away. Wait through that time and any partial continuations, then run the following.

~~~bash
installed_aurora email-report
installed_aurora email-alert-preview
~~~

Require **Alerts on**, baseline equal to the selected count, fresh complete results, zero new queued mail digests and a closed gate. The zero cap blocks delivery. Important items observed **after** a mailbox establishes its baseline can wait behind that cap. Review them before lifting it. To start over, turn alerts off, wait for a full jobs tick showing baseline zero, then repeat. No cursor reset or historical import is needed.

### 22. Enable recommended personal email alerts

In the private chat inspect /proactive and /mode. Respect off or quiet if intentional. Briefings-only controls general proactive suggestions. A separate explicit mail opt-in can add digests in that mode. Inspect your shared allowance. Choose **EMAIL_ALERTS_MAX_PER_DAY=2** if ready. Leave EMAIL_ALERTS_URGENT_MAX_PER_DAY=0 unless you explicitly approve extra urgent capacity as explained below. Leave the switch true to keep the baseline.

~~~bash
sudoedit /etc/aurora/aurora.env && reload_aurora
installed_aurora email-alert-preview
installed_aurora email-report
~~~

Expect baseline intact. An open gate means eligible, never guaranteed. If quiet, protected, busy, away with alerts excluded or at the cap, expect a hold. First delivery should concern a genuinely new item. Turn alerts off immediately for unexpected history or overly revealing text.

### 23. Configure optional AI capabilities

No change is needed for local advice. Inspect /ai first. For an optional paid trial, verify API billing and current rates privately, keep existing limits and use /ai smart in Telegram. Choose **one** desired switch from the configuration below. For example, enable OPPORTUNITY_AI_ENABLED for /assess. Leave EMAIL_AI_ENABLED off unless you separately consent to releasing aggregate counts. Enable briefing synthesis independently. This block is only for a deliberate configuration change.

~~~bash
sudoedit /etc/aurora/aurora.env && reload_aurora
installed_aurora intelligence PERIOD=today
~~~

Require only intended permissions and the expected budget. Stop for unknown billing authority, unexpected external permissions or an unpriced test you have not budgeted for. Do not paste a key in shell history or use the builder as an inference provider.

### 24. Verify AI usage and budget reporting

~~~bash
installed_aurora intelligence PERIOD=today
installed_aurora intelligence PERIOD=week
installed_aurora intelligence PERIOD=month
~~~

Compare /aiusage, /aiusage week, /aiusage month and /why in private Telegram. Expect recorded routes, attempts, completed calls, validations, tokens, reservations, estimates and remaining allowance. A zero local count or unknown price is possible. Reports incur no new inference charge. Stop optional AI if limits, provider invoices or permissions disagree.

### 25. Confirm autonomous builder scheduling remains disabled

~~~bash
systemctl show aurora-commission.timer aurora-commission.service -p Id -p LoadState -p ActiveState -p UnitFileState
systemctl show aurora-{codex,engineering}.socket -p Id -p ActiveState -p SubState
sudo grep -E '^BUILDER_(AUTH_MODE|ALLOW_API_FALLBACK|SCHEDULED_ENABLED)=' /etc/aurora/aurora.env
record_units > "$maintenance/after"
diff -u "$maintenance/before" "$maintenance/after"
~~~

Require commission timer disabled or absent, dispatcher inactive, scheduling false or absent, original supervised socket state and unchanged authentication and fallback. Recheck transient one-shot differences when idle. Investigate any persistent difference. No smoke test or assignment.

### 26. Verify the next scheduled processing cycle

~~~bash
date -Is
systemctl list-timers --all 'aurora*' --no-pager
systemctl show aurora-jobs.service aurora-calendar-sync.service -p Id -p Result -p ExecMainStatus -p ExecMainExitTimestamp
installed_aurora email-report
installed_aurora polling-status
~~~

Repeat after the reported next attempt and another minute tick. Expect a newer attempt, completed checkpoint when coverage is valid, fresh Ledger after refresh and healthy polling. For a naturally arriving important item compare receipt, detection, queue and private delivery. Check /email E15 using the actual item number. A timer success alone cannot prove any of those stages. A quiet cycle with no eligible item is valid. Never manufacture urgency to test production.

### 27. Disable individual new capabilities

Use the corresponding line only. EMAIL_ALERTS_ENABLED=false stops new mail digests. EMAIL_ALERTS_DURING_HOLIDAY=false suppresses the holiday option. EMAIL_ALERTS_SENSITIVE_MODE=off excludes private notices. EMAIL_AI_ENABLED=false, OPPORTUNITY_AI_ENABLED=false and BRIEFING_AI_ENABLED=false act independently. MAILOPOLY_SCHEDULED=false stops future scheduled retrieval. For a complete mail stop turn off alerts, scheduling and MAILOPOLY_ENABLED. /ai local stops enhanced conversation. Use VOICE_ENABLED=false and DAILY_BUDGET=0 for a hard local API stop.

~~~bash
sudoedit /etc/aurora/aurora.env && reload_aurora
installed_aurora email-report
installed_aurora intelligence PERIOD=today
~~~

Let a full tick complete before re-enabling. Expect baseline zero for selected accounts after alerts are disabled. An in-flight request may finish. For urgent revocation use the provider directly. No purge is needed.

### 28. Recover or roll back only if necessary

A plan failure changes no services. If optional units were paused and the original core is verified intact, use the existing snapshot to restore steps 15–17. A failed rotation attempts recovery. Inspect the actual installed marker, schema and health first. **Do not roll back twice.**

~~~bash
make version
make health
aurora_sql 'SELECT max(version) FROM aurora_versions'
sudo cat /opt/aurora/DEPLOYED
sudo cat /opt/aurora-releases/previous
record_units
~~~

For deliberate code rollback require a verified 0.8.1 installation on 14, a known compatible 0.7.1.1 or 0.8.0 previous snapshot, and a verified backup. First set EMAIL_ALERTS_URGENT_MAX_PER_DAY=0 and use step 27 to disable new features, disable paid processing and let the jobs and delivery workers clear pending notices. Restore any original interval and preserve authentication. Record a fresh pre-rollback fingerprint with `before_settings=$(settings_fingerprint)` after reviewing intentional edits. Repeat step 10. If the old state file is expired, establish a **new** private record following steps 3 and 6 while healthy, before pausing. Never replace the record of previously active units with a paused snapshot.

~~~bash
prior=$(sudo cat /opt/aurora-releases/previous)
if [[ "$prior" =~ ^[0-9]+T[0-9]+Z-previous$ ]]; then
  sudo cat "/opt/aurora-releases/$prior/DEPLOYED"
  sudo cat "/opt/aurora-releases/$prior/ACTIVE"
fi
aurora_sql "SELECT count(*) FROM outbox WHERE turn_ref LIKE 'job:mail:%' AND sent_at IS NULL AND expires_at>now()"
~~~

Require the correct old marker and no unexpired mail outbox entries. After inspecting the snapshot, use the **Day 8 source driver**.

~~~bash
test "$(git rev-parse HEAD)" = "$candidate" &&
optional_services pause &&
make rollback
~~~

Type **ROLLBACK** only at the confirmation prompt. Require Verified with the earlier deployed code. Schema **stays at 14**. The source version remains 0.8.1. Verify again before selectively resuming.

~~~bash
make version && make health
aurora_sql 'SELECT max(version) FROM aurora_versions'
installed_aurora polling-status
systemctl list-timers --all 'aurora*' --no-pager
~~~

Repeat steps 14–17 and 25 using the old feature set. Compare Ledger credentials and builder files with the original record. Keep Day 8 switches off. If the snapshot, schema, data, active list or automatic recovery is uncertain, keep optional services paused. Preserve the dumps, private records and deployment markers for manual recovery. Never restore over a live database or run a down migration.

## Settings in one place

**Required new settings** — none. Keep the existing managed environment, owner, timezone, API limits, read-only key, precise personal mailbox selection, verified channel assumptions, holiday and protected time. Preserve the Ledger environment and digest, supervised authentication method, API fallback policy and disabled scheduling. No secrets belong in this guide.

**Complete set of new optional settings with shipped defaults** — edit /etc/aurora/aurora.env using sudoedit only. Do not paste this file into a shell or replace the working environment.

~~~dotenv
EMAIL_ALERTS_ENABLED=false
EMAIL_ALERTS_MODE=important
EMAIL_ALERTS_MAX_PER_DAY=3
EMAIL_ALERTS_URGENT_MAX_PER_DAY=0
EMAIL_ALERTS_GROUP_MINUTES=15
EMAIL_ALERTS_DURING_HOLIDAY=true
EMAIL_ALERTS_SENSITIVE_MODE=generic
OPPORTUNITY_AI_ENABLED=false
EMAIL_AI_ENABLED=false
~~~

**Recommended steady state after steps 18–22** — this example includes existing options. Adopt the interval only after observing successfully completed pages. Keep any stricter existing privacy or spending choices. Important includes urgent. The alternative mode is urgent. The sensitive alternative is off.

~~~dotenv
MAILOPOLY_SYNC_INTERVAL_MINUTES=15
MAILOPOLY_CONTENT_MODE=metadata
MAILOPOLY_INCLUDE_BULK=false
EMAIL_ALERTS_ENABLED=true
EMAIL_ALERTS_MODE=important
EMAIL_ALERTS_MAX_PER_DAY=2
# Optional extra interruption. Keep zero to preserve the existing ceiling.
EMAIL_ALERTS_URGENT_MAX_PER_DAY=1
EMAIL_ALERTS_GROUP_MINUTES=15
EMAIL_ALERTS_DURING_HOLIDAY=true
EMAIL_ALERTS_SENSITIVE_MODE=generic
OPPORTUNITY_AI_ENABLED=false
EMAIL_AI_ENABLED=false
BUILDER_SCHEDULED_ENABLED=false
BUILDER_ALLOW_API_FALLBACK=false
# Retain existing QUIET_START and QUIET_END values.
# Retain DAILY_NOTIFICATION_LIMIT unless explicitly reserving capacity below.
# Preserve DAILY_BUDGET, MONTHLY_BUDGET and CONVERSATION_DAILY_CAP.
~~~

**Urgent capacity is an explicit choice.** EMAIL_ALERTS_URGENT_MAX_PER_DAY allows 0–5 extra urgent digests per local day after normal capacity runs out. It defaults to zero. Zero here leaves ordinary urgent delivery possible. Positive values can exceed both the ordinary mail cap and the shared daily limit. To preserve a hard total of four while reserving one urgent slot, deliberately set DAILY_NOTIFICATION_LIMIT=3 and EMAIL_ALERTS_URGENT_MAX_PER_DAY=1. This reduces room for ordinary jobs. For an unchanged hard limit leave overflow at zero. Either DAILY_NOTIFICATION_LIMIT=0 or EMAIL_ALERTS_MAX_PER_DAY=0 blocks **all** mail digests even with overflow configured. Keep both builder switches false and leave supervised authentication unchanged.

The defaults for existing scheduled retrieval are off and a 60-minute interval. Existing installations must already have MAILOPOLY_ENABLED, MAILOPOLY_SEARCH_VERIFIED and MAILOPOLY_SCHEDULED true for automatic retrieval, with a valid key and explicit MAILOPOLY_ALLOWED_ACCOUNTS. Do not widen MAILOPOLY_EMAIL_ONLY_ACCOUNT. Snippet mode can inspect up to 400 returned characters locally if explicitly chosen. Default row budget is 50 shared between accounts. Partial pages resume after five minutes. The scheduled interval is measured from a completed attempt. Connection and search failures back off from five minutes up to six hours. Keep the existing jobs timer.

### What interrupts you

A new inbound request, changed arrangement or time-sensitive obligation can qualify. Promotional urgency alone does not. Age must be under 18 hours. Initial windows and content at or before each activation cutoff stay silent. A later delayed result can qualify only with a recent enough receipt. A repeated event within 48 hours in the same account is suppressed by a thread or subject, sender, evidence and date signature. Rewritten messages can slip through, and similar events can be combined.

The next minute tick after a completed check can queue an urgent digest. Other important items wait for grouping. Up to three items share a digest. Urgent mail skips routine cooldown but waits at least 15 minutes after another urgent queue on the same local date. The shared DAILY_NOTIFICATION_LIMIT reserves one slot. With a limit of four and two jobs already recorded, there is room for one extra digest. Queues count even if they expire. Quiet hours, /mode quiet, protected blocks, timed calendar occupancy, holiday choices, capacity and incomplete windows can delay or suppress delivery. /proactive off blocks extra digests. A queued digest expires in 30 minutes. A stale member is removed and the remaining buttons and ordinals are rebuilt in the same slot. A global permission change or no remaining members stops the whole digest. Retries after an ambiguous network acknowledgement can duplicate a send. Provider delay and partial coverage can miss a deadline entirely.

**Example from the simulated private Telegram delivery**

> **Urgent personal email**
>
> 1. Football · A response appears to be requested · mentions Sat 27 Jun. Decide whether to reply. · E15
>
> Received 26 Jun 13:39 · checked 13:40
>
> 2. Travel · Possible change or cancellation · mentions Fri 26 Jun. Review calendar manually. · E23
>
> Received 26 Jun 13:38 · checked 13:40
>
> 3. Private correspondence · details withheld. Review your personal mailbox. · E13
>
> Received 26 Jun 13:35 · checked 13:40

Select Details for one item in a group. More detail, Remind tomorrow, Add commitment, Already handled and Dismiss are local actions. A private item reveals timing and existence. Suppress a recognised topic with /emailpreferences category delivery quiet, or disable all generic private alerts. Rules apply to future intake. Use /emailpreferences to inspect codes and /emailpreferences remove CODE to reverse one. The category delivery rule also covers delivery problems. Existing evidence is not reclassified. Verify an important sender independently.

### What AI can cost

- **No extra Aurora model spend** for local filtering, alerts, browser views, arithmetic or local /assess. Telegram, Mailopoly and other services retain their own terms. A ChatGPT subscription and supervised Codex billing remain separate from the existing OpenAI API account.
- /ai local keeps enhanced reasoning off. For no Aurora API spend set DAILY_BUDGET=0 and VOICE_ENABLED=false as well. An absent AI_PROCESSING_MODE preserves legacy behaviour. /ai smart or /ai first stores an owner override. /mode changes reply style separately. Smart can send a short eligible trade-off, relevant recent context, approved memories and selected manual evidence. Simple durations generally stay local. Classification and voice have their own routes.
- BRIEFING_AI_ENABLED=true allows an eligible morning, evening or weekly narrative during initial delivery in an enhanced mode, with enough evidence and budget. The local briefing can contain calendar and mail information. The model receives a separate bounded packet excluding imported correspondence, raw work and calendar titles. Full holiday mode stays local. Additional proactive synthesis has separate gates including PROACTIVE_DAILY_CAP. No narrative is generated by Ledger.
- OPPORTUNITY_AI_ENABLED=true lets an explicit /assess request an experiment choice using numerical evidence, action, effort, friction, costs, confidence and enjoyment signals for an eligible personal routine. EMAIL_AI_ENABLED=true permits an explicit /emailinsight using seven-day assessment, bulk, repeat, incomplete and request counts. Both use the existing conversational model. Only an allowed trial with a valid summary reference and confidence is accepted. Local text supplies the suggestion. No single email, excerpt, address, employer record or assignment goes into these packets.
- Use the current project's actual INPUT_USD_PER_MILLION and OUTPUT_USD_PER_MILLION. Multiply tokens by the respective rates, add and divide by one million. **Illustration only** at hypothetical rates of USD 2 and USD 8, a 1,000-input, 150-output call costs an estimated USD 0.0032. Two uncached calls daily for 30 days would be USD 0.192. Three similar daily calls would be USD 0.288. These figures exclude other traffic. Real pricing is unknown here. Never infer it from a model name.
- REQUEST_RESERVE defaults to USD 0.05 and can be increased by the calculated bound. A positive MONTHLY_BUDGET or CONVERSATION_DAILY_CAP adds a ceiling. Zero for either means no extra ceiling. A daily budget of zero blocks calls. Uncertain and unpriced attempts can consume a reservation. Reuse of a validated cached choice can avoid a call. Compare actual invoices. Keep existing ceilings until you can judge value.

## Things to say in Telegram

Use examples individually. Logging examples create personal records. State-changing examples are alternatives. Use them only when true. For the second group, first open a single current item unless the example selects an ordinal. Direct replies can refer to a retained turn for 12 hours. Implicit context lasts up to two hours. Refresh stale controls.

| # | Try saying | Expected focus |
|---|---|---|
| 1 | Anything important in my email? | Important and urgent items |
| 2 | What have I missed today? | Today's selected open correspondence |
| 3 | What's happened since I last checked? | First observations since a retained delivered inbox view, otherwise recent items |
| 4 | Any important messages while I'm on holiday? | Current leave period |
| 5 | What do I need to respond to? | Requests |
| 6 | Have I forgotten to reply? | Possible unanswered requests |
| 7 | Do I owe anyone a response? | Response list |
| 8 | Who am I waiting for? | Waiting list |
| 9 | Who am I waiting to hear from? | Outstanding replies |
| 10 | Have I promised to send anything? | Confirmed and tentative correspondence commitments |
| 11 | Any promises this week? | This week's mail promises |
| 12 | Any subscriptions coming up for renewal? | Bills and renewals |
| 13 | Any bills I should look at? | Same filtered view |
| 14 | Anything I need to do before the weekend? | Dated items |
| 15 | What's coming up next week? | Upcoming plans and dated correspondence |
| 16 | How much junk mail have I had? | Seven-day filtering report |
| 17 | What personal admin could I automate? | Local administration patterns |
| 18 | Tell me more about the second one. | Second listed item |
| 19 | Tell me more about the first email. | First listed item |
| 20 | Why was that marked important? | Evidence and confidence |
| 21 | Why wasn't I notified about that? | Retained alert disposition |
| 22 | Is that booking in my calendar? | Tentative comparison |
| 23 | Remind me about that tomorrow. | Defer until tomorrow's review |
| 24 | Chase that next Tuesday. | Bring back on a local date |
| 25 | I'm waiting for them. | Mark waiting locally |
| 26 | I accept that. | Confirm a local follow-up |
| 27 | I've already dealt with that. | Complete locally |
| 28 | That's already sorted. | Complete locally |
| 29 | That isn't my responsibility. | Dismiss |
| 30 | This sender is important. | Future priority preference where evidence remains |
| 31 | Keep this type of correspondence private. | Future category rule |
| 32 | Flag subscription renewals. | Prioritise renewal mail |
| 33 | Don't notify me about ordinary delivery updates. | Quiet the delivery category |
| 34 | Which routine should I simplify? | Review a personal pattern |
| 35 | Should I change my biggest time commitment? | Review the leading eligible opportunity |
| 36 | Just finished 45 minutes of reporting. | Relative interval |
| 37 | About an hour of gardening this morning. | Approximate effort |
| 38 | Spent between 1.5 and 2 hours reading. | Uncertain duration band |
| 39 | Starting to work on Aurora. | Open a named session |
| 40 | Just finished working on Aurora. | Finish a matching session |

For a precise target, use /email E15, /email E15 waiting, /email E15 confirm, /email E15 done or /email E15 dismiss with your real item number. Owner and message checks still apply. Timing and status changes affect local records only.

## Seven days to decide whether it helps

- [ ] **Day 1** Compare the last indexed check with the native mailbox and note any delays. Confirm that baseline activation sent no historical mail.
- [ ] **Day 2** Sample a few routine newsletters and actual requests in the source. Record misses without copying private text into chat.
- [ ] **Day 3** Review one genuine notification's receipt, check and delivery times. Verify sensitive previews, quiet time and holiday behaviour. If no event occurs, mark delivery untested.
- [ ] **Day 4** Use a reminder or waiting state for a real follow-up. Check a calendar suggestion without altering the source. Reverse any unwanted rule.
- [ ] **Day 5** Compare /aiusage week with the provider account. Identify one decision improved by advice. Leave unnecessary external routes off.
- [ ] **Day 6** Compare Ledger Inbox and Telegram at similar snapshot times. Review one routine, estimate setup and upkeep, and protect an activity you enjoy.
- [ ] **Day 7** Count useful alerts, false alarms and missed requests. Keep, quiet or disable categories. Confirm the backup and calendar timers, check the next weekday after leave, and count only verified net time recovered.

## Technical audit of the starting point

The reviewed main tree includes the 0.7.1.1 release. The owner's report of a successful checkpoint, one observation and low token use was a lead for investigation. No live state was inferred.

1. **AI entry points.** The private Telegram receiver persisted the inbox and cursor. The worker dispatched through activities, dialogue and memory. Eligible SMART and AI_FIRST questions, complex notes, /ask, enabled coaching, legacy classification, transcription and eligible review synthesis used the existing AI client. Workday aggregation and proactive synthesis had independent controls.
2. **Bypasses.** Slash commands, existing local intents, short simple SMART observations, private exclusions, unshared context, disabled modes, absent credentials and budget checks could all prevent generation. A local reply alone could not distinguish them. Time spent writing a message does not predict tokens.
3. **Deterministic work.** Ownership, corrections, duration and session arithmetic, commitments, approval, preferences, calendar evidence, verified savings and delivery gates belong in application logic. Day 8 keeps them there.
4. **Where reasoning helps.** Short trade-offs, an elliptical continuation, comparing alternatives and choosing a reversible experiment benefit from context. Day 8 expands those routes, keeps simple logs brief and checks evidence and model output. Sparse or ambiguous evidence can still require a specific follow-up.
5. **Missing observations.** Search returned more than the narrow set of retained findings. Conservative bulk and sensitivity patterns, missing keywords, exclusions and duplicate reduction could all remove items. Discarded prose was unavailable for retrospective analysis. New first-assessment counters explain future filtering.
6. **Coverage.** Owner-scoped hashed sources and thread evidence, account progress, a session lock, UTC date windows with at least 24 hours of overlap and committed offsets supported replay. Discarded IDs previously lacked a general seen ledger. New short-lived identities account for them. Incomplete pages retain progress without advancing the last completed checkpoint.
7. **Prior notifications.** Selected open observations could appear in digests or existing attention handling. An indexed important message alone lacked a dedicated post-ingestion alert decision, silent activation cutoff and audited delivery. Day 8 uses the existing outbox.
8. **Leave and quiet.** Local schedules already adapted Workday and general attention to absence, quiet settings and availability. Full leave reduced routine prompts. The new personal alert policy is independently configurable and still honours stop, time and eligibility checks.
9. **Failure visibility.** The shared jobs timer invokes tick every minute. Local jobs commit before scheduled email search. The CLI catches email exceptions so a successful one-shot can coexist with incomplete mail processing. Day 8 records scheduler and calendar success markers separately from per-account search stages, backoff and completion.
10. **Costs.** ai_usage held reference, model, role, token counts, reservations and estimates. reply_metrics distinguished generated, local, fallback and delivered outcomes. Reservations use advisory lock 831209 before network work. Day 8 adds visible routing reasons, assessment roles, budget headroom and the latest completed call. Display periods are local. Spending windows use UTC.

## Verification record

| Item | Evidence |
|---|---|
| Verified base | main `c9d2591bbed56b2bb490bebd72007f1210ab69f5`, PR #25, tree identical to `ea17134c1a12568512a347a28905e256630d87d2` containing `c5fa79cf08408674545f4eaa0d41b63953115a76` |
| Branch and review | feature/aurora-day-eight · [PR #27](https://github.com/leasks/daily-habits/pull/27) against main. Open for independent review |
| Final executable candidate | `16abd07a4bee274470d23ae3d1f5b1799753d3e3`. Subsequent documentation commits are outside the executable manifest |
| Version and schema | 0.8.1 · 14 unchanged for 0.8.0, 13 → 14 via sql/migrations/014_inbox.sql registered in sql/migrate.sql. Forced owner RLS on email_runs and email_seen. Added activation cutoff to email_progress and importance and withheld fields to follow_ups. Version-column read granted for status |
| Dependencies | No requirements or unit changes. Existing optional mcp 1.30.0 installed in the private development venv. No new provider |
| Baseline | 0.8.0 had 848 passing tests. Patch starts at bd9b13c on PR #27. An unnecessary baseline run was stopped after 64 tests. Targeted checks preceded one complete pinned run |
| Final pinned planner | make upgrade-plan fetched the candidate, checked the manifest and dependencies, and ran the full disposable suite from the archive. **898 passed, 0 skipped**, one Starlette TestClient httpx deprecation warning. Dry run complete. Pip disabled its unwritable download cache |
| Static checks | make lint passed Ruff, format, Bash syntax and ShellCheck. scripts/verify_units.sh passed the adapted user-mode unit set. Earlier 0.8.0 isolated system-mode systemd-analyze verification passed the three original Ledger units. No real system manager activation |
| Demos | 0.8.1 chief-of-staff-demo passed. Earlier 0.8.0 intelligence-demo, time-demo, demo, conversation-demo, passive-capture-demo, usability-demo, proactive-demo and telegram-menu-preview passed. Synthetic Ledger browser fixture and 26 Ledger tests passed. No builder launch, paid evaluation or live menu change |
| Operator examples | On 0.8.0 ran all 40 examples through the local handler on a disposable copy of the demo dataset and inspected the responses. For 0.8.1 checked 36 Bash blocks with bash -n and validated both settings examples against the application configuration. These are offline checks only |
| Browser | 0.8.0 evidence retained for unchanged views. Headless Chromium and Playwright exercised six views at four sizes, one active navigation link per view and no horizontal overflow. Switched all three Inbox periods. Synthetic evidence below |
| Upgrade rehearsal | Two separate disposable PostgreSQL clusters used real ea17134 (0.7.1.1) and 681ce2d (0.8.0) archives. Both passed fixture backup, staging, migration and preserved activity, follow-up, source, checkpoint and outbox checks. The 14 → 14 rehearsal also checked the existing alert baseline and seen count. Host privileges, service activation and health calls were simulated |
| Rollback rehearsal | Both previous file sets were restored on schema 14 and read the retained inbox. These two isolated runs are separate from the pinned suite |
| Recovery coverage | Suite exercised release failures, incompatible schema guard, optional units present and absent, supervised socket states, forced RLS, migration and isolated backup/restore paths. Transfer export suppresses pending alerts, clears baselines and invalidates pending assignments in staging. No production restore |

### Synthetic results

Two selected personal fixture accounts, seven days. These are measurements from the demo, independent of the owner's inbox.

| Measure | Last 24 hours | Seven days |
|---|---:|---:|
| Mailbox attempts / incomplete | 10 / 5 | 22 / 5 |
| Returned / validated | 105 / 104 | 141 / 140 |
| Repeat scans / newly assessed | 52 / 52 | 52 / 88 |
| Urgent / important | 3 / 7 | 3 / 7 |
| Informational / bulk | 7 / 30 | 25 / 48 |
| Withheld only / unsafe / uncertain | 3 / 1 / 1 | 3 / 1 / 1 |
| Private flag across classes | 5 | 5 |
| New follow-ups / collapsed duplicates | 17 / 0 | 23 / 12 |
| Digests queued / simulated delivered | 2 / 2 | 2 / 2 |
| Deferred items at snapshot | 4 | 4 |

Seven days contained 17 indexed attempts, four partial and one invalid. Three detected requests, one possible promise and one waiting item overlap the classification totals. In the seven-day partition, 3 + 7 + 25 + 48 + 3 + 1 + 1 = 88. Private is counted separately. One returned row failed validation. 140 validated rows split into 88 first assessments plus 52 repeats. The same item in two mailboxes can count twice. Short retention can reduce historical alert evidence. No claim of complete mailbox coverage.

### Browser evidence

| Screen | Desktop | Tablet | Phone | Small phone |
|---|---|---|---|---|
| Inbox | [1440 × 1000](docs/ledger/inbox-1440.png) | [1024 × 768](docs/ledger/inbox-1024.png) | [390 × 844](docs/ledger/inbox-390.png) | [375 × 812](docs/ledger/inbox-375.png) |
| System | [1440 × 1000](docs/ledger/system-1440.png) | [1024 × 768](docs/ledger/system-1024.png) | [390 × 844](docs/ledger/system-390.png) | [375 × 812](docs/ledger/system-375.png) |

### Limits and outstanding checks

- Search offsets can shift, timestamps and channel assumptions need continued operator validation, and a connection error alone cannot reliably distinguish rejected credentials from throttling. Short-lived retained counters start on upgrade. No historical reconstruction.
- The local rules are English-language heuristics. Quoted text, ambiguous dates, deceptive senders and complex threads can defeat them. Calendar comparison uses a single supported date and at least two shared words within a week either side. It cannot confirm attendance. Privacy matching can over-filter or miss sensitive language. Details of ordinary subjects can reach Telegram.
- Category quieting and global generic/off choices provide coarse privacy controls. There is no separate taxonomy of medical or financial exceptions, full-body processing, per-message AI, background AI inbox sweep or autonomous reassessment of old records. Event grouping and capped delivery favour fewer interruptions. A permission change that cannot be verified from retained evidence suppresses affected items conservatively. Delivery cannot retract a message already in flight.
- Ledger deliberately receives aggregates and local evidence. It cannot replay the generated Telegram narrative, inspect real socket or sign-in state, confirm a backup, contact providers or launch a task. System health draws from retained evidence and may show unknown. No production metrics are simulated on the server.
- The personal experiment selector evaluates the leading eligible routine. It cannot establish causal benefit. Workday opportunities remain high-level and local. Five 45-minute reporting sessions yield 225 minutes and a 56-minute scenario. Three comparable Workday summaries yield 135 and 34 minutes. Neither is verified Time Dividend.
- Pending operator evidence includes host systemd behaviour, sudo and managed-file permissions, trusted backup recovery, actual SSH and Ledger authentication, Telegram callbacks and unread preservation, selected personal index latency and accuracy, leave and quiet outcomes, the next calendar and backup runs, and voluntary assessment of model quality and billing. No live account, employer, subscription, assignment or production test was used.

See [filtering](docs/EMAIL_INTELLIGENCE.md), [delivery](docs/EMAIL_NOTIFICATIONS.md), [AI routing](docs/AI_INTELLIGENCE.md), [costs](docs/AI_COSTS.md), [Ledger metrics](docs/LEDGER_METRICS.md) and [future review questions](docs/DAY_NINE.md).
