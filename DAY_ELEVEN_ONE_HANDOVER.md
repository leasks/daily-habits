QUICK START FOR STEPHEN
=======================

**HOLD production at 0.10.2.** This is a review candidate. Read the [synthetic week](docs/DAY_ELEVEN_ONE_DEMO.md) and limitations below before approving a supervised upgrade. The new scopes are optional. No production changes or paid evaluation were made.

| Evidence | Exact value |
|---|---|
| Branch and draft review | feature/aurora-day-eleven · [PR #30 against main](https://github.com/leasks/daily-habits/pull/30) |
| Last reviewed executable | 4d1b5a9388812f8629af05a0cc46dc7d4ee4e1aa · 0.10.2 · schema 16 |
| Reviewed documentation | 3d0614107aa838dc8bfbe2e5aaeb0a7c001bacff |
| Base | 5307843978343231c78491f033f7c7de7ff857a1 · merged main, identical tree to the reviewed documentation |
| Installation pin | 2db635230e98345429e04a94b7cec40153d6cb51 · 0.11.1 · schema 18 |
| Managed manifest | f9d08600baaf5aaca18c8a4bfd0a3ce86de0797af407833a6ff4af61fb282f7f · [files](docs/0.11.1-managed.sha256) |

The patch starts from da63d9ef97d24b4e727f8d9b5ef63b13b81cc011 on the existing branch. It verifies the scope of agreement, uses one confirmed goal store, catches up missed reviews and offers separate paid planning and board synthesis. Migration 018 adds two nullable review columns. No new services, dependencies, bindings or budget increases.

Before maintenance, finish open timers, resolve /pending, check /ai, note the current mode and choose /ai local. This does not turn off voice. Let unsent replies drain. Do not send new messages during maintenance. Keep this document open separately from the checkout. Treat all private output as sensitive. Run blocks one by one in the same shell and stop on any failure.

## 1. Mandatory managed upgrade

For the existing Ubuntu Server Mac mini with PostgreSQL, Telegram, calendar connections, Mailopoly and optional Ledger. Use one private Bash session as the ordinary deployment user after approval. Keep this guide open outside the checkout. Stop at any error, unknown installation marker, drift, unexpected unit state or active assignment. Never source credentials, run setup, deploy afresh, re-register providers or change the optional builder. Keep its supervised chatgpt authentication, false API fallback, false scheduling and existing execution setting.

### Inspect and pin

~~~bash
cd "$HOME/aurora-source"
umask 077
sudo cat /opt/aurora/DEPLOYED
sudo grep -E '^(VERSION|SCHEMA) =' /opt/aurora/app/version.py
sudo test -f /etc/aurora/.managed && sudo test -s /etc/aurora/.database && echo Managed
aurora_sql() { sudo -u postgres psql -X -v ON_ERROR_STOP=1 -h /var/run/postgresql -p 5432 -d aurora -Atc "$1"; }
aurora_sql 'SELECT max(version) FROM aurora_versions'
counts() { aurora_sql "SELECT (SELECT count(*) FROM activities),(SELECT count(*) FROM knowledge),(SELECT count(*) FROM commitments),(SELECT count(*) FROM user_preferences WHERE key LIKE ':board:%'),(SELECT count(*) FROM email_progress),(SELECT count(*) FROM follow_ups),(SELECT count(*) FROM ai_usage)"; }
counts
systemctl is-active aurora.service
systemctl list-timers --all 'aurora*' --no-pager
sudo grep -E '^BUILDER_(AUTH_MODE|ALLOW_API_FALLBACK|SCHEDULED_ENABLED|EXECUTION_ENABLED)=' /etc/aurora/aurora.env
sudo grep -E '^(AI_PROCESSING_MODE|DAILY_BUDGET|MONTHLY_BUDGET|CONVERSATION_DAILY_CAP|ADVISER_AI_ENABLED|BOARD_AI_ENABLED|ADVISER_CONTEXT_MODE|BOARD_CONTEXT_MODE|ADVISER_QUESTION_CONTEXT|VOICE_ENABLED|WORKDAY_AI_ENABLED|EMAIL_AI_ENABLED|OPPORTUNITY_AI_ENABLED|BRIEFING_AI_ENABLED|MAILOPOLY_SCHEDULED)=' /etc/aurora/aurora.env
installed_aurora() { sudo -u aurora make -s -C /opt/aurora "$@"; }
installed_aurora polling-status
systemctl show aurora-calendar-sync.service aurora-jobs.service aurora-backup.service -p Id -p Result -p ExecMainStatus
git status --short --branch
git remote get-url origin | grep -Eq '^(https://github.com/|git@github.com:|ssh://git@github.com/)leasks/daily-habits(\.git)?$' && echo 'Expected origin'
~~~

Require managed 0.10.2 schema 16 at 4d1b5a9388812f8629af05a0cc46dc7d4ee4e1aa, or, for a development installation only, 0.11.0 schema 17 at 412ccfd12235de416dc3c77f08e1bc9c386a7c9f. Require the expected origin, clean source checkout and known healthy worker. Review the fetched files before running them. The following works with the exact candidate even after the documentation commit, while that commit is reachable on origin.

~~~bash
candidate=2db635230e98345429e04a94b7cec40153d6cb51
base=5307843978343231c78491f033f7c7de7ff857a1
test -z "$(git status --porcelain)" &&
git fetch --no-tags origin feature/aurora-day-eleven &&
git merge-base --is-ancestor "$candidate" FETCH_HEAD &&
git fetch --no-tags origin "$candidate" &&
test "$(git rev-parse FETCH_HEAD)" = "$candidate" &&
git merge-base --is-ancestor "$base" "$candidate" &&
git diff --stat "$base" "$candidate"
git diff "$base" "$candidate" -- app scripts sql tests Makefile .env.example 'requirements*.txt'
~~~

Stop if the pin is unavailable or the installed version differs. Review the exact candidate and the managed file changes. The documentation commit follows the installation pin.

~~~bash
test -z "$(git status --porcelain)" && git switch --detach "$candidate" &&
test "$(git rev-parse HEAD)" = "$candidate" && echo 'Pin verified'
maintenance=$(mktemp -d "$HOME/aurora-maintenance.XXXXXXXX")
echo "$maintenance"
state="$maintenance/units.json"
optional_services() { /usr/bin/python3 -I scripts/maintenance.py "$1" "$state"; }
fingerprints() {
  sudo sha256sum /etc/aurora/aurora.env || return 1
  if sudo test -f /etc/aurora-ledger/ledger.env; then
    sudo sha256sum /etc/aurora-ledger/{ledger.env,ledger.digest} || return 1
  fi
}
builder_files() {
  if sudo test -d /opt/aurora-builder; then
    sudo find /opt/aurora-builder/app -maxdepth 1 -type f -name '*.py' -exec sha256sum {} + || return 1
    sudo sha256sum /opt/aurora-builder/codex || return 1
    sudo find /etc/systemd/system -maxdepth 1 -type f \( -name 'aurora-codex*' -o -name 'aurora-engineering*' -o -name 'aurora-commission*' \) -exec sha256sum {} +
  fi
}
systemctl list-units --state=active,activating,deactivating 'aurora-*@*.service' --no-pager
builder_files > "$maintenance/builder.before" &&
fingerprints > "$maintenance/settings.before" && optional_services record
~~~

Save the maintenance path privately. The snapshot lasts 24 hours. Wait for idle one-shot units and require inactive commissioning. Keep existing development venv dependencies. Only if missing, prepare the source venv using Python 3.11+ with PostgreSQL tools, FFmpeg and ShellCheck available. Do not alter the installed venv.

~~~bash
test -x .venv/bin/python || python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt -r requirements-mailopoly.txt
~~~

Run the offline comparison and planner. No live evaluation or builder is needed.

~~~bash
.venv/bin/python -m pip check && make lint && scripts/verify_units.sh &&
make chief-of-staff-check chief-of-staff-week-demo chief-of-staff-acceptance &&
make check-update TARGET="$candidate" &&
make upgrade-plan TARGET="$candidate" && make health
~~~

Require the exact manifest above, successful offline tests, Dry run complete and healthy installation. Verify original units on Ubuntu with the installed paths and system manager before rotation. If necessary check optional units only when installed.

~~~bash
sudo systemd-analyze --man=no verify systemd/aurora*
if sudo test -f /etc/systemd/system/aurora-ledger.service; then sudo systemd-analyze --man=no verify ledger/aurora*; fi
~~~

### Back up, restore in isolation, then rotate

~~~bash
sudo -u postgres env RETENTION_DAYS=9999 /opt/aurora/scripts/backup.sh &&
latest=$(sudo find /var/backups/aurora -maxdepth 1 -type f -name 'aurora-*.dump' | sort | tail -1) &&
printf 'Check this new trusted archive %s\n' "$latest"
~~~

Check the path against the new archive before trusting it. Keep a protected independent copy. The temporary copy below is also private.

~~~bash
test -n "$latest" && sudo cat "$latest" > "$maintenance/backup.dump" &&
scripts/restore.sh --trust-dump "$maintenance/backup.dump"
~~~

Require PASS and plausible counts. Then pause previously active optional services, leave inactive services alone and let the managed driver handle core timers.

~~~bash
test "$(git rev-parse HEAD)" = "$candidate" &&
test -z "$(git status --porcelain)" &&
optional_services pause &&
make upgrade TARGET="$candidate"
~~~

Review the pin and manifest again. Type TEST at the test prompt and only confirm **2db635230e98** after success. On failure use section 4. Never substitute a moving branch tip.

~~~bash
make version && make health &&
fingerprints > "$maintenance/settings.after" &&
cmp "$maintenance/settings.before" "$maintenance/settings.after"
counts
aurora_sql 'SELECT max(version) FROM aurora_versions'
installed_aurora polling-status
sudo -u aurora env AURORA_CHECK_OWNER=1 make -s -C /opt/aurora ai-first-check
~~~

Require verified 0.11.1, schema 18, matching settings, expected counts and normal polling. Restore only previously active Ledger units. Confirm a fresh report, private loopback binding and HTTP 401 before login. Verify SSH access and existing login privately. No builder start or commission is required. The installed check reads settings and aggregate usage locally. Source checks use the process environment and skip the installed database. Both are free. Sample reservation fit does not guarantee that a longer message will fit.

~~~bash
optional_services ledger
systemctl list-timers --all 'aurora*' --no-pager
sudo ss -ltnp 'sport = :8787'
if systemctl is-active --quiet aurora-ledger.service; then
  sudo stat -c '%U:%G %a %y %n' /run/aurora-ledger/report.json
  curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8787/
fi
~~~

Only if you already use and approve supervised sockets, verify unchanged files and resume the recorded subset. Leave commissioning inactive and scheduling disabled. Stop if any instance is busy.

~~~bash
builder_files > "$maintenance/builder.after" &&
cmp "$maintenance/builder.before" "$maintenance/builder.after" &&
cmp "$maintenance/settings.before" "$maintenance/settings.after" &&
optional_services sockets
systemctl show aurora-{codex,engineering}.socket aurora-commission.timer -p Id -p UnitFileState -p ActiveState
systemctl list-units --state=active,activating 'aurora-*@*.service' --no-pager
~~~


## 2. Activate in stages

**Stage A · required, free.** Keep paid permissions as they were and the mode local. Check /version, /ai, /commitments, /goals, /plan, /tomorrow, /plan next week, /agents, /board preview and /aiusage. Compare a known appointment privately. Wait for a successful scheduled calendar sync before trusting coverage. Unknown, stale or partial coverage is not free time. Keep the existing SSH tunnel and Ledger login. Inspect the Board tab and AI usage. Do not rebind, set up a new database, register the menu or change builder authentication.

**Stage B · optional, paid.** Review existing AI settings. Four optional settings are listed below. Only change the intended existing lines, avoiding duplicate keys.

~~~bash
sudoedit /etc/aurora/aurora.env
sudo systemctl restart aurora.service &&
make health &&
sudo -u aurora env AURORA_CHECK_OWNER=1 make -s -C /opt/aurora ai-first-check
~~~

Use the same restart after subsequent environment changes. Timer jobs read settings on their next invocation. Keep provider credentials private. Do not start a commissioning service.

| Existing control | Default and recommendation |
|---|---|
| AI_PROCESSING_MODE | Example local, absent legacy. Select /ai first only after the checks. The owner override persists. Eligible personal messages are sent for interpretation. |
| LLM_MODEL, CLASSIFICATION_MODEL, CONVERSATIONAL_MODEL, REASONING_MODEL, REVIEW_MODEL | Keep the current working model. Empty role overrides inherit. The classifier handles orchestration and planning intent. Advisers use reasoning or conversation. Chair uses review or reasoning. |
| DAILY_BUDGET, MONTHLY_BUDGET, CONVERSATION_DAILY_CAP | Keep existing ceilings. Daily zero blocks paid use. Monthly and conversation zero mean no extra cap. Check INPUT_USD_PER_MILLION and OUTPUT_USD_PER_MILLION against current prices for every selected model. Retain a conservative REQUEST_RESERVE. |
| ADVISER_AI_ENABLED | Default false. Set true for paid specialist reasoning only if authorised. |
| ADVISER_QUESTION_CONTEXT | Default intent_only. Recommend screened_personal for equipment and short follow-ups if comfortable transmitting screened wording again. Work and engineering wording requires the extra switch below. |
| ADVISER_CONTEXT_MODE, BOARD_CONTEXT_MODE | Default aggregates. Start there. Optional approved_personal also needs /profile allow ID fitness or another selected domain. Review /profile and /private ID before disclosing any wording. |
| BOARD_AI_ENABLED | Default false. Enable separately after testing individual advice. A new eligible meeting can send scoped evidence for synthesis. Reopening an existing meeting does not force another call. |
| BOARD_ENABLED | Default false. Preserve the current schedule. Manual /board works without enabling a new scheduled meeting. Keep briefing, Workday, voice, mail, opportunity, proactive and builder switches unchanged. |

### Recommended intelligent configuration after review

Merge these individual lines into the existing file with sudoedit. Never replace the file. Preserve binding, secrets, verified prices, quotas, timeout, working model names, timezone, calendar, mail, notification schedule, Ledger, builder and all unrelated settings. Check /ai for the stored mode override. First use aggregates and no new scheduled spending. The existing AI First switch is independent of forwarding to another role.

~~~dotenv
AI_PROCESSING_MODE=ai_first
ADVISER_AI_ENABLED=true
ADVISER_QUESTION_CONTEXT=screened_personal
ADVISER_CONTEXT_MODE=aggregates
BOARD_AI_ENABLED=true
BOARD_CONTEXT_MODE=aggregates
PLANNING_AI_ENABLED=true
COUNCIL_AI_ENABLED=true
PROFESSIONAL_QUESTIONS=false
BRIEFING_AI_ENABLED=false
EVALUATION_MAX_USD=0
~~~

| New variable | Default | Effect if enabled |
|---|---|---|
| PLANNING_AI_ENABLED | false | Recommended after diary review. Forwards screened requests, time, calendar coverage, anonymous busy intervals and possible windows, working and away flags, domain counts, goal and commitment dates and action states. Important follow-up counts require existing email AI permission. One synthesis call plus at most one repair. |
| COUNCIL_AI_ENABLED | false | Recommended after testing planning. Requires First, planning, board and adviser AI. A new /board can cost up to six specialist requests, one Chair and one possible Chair repair. Only the Chair gets cross-domain context. A scheduled board slot becomes an invitation to open /board. |
| PROFESSIONAL_QUESTIONS | false | Leave off unless happy to send screened general engineering or work wording to the adviser. Work aggregates retain their own permission. Never supply employer material or credentials. |
| EVALUATION_MAX_USD | 0 | Leave zero. A positive per-run ceiling allows a separately confirmed interactive test of synthetic data with metering. No recurring job. |

Restart aurora.service after changing worker settings. The evaluation command reloads settings for each run. To reverse, set the four new values back to their defaults and restart. Select /ai local to stop First routing. Voice and existing scheduled options are independent. Preserve existing choices if they differ from the example.

**Stage C · optional personalised trial.** In private Telegram select /ai first. Try “Ask the fitness coach for a home chest and arms routine using only dumbbells, bands or body weight.” Then “Can we make it shorter?” and, only if intended, “Make that my goal.” Verify /goals. Ask “What's the plan for tomorrow?” Compare the actual diary, deadlines and suggested outcomes. No calendar write occurs. Check /why immediately after a turn, then /aiusage and /intelligence month. Check the private Ledger for per-role tokens and estimates. Charges are estimates or holds. Do not send test prompts containing protected names or employer details.

## 3. Recover the missed commitment and start a meeting

Installation never adds the missed commitment. First confirm the intended week. “Next week” means the next London Monday through Sunday at message time. If the original week has passed, choose an appropriate new date. Check /commitments for duplicates before sending once.

> For next week, make activities that are fun for my family a commitment to monitor.

Look for **Commitment saved**, the dates, the Family and Home PA and review date. Verify /commitments and /plan next week independently. If missing, treat it as unsaved. Check /why, /pending and the lists before resending. A generic acknowledgement is not a receipt. Avoid names or details about an absent relative. A review does not guarantee a separate notification. For an explicit reminder select one commitment and supply a day and exact HH:MM. /undo only reverses the latest supported activity change.

Open /board preview first, then /board to save. Use /board resume when interrupted. Answer the missing-objective question, inspect the proposed local adviser objective and use Confirm, or say “Dismiss that question” or “Ask later”. With AI off use /fitness goal followed by your objective and confirm the button. Try /family goal or /strategy goal similarly. Confirming creates a private knowledge goal. Check /goals and /profile goals. Old preferences remain local hints until you explicitly set a goal. Inspect /board details before agreement. In First say “Change the first proposal to protect family time” and reopen /board to check all proposals. Agree the displayed plan only if intended or use individual buttons. Verify /board review and /plan next week. Accepted priorities are intentions, not completed activities or new appointments.

**First week.** Day one compare the synced diary and a single write. Day two try a shorter routine and review the usage cost. Midweek inspect /commitments and /board review. Use updates or completion only for real changes. At the weekend review conflicts and one objective, check /aiusage and decide whether to retain First. Return to /ai local if advice is unreliable. Keep separate voice and provider permissions under review.

**Agreement.** Start a fresh week with /board, then /why. Look for Chair synthesis and actual contributors. If a meeting already exists, it reopens without a paid rerun. Inspect /board details. Use “Accept the first and third” or “Agree the whole plan” only for the currently displayed revision. A singular reply without one clear target should leave everything unchanged. Use /board resume if needed. Use /board review to record progress. For a goal answer, inspect the proposed wording before saying Yes. Check /goals after amendment, pause or resumption. For optional personal context switch both context modes to approved_personal, restart and grant a suitable confirmed record with /profile allow ID fitness. Use /private ID to revoke. This can share text. Never grant sensitive facts.

**Monitoring.** For private recovery send /familycommit next week once instead of retrying sensitive wording. It saves only “Family time” for the next Monday–Sunday. Verify /commitments. Use /monitor ID snooze 3, /monitor ID every 7 or /monitor ID stop with the commitment number. Check evening briefings with proactive mode briefings_only or above. Up to three eligible reviews share a briefing. The default is one check. No new paid monitoring is required. After reviewing costs, BRIEFING_AI_ENABLED=true enables scheduled synthesis with the existing notification policies and permitted roles. Restart the worker. Check /aiusage and Ledger for planning requests. Set it back to false to stop. Local command previews do not tell you how a paid model will respond.

**Optional operator evaluation.** Read [evaluation controls](docs/AI_EVALUATION_111.md). After installation the free preview is safe without a provider request.

~~~bash
installed_aurora ai-evaluation-preview CASE=smoke
installed_aurora ai-evaluation-preview CASE=all
~~~

Only if you intend to pay, verify the quoted prices, choose a small cap above the smoke reservation using sudoedit, and run the following interactively. Review the exact model and cap before typing the requested confirmation. Return the cap to zero afterwards.

~~~bash
installed_aurora ai-evaluation CASE=smoke
~~~

## 4. Recovery and rollback

A failed plan makes no service changes. If service checks fail, inspect systemctl status locally for the affected unit. Keep any output private. After a failed rotation inspect make version, make health and the installed marker before doing anything else. If the driver recovered the known earlier release, verify counts and settings then resume recorded Ledger state. Do not blindly roll back a second time.

For deliberate rollback resolve /pending, select /ai local, turn off enhanced advice, board AI and new scheduling in the environment, restart and check health. Disable incompatible mobile exposure. Wait for old buttons and pending deliveries to expire or drain. Older code cannot enforce newer context or feedback choices. Back up again as in section 1. Use the same 0.11.1 source pin. For a later maintenance window take a fresh optional_services record while healthy. Never replace an active-unit record with paused states.

~~~bash
prior=$(sudo cat /opt/aurora-releases/previous)
if [[ "$prior" =~ ^[0-9]+T[0-9]+Z-previous$ ]]; then
  sudo cat "/opt/aurora-releases/$prior/DEPLOYED"
  sudo cat "/opt/aurora-releases/$prior/ACTIVE"
fi
aurora_sql "SELECT count(*) FROM outbox WHERE sent_at IS NULL AND (expires_at IS NULL OR expires_at>now())"
~~~

Require no pending deliveries and the expected compatible snapshot. Confirm ROLLBACK only at the prompt.

~~~bash
test "$(git rev-parse HEAD)" = "$candidate" &&
optional_services pause && make rollback &&
make version && make health
counts
~~~


Verify the previous 0.10.2 or development 0.11.0 marker with schema **18 retained**, compare settings, then run optional_services ledger to restore the recorded Ledger state. Leave builder execution off. The prior runtime ignores the new metadata and has its own original prompts. Use the 0.11.1 source driver for health on schema 18. Do not downgrade or restore over the live database. Keep backups and snapshots if recovery is uncertain. See [rollback](docs/ROLLBACK.md).

## 5. Independent review follow-up

| Finding | Implementation and regression evidence | Result and residual risk |
|---|---|---|
| “Previous” approved everything | app/board.py, chief.py, semantic.py. tests/test_patch111.py test_scope and test_snapshot | Passed for three proposals, whole scope, subset, stale digest, changed visibility, selected previous and replay. Depends on correct model interpretation of explicit whole-plan intent. |
| False success and invented history | app/chief.py, claims.py, reasoning.py, adviser_ai.py. test_claims and tests/test_eleven.py failed_write, partial_and_followup, combined_timeout, false_claim | Passed for the reported strings and failure cases. Only application receipts evidence a write. Pattern screening still cannot prove arbitrary generated prose. Older operations keep their existing confirmation paths. |
| Programme formatting and context | app/adviser_ai.py, roles.py. test_week, test_repair_cache and tests/test_adviser_ai.py | Mocked multiline and numerical programmes passed. Typed proposal text still carries exercise details. No proof of model or medical quality. Question forwarding is bounded to 1,800 characters. |
| Family paraphrases and private recovery | app/semantic.py and semantic_dispatch.py. test_family, test_restricted, test_overdue_and_private_recovery | Both requested phrasings passed. Named and sensitive fixtures stay local. Span screening is conservative and cannot detect every identifier. Use the explicit local command for private arrangements. |
| Two goal stores | app/board.py, chief.py and memory.py. test_week, test_edit_and_pause and test_outcome | Confirmed board goals appeared in /goals and planning. Revision checks support amendment and lifecycle. Unconfirmed legacy preferences stay hints. Review dates do not implement a full goal reminder service. |
| Fixed planning advice | app/council.py, worker.py, semantic_dispatch.py. test_week, test_repair_and_judgement and test_reject_bad_plan | Verified real routing into mocked planning, privacy of calendar titles, acceptance of model alternatives and rejection of bad slots, clocks and evidence. Slash views remain local. No autonomous diary updates. |
| Canned board, inappropriate actions and repetitive discovery | app/jobs.py, council.py, board.py. test_week, test_snapshot and tests/test_ten.py | Three independent mock contributions and a Chair produced an amendable persistent plan. Discovery is limited to one question. Suppression is coarse by domain. Discussion can require a fresh explicit selection. No full negotiation loop. |
| Missed or duplicated checks | sql/migrations/018_reviews.sql, briefings.py, worker.py. test_overdue_and_private_recovery and existing jobs tests | Verified due and overdue grouping and stopped monitoring. The regression simulates delivery state for catch-up. Full live delivery, midweek prioritisation and evidence-based suppression remain unverified. |
| Hidden usage and limited owner views | app/intelligence.py, ledger_export.py, ledger_view.py. Ledger suite and isolated Chromium | Role totals and adviser review dates are visible. The Ledger deliberately omits goal text. Most validation failures still report a broad invalid-output category. |
| Live quality unknown | app/model_trial.py and test_trial_default_off | Preview and default-off behaviour checked. No live trial, recurring evaluation, paid call or model quality claim. The evaluation exercises individual contracts, without measuring end-to-end routing accuracy. |
| Managed upgrades | scripts/release.py, sql/migrate.sql, tests/test_postgres.py, tests/test_release.py | Rehearsed both populated source versions and code compatibility. No real service rotation, production backup or server changes. |

The older review fixture now checks the missing-workout question in the evidence detail and requires actionable choices. The numbered discussion fixture supplies a second concrete activity. The synthetic month and Ledger seed bind approval to a displayed digest. The previous transcript names the first proposal. These changes make the tests exercise the new consent and action requirements.

## 6. Verification and remaining decisions

The remote-pinned managed upgrade plan fetched 2db635230e98345429e04a94b7cec40153d6cb51, verified the manifest above and completed the dry run. **1,204 tests passed** in 313.44 seconds with one Starlette test client deprecation warning. The reviewed baseline at da63d9e passed 1,180 tests. A development regression run exposed three assumptions about questions, proposal counts and missing approval snapshots. Focused tests passed after the fixes.

- Offline checks passed for Ruff, formatting, shell syntax, ShellCheck, pip dependencies and scripts/verify_units.sh. Verify the installed unit paths separately on Ubuntu.
- Chief of Staff acceptance passed 131 tests. AI First acceptance passed 196. Ledger passed 27 with a Starlette/httpx deprecation warning. Counts overlap the complete suite.
- The offline activity, conversation, capture, intelligence, usability, menu, proactive, builder simulation, time, email, board, routing, profile, insights, fitness, import, mobile, AI First and Chief of Staff demonstrations passed. The [captured week](docs/DAY_ELEVEN_ONE_DEMO.md) includes a connection restart and a simulated provider timeout. No builder was enabled.
- Separate temporary PostgreSQL rehearsals used SQL from both exact earlier executable pins, populated activities, commitments, goals and board history, backed up and restored in isolation, ran current migrations twice and compared retained data. Both archived Python runtimes logged an activity on schema 18 in another disposable database. Managed rotation tests use simulated services. This is limited backward compatibility evidence.
- Synthetic Today and Board pages rendered at 360, 390 and 1,280 pixels in offline headless Chromium without horizontal document overflow. The Board showed the confirmed count and next review without goal wording. No public endpoint, real mobile login or SSH path was tested.

**Why hold.** The mock week demonstrates working operations and actual planning calls. It also shows the family activity without an automatic match to a particular promise. The plan remains open until the owner reports its outcome. A recommendation can lack personal detail because aggregate context hides titles and sensitive history. No guarantee exists that the live model chooses the right approval scope or always avoids misleading prose. Reviews catch up in batches rather than ranking by progress. Manual briefings cannot fully simulate the paid scheduled experience. Review these limits and the additional timing disclosures before installation. No live provider, Telegram, calendar, email, production performance or service behaviour has been validated.
