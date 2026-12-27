QUICK START FOR STEPHEN
=======================

Aurora 0.9.0 keeps one private bot and one read-only Ledger. Try /agents, then /board preview. Use /board when you want to keep this week's proposals. Accepting one records a decision. It does not book anything, contact anyone, start development or create a second commitment. Review the date before relying on older evidence.

| Adviser | What works immediately |
|---|---|
| Fitness Coach | Exercise frequency, duration, activity mix, enjoyment and comparisons from timed manual records. Ask about exercise opportunities for possible diary gaps. |
| Family and Home PA | Next seven days of dated commitments and calendar plans, with possible clashes. Check /followups separately for personal mail. |
| Work Strategist | Reporting, administration and meeting minutes from eligible Workday entries only when enabled. Paused on leave. |
| Personal Development Coach | Timed reading, learning and development including enjoyable Aurora work. |
| Engineering Manager | Opportunity and active job counts, verified trial dividend and simpler alternatives. |
| Strategy Adviser | Counts confirmed objectives and prompts a decision. Use /priorities for the supporting goals. |

Local reviews work without AI. Board scheduling and private mobile mode start off. Keep the existing SSH tunnel and settings. Existing voice transcription and permitted AI calls can incur API charges. SMART can now use the reasoning model for selected strategic questions. Shared, relevant personal facts, eligible manual activity details and selected flags can accompany a personal question. No board packet, provider health feed or individual email is sent to a model. Telegram receives your bot messages and replies. Keep confidential details out of chat. [Routes](docs/AI_ROUTING.md) · [privacy](docs/PRIVACY.md) · [advisers](docs/SPECIALIST_AGENTS.md) · [board](docs/BOARD_MEETING.md).

## Release record

Verified main a6437735378382e5d26573a3920ab10a76a1f3e3 merged PR #27, identical tree to e10f93715a7cafca3c4e124c0f1c026f36174c4b including 16abd07a4bee274470d23ae3d1f5b1799753d3e3. Baseline 0.8.1, schema 14. Candidate **9715db8c214c8d4d9357f7c0efa619b444415014**, schema 14. Manifest **0594b1a7e34d59f13ebb2e87e835cd40071aad56fa226f8740a0feddac6fb3fe**. No migration, new production dependency, service installation, paid call or deployment.

## One in-place upgrade from managed 0.8.1

Use one private Bash session as your ordinary deployment account. Keep this guide open separately. Execute individual blocks only after reviewing their checks. Stop on errors, unexplained drift, active assignments or missing prerequisites. Never source settings or run setup, deploy, bind, builder installation or ledger installation for this upgrade. Leave absent components absent. Text blocks are for the existing private Telegram chat.

### 1. Inspect production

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

Require managed 0.8.1, schema 14 and your known deployed marker. Keep private counts for comparison.

~~~bash
aurora_sql 'SELECT count(*),min(day),max(day) FROM activities'
aurora_sql 'SELECT (SELECT count(*) FROM email_progress),(SELECT count(*) FROM follow_ups),(SELECT count(*) FROM ai_usage)'
~~~

### 2. Check services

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

Check successful jobs, original timers and loopback-only Ledger if installed. Keep the fingerprints private.

### 3. Record optional services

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

Keep the directory path. Require inactive commissioning timer and dispatcher, disabled automatic scheduling and API fallback, no active builder instance and no fingerprint errors. Wait for one-shot units to finish.

### 4. Fetch and inspect

~~~bash
git status --short --branch
git log -4 --oneline
git remote get-url origin | grep -Eq '^(https://github.com/|git@github.com:|ssh://git@github.com/)leasks/daily-habits(\.git)?$' && echo 'Expected origin'
test -z "$(git status --porcelain)" && echo 'Clean checkout'
git ls-remote origin refs/heads/main refs/heads/feature/aurora-day-nine
~~~

Require expected origin and clean tree. Preserve edits first. Inspect changes before executing any new code.

~~~bash
git fetch --no-tags origin feature/aurora-day-nine &&
git log -8 --oneline FETCH_HEAD &&
git diff --stat a6437735378382e5d26573a3920ab10a76a1f3e3 FETCH_HEAD
~~~

### 5. Verify the exact pin

~~~bash
base=a6437735378382e5d26573a3920ab10a76a1f3e3
candidate=9715db8c214c8d4d9357f7c0efa619b444415014
git fetch --no-tags origin refs/heads/main:refs/remotes/origin/main \
  refs/heads/feature/aurora-day-nine:refs/remotes/origin/feature/aurora-day-nine &&
