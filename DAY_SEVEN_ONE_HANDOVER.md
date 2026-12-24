QUICK START FOR STEPHEN
=======================

**Aurora 0.7.1.1 · schema 13 · existing Ledger installation**

**Corrective release for PR #25.** Upgrade directly from 0.7.0 or 0.7.1. Skip the earlier 7c95373 build. Keep your existing installation, database, Telegram binding, calendar, Mailopoly settings, Ledger key, SSH tunnel and port. No schema or package changes. [Go to the upgrade procedure](#upgrade-a-working-installation).

Tell Aurora how long something took. You can leave out the clock times. “Just finished 45 minutes of reporting” sent at 14:30 puts it at 13:45–14:30 even if a voice note is processed later. “About 45 minutes on reporting earlier” counts too. You can leave that entry exactly as it is.

Before, Ledger led with confirmed clock intervals. A duration could be saved successfully yet disappear from the ring. The parser recognised a narrow set of recent endings. A follow-up in the placement flow deliberately offered an estimate for approval. Weekly opportunities compared an entire week's placed time against just one floating record and overlooked Workday observations.

Now **recorded effort** includes completed personal activities with reported durations. **Accounted clock time** counts shared minutes once and shows what approximate intervals add. Estimated effort is a subset. Professional reports appear separately because they can overlap personal logs. No empty period implies inactivity. The 25% scenario is a planning assumption. Only comparable, explicitly verified results after costs count as time recovered.

[Today](docs/ledger/today-1440.png) · [Time](docs/ledger/time-1440.png) · [Opportunities](docs/ledger/opportunities-1440.png) · [Phone](docs/ledger/today-390.png) · [Detailed rules](docs/LEDGER_METRICS.md)

### Independent review corrections

| What you send | Previous interpretation | 0.7.1.1 |
|---|---|---|
| Just finished 1.5 hours reporting | 300m | 90m |
| Just finished 1 hour 30 minutes of reporting | 60m | 90m |
| Just finished 1h 30m reporting | 60m | 90m |
| Just finished 1hr 30mins of reporting | 60m | 90m |
| Just finished 1 hour and 30 minutes of admin | Two activities | One 90m activity |
| 45 minutes reporting do not automate this | Automation suggested | 45m retained, automation excluded |
| 45 minutes of reporting I don't want to delegate | Delegation suggested | 45m retained, delegation excluded |

“Just finished 90 minutes on Aurora” closes a matching open timer. A difference of up to five minutes uses the reported duration ending at the stated or message time. Above five minutes the session stays open for clarification. Use /correct ID followed by the duration to resolve it, or finish without a duration to use the timer. The existing 12-hour guard still applies.

A refusal applies to its action and topic in the seven-day opportunity window. “Don’t automate this, but I could delegate it” still allows delegation. A reply to an unambiguous recent observation can change its flags. Use /undo immediately to reverse it. To keep an entire opportunity off the list use /dismiss reporting, substituting the topic. This update creates no permanent global preference or execution approval.

Use a decimal point, for example 1.25h. Partial minutes round to the nearest minute with halves up. The parser treats “an hour and 30 minutes reading” as one duration and “an hour reading and 30 minutes gardening” as two. For an ambiguous input, resend with explicit units. If you already ran 0.7.1, use /timeline and /correct ID 90 minutes to fix a misread duration. Check split activities individually before correcting or skipping duplicates. Historical logs are left unchanged.

### Messages to try

Send individual messages privately. The start, finish and correction examples belong together. Replace example record numbers with the actual ones in /timeline. Keep work descriptions general.

~~~text
Just finished 45 minutes of reporting
I’ve just spent an hour at the gym
Just done 20 minutes of admin
Been working on Aurora for the last two hours
I’ve just finished working on Aurora for 90 minutes
Spent the last half an hour reading
Just finished a two-hour meeting
Just back from a 45 minute walk
That’s another 30 minutes on emails just finished
Started gardening at 13:00 and just finished
Finished my meeting at 14:00, lasted 45 minutes
Finished my meeting 15 minutes ago, lasted an hour
Started work two hours ago and just finished
Just finished about 30 minutes of email
Probably spent two hours doing Christmas shopping
Roughly an hour in the gym this morning
About 45 minutes on reporting earlier
Spent 45 minutes on emails today
An hour of admin this morning
Yesterday I spent two hours working on Aurora
Had a 30 minute catch-up after lunch
Just finished an hour of admin followed by 30 minutes of emails
Spent an hour reading and 45 minutes gardening today
Spent two hours travelling including 30 minutes of calls
Worked on Aurora from 23:30 to 00:15
Starting to work on Aurora
Just finished
Actually I finished at 11:20
Starting gardening
Cancel that activity
Just finished gardening
45 minutes
/correct 42 30 minutes
/undo
/workday 45 minutes reporting, automate this
/workday Two hours reporting including one hour of meetings, of which 30 minutes useful
~~~

