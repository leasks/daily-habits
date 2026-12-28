QUICK START FOR STEPHEN
=======================

**I recommend a controlled direct upgrade from managed 0.10.2** once you have reviewed the pin and passed the checks below. The [synthetic week](docs/DAY_ELEVEN_TWO_DEMO.md) demonstrates approval, replacement, reconnect and follow-through. Start in Local mode, then trial paid capabilities separately. Nothing has been installed on your server.

| Evidence | Exact value |
|---|---|
| Branch and draft review | feature/aurora-day-eleven · [PR #30 against main](https://github.com/leasks/daily-habits/pull/30) |
| Last reviewed executable | 4d1b5a9388812f8629af05a0cc46dc7d4ee4e1aa · 0.10.2 · schema 16 |
| Reviewed documentation | 3d0614107aa838dc8bfbe2e5aaeb0a7c001bacff |
| Base | 5307843978343231c78491f033f7c7de7ff857a1 · merged main, identical tree to the reviewed documentation |
| Installation pin | e74c0743c6e53c4e8abc01717ee987d2e346d32c · 0.11.2 · schema 18 |
| Managed manifest | 85d8c034222b594ef4cbc1cc77ac355e98d37a95a2a6d1e0ed180a56738f1dab · [files](docs/0.11.2-managed.sha256) |

The patch starts at 7807dd6324d823f9e0289603b20c4cca95feaff3. Restricted family requests now use limited concepts or stay local. Today and tomorrow can have an exact, reviewable AI proposal. Acceptance, rejection and replacement are separate from board decisions. Progress requires owner review. Schema 18 is unchanged from 0.11.1. The driver applies outstanding migrations 017 and 018 directly from schema 16. No intermediate installation, new infrastructure, budget increase or rebind is needed.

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

Require managed 0.10.2 schema 16 at 4d1b5a9388812f8629af05a0cc46dc7d4ee4e1aa, or, for a development installation only, 0.11.0 schema 17 at 412ccfd12235de416dc3c77f08e1bc9c386a7c9f or 0.11.1 schema 18 at 2db635230e98345429e04a94b7cec40153d6cb51. Require the expected origin, clean source checkout and known healthy worker. Review the fetched files before running them. The following works with the exact candidate even after the documentation commit, while that commit is reachable on origin.

~~~bash
candidate=e74c0743c6e53c4e8abc01717ee987d2e346d32c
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

Review the pin and manifest again. Type TEST at the test prompt and only confirm **e74c0743c6e5** after success. On failure use section 4. Never substitute a moving branch tip.

~~~bash
make version && make health &&
fingerprints > "$maintenance/settings.after" &&
cmp "$maintenance/settings.before" "$maintenance/settings.after"
counts
aurora_sql 'SELECT max(version) FROM aurora_versions'
installed_aurora polling-status
sudo -u aurora env AURORA_CHECK_OWNER=1 make -s -C /opt/aurora ai-first-check
~~~

Require verified 0.11.2, schema 18, matching settings, expected counts and normal polling. Restore only previously active Ledger units. Confirm a fresh report, private loopback binding and HTTP 401 before login. Verify SSH access and existing login privately. No builder start or commission is required. The installed check reads settings and aggregate usage locally. Source checks use the process environment and skip the installed database. Both are free. Sample reservation fit does not guarantee that a longer message will fit.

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

**Stage B · optional, paid.** Review existing AI settings. Five optional settings since 0.10.2 are listed below. Only change the intended existing lines, avoiding duplicate keys.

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
PLANNING_CONTEXT_MODE=aggregates
COUNCIL_AI_ENABLED=true
PROFESSIONAL_QUESTIONS=false
BRIEFING_AI_ENABLED=false
EVALUATION_MAX_USD=0
~~~

| Optional variable since 0.10.2 | Default | Effect if enabled |
|---|---|---|
| PLANNING_AI_ENABLED | false | Recommended after diary review. Forwards screened requests, time, calendar coverage, anonymous busy intervals and possible windows, working and away flags, domain counts, goal and commitment dates and action states. Important follow-up counts require existing email AI permission. One synthesis call plus at most one repair. |
| PLANNING_CONTEXT_MODE | aggregates | Only new setting in 0.11.2. Keep aggregates initially. approved_personal allows separately authorised wording in planning. May add tokens to existing calls. Restart the worker. |
| COUNCIL_AI_ENABLED | false | Recommended after testing planning. Requires First, planning, board and adviser AI. A new /board can cost up to six specialist requests, one Chair and one possible Chair repair. Only the Chair gets cross-domain context. A scheduled board slot becomes an invitation to open /board. |
| PROFESSIONAL_QUESTIONS | false | Leave off unless happy to send screened general engineering or work wording to the adviser. Work aggregates retain their own permission. Never supply employer material or credentials. |
| EVALUATION_MAX_USD | 0 | Leave zero. A positive per-run ceiling allows a separately confirmed interactive test of synthetic data with metering. No recurring job. |

Restart aurora.service after changing worker settings. The evaluation command reloads settings for each run. To reverse, set the five optional values back to their defaults and restart. Select /ai local to stop First routing. Voice and existing scheduled options are independent. Preserve existing choices if they differ from the example.

**Stage C · optional personalised trial.** In private Telegram select /ai first. Try “Ask the fitness coach for a home chest and arms routine using only dumbbells, bands or body weight.” Then “Can we make it shorter?” and, only if intended, “Make that my goal.” Verify /goals. Ask “What's the plan for tomorrow?” Compare the actual diary, deadlines and suggested outcomes. No calendar write occurs. Check /why immediately after a turn, then /aiusage and /intelligence month. Check the private Ledger for per-role tokens and estimates. Charges are estimates or holds. Do not send test prompts containing protected names or employer details.

## 3. Recover the missed commitment and start a meeting

Installation never adds the missed commitment. First confirm the intended week. “Next week” means the next London Monday through Sunday at message time. If the original week has passed, choose an appropriate new date. Check /commitments for duplicates before sending once.

> For next week, make activities that are fun for my family a commitment to monitor.

Look for **Commitment saved**, the dates, the Family and Home PA and review date. Verify /commitments and /plan next week independently. If missing, treat it as unsaved. Check /why, /pending and the lists before resending. A generic acknowledgement is not a receipt. Avoid names or details about an absent relative. A review does not guarantee a separate notification. For an explicit reminder select one commitment and supply a day and exact HH:MM. /undo only reverses the latest supported activity change.

Open /board preview first, then /board to save. Use /board resume when interrupted. Answer the missing-objective question, inspect the proposed local adviser objective and use Confirm, or say “Dismiss that question” or “Ask later”. With AI off use /fitness goal followed by your objective and confirm the button. Try /family goal or /strategy goal similarly. Confirming creates a private knowledge goal. Check /goals and /profile goals. Old preferences remain local hints until you explicitly set a goal. Inspect /board details before agreement. In First say “Change the first proposal to protect family time” and reopen /board to check all proposals. Agree the displayed plan only if intended or use individual buttons. Verify /board review and /plan next week. Accepted priorities are intentions, not completed activities or new appointments.

### Test one decision at a time

* Ask “What’s the plan for tomorrow?” in First. Look for **Proposed internal outcomes** and the London date. Read the private diary and the numbered outcomes. Use **Accept day** or reply directly “That sounds good. Let’s go with that.” Check **Agreed outcomes** and /plan tomorrow. A plain agenda, week or range has no such approval. If uncertain, reopen the intended view.
* Ask “Actually, keep tomorrow afternoon free.” Check the entire **Proposed replacement**. Accept with **Replace agreed day** or reply Yes to the specific offer. **Reject proposal** leaves the previous agreement intact. Use the original button if the provider goes offline. Request a fresh proposal if evidence or settings change, the day rolls over or two hours pass. Check /plan tomorrow again and the morning briefing on the day. Optional starts do not reserve calendar time.
* After a goal, promise or diary change use /board reconsider for a fresh paid deliberation when enabled. Compare /board details and approve only the revised proposals you want. Existing decisions remain. Reopening normally does not rerun the council.
* After logging a relevant activity, open /progress. Review the actual activity and target together. Choose Yes, Partly, No or Don’t ask again. Check /progress and /why. A positive association leaves completion unconfirmed. A delivered evening review is also separate from completion. Revisit /commitments and /board review if you missed one.

### Optional additional disclosure

Set PLANNING_CONTEXT_MODE=approved_personal only after the aggregate trial. Restart as above. Check /planning and /profile privately. Replace ID or N with the displayed number.

| Purpose | Consent | Withdrawal |
|---|---|---|
| Eligible confirmed wording | /profile allow ID planning after reviewing the exact text. This replaces the record’s existing role grant. For a time limit set /profile until ID YYYY-MM-DD first. | /private ID. Review other sharing separately. |
| Open family commitment | /planning family ID permits only “Protect family time” for seven days, tied to the commitment. | /planning revoke ID |
| One agreed weekly outcome | Open /board then /planning weekly N for an eligible non-work, non-engineering item. Expires after seven days or a revision change. | /planning weekly off |

Do not grant identifying wording. These grants are for planning. The other roles retain separate controls. Revocation can prevent future use and invalidate outstanding responses. It cannot recall a request already transmitted. Disable the mode and revoke individual grants before rollback.

**First week.** Day one compare the synced diary and a single write. Day two try a shorter routine and review the usage cost. Midweek inspect /commitments and /board review. Use updates or completion only for real changes. At the weekend review conflicts and one objective, check /aiusage and decide whether to retain First. Return to /ai local if advice is unreliable. Keep separate voice and provider permissions under review.

**Agreement.** Start a fresh week with /board, then /why. Look for Chair synthesis and actual contributors. If a meeting already exists, it reopens without a paid rerun. Inspect /board details. Use “Accept the first and third” or “Agree the whole plan” only for the currently displayed revision. A singular reply without one clear target should leave everything unchanged. Use /board resume if needed. Use /board review to record progress. For a goal answer, inspect the proposed wording before saying Yes. Check /goals after amendment, pause or resumption. For optional personal context switch both context modes to approved_personal, restart and grant a suitable confirmed record with /profile allow ID fitness. Use /private ID to revoke. This can share text. Never grant sensitive facts.

**Monitoring.** For private recovery send /familycommit next week once instead of retrying sensitive wording. It saves only “Family time” for the next Monday–Sunday. Verify /commitments. Use /monitor ID snooze 3, /monitor ID every 7 or /monitor ID stop with the commitment number. Check evening briefings with proactive mode briefings_only or above. Up to three eligible reviews share a briefing. The default is one check. No new paid monitoring is required. After reviewing costs, BRIEFING_AI_ENABLED=true enables scheduled synthesis with the existing notification policies and permitted roles. Restart the worker. Check /aiusage and Ledger for planning requests. Set it back to false to stop. Local command previews do not tell you how a paid model will respond.

**Optional operator evaluation.** Read [evaluation controls](docs/AI_EVALUATION_112.md). After installation the free preview is safe without a provider request.

~~~bash
installed_aurora ai-evaluation-preview CASE=smoke
installed_aurora ai-evaluation-preview CASE=all
~~~

Only if you intend to pay, verify the quoted prices, use sudoedit to set EVALUATION_MAX_USD=0.05 only if the smoke reservation fits and you accept that cost, and run the following interactively. Review the exact model and cap before typing PAY FOR SYNTHETIC TEST. Preview CASE=planning separately before considering the longer trial. Return the cap to zero afterwards.

~~~bash
installed_aurora ai-evaluation CASE=smoke
~~~

## 4. Recovery and rollback

A failed plan makes no service changes. If service checks fail, inspect systemctl status locally for the affected unit. Keep any output private. After a failed rotation inspect make version, make health and the installed marker before doing anything else. If the driver recovered the known earlier release, verify counts and settings then resume recorded Ledger state. Do not blindly roll back a second time.

For deliberate rollback resolve /pending, select /ai local, turn off enhanced advice, board AI and new scheduling in the environment, restart and check health. Disable incompatible mobile exposure. Wait for old buttons and pending deliveries to expire or drain. Older code cannot enforce newer context or feedback choices. Back up again as in section 1. Use the same 0.11.2 source pin. For a later maintenance window take a fresh optional_services record while healthy. Never replace an active-unit record with paused states.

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


Verify the previous 0.10.2 or development 0.11.0 or 0.11.1 marker with schema **18 retained**, compare settings, then run optional_services ledger to restore the recorded Ledger state. Leave builder execution off. The prior runtime ignores the new metadata and has its own original prompts. Use the 0.11.2 source driver for health on schema 18. Do not downgrade or restore over the live database. Keep backups and snapshots if recovery is uncertain. See [rollback](docs/ROLLBACK.md).

## 5. Independent review findings

All named tests below are in tests/test_patch112.py unless otherwise stated. They exercise synthetic records. See the [captured week](docs/DAY_ELEVEN_TWO_DEMO.md) and [execution paths](docs/CHIEF_OF_STAFF.md).

| Finding | Implementation | Regression evidence and outcome |
|---|---|---|
| Family projection leaked lower-case names, leading names and addresses | app/semantic.py, ai.py, reasoning.py. Use constants or withhold detected restricted input. Check subsequent contexts. | test_payload and test_voice_projection passed, inspecting HTTP bodies including interpretation and later requests. The voice case starts from a transcript. |
| Displayed AI outcomes could not be accepted | app/council.py, planning.py, chief.py. Persist the offer separately, require delivery, compare the prior revision, read back exact stored values inside the transaction. | test_daily, test_button, test_local_button_after_timeout passed for natural approval, reconnection, replacement, rejection, original button and exact values. |
| Weekly and daily scopes could be confused | app/semantic_dispatch.py, menus.py, planning.py. Bind the displayed subject and guard competing targets. | test_different_scopes, test_direct_reply_stale_and_current, test_evidence_changes, test_range_no_approval and test_patch111.py scope tests passed. Calendar, withdrawal, meeting revision, expiry and a competing draft can prevent acceptance. |
| Invented history and reminder status | app/claims.py and adviser_ai.py. Restrict record components to supported local values. Keep proposal screening and separate receipts. | test_unverified and test_record_component passed for reported phrases and an invented record selector. The week preserves multiline numerical training advice. |
| Planning lacked approved wording | app/profile.py, followthrough.py, council.py. Add purpose-specific grants with evidence checks. | test_context_and_revocation, test_grant_expires_or_changes, test_revoke_before_delivery and test_different_scopes passed. Default remains aggregates. |
| Recorded activity was disconnected from goals and commitments | app/followthrough.py, council.py. Store reviewed reference pairs, exclude stale rows, leave status and minutes alone. | test_progress and test_patch111.py test_week passed for Yes, Partly, No, suppression, replay, cancellation and Friday retrieval. |
| Board could not revisit changed circumstances | app/board.py and council.py. Reconsider explicitly, preserve decisions and retain bounded history. | test_reconsider passed. No automatic rerun or guarantee a new suggestion will be better. |
| Briefings and outstanding reviews | app/briefings.py and planning.py. Read accepted outcomes, retain existing review delivery policy. | test_daily and the week verified exact briefing wording after reconnect and replacement. A delivery receipt does not resolve an action. |
| Evaluation was detached from real contracts | app/model_trial.py uses production prompts, validators, model selection and metering with synthetic packets. | test_evaluation_contracts and free preview passed. Provider responses and failure handling are tested offline. Live trials remain optional. |
| Visibility of proposals and progress | app/ledger_export.py, ledger_view.py and council.py. Show date, decision state, counts and role evidence privately. | Ledger suite passed. Synthetic Today and Board pages fitted 360, 390 and 1280 pixel layouts. Telegram rechecks any pending offer. |
| Direct upgrade and recovery | Existing SQL migrations and scripts/release.py. No migration beyond 018. | Populated archive, restore and replay checks passed from all three prior pins. See below for simulation boundaries. |

## 6. Verification and decision

The pre-patch suite passed 1,204 tests. The final candidate used disposable PostgreSQL and mocked model transport. No live calendar, mailbox, Telegram, account, production host or paid evaluation was used.
The remote upgrade planner fetched e74c0743c6e53c4e8abc01717ee987d2e346d32c, verified the pinned manifest and completed its dry run. **1,238 tests passed** in 371.14 seconds with one warning. All 155 managed checksums matched. The 17 Bash blocks in this guide passed syntax checks. Host preflight remains necessary.

* The 34 patch cases, 165 Chief of Staff acceptance tests, 196 AI First acceptance tests and 27 Ledger tests passed. Counts overlap. Both synthetic week tests passed. The existing offline demonstrations completed, including board, AI routing, fitness, email, mobile access and supervised builder fixtures. The free all-case evaluation preview showed a maximum of 15 requests. No money was spent.
* Ruff, formatting, shell syntax, ShellCheck, dependency checks and repository unit-file verification passed. The test environment reported a Starlette test client deprecation warning. The guide still requires host checks against installed paths.
* For each prior executable, a disposable harness loaded its archived SQL, bound a synthetic owner, inserted a linked activity and commitment, goal and board record, took a fixture backup and tested an isolated restore. It applied current migrations twice, compared the retained values and verified schema 18. Separate runs exercised each earlier Python runtime logging an activity on retained schema 18. Release tests use simulated service rotation, recovery and optional units. No live switch or restore was performed. These checks sample retained data and do not reproduce Stephen’s full database.

### Where to draw the line

**Installation blockers.** Stop on a different source or manifest, unknown schema or marker, unhealthy polling, unexpected writes or service activity, failed offline tests, missing snapshot or failed restore. No reported P0 failure remains reproducible in the reviewed offline scenarios. The unchanged schema since 0.11.1, sampled older-runtime compatibility and reversible activation support a supervised upgrade.

**Activation blockers.** Keep paid features off until prices, budgets, provider selection and the information each permission releases are understood. Use ordinary local commands if coverage is missing. Do not rely on proposed free time before a healthy sync. For sensitive household arrangements use /familycommit next week or another deliberate local entry. The constant projection protects recognised restricted text. It can drop important nuance or reject a request. It is not a universal detector of names, addresses, novel relationship wording or identifying data in earlier records. Review legacy grants and avoid putting personal details into ordinary First requests. Existing retention still applies. Voice processing may transmit audio before transcript screening.

**Model trial.** Start with the free preview. If choosing paid activation, check the smoke case and read synthetic answers before relying on planning or board judgement. The evaluator uses synthetic fixtures and production contracts. It does not recreate real records or perform writes to owner plans. An estimate depends on configured prices. The model can misinterpret approval language. Prefer the displayed buttons for consequential changes. Typed records and transactional receipts are authoritative. Prose screening cannot establish the truth of every generated sentence.

**Scope for improvement.** Daily offer approval covers today and tomorrow, up to three priorities. A replacement is reviewed as a whole. Weekly and longer advice stays separate. A local command can show its own suggestions. Reconsideration is a fresh bounded meeting, with six prior snapshots, rather than continuous background deliberation. Progress review is on demand. It uses domain and date overlap among up to 60 recent eligible observations over 14 days. The last 300 association decisions are retained. A correction, changed target or restored row version can require reconfirmation. A link to a promise does not prove completion of a related weekly action. The mock week shows that distinction. Broader correction combinations and long-term cross-week analysis would benefit from further coverage.

Real model quality, network behaviour, live delivery retries, external calendar freshness, Ubuntu service rotation and performance on the Mac mini remain unverified. Nothing here authorises automatic activation, commissioning or merging.