tip=$(git rev-parse origin/feature/aurora-day-nine) &&
git merge-base --is-ancestor "$base" origin/main &&
git merge-base --is-ancestor "$base" "$candidate" &&
git merge-base --is-ancestor "$candidate" "$tip" &&
git diff --quiet "$candidate" "$tip" -- app scripts ledger systemd builder sql tests Makefile .env.example 'requirements*.txt' &&
test -z "$(git status --porcelain)" && git switch --detach "$candidate" &&
test "$(git rev-parse HEAD)" = "$candidate" && echo 'Pin verified'
~~~

Require Pin verified. Review the diff before the following helper runs. Confirm the service record is private, owned by you, mode 600, and matches step 3. Its lifetime is 24 hours.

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

### 6. Prepare the development environment

Use the existing private source venv, Python 3.11+, PostgreSQL tools, FFmpeg and ShellCheck. Only if the development venv or packages are missing run this first.

~~~bash
test -x .venv/bin/python || python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt -r requirements-mailopoly.txt
~~~

~~~bash
.venv/bin/python -m pip check &&
.venv/bin/python -c 'import mcp, psycopg, pytest; print("Test imports OK")' &&
make lint && scripts/verify_units.sh && make ledger-test
~~~

### 7. Run synthetic checks

~~~bash
make board-demo && make ai-routing-demo && make mobile-access-check
~~~

The aliases agents-demo and fitness-demo share board-demo. No external accounts or live port are needed.

### 8. Plan the upgrade

~~~bash
test "$(git rev-parse HEAD)" = "$candidate" && make upgrade-plan TARGET="$candidate" && make health
~~~

Require Dry run complete, matching manifest and healthy installation. Stop on any failure or unexplained difference.

### 9. Create and verify the backup

~~~bash
sudo -u postgres env RETENTION_DAYS=9999 /opt/aurora/scripts/backup.sh &&
latest=$(sudo find /var/backups/aurora -maxdepth 1 -type f -name 'aurora-*.dump' | sort | tail -1) &&
printf 'Verify this NEW archive %s\n' "$latest"
~~~

Check this is the newly created trusted dump. Never restore an untrusted archive.

~~~bash
test -n "$latest" && sudo cat "$latest" > "$maintenance/backup.dump" &&
scripts/restore.sh --trust-dump "$maintenance/backup.dump" &&
rm -- "$maintenance/backup.dump"
~~~

Require a successful isolated restore with plausible counts. Keep the original and a protected independent copy. Only the temporary verification copy is removed.

### 10. Pause optional services

~~~bash
test "$(git rev-parse HEAD)" = "$candidate" && optional_services pause
systemctl show aurora-ledger.service aurora-ledger-refresh.{timer,service} \
  aurora-{codex,engineering}.socket aurora-commission.{timer,service} -p Id -p ActiveState
~~~

Require idle optional units. Preserve enablement. Leave core services under driver control.

### 11. Upgrade

~~~bash
test "$(git rev-parse HEAD)" = "$candidate" &&
test -z "$(git status --porcelain)" &&
make upgrade TARGET="$candidate"
~~~

Review the manifest again. Type TEST when prompted. After tests pass, confirm only **9715db8c214c**. Require Verified with the correct 0.9.0 marker. On failure go to step 26.

### 12. Check database and settings

~~~bash
make version && make health
aurora_sql 'SELECT max(version) FROM aurora_versions'
aurora_sql "SELECT relname,relrowsecurity,relforcerowsecurity FROM pg_class WHERE relname IN ('email_runs','email_seen') ORDER BY 1"
aurora_sql 'SELECT (SELECT count(*) FROM activities),(SELECT count(*) FROM email_progress),(SELECT count(*) FROM follow_ups),(SELECT count(*) FROM ai_usage)'
test "$before_settings" = "$(settings_fingerprint)" && echo 'Settings and Ledger credentials unchanged'
~~~

Confirm schema 14, forced RLS, unchanged settings and plausible retained counts. Check the worker before resuming optional components.

### 13. Restore Ledger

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

Only previously active units resume. Require a fresh report with directory mode 750 and file mode 640 under aurora:aurora-report. If refresh fails, pause again and investigate.

### 14. Restore supervised sockets

~~~bash
builder_files > "$maintenance/builder.after" &&
cmp "$maintenance/builder.before" "$maintenance/builder.after" &&
test "$before_settings" = "$(settings_fingerprint)" &&
echo 'Optional runtime and application settings unchanged'
systemctl show aurora-{codex,engineering}.socket aurora-commission.timer -p Id -p LoadState -p UnitFileState -p ActiveState
~~~