For the correction example start before 11:20 and finish after it. An unmatched named finish offers 15, 30, 45 or 60 minutes, Other or Leave duration unknown. Text works too. A plain duration answer refers to the recent question. A timer remains open across restarts. Use /undo immediately after finishing to reopen it. Multiple matches need a name. Check sessions longer than 12 hours manually using /correct ID followed by the elapsed minutes. Use one Workday example per day. Preserve existing exclusions.

## Upgrade a working installation

Recommendation — review the pull request, run the dry run and verify a trusted backup first. No production changes have been made. The file rotation, rollback, synthetic refresh and release checks were rehearsed in isolation. Real sudo, system manager, credentials, production backups, SSH and integrations still require the operator. Do not run setup, deploy, bind, ledger-install or key generation. Keep the builder disabled throughout. Use Bash as your normal account. Keep terminal A open and use a second login B for the short Ledger pause. Stop at any unexpected result.

### 1. Inspect the installation in A

~~~bash
cd ~/aurora-source
make version
sudo cat /opt/aurora/DEPLOYED
sudo test -f /etc/aurora/.managed && sudo test -s /etc/aurora/.database && echo 'Managed'
sudo -u postgres psql -X -h /var/run/postgresql -p 5432 -d aurora -Atc 'SELECT max(version) FROM aurora_versions'
sudo systemctl is-active aurora.service
sudo systemctl list-timers --all 'aurora*' --no-pager
~~~

Require a healthy 0.7.0 or 0.7.1 deployment, Managed, 13 and an active worker. Record the deployed SHA and timer states privately. Read the deployed field separately from the checkout version.

### 2. Verify Ledger and record configuration fingerprints in A

~~~bash
make ledger-status
sudo ss -ltnp 'sport = :8787'
curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8787/
sudo grep -Fx LEDGER_ENABLED=true /etc/aurora-ledger/ledger.env
settings_fingerprint() {
  sudo sha256sum /etc/aurora/aurora.env /etc/aurora-ledger/ledger.env /etc/aurora-ledger/ledger.digest
}
before_settings=$(settings_fingerprint) && echo 'Settings recorded in this shell'
sudo systemctl list-units --state=active,activating 'aurora-commission*' 'aurora-engineering*' 'aurora-codex*' --no-pager
~~~

The working dashboard should have only 127.0.0.1:8787, unauthenticated HTTP 401 and a fresh authenticated page. No optional builder unit or socket may be running. Check step 17 now too. If a dispatcher or client job is running, pause until idle. If an unused socket or timer is active, stop only those listed as active using sudo systemctl stop followed by their exact names. Repeat the active-unit check. Leave the builder off. Keep fingerprints private.

### 3. Inspect the checkout

~~~bash
git status --short --branch
git log -3 --oneline
git remote get-url origin | grep -Eq '^(https://github.com/|git@github.com:|ssh://git@github.com/)leasks/daily-habits(\.git)?$' && echo 'Expected origin'
test -z "$(git status --porcelain)" && echo 'Clean checkout'
~~~

Require both confirmations. Preserve any local changes before continuing.

### 4. Fetch and review

~~~bash
git fetch origin refs/heads/feature/aurora-day-seven-one:refs/remotes/origin/feature/aurora-day-seven-one
base=e96804fa5f52170da7561a2968975b50b7d5d2d5
tip=$(git rev-parse origin/feature/aurora-day-seven-one)
git log --oneline "$base..$tip"
git diff --stat "$base" "$tip"
git diff "$base" "$tip" -- app scripts ledger tests sql Makefile systemd
~~~

Expect no migration, new requirements, optional unit or production settings changes. Review the release script and tests as executable code.

### 5. Pin the reviewed executable

~~~bash
candidate=c5fa79cf08408674545f4eaa0d41b63953115a76
git merge-base --is-ancestor "$base" "$candidate" &&
git merge-base --is-ancestor "$candidate" "$tip" &&
git diff --quiet "$candidate" "$tip" -- app ledger scripts systemd builder sql tests Makefile 'requirements*.txt' &&
test -z "$(git status --porcelain)" && git switch --detach "$candidate"
test "$(git rev-parse HEAD)" = "$candidate" && make check-update TARGET="$candidate"
~~~

