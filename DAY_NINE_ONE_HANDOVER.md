QUICK START FOR STEPHEN
=======================

**Install directly from managed 0.8.1. Skip 0.9.0.** The database stays at schema 14. Keep the current bot, poller, calendars, personal Mailopoly connection, SSH tunnel and supervised builder setup. Complete steps 1–17 before opting into anything. Use step 26 for recovery.

Try /agents and /board preview. Your preview is free and does not use up Sunday’s meeting. The board now weighs deadlines, repeated effort, objectives and enjoyment. Running tests is not exercise. Reading email is not a learning session. The board separates learning value from verified time recovered. Your numbered acceptance records an intention only.

| Adviser | What works immediately |
|---|---|
| Fitness Coach | Exercise frequency, duration, activity mix, enjoyment and comparisons from manual records, including untimed sessions. Ask about exercise opportunities for possible diary gaps. |
| Family and Home PA | Next seven days of dated commitments and calendar plans, with possible clashes. Check /followups separately for personal mail. |
| Work Strategist | Reporting, administration and meeting minutes from eligible Workday entries only when enabled. Routine work advice pauses on leave. |
| Personal Development Coach | Book reading, learning and development including enjoyable Aurora work. |
| Engineering Manager | Opportunity and active job counts, verified trial dividend and simpler alternatives. |
| Strategy Adviser | Counts confirmed objectives and prompts a decision. Use /priorities for the supporting goals. |

Local reviews work immediately. Adviser AI, board AI, weekly delivery and private mobile mode each start off. Existing permissions for general chat, transcription and other features remain in force. Telegram receives bot messages and replies. Avoid confidential material. New paid paths can share selected counts, time totals and flags. Objective wording, revised actions, raw narratives, provider health feeds and email content stay out of these paths. See [routes](docs/AI_ROUTING.md), [privacy](docs/PRIVACY.md), [advisers](docs/SPECIALIST_AGENTS.md) and [the meeting](docs/BOARD_MEETING.md).

## Release record