Only after a match and if previously authorised sockets still have approval, run the next block. Never enable the timer or dispatcher.

~~~bash
optional_services sockets
systemctl show aurora-{codex,engineering}.socket -p Id -p ActiveState -p SubState
systemctl list-units --state=active,activating 'aurora-codex@*.service' 'aurora-engineering@*.service' --no-pager
~~~

Confirm only the intended listeners and no active assignment.

### 15. Verify SSH fallback

If Ledger was active, require loopback only and 401 before authentication.

~~~bash
make ledger-status
sudo ss -ltnp 'sport = :8787'
curl --retry 6 --retry-connrefused --retry-delay 1 -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8787/
~~~

Reuse your tunnel. If disconnected, use this in a separate terminal on your computer.

~~~bash
read -r -p 'Existing SSH destination ' mini
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8787:127.0.0.1:8787 "$mini"
~~~

Open http://127.0.0.1:8787/ and enter the saved key in the sign-in form. Check Today, Board and System.

### 16. Verify Telegram, calendars and personal mail

Use only existing authorised personal integrations. Omit live discovery if not enabled or authority has changed. Keep output private.

~~~bash
installed_aurora polling-status
installed_aurora calendar-status
systemctl show aurora-calendar-sync.service aurora-jobs.service -p Id -p Result -p ExecMainStatus
systemctl list-timers --all 'aurora*' --no-pager
~~~

~~~text
/version
/status
/calendar
/today
~~~

~~~bash
installed_aurora email-verify STAGE=local
sudo grep -E '^(MAILOPOLY_(ENABLED|SEARCH_VERIFIED|SCHEDULED|SYNC_INTERVAL_MINUTES|CONTENT_MODE)|EMAIL_ALERTS_ENABLED)=' /etc/aurora/aurora.env
systemctl is-active aurora-jobs.timer
~~~

After verifying the existing read-only account allowlist and unread attestation, check discovery and recent runs.

~~~bash
installed_aurora email-status
~~~

~~~bash
installed_aurora email-report
~~~

Wait through the next scheduled window. Check /emailstatus and /emailreport latest. Do not reset checkpoints or activation baselines.

### 17. Verify notifications

~~~bash
installed_aurora email-alert-preview
~~~

~~~bash
systemctl show aurora-commission.timer aurora-commission.service -p Id -p LoadState -p ActiveState -p UnitFileState
systemctl show aurora-{codex,engineering}.socket -p Id -p ActiveState -p SubState
sudo grep -E '^BUILDER_(AUTH_MODE|ALLOW_API_FALLBACK|SCHEDULED_ENABLED)=' /etc/aurora/aurora.env
record_units > "$maintenance/after"
diff -u "$maintenance/before" "$maintenance/after"
~~~

Expect a dry run and the original active states. Investigate persistent differences, including autonomous scheduling. Keep the original quiet hours and shared cap.

### 18. Review AI permission

~~~text
/ai
/aiusage month
/why
~~~

Keep all existing permissions and budgets unless you deliberately change them. Check current provider pricing for the configured roles before opting in.

### 19. Optional SMART routing

Only with approved personal API billing and context sharing, send the following. /ai local is the local alternative. Voice has a separate setting.

~~~text
/ai smart
/ai
~~~

### 20. Configure advisers

~~~text
/agents
/fitness
/family
/work
/learning
/engineering
/strategy
~~~

Default availability requires no edits. For exclusions, set SPECIALISTS_DISABLED in the core file. Define this function once for the remaining edits. Do not duplicate names.

~~~bash
reload_aurora() {
  installed_aurora email-report >/dev/null &&
  sudo systemctl restart aurora.service && make health
}
~~~

### 21. Preview without creating a meeting

~~~text
/board preview
~~~

Check the evidence first. /board creates or reopens a meeting. Use a numbered button, then reopen /board after expiry. Modify presents a fixed alternative for fresh acceptance. Progress is owner-reported. A meeting saved before the scheduled time on the same day suppresses another summary.

### 22. Enable Sunday only if wanted

Set BOARD_ENABLED=true, BOARD_DAY=6, BOARD_TIME=18:00 and BOARD_MAX_PRIORITIES=3. Check TIMEZONE is Europe/London. This replaces weekly delivery and keeps the existing timer and notification cap.

~~~bash
sudoedit /etc/aurora/aurora.env && reload_aurora
systemctl is-active aurora-jobs.timer
~~~