Expect proposed 0.7.1.1 and schema 13. Only documentation and screenshots should follow this pin. Keep the handover open on GitHub.

### 6. Try the synthetic week

~~~bash
.venv/bin/python -m pip check
make time-demo
make ledger-test
make lint
scripts/verify_units.sh
~~~

Use the existing source development venv with PostgreSQL tools, FFmpeg and ShellCheck. If source dependencies are missing, run `.venv/bin/python -m pip install -r requirements-dev.txt -r requirements-mailopoly.txt` from ~/aurora-source only. Leave the installed venv unchanged. Expect 225 minutes reporting, 56 minutes in the scenario, no verified saving. For the browser demo use a separate development computer with port 8787 free and no SSH forward there. Never compete with the installed listener.

~~~bash
make ledger-demo
~~~

Open http://127.0.0.1:8787/ on that computer. Require Synthetic demo, 5h effort and 4h 15m firm. Stop the demo with Ctrl-C.

### 7. Run the pinned planner in A

~~~bash
test "$(git rev-parse HEAD)" = "$candidate" && make upgrade-plan TARGET="$candidate"
make health
~~~

Require Dry run complete, passing tests, health and manifest `69c808053f3c1874555368bced4c2312c47e82197c94e630b2eb7451d6fd1c94`. Investigate any difference. No privileged rotation has occurred.

### 8. Back up and verify

~~~bash
sudo -u postgres env RETENTION_DAYS=9999 /opt/aurora/scripts/backup.sh
latest=$(sudo find /var/backups/aurora -maxdepth 1 -type f -name 'aurora-*.dump' | sort | tail -1)
printf '%s\n' "$latest"
~~~

Check the filename against the new archive. Only verify a trusted dump. Verification runs in a disposable cluster as the ordinary account.

~~~bash
umask 077
rehearsal=$(mktemp -d)
test -n "$latest" && sudo cat "$latest" > "$rehearsal/backup.dump" &&
scripts/restore.sh --trust-dump "$rehearsal/backup.dump"
~~~

Require PASS and plausible counts. Keep a verified protected off-machine copy. Remove only the temporary verification copy after success.

~~~bash
rm -- "$rehearsal/backup.dump" && rmdir "$rehearsal"
~~~

### 9. Prepare the upgrade in A and pause Ledger in B

In A run the following and enter TEST. Leave Ledger running during the repeated tests. **Wait at the twelve-character prompt.**

~~~bash
test "$(git rev-parse HEAD)" = "$candidate" && make upgrade TARGET="$candidate"
~~~

In B use the same ordinary login. Record active and enabled states privately. The refresh service is a one-shot that normally exits between ticks.

~~~bash
cd ~/aurora-source
umask 077
state_file=$(mktemp "$HOME/ledger-state.XXXXXX")
printf 'Keep this path for recovery: %s\n' "$state_file"
web=aurora-ledger.service
timer=aurora-ledger-refresh.timer
refresh=aurora-ledger-refresh.service
for unit in "$web" "$timer" "$refresh"; do
  printf '%s %s %s\n' "$unit" "$(systemctl is-active "$unit")" "$(systemctl is-enabled "$unit")"
done | tee "$state_file"
~~~

Require familiar active or inactive states. Wait for any refresh to finish. Stop without disabling.

~~~bash
sudo systemctl stop "$timer" && sudo systemctl stop "$web" "$refresh"
systemctl show -p ActiveState "$web" "$timer" "$refresh"
~~~

Require three inactive states. Keep B open.

### 10. Upgrade the core in A

Only now enter the following at the waiting prompt, after confirming the manifest again. This is input to make upgrade.

~~~text
c5fa79cf0840
~~~

The driver requests sudo, takes another backup and retains a previous code snapshot. Require Verified. If it fails go to step 18 before restarting Ledger.

### 11. Verify the worker and calendar in A

~~~bash
make version
make health
sudo systemctl is-active aurora.service
sudo -u aurora make -s -C /opt/aurora polling-status
sudo systemctl list-timers --all 'aurora*' --no-pager
sudo journalctl -u aurora.service -u aurora-calendar-sync.service -n 20 --no-pager
test "$before_settings" = "$(settings_fingerprint)" && echo 'Settings and authentication unchanged'
~~~

Require the deployed candidate, 0.7.1.1, schema 13, a single healthy worker, expected calendar timer and unchanged settings. An empty successful poll is normal. Keep local journals private. No forced integration sync.

### 12. Generate a fresh report in B