- Main **a6437735378382e5d26573a3920ab10a76a1f3e3**, 0.8.1, schema 14. Verify the actual installed marker separately.
- Reviewed Day 9 tip **515934fc07a3dfcf24a2f7ea05fd2a40f1fb87c6**, executable **9715db8c214c8d4d9357f7c0efa619b444415014**. These are historical references.
- Install **e5d8a45000fc734b4353037353064bfa31a6636d** from [PR 28](https://github.com/leasks/daily-habits/pull/28). Version 0.9.1, schema 14. No migrations or dependency changes.
- Managed manifest **6fe8205ae91238bf2fd687b869c3c2b6cb5d64ef68cdfc8e210ec199ec22398e**. The branch also carries later documentation. Keep this guide open on GitHub when detaching the source checkout.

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

For this procedure require managed 0.8.1, schema 14 and your known deployed marker. Keep private counts for comparison.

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
sudo grep -E '^BUILDER_(AUTH_MODE|ALLOW_API_FALLBACK|SCHEDULED_ENABLED|EXECUTION_ENABLED)=' /etc/aurora/aurora.env
~~~

Keep the directory path. Preserve BUILDER_AUTH_MODE=chatgpt for the existing supervised installation. Require inactive commissioning timer and dispatcher, disabled automatic scheduling and API fallback, no active builder instance and no fingerprint errors. Wait for one-shot units to finish.

### 4. Fetch and inspect

~~~bash
git status --short --branch
git log -4 --oneline
git remote get-url origin | grep -Eq '^(https://github.com/|git@github.com:|ssh://git@github.com/)leasks/daily-habits(\.git)?$' && echo 'Expected origin'
test -z "$(git status --porcelain)" && echo 'Clean checkout'
git ls-remote origin refs/heads/main refs/heads/feature/aurora-day-nine
~~~

Require expected origin and clean tree. If the machine has 0.9.0 already, verify its known deployed marker and schema 14 before following the same sequence. Preserve edits first. Inspect changes before executing any new code.

~~~bash
git fetch --no-tags origin feature/aurora-day-nine &&
git log -8 --oneline FETCH_HEAD &&
git diff --stat a6437735378382e5d26573a3920ab10a76a1f3e3 FETCH_HEAD
~~~

### 5. Verify the exact pin

~~~bash
base=a6437735378382e5d26573a3920ab10a76a1f3e3
candidate=e5d8a45000fc734b4353037353064bfa31a6636d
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

Review the manifest again. Type TEST when prompted. After tests pass, confirm only **e5d8a45000fc**. Require Verified with the correct 0.9.1 marker. On failure go to step 26.

### 12. Check database and settings

~~~bash
make version && make health
aurora_sql 'SELECT max(version) FROM aurora_versions'
aurora_sql "SELECT relname,relrowsecurity,relforcerowsecurity FROM pg_class WHERE relname IN ('email_runs','email_seen') ORDER BY 1"
aurora_sql 'SELECT (SELECT count(*) FROM activities),(SELECT count(*) FROM email_progress),(SELECT count(*) FROM follow_ups),(SELECT count(*) FROM ai_usage)'
test "$before_settings" = "$(settings_fingerprint)" && echo 'Settings and Ledger credentials unchanged'
~~~

Confirm schema 14, forced RLS, unchanged settings and plausible retained counts. Require the 0.9.1 marker with the full candidate SHA. Check the worker before resuming optional components.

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

Check the next authorised scheduled calendar run and the expected events in /calendar. After verifying the existing read-only account allowlist and unread attestation, check discovery and recent runs.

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
sudo grep -E '^BUILDER_(AUTH_MODE|ALLOW_API_FALLBACK|SCHEDULED_ENABLED|EXECUTION_ENABLED)=' /etc/aurora/aurora.env
record_units > "$maintenance/after"
diff -u "$maintenance/before" "$maintenance/after"
~~~

Expect a dry run and the original active states. Investigate persistent differences, including autonomous scheduling. Keep the original quiet hours and shared cap.

## Optional features after the core checks

### 18. Review existing AI permissions

~~~text
/ai
/aiusage month
/why
~~~

Leave the installation as it is if local advice is enough. Keep the current limits. Review pending classification and coaching before enabling richer routing. For changes below define this helper once. It checks the core configuration with a local report before restarting the bot. Keep the same private shell.

~~~bash
reload_aurora() {
  installed_aurora email-report >/dev/null &&
  sudo systemctl restart aurora.service && make health
}
~~~

### 19. Optional adviser AI

For a balanced first week, keep the working conversation model and any reviewed role overrides. Verify availability, strict JSON support and [current rates](https://openai.com/api/pricing/) for all selected text roles in your project. Aurora has one pair of text rates. Use conservative rates covering every active role. If the models or prices are uncertain, leave the new switches off. Preserve DAILY_BUDGET, MONTHLY_BUDGET, CONVERSATION_DAILY_CAP and REQUEST_RESERVE.

Only if you approve external review, set ADVISER_AI_ENABLED=true, keep BOARD_AI_ENABLED=false and check INPUT_USD_PER_MILLION and OUTPUT_USD_PER_MILLION. Edit existing names once. Never paste a secret into Telegram. Workday sharing requires separate approval.

~~~bash
sudoedit /etc/aurora/aurora.env && reload_aurora
~~~

In Telegram, /ai smart also enables eligible ordinary conversation. It overrides the environment mode until changed. Use /ai local to stop conversational and adviser inference. Voice has its own permission.

~~~text
/ai smart
/ai
How is my run training going?
/why
~~~

### 20. Check advisers and optionally authorise board AI

~~~text
/agents
/fitness
/family
/work
/learning
/engineering
/strategy
~~~

Use SPECIALISTS_DISABLED to exclude a domain. For one optional paid synthesis at the first saved meeting, set BOARD_AI_ENABLED=true with the same pricing and budget checks. This is independent of ADVISER_AI_ENABLED and the schedule.

~~~bash
sudoedit /etc/aurora/aurora.env && reload_aurora
~~~

### 21. Preview locally

~~~text
/board preview
~~~

Check the recorded week and upcoming commitments. Review /timeline and correct mistakes using the actual record ID, for example /correct 42 Administration. Preview again. The preview never uses board AI.

To request the authorised synthesis now, type **/board** in the private chat after step 20. This saves the week, even on local fallback. Use /why immediately afterwards. If a meeting already exists, it reopens without spending. Wait for the next period for a fresh assessment. If you prefer scheduled delivery, leave the week unopened. The button menu opens a local meeting.

### 22. Optional Sunday schedule

Set BOARD_ENABLED=true, BOARD_DAY=6, BOARD_TIME=18:00 and BOARD_MAX_PRIORITIES=3. Confirm TIMEZONE=Europe/London. This substitutes for the old weekly delivery in the same timer and notification cap. It works locally with BOARD_AI_ENABLED=false.

~~~bash
sudoedit /etc/aurora/aurora.env && reload_aurora
systemctl is-active aurora-jobs.timer
~~~

Expect one private message in the next eligible Sunday slot. The scheduler has a two-hour catch-up window. Quiet mode, a full cap or an already opened meeting can suppress it. Review the saved meeting manually with /board.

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

Set ADVISER_AI_ENABLED=false or BOARD_AI_ENABLED=false to stop either paid path. Set BOARD_ENABLED=false to resume the previous weekly schedule. To pause all advisers set SPECIALISTS_DISABLED=fitness,family,work,learning,engineering,strategy. To disable optional opportunity inference set OPPORTUNITY_AI_ENABLED=false. /ai local controls personal reasoning. Preserve unrelated settings.

~~~bash
sudoedit /etc/aurora/aurora.env && reload_aurora
~~~

Use the separate mobile removal procedure below. Do not disturb email activation or builder authentication.

## 26. Recover safely

A failed plan makes no service changes. A failed rotation may already have recovered. Check before acting and never roll back twice.

~~~bash
make version
make health
aurora_sql 'SELECT max(version) FROM aurora_versions'
sudo cat /opt/aurora/DEPLOYED
sudo cat /opt/aurora-releases/previous
record_units
~~~

If the old installation is healthy after a failed attempt, use the original optional service record and steps 13–16. For deliberate rollback first disable both new AI switches, board scheduling and new private mobile access, disable paid processing, wait for pending board messages and two-hour buttons to expire and repeat step 9. Refresh before_settings after intentional changes. If the state record expired, repeat steps 3 and 5 while healthy to create a new record. Never overwrite a record of active units with paused states.

~~~bash
prior=$(sudo cat /opt/aurora-releases/previous)
if [[ "$prior" =~ ^[0-9]+T[0-9]+Z-previous$ ]]; then
  sudo cat "/opt/aurora-releases/$prior/DEPLOYED"
  sudo cat "/opt/aurora-releases/$prior/ACTIVE"
fi
aurora_sql "SELECT count(*) FROM outbox WHERE turn_ref LIKE 'job:board:%' AND sent_at IS NULL AND expires_at>now()"
~~~

Require zero unexpired board messages and a known compatible 0.8.1 previous snapshot. Use the pinned 0.9.1 source driver. If upgrading from 0.9.0 instead, check for that known previous marker.

~~~bash
test "$(git rev-parse HEAD)" = "$candidate" &&
optional_services pause &&
make rollback
~~~

Confirm ROLLBACK only at the prompt. Require the earlier deployed code on schema 14. The source version remains 0.9.1.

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

Keep /etc/aurora/aurora.env private. Defaults below describe the application when a key is absent. Preserve existing values unless making an explicit choice. Restart means aurora.service for persistent core changes. Timer jobs read settings on their next run. Ledger keys below belong only in /etc/aurora-ledger/ledger.env. No new credential is needed.

| Setting | Purpose | Default | Recommended initially | Can cost | Restart |
|---|---|---|---|---|---|
| ADVISER_AI_ENABLED | One eligible opinion | false | false, then optional true | Yes | Core |
| BOARD_AI_ENABLED | One synthesis per new saved board | false | false until previewed | Yes | Core |
| BOARD_ENABLED | Replace weekly message | false | false, then optional true | Only with board AI | Core |
| BOARD_DAY / BOARD_TIME | Local start and delivery | 6 / 18:00 | Sunday 18:00, Monday is 0 | No | Core |
| BOARD_MAX_PRIORITIES | Maximum proposals | 3 | 3 | No | Core |
| SPECIALISTS_DISABLED | Comma-separated IDs without slash | empty | empty or chosen exclusions | No | Core |
| TIMEZONE / WEEKLY / WEEKLY_DAY | Local schedule and prior weekly fallback | Europe/London / 18:00 / 6 | Preserve | Existing briefing permission | Core |
| DAILY_NOTIFICATION_LIMIT / QUIET_START / QUIET_END | Shared slots and quiet hours | 4 / off / off | Preserve | No | Core |
| AI_PROCESSING_MODE | Initial text mode | legacy, example file local | Preserve, opt into /ai smart | Yes | Core for file, none for chat |
| OPENAI_API_KEY | Existing runtime account | empty | Preserve privately | Yes | Core |
| LLM_MODEL | Existing base fallback | gpt-4.1-mini | Verify current access and lifecycle | Yes | Core |
| CONVERSATIONAL_MODEL / CLASSIFICATION_MODEL | Chat and classification overrides | empty | Preserve | Yes | Core |
| REASONING_MODEL / REVIEW_MODEL | Adviser and board overrides | empty | Preserve verified choices | Yes | Core |
| INPUT_USD_PER_MILLION / OUTPUT_USD_PER_MILLION | Text token price estimates | unset | Verified positive rates for opt-in | No direct charge | Core |
| DAILY_BUDGET / MONTHLY_BUDGET / CONVERSATION_DAILY_CAP | USD limits | 0 / 0 / 0 | Preserve. Daily zero blocks spending. Other zero values add no ceiling | Control only | Core |
| REQUEST_RESERVE | Minimum per-request USD reservation | 0.05 | Preserve | Control only | Core |
| WORKDAY_ENABLED / WORKDAY_DAYS | Work history and prompt weekdays | false / 0,1,2,3,4 | Preserve | No | Core |
| WORKDAY_INCLUDE / WORKDAY_EXCLUDE | Local prompt dates | empty | Preserve. Exclusion wins | No | Core |
| WORKDAY_AI_ENABLED | Permit high-level professional aggregates | false | Preserve explicit consent only | Yes | Core |
| BRIEFING_AI_ENABLED / OPPORTUNITY_AI_ENABLED / EMAIL_AI_ENABLED | Separate existing permissions, mail counts only | false each | Preserve | Yes | Core |
| VOICE_ENABLED / VOICE_USD_PER_MINUTE | Transcription and price | true / unset | Preserve and verify | Yes | Core |
| BUILDER_AUTH_MODE | Separate supervised identity | disabled | Preserve chatgpt where installed | Separate subscription | No change |
| BUILDER_ALLOW_API_FALLBACK / BUILDER_SCHEDULED_ENABLED / BUILDER_EXECUTION_ENABLED | Builder controls | false each | Keep first two false. Preserve existing execution permission | No activation | No change |
| LEDGER_REMOTE_ENABLED / LEDGER_EXTERNAL_ORIGIN / LEDGER_REMOTE_SESSION_MINUTES | Private HTTPS | false / empty / 120 | Keep off for installation | No AI | Ledger |

Adviser inference uses REASONING_MODEL or the conversation model. Board uses REVIEW_MODEL or the adviser model. Conversation and classification fall back to LLM_MODEL. Model names are configuration examples, with no guarantee of current provider availability. Review [model lifecycle](docs/AI_CONFIGURATION.md) and [costs](docs/AI_COSTS.md). Preserve unrelated Telegram and polling settings, account and calendar lists, provider attestations, notification limits, holidays, backups, Ledger key, host and port. Do not copy the example environment over production.

## First week in the private chat

1. Start with /agents and /fitness. Try “How many miles did I run this week?” Expect a clear limitation if distance is missing.
2. Only if it is your goal, send /fitness goal run three times a week and tap Confirm. Inspect /fitness goal, change by submitting a replacement or use /fitness goal remove and confirm.
3. Ask “What could I delegate at work?” then /why. Try “Is all this time developing Aurora worthwhile?” followed immediately by “Challenge that recommendation.” Check /aiusage week. Eligible opinions can cost money.
4. Compare /board preview with your records. After authorisation, use the typed /board to create a meeting, then /board details. Reopen /board and ask “Why did you choose that?” or “What would happen if I did nothing?”
5. To change an actual proposal, reopen /board and send /board revise 1 Review the report preparation step. Confirm revision, then tap Accept 1 only if you agree. For a fitness proposal you can say “Make that two runs rather than three, and review it in a fortnight.” New wording needs fresh acceptance.
6. To link a real existing open commitment, reopen /board and send /board link 1 #42 with the correct numbers. Confirm the link. No experiment, job, reminder, new commitment or booking follows automatically.
7. Use /board review for progress, /board previous for the preceding week and /board history for earlier decisions. Start, complete or withdraw using the numbered buttons. Progress is owner-reported. Only measured trials contribute to verified savings.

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

The untouched Day 9 branch passed 944 tests. The pinned 0.9.1 planner fetched the exact remote candidate, verified the manifest, passed pip check and ran **1,016 passed, 0 failed, 0 skipped**. One existing Starlette TestClient deprecation warning remains. Lint, formatting, shell syntax, ShellCheck, user-mode unit verification and offline demos passed. The limited unit verifier substitutes temporary paths and omits DynamicUser. It cannot establish target service readiness.

Disposable PostgreSQL rehearsals seeded each archived release, verified a backup by isolated restore, replayed migrations, rotated managed files using the release driver and checked 207 activities and 23 usage records. Both restored the original file manifest and rendered Ledger with the earlier code. Host checks, service control and production identities were simulated. The test suite also covers failure recovery, optional sockets and Ledger absence. No production installation was contacted.

Today and Board passed synthetic headless Chromium checks using an in-process HTTP test client at [375 × 812](docs/day-nine-one/board-375.png), [390 × 844](docs/day-nine-one/board-390.png), [768 × 1024](docs/day-nine-one/board-768.png), [1024 × 768](docs/day-nine-one/board-1024.png) and [1440 × 1000](docs/day-nine-one/board-1440.png). No horizontal document overflow. The private proxy, logout and expiry were simulated. No physical phone, tailnet, live provider, Watch, mailbox, Telegram delivery, paid inference or real builder was tested.

Classification and local synthesis still use rules. The board considers one suggestion per domain, with stable tie-breaking. Optional AI can recommend a different sequence within eligible selected items, choose a bounded approach and phrase a short challenge. It cannot change the saved order or write decisions. Complex preferences and arbitrary follow-ups are not generally understood. The single local objective per adviser is separate from broader knowledge. No automatic experiment creation, recurring reminders, direct health imports or distance measurements. See [future review](docs/DAY_TEN.md).

**Recommendation** Install the pin once the server checks and isolated restore pass. Start with local previews. Enable paid features and mobile access separately.