Verify one private message at the next eligible Sunday slot. The scheduler has a two-hour local catch-up window. No new AI permission is required.

### 23. Check cost

~~~bash
installed_aurora intelligence PERIOD=today
installed_aurora intelligence PERIOD=week
installed_aurora intelligence PERIOD=month
~~~

Compare Telegram /aiusage week, /why and Ledger System. Review failures, unknown prices, reservations and remaining limits. No builder charge is included.

### 24. Check history

~~~bash
aurora_sql 'SELECT count(*),min(day),max(day) FROM activities'
aurora_sql "SELECT count(*) FROM user_preferences WHERE key LIKE ':board:%'"
~~~

Compare step 1 with allowance for new arrivals. Check /timeline and /week. Zero board rows is expected after preview only.

### 25. Disable capabilities independently

Set BOARD_ENABLED=false to resume the previous weekly schedule. To pause all advisers set SPECIALISTS_DISABLED=fitness,family,work,learning,engineering,strategy. To disable optional opportunity inference set OPPORTUNITY_AI_ENABLED=false. /ai local controls personal reasoning. Preserve unrelated settings.

~~~bash
sudoedit /etc/aurora/aurora.env && reload_aurora
~~~

Use the separate mobile removal procedure below. Do not disturb email activation or builder authentication.

### 26. Recover safely

A failed plan makes no service changes. A failed rotation may already have recovered. Check before acting and never roll back twice.

~~~bash
make version
make health
aurora_sql 'SELECT max(version) FROM aurora_versions'
sudo cat /opt/aurora/DEPLOYED
sudo cat /opt/aurora-releases/previous
record_units
~~~

If the old installation is healthy after a failed attempt, use the original optional service record and steps 13–16. For deliberate rollback first disable the board and private mobile access, disable paid processing, wait for pending board messages and two-hour buttons to expire and repeat step 9. Refresh before_settings after intentional changes. If the state record expired, repeat steps 3 and 5 while healthy to create a new record. Never overwrite a record of active units with paused states.

~~~bash
prior=$(sudo cat /opt/aurora-releases/previous)
if [[ "$prior" =~ ^[0-9]+T[0-9]+Z-previous$ ]]; then
  sudo cat "/opt/aurora-releases/$prior/DEPLOYED"
  sudo cat "/opt/aurora-releases/$prior/ACTIVE"
fi
aurora_sql "SELECT count(*) FROM outbox WHERE turn_ref LIKE 'job:board:%' AND sent_at IS NULL AND expires_at>now()"
~~~

Require zero unexpired board messages and a known compatible 0.8.1 previous snapshot. Use the Day 9 source driver.

~~~bash
test "$(git rev-parse HEAD)" = "$candidate" &&
optional_services pause &&
make rollback
~~~

Confirm ROLLBACK only at the prompt. Require the earlier deployed code on schema 14. The source version remains 0.9.0.

~~~bash
make version && make health
aurora_sql 'SELECT max(version) FROM aurora_versions'
installed_aurora polling-status
systemctl list-timers --all 'aurora*' --no-pager
~~~

Repeat steps 13–17 with the old feature set. If recovery is uncertain keep optional services paused and preserve backups and markers. Never overwrite the live database or down-migrate. See [recovery](docs/ROLLBACK.md).

## SECURE MOBILE ACCESS FOR STEPHEN

Use the [complete independent mobile procedure](docs/MOBILE_ACCESS.md) after the existing SSH login works. Check existing Tailscale and Serve settings, install only if absent, authenticate with the personal account, restrict devices and review certificate name disclosure before enabling the exact private origin. Serve proxies privately to 127.0.0.1:8787. Sign in again on the phone and add to the home screen. Verify Wi-Fi, mobile data, denial, sign-out, reboot persistence and SSH. The guide includes targeted removal and lost-phone revocation. Never reset unrelated Serve settings.

## FITNESS COACH AND STRAVA FOR STEPHEN

Log exercise manually and try /fitness. The official joint bundle is listed as eligible for read-only MCP access. Strava permits personal applications under its policy, but Aurora lacks a verified independent client contract. No connect command or scheduled provider read is available. [Fitness integration findings](docs/FITNESS_INTEGRATIONS.md) cover approved assistants, checking activity visibility and revoking access, Watch and Runna synchronisation, future iPhone permission and duplicate handling.

## Consolidated configuration