~~~bash
stamp=$(date +%s)
sudo systemctl start "$refresh"
sudo systemctl show "$refresh" -p Result -p ExecMainStatus
sudo stat -c '%U:%G %a %y %n' /run/aurora-ledger /run/aurora-ledger/report.json
test "$(sudo stat -c %Y /run/aurora-ledger/report.json)" -ge "$stamp" && echo 'Fresh report'
~~~

Require success, exit zero, aurora:aurora-report with directory 750 and report 640, and Fresh report. A skipped condition is a failure here. Check the existing ledger.env privately. Never print the report or digest.

### 13. Restore only the previously active Ledger units in B

~~~bash
restore_ledger() {
  for unit in "$timer" "$web"; do
    if grep -q "^$unit active " "$state_file"; then
      sudo systemctl start "$unit" || return 1
    fi
    test "$(systemctl is-enabled "$unit")" = "$(awk -v u="$unit" '$1==u {print $3}' "$state_file")" || return 1
  done
}
restore_ledger && echo 'Enablement preserved'
make ledger-status
sudo ss -ltnp 'sport = :8787'
curl --retry 6 --retry-connrefused --retry-delay 1 -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8787/
~~~

Allow time for Python to bind. Expect HTTP 401 and loopback only for a previously active web service. If intentionally inactive leave it stopped and skip the browser check. The one-shot need not stay active.

### 14. Reconnect from your computer

Reuse the existing tunnel if still connected. Otherwise use the same SSH destination as before.

~~~bash
read -r -p 'Existing SSH destination: ' mini
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8787:127.0.0.1:8787 "$mini"
~~~

Open http://127.0.0.1:8787/ in your private profile and use the same key. A restart can require a new session. Check Today, Time, Opportunities and Progress for fresh data.

### 15. Audit historical effort in A

~~~bash
sudo -u aurora make -s -C /opt/aurora time-audit
~~~

Expect counts and minute totals over the last 56 local dates. Newly recognised minutes are those outside firm intervals included in the effort headline. Overlap can also change the difference from the old ring. No private text, AI request, database edit or historical backfill.

### 16. Test private capture

Use a genuine activity. For a disposable test, undo the new entry immediately after inspecting it and before another change. Check /calendar separately against the familiar schedule.

~~~text
/version
/status
/holiday status
Just finished 1h 30m of admin
/today
/timeline
/undo
/week
/calendar
~~~

Expect one 90-minute activity finishing at the sent minute. Use a different task if you already have an admin timer open. Wait for a refresh tick before comparing the dashboard.

### 17. Confirm builder settings remain disabled in A

~~~bash
(cd /opt/aurora && sudo -u aurora env -i PATH=/usr/bin:/bin .venv/bin/python -B - <<'PY'
from app.config import Settings
s = Settings.load()
for key in ('builder_enabled','builder_execution_enabled','builder_auth_mode','builder_allow_api_fallback','builder_scheduled_enabled'):
    value = getattr(s, key)
    print(key.upper(), str(value).lower(), sep='=')
    if value != ('disabled' if key == 'builder_auth_mode' else False):
        raise SystemExit('Stop and review builder settings')
PY
)
~~~

Expected values follow. Stop if any differ. The upgrade never overrides operator settings.

~~~dotenv
BUILDER_ENABLED=false
BUILDER_EXECUTION_ENABLED=false
BUILDER_AUTH_MODE=disabled
BUILDER_ALLOW_API_FALLBACK=false
BUILDER_SCHEDULED_ENABLED=false
~~~

### 18. Recover safely if necessary

A failed plan needs no rollback. A failed rotation can already have recovered the prior version. Inspect in A first.

~~~bash
make version
sudo cat /opt/aurora/DEPLOYED
sudo cat /opt/aurora-releases/previous
make health
~~~

If already healthy on the previous code, repeat steps 12–14 from the saved state. If 0.7.1.1 was installed and must be reverted, confirm the previous snapshot points to the previously recorded 0.7.0 or 0.7.1 installation. In B retain the original state file and stop all three units again.

~~~bash
sudo systemctl stop "$timer" && sudo systemctl stop "$web" "$refresh"
systemctl show -p ActiveState "$web" "$timer" "$refresh"
~~~

In A use the same reviewed 0.7.1.1 source driver. Type ROLLBACK only after confirming the target.

~~~bash
test "$(git rev-parse HEAD)" = "$candidate" && make rollback
make version
make health
~~~

Expect the former code on schema 13. No database restore. Repeat steps 11–14 against the previous version, using B’s original state file and the same key. If the shell was lost, recover the recorded path, reset the three unit variables and redefine restore_ledger from step 13. For a failed health check or unexpected schema leave Ledger stopped and consult [recovery](docs/ROLLBACK.md). Never rotate twice blindly.

## Engineering record and limits

Verified remote main at 5ec758807195fdbc7bb1a96b4647da2a9b6ac860 still held 0.5.1 / schema 12. The complete Day 7 implementation was on feature/aurora-day-seven at e96804fa5f52170da7561a2968975b50b7d5d2d5, 0.7.0 / schema 13. This includes the later e1d2499 executable with the Codex access patch. The clean baseline passed 658 tests. This branch stacks on that Day 7 tip. No change to dependencies, SQL, service templates, polling, SSH, AI budgets, holiday or builder configuration.

Telegram checks the private owner before committing the inbox and cursor together. The worker passes personal_logs.received into the same handler for text and transcribed speech. A missing anchor blocks relative capture. The session handler, parser and timing rules run inside the existing owner transaction. An activity ID and previous fields support undo. Stored conversation subjects, sender checks, nonce, delivered message and revision checks protect the duration buttons. Weekly reporting and the read-only export consume the current activities via app.review. The browser consumes the allowlisted report only.

The corrective build starts from the previous PR tip 28474f6 (715 passing tests at the preceding executable pin). The pinned 0.7.1.1 GitHub archive passed 795 tests with no failures or skips on disposable PostgreSQL with the optional SDK installed. The existing Starlette TestClient deprecation warning remains. Version assertions now expect 0.7.1.1. Release tests check both prior versions with and without Ledger. The original Day 7.1 browser checks below remain applicable to the unchanged templates. Existing same-day conservative, correction and voluntary placement checks remain. New tests exercise the deliberate change from firm-only allocation to an effort ring, per-date scenario rounding and explicit Workday evidence. Ruff, formatting, Bash syntax, ShellCheck, user-mode unit verification, Ledger tests, conversation, passive, usability, general and time demos passed. Chromium exercised Today, Time, Opportunities, Progress and System at 375, 390, 1024 and 1440 CSS pixels, including range changes and opening opportunity details. The phone previews are full page captures with fixed navigation.

| Synthetic check | Result |
|---|---|
| A · four observations | 155m effort, 90m firm, 45m additional approximate, 20m floating |
| B · two overlapping hours | 120m effort, 90m clock, 30m overlap |
| C · approximate second hour | 60m firm, 30m additional approximate, 30m overlap |
| D · confirmed calendar copy | 60m counted once |
| E · professional total with meeting and useful subset | 120m professional |
| F · five 45m days | 225m, 56m weekly scenario |
| F · three 45m Workday reports with automation interest | 135m, 45m average, 34m weekly scenario, ranked |
| G · corrected 60m estimate | 45m only, undo restores 60m |
| H · delayed text and mocked voice | 13:30–14:30 from a 14:30 message |
| Seven-day inbox demo | 28 activities, 1,395m effort, 420m firm, 210m approximate, 765m floating |

A separate synthetic calculation checked the overlap, calendar, professional, recurrence and anchor examples. The correction and delayed worker cases use the database suite. Temporary installations also restored the exact previous 0.7.1 manifest 764ad2fa4597c7c621aa2f6f0c4ecb26693ef736b232d573026c34b5bdb5e813. The direct upgrade staged the actual e1d2499 archive, installed the pinned manifest and returned to the exact previous digest d998ed59f67e382ea49abb5705df93761c1e005e2fd00d1d6e7838b3ac73f884. Release tests cover installed and absent Ledger, running unit rejection, stopped rotation, unchanged environment and digest fixtures, recovery failures and rollback. The database suite generates a new report from legacy-shaped rows. Service and privileged host operations were simulated. Bash blocks were syntax checked. A cloud test cannot certify the Mac mini's system manager, backup, Telegram, calendar or SSH session.

The grammar is deliberately bounded. Use separate messages for complex sequences, ambiguous durations and simultaneous timers. Use the same activity or project name when supplying a duration with a finish. A different name can be logged as a separate activity. Repeated manual descriptions with different identifiers may overlap even when the wording looks similar. Same-boundary calendar copies are treated conservatively. No midpoint is guessed for ranges. A quick reply expires with the conversation. A missed answer leaves the duration unknown. Historical timestamps remain as recorded. Estimates contribute to discovery only and cannot verify a trial. The dashboard refresh interval and five-minute expiry still apply. No Day 8 intelligence is enabled.