| File | Setting | Default or instruction |
|---|---|---|
| /etc/aurora/aurora.env | BOARD_ENABLED, BOARD_DAY, BOARD_TIME, BOARD_MAX_PRIORITIES | false, 6, 18:00, 3. Monday 0 to Sunday 6. Choose 1–3. |
| same | SPECIALISTS_DISABLED | empty. Comma-separated command names without slash. |
| same | WORKDAY_ENABLED, TIMEZONE, WEEKLY, WEEKLY_DAY | Preserve current values. Work requires Workday. Board uses its own schedule when enabled. |
| same | AI_PROCESSING_MODE, DAILY_BUDGET, MONTHLY_BUDGET, CONVERSATION_DAILY_CAP | Keep current [configuration and pricing](docs/AI_CONFIGURATION.md). No limit increase. |
| same | BRIEFING_AI_ENABLED, OPPORTUNITY_AI_ENABLED, EMAIL_AI_ENABLED, WORKDAY_AI_ENABLED, VOICE_ENABLED | Existing separate permissions. Email counts only. |
| same | BUILDER_SCHEDULED_ENABLED, BUILDER_ALLOW_API_FALLBACK | Both false. |
| /etc/aurora-ledger/ledger.env | LEDGER_REMOTE_ENABLED, LEDGER_EXTERNAL_ORIGIN, LEDGER_REMOTE_SESSION_MINUTES | false, empty, 120. Exact HTTPS machine name. Range 5–120. Local session 30 minutes. |

## Telegram examples

Send one at a time. Use real observations only. /ask may incur an API charge.

~~~text
/agents
How’s my running going?
Ask my fitness coach how I'm doing.
How consistent have I been with exercise?
How many times have I exercised this month?
Which days do I normally exercise?
Help me find three opportunities to exercise next week.
Spent 30 minutes running.
Spent another couple of hours developing Aurora this afternoon. Really enjoyed learning.
Did an hour in the garden, went shopping for about 40 minutes and spent the rest of the afternoon with family.
Spent an hour doing that report again. It's becoming ridiculous but it's too sensitive to automate.
Actually that was closer to an hour and a half and the last 20 minutes were a call.
Ask the family PA what we need to arrange.
What do I need to sort out before the weekend?
Get the work strategist to review my week.
What could I delegate at work?
Is spending so much time on Aurora worthwhile?
Ask the engineering manager what is worth building.
Why am I finding it difficult to make time for exercise?
Which of my objectives am I neglecting?
What should I prioritise next week?
Give me a review across all areas.
Get the board's view on this.
/board preview
/board
/board previous
/board history
/workday
/followups
/assess
/ask What would you recommend in my position?
/aiusage week
/why
/timeline
/undo
~~~

## Verification and limits

The first dry run found two regressions. Specialist routing intercepted protected-time scheduling and the existing priorities query. After restoring precedence, 71 focused tests passed. The corrected pinned planner fetched 9715db8, verified the manifest, passed pip check and completed **944 passed, 0 failed, 0 skipped** with one Starlette TestClient deprecation warning. The planner ran in development without a live installation. The release tests simulated 0.8.1 file rotation and rollback with and without Ledger, failure recovery and optional socket states. No production upgrade or rollback occurred.

Lint, formatting, shell syntax, ShellCheck and the limited user-mode unit verifier passed. Synthetic PostgreSQL backup, isolated restore, migration replay and fresh data transfer passed with 207 activities and the board key retained. Browser checks used headless Chromium, an in-process synthetic HTTP client and a disposable database. Both Today and Board rendered without horizontal document overflow. Synthetic full-page captures at [1440 × 1000](docs/day-nine/board-1440.png), [1024 × 768](docs/day-nine/board-1024.png), [390 × 844](docs/day-nine/board-390.png) and [375 × 812](docs/day-nine/board-375.png). Fixed navigation may overlay part of a full-page capture. Scroll in the browser.

No end-to-end VPN, mobile device, certificate, system service, real assistant, provider entitlement, fitness hardware, production mailbox or live bot validation. No paid AI or real builder execution. The remote host contract was exercised with simulated proxy requests only. The board uses deterministic summaries, fixed candidate order and owner-reported progress. No background model synthesis, adaptive per-adviser memory, automatic commitment linking or live fitness provider. Calendar months and historical comparisons can have incomplete capture. Local parsing handles specific phrases, with model advice separate from writes. See [deferred work](docs/DAY_TEN.md).

**Recommendation** Review the pin, rehearse on the target with existing settings and check one private board before enabling delivery. Test mobile access separately. Keep SSH available throughout.
