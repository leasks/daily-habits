# QUICK START FOR STEPHEN

Aurora 0.10.2 · schema 16 · [stacked PR #29](https://github.com/leasks/daily-habits/pull/29)

**Recommendation** — use the executable pin below for a controlled trial once all server checks pass. No merge or intermediate release required. In the owner chat check /ai, resolve any /pending items if supported, finish open timers and select /ai local before maintenance. Leave First off until you have reviewed the classifier disclosure and current prices. Keep voice settings under separate review. Start with local /profile, /fitness, /board preview and /insights. No API key, additional service or mobile configuration is needed for those. Keep the SSH tunnel and existing authentication. No production installation has been performed.

| Release evidence | Value |
|---|---|
| Development branch | feature/aurora-day-ten |
| Main | a6437735378382e5d26573a3920ab10a76a1f3e3, 0.8.1 |
| Reviewed Day 9.1 executable | e5d8a45000fc734b4353037353064bfa31a6636d |
| Stack base | 77289e5e95e97b24d27bc1f89cbb2172a287f5e7, documentation only after that executable |
| Day 10 executable | b963784c38557e5498edfa958866a76302860ab6 · 0.10.0 |
| Day 10.2 parent | af154547f03932f5c1e0283d3b8bfa18d6d80c59 · reviewed Day 10.1 tip |
| **Installation pin** | **4d1b5a9388812f8629af05a0cc46dc7d4ee4e1aa** |
| Managed SHA-256 manifest | **8463ec7c0a30857dec1494c02b9e0d9d32c071b9edd33c5ab164b148c296ddc2** |

[PR #28](https://github.com/leasks/daily-habits/pull/28) and #29 were open on 27 December 2026. #29 still targets feature/aurora-day-nine. Main was the merge base and lacked the implementation. Merge #28 first after review. For a history-preserving merge retarget #29 to main and rerun checks. For a squash or rebase compare trees, then replay only commits after 77289e5 on a fresh branch from updated main and review the resulting diff. Preserve subsequent changes. Never force push. Re-pin and revalidate any changed executable. Branch merge order is independent of installation order. Direct upgrade baselines are managed 0.8.1, 0.9.1 and 0.10.0 on schema 14 and 0.10.1 (ae46b63545d368f47049909741e347129cdf0c94) on schema 15. Dependencies are unchanged. Transactional migration 015 adds four activity columns and two indexes under existing owner RLS. It preserves historical rows and requires no rebind. Allow for the schema lock during rotation. Migration 016 adds a nullable checked opportunity choice on activities. Existing rows keep their original labels. Next migration is 017.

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
counts() { aurora_sql 'SELECT (SELECT count(*) FROM activities),(SELECT count(*) FROM knowledge),(SELECT count(*) FROM email_progress),(SELECT count(*) FROM follow_ups),(SELECT count(*) FROM ai_usage)'; }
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

Require managed schema 14 or 15, expected origin, clean source checkout and known healthy worker. Review the fetched files before running them. The following works with the exact candidate even after the documentation commit, while that commit is reachable on origin.

~~~bash
candidate=4d1b5a9388812f8629af05a0cc46dc7d4ee4e1aa
base=af154547f03932f5c1e0283d3b8bfa18d6d80c59
test -z "$(git status --porcelain)" &&
git fetch --no-tags origin "$candidate" &&
test "$(git rev-parse FETCH_HEAD)" = "$candidate" &&
git merge-base --is-ancestor "$base" "$candidate" &&
git diff --stat "$base" "$candidate"
git diff "$base" "$candidate" -- app scripts sql tests Makefile .env.example 'requirements*.txt'
~~~

For 0.8.1 also review git diff a643773 "$base". For 0.9.1 review git diff e5d8a45 "$base". For 0.10.0 review git diff b963784 "$base". For 0.10.1 review git diff ae46b63 "$base". The base used by these inspection commands is the reviewed Day 10.1 tip. If the pin is unavailable or a newer installation is present, stop and obtain a newly reviewed pin.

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
make ai-first-check ai-first-demo ai-first-acceptance &&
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

Review the pin and manifest again. Type TEST at the test prompt and only confirm **4d1b5a938881** after success. On failure use section 8. Never substitute a moving branch tip.

~~~bash
make version && make health &&
fingerprints > "$maintenance/settings.after" &&
cmp "$maintenance/settings.before" "$maintenance/settings.after"
counts
aurora_sql 'SELECT max(version) FROM aurora_versions'
installed_aurora polling-status
sudo -u aurora env AURORA_CHECK_OWNER=1 make -s -C /opt/aurora ai-first-check
~~~

Require verified 0.10.2, schema 16, matching settings, expected counts and normal polling. Restore only previously active Ledger units. Confirm a fresh report, private loopback binding and HTTP 401 before login. Verify SSH access and existing login privately. No builder start or commission is required. The installed check reads settings and aggregate usage locally. Source checks use the process environment and skip the installed database. Both are free. Sample reservation fit does not guarantee that a longer message will fit.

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

Check local calendar and Mailopoly diagnostics in a private session. Run the mail checks only for an enabled installation. Check the existing allowed accounts and the next authorised scheduled scan. Do not repeat initial authorisation.

~~~bash
installed_aurora calendar-status
installed_aurora email-verify STAGE=local
installed_aurora email-report
systemctl show aurora-calendar-sync.service aurora-jobs.service -p Id -p Result -p ExecMainStatus
~~~

In the owner chat send /version, /status, /calendar, /emailstatus and /today. Check for a single reply, expected diary items and recent scan timestamps. From the existing SSH client use the usual host alias as the value of AURORA_HOST.

~~~bash
read -r -p 'Existing SSH alias: ' AURORA_HOST
ssh -N -L 127.0.0.1:8787:127.0.0.1:8787 "$AURORA_HOST"
~~~

Open http://127.0.0.1:8787/ on the client and verify Today, Board, System and logout with the existing key. If already using Tailscale, check the approved private HTTPS origin on your phone, authentication and logout. Keep Funnel off. Retire the temporary dump securely after recovery checks according to your private backup policy.

## 2. Optional AI context

Preserve settings during upgrade. For balanced use start with /ai local and inspect /ai. Keep all optional AI permissions off for the initial classification trial. First sends eligible personal messages, even questions, and configured options to the classification role. The adviser wording switch only governs a subsequent reasoning request. Reserve professional material for high-level /workday capture. Keep confidential and third-party data, secrets, health records and mail out of ordinary text. Screening is imperfect. Review /why and /aiusage week after a question before enabling any other sharing. Add approved_personal only for the desired role and grant individual statements separately. Keep scheduled synthesis off initially.

To deliberately activate First, check the selected classification model supports strict Responses schemas, review CATEGORIES and PROJECTS for sensitive names, and verify prices and remaining budget. In private Telegram send /ai first and /ai. Use /mode balanced. This choice is persistent and immediate. Expect at least a classification attempt for each eligible natural message, even a short log. Additional chat, adviser or opportunity work can cost another request. Use /ai smart for fewer calls or /ai local to disable external text processing. Never raise limits to clear a backlog. Voice transcription is separately controlled.

For optional richer advice, enable ADVISER_AI_ENABLED only after these checks. ADVISER_QUESTION_CONTEXT=screened_personal adds eligible wording to the second request. ADVISER_CONTEXT_MODE=approved_personal and BOARD_CONTEXT_MODE=approved_personal cover individual specialist grants. Leave all three at default until you want those disclosures. Review /profile and /ai first. Restore intent_only and aggregates, set unwanted AI flags false and restart to disable these capabilities. Set VOICE_ENABLED=false separately if required.

Edit only the relevant lines once. For changes to the application environment use this block after maintenance. Never paste a key into chat.

~~~bash
sudoedit /etc/aurora/aurora.env &&
sudo -u aurora make -s -C /opt/aurora email-report >/dev/null &&
sudo systemctl restart aurora.service && make health
~~~

| Exact setting | Purpose | Default | Initial recommendation | Potential cost and privacy | Restart | Optional |
|---|---|---|---|---|---|---|
| ADVISER_QUESTION_CONTEXT | Adviser question and one valid prior recommendation | intent_only | intent_only | screened_personal adds bounded wording and tokens to enabled adviser requests | worker | yes |
| OPENAI_API_KEY | Provider authentication | empty | preserve privately | enables paid requests with permission and budget | worker | required for external AI |
| LLM_MODEL | Text fallback | gpt-4.1-mini | keep verified existing ID | billed according to role, check access and lifecycle | worker | fallback |
| CLASSIFICATION_MODEL | Semantic and older note classification | empty | empty to inherit a verified LLM_MODEL | eligible input and taxonomy, paid | worker | inherits LLM_MODEL |
| CONVERSATIONAL_MODEL | Chat and coaching | empty | empty to inherit LLM_MODEL | eligible wording and context, paid | worker | inherits LLM_MODEL |
| CATEGORIES | Personal taxonomy | empty uses built-in labels | review names | options included in classification | worker | yes |
| PROJECTS | Personal projects | Aurora | review names | screened choices included in First | worker | yes |
| RESPONSE_MODE | Response style | balanced | balanced | style in prompts, no independent call | worker or /mode | yes |
| RESPONSE_TOKENS | Output cap | 4096 | preserve | affects reservation | worker | yes |
| AI_TIMEOUT | Provider seconds | 35 | preserve | failed attempts can retain holds | worker | yes |
| CONTEXT_CHARS | Chat context | 1800 | preserve | extra evidence can cost tokens | worker | yes |
| REASONING_CONTEXT_CHARS | Deep context allowance | 8000 | preserve | eligible context and cost | worker | yes |
| COACHING | Separate explicit coaching and legacy advice | false | false | paid context | worker | yes |
| OPPORTUNITY_AI_ENABLED | Trial assessment | false | false | paid summary via reasoning | worker | yes |
| EMAIL_AI_ENABLED | Explicit mail counts | false | false | paid aggregate only | worker | yes |
| BRIEFING_AI_ENABLED | Scheduled synthesis | false | false | paid eligible briefings | worker | yes |
| PROACTIVE_DAILY_CAP | Extra USD ceiling | 0 | preserve | zero blocks proactive model requests | worker | yes |
| VOICE_ENABLED | Transcription switch | true | retain only if wanted | audio goes to provider even in Local with key and budget | worker | independent |
| TRANSCRIPTION_MODEL | Speech role | gpt-4o-mini-transcribe | verify existing model | paid audio | worker | with voice |
| VOICE_USD_PER_MINUTE | Speech rate | unset | verify actual price | audio estimate, no extra disclosure | worker | with voice |
| RAW_DAYS | Raw retention | 30 | preserve | unresolved turns last at most seven days | next tick | yes |
| ADVISER_CONTEXT_MODE | On-demand context | aggregates | aggregates | approved_personal can add approved wording and tokens | worker | yes |
| BOARD_CONTEXT_MODE | First meeting context | aggregates | aggregates | same, independent of adviser setting | worker | yes |
| ADVISER_AI_ENABLED | Single opinion | false | false then opt in | paid aggregate or approved context | worker | yes |
| BOARD_AI_ENABLED | Single synthesis | false | false | paid on first eligible meeting | worker | yes |
| AI_PROCESSING_MODE | Initial text routing | legacy | preserve, /ai local then /ai first for trial | eligible conversation may be external | worker for env | yes |
| WORKDAY_AI_ENABLED | Employment aggregates | false | false | shares eligible totals only | worker | yes |
| REASONING_MODEL | Opinion model | empty | empty | inherits conversational role, billed | worker | yes |
| REVIEW_MODEL | Meeting model | empty | empty | inherits reasoning role, billed | worker | yes |
| INPUT_USD_PER_MILLION | Input rate | unset | verified upper bound | shared pricing, no content | worker | needed for First and coordinator |
| OUTPUT_USD_PER_MILLION | Output rate | unset | verified upper bound | shared pricing, no content | worker | needed for First and coordinator |
| DAILY_BUDGET | UTC daily USD | 0 | preserve | zero blocks paid calls | worker | positive for paid use |
| MONTHLY_BUDGET | UTC monthly USD | 0 | preserve | zero means uncapped month | worker | yes |
| CONVERSATION_DAILY_CAP | Conversation USD | 0 | preserve | zero adds no sub-cap | worker | yes |
| REQUEST_RESERVE | Minimum hold USD | 0.05 | preserve | larger computed reservation can apply | worker | yes |
| BOARD_ENABLED | Replace weekly briefing | false | false | local unless separately authorised | worker | yes |
| BOARD_DAY | Week start | 6 | 6 (Sunday) | changes meeting boundary | worker | yes |
| BOARD_TIME | Local schedule | 18:00 | 18:00 | no extra slot | worker | yes |
| BOARD_MAX_PRIORITIES | Visible decisions | 3 | 3 | local | worker | yes |
| SPECIALISTS_DISABLED | Excluded domains | empty | preserve | reduces eligible sources | worker | yes |
| WORKDAY_AI_CONTEXT | Workday disclosure | aggregates | aggregates | high-level totals only if separately enabled | worker | yes |
| /profile depth | Adviser detail | balanced | /profile depth balanced | may affect output length | immediate | yes |
| BUILDER_AUTH_MODE | Existing supervised authentication | disabled | chatgpt | separate supervised workflow | preserve | yes |
| BUILDER_ALLOW_API_FALLBACK | Builder fallback | false | false | avoid API charges | preserve | yes |
| BUILDER_SCHEDULED_ENABLED | Scheduling | false | false | no automatic assignments | preserve | yes |
| BUILDER_EXECUTION_ENABLED | Execution | false | preserve unchanged | separate owner authority | preserve | yes |

Existing Telegram mode overrides the initial mode. /ai local leaves separate voice permissions intact. No new service settings since 0.10.1. Empty role overrides mean inherit. Keep existing verified custom models in place. The optional process flag AURORA_CHECK_OWNER defaults to unset, needs no restart and is only for the installed diagnostic. The listed defaults apply to omitted settings. The example file chooses local. Check both text rates against the maximum applicable rates across all roles. No automatic price lookup or per-role billing table is used. No price estimate is possible without the selected models and actual usage. See [cost controls](docs/AI_COSTS.md) and [routing](docs/AI_ROUTING.md).

## 3. Personal profile and first week in private Telegram

Use genuine observations and actual IDs only. Run synthetic examples in the offline suite. No live model test was run during development.

1. **Basic logging** — After checking /aiusage and the installed check, choose /ai first only if you accept a possible charge and external processing. Log the next real, non-sensitive task in your own words with its actual duration. Inspect /why immediately, /today and /aiusage. One validated classification and the expected stored fields establish a first compatibility check. If rejected, stop paid testing and use /ai local while checking the role, response cap, pricing, permissions and budget.
2. **Mixed purpose** — If you walk with family, describe both purposes. Verify /fitness and /timeline count one period. For a genuine mistake reply to the receipt with the corrected sport or purpose. Check all proposed fields before yes. /undo reverses the latest eligible change. Manual alternatives include /correct 42 Health and energy, /correct 42 sport none and /correct 42 35 minutes. For a real timed run say “Starting my run now” then “Finished” at the end. If abandoned, cancel it. Check any elapsed time before accepting it.
3. **Quantities** — Describe two actual tasks with separate times or an actual compound duration. Compare the receipt and /today with your total. Review /pending. Check original wording, choose a category and Enter duration or explicitly invoke local interpretation. For mixed input avoid duplicating any previously saved records.
4. **Profile** — /profile review and /onboard are local. Confirm only accurate preferences. /remember 17 corrected wording edits a fact. /profile allow 17 fitness permits a current fact under approved_personal. /private 17 revokes both specialist and chat sharing. /forget 17 requires confirmation. Ask “How is my running going?” and “Why?” if relevant. An optional adviser call requires its own permission.
5. **Time recovery** — Review /week and /assess. If you genuinely prefer to keep a task, state that boundary with your next real observation. Inspect /why. Check an illustrative scenario against measured /experiments and keep judgement and approval with you.
6. **Patterns** — /insights, /fitness and /week show coverage. Ask about learning if you have recorded study. Check omissions against known gaps. Missing evidence cannot establish inactivity.
7. **Board** — /board preview first. Use /board to save when ready. Inspect /board details and /board review. Challenge a numbered proposal. Review /aiusage week, time spent correcting records, and which recommendations helped. Choose /ai smart or /ai local if usefulness fails to justify cost.

### Resolve and diagnose

Use /pending for up to 20 oldest items. Open a fresh menu when a single-use button expires after two hours. The item expires after min(RAW_DAYS, 7) days. Review later keeps that deadline. Replace 123 in /interpret 123 show, /interpret 123 local, /interpret 123 category Administration or /interpret 123 dismiss. Manual category creates one AI-excluded observation with unknown duration. Local selection invokes the existing parser. Both can retain the original as activity text. Record workout uses a generic local title. No provider import occurs. Private items cannot be externally retried. After a UTC budget reset or correcting configuration, /interpret 123 retry authorises a new potentially paid request. Retry can resolve logs only. Ask questions separately.

A validated but mistaken category is a model choice. Correct it and compare reports. Private means screening or authorisation stopped the route. Timeout or provider_error indicates an incomplete or failed request. Invalid_output means contract or evidence validation failed, including uncovered durations. Insufficient means ambiguity or thin evidence. A persisted choice changing in a later report, duplicate record, or incorrect elapsed sum warrants defect investigation. Capture only version, approximate time and zone, mode, anonymised operation, reason code, expected versus actual fields and aggregate call counts. Never share keys, raw logs, configuration files, personal messages or screenshots of private data.

## 4. Optional insights

No new proactive delivery. /insights month shows diary comparisons only with sufficient samples. /insights dismiss diary, /insights reset diary and /insights feedback manage local preferences. Never interpret missing logs as free time.

## 5. Board configuration

Use the table above only if you want the weekly replacement. The local Chair ranks evidence and preserves up to three decisions. One intention no longer blocks an entire domain. New evidence can change the ranking. Reopen for buttons, preview for updated evidence. /board review 2 pages through older outstanding meetings. Use /board revise 1 followed by your proposal and confirm before accepting. For a fitness proposal use /board revise 1 Plan two runs. Confirm, accept and press Remind only if desired. Start and Complete record progress, never measured recovery. /board feedback explains ranking controls. [Detailed behaviour](docs/BOARD_MEETING.md).

## 6. Fitness import

~~~bash
cd "$HOME/aurora-source"
make fitness-import-demo
.venv/bin/python -m app.workout_import validate examples/workout.json
~~~

Follow the [preview, confirmed import, comparison, correction and removal procedure](docs/WORKOUT_IMPORT.md). Only the private CLI sees these imports. Continue Telegram logging for coaching. No native Apple archive ingestion, background transfer or Strava connection. [Official evidence and unresolved permissions](docs/FITNESS_INTEGRATIONS.md).

## 7. Optional mobile configuration

Keep the SSH tunnel. If later approved use [private Ledger instructions](docs/MOBILE_ACCESS.md) with an exact private origin, device controls, authentication and loopback. No Funnel, workout endpoint or Ledger changes.

## 8. Recovery and rollback

A failed plan makes no service changes. If service checks fail, inspect systemctl status locally for the affected unit. Keep any output private. After a failed rotation inspect make version, make health and the installed marker before doing anything else. If the driver recovered the known earlier release, verify counts and settings then resume recorded Ledger state. Do not blindly roll back a second time.

For deliberate rollback resolve /pending, select /ai local, turn off enhanced advice, board AI and new scheduling in the environment, restart and check health. Disable incompatible mobile exposure. Wait for old buttons and pending deliveries to expire or drain. Older code cannot enforce newer context or feedback choices. Back up again as in section 1. Use the same 0.10.2 source pin. For a later maintenance window take a fresh optional_services record while healthy. Never replace an active-unit record with paused states.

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

Earlier code ignores opportunity selections and versions before 0.10.1 ignore structured participation and can classify titles differently. Keep AI local until reviewed. Confirm the previous marker and retained schema 16 before optional_services ledger. Keep the database intact. If uncertain, leave optional units paused and preserve backups and snapshots. [Recovery guide](docs/ROLLBACK.md).

## Verification record

- Baseline at af15454 passed 1,107 tests. Offline AI First acceptance passed 196 tests. The remote planner fetched the exact installation pin, verified the managed manifest, checked dependencies and completed the disposable suite with **1,149 passed**, no skips and one Starlette test-client deprecation warning. The [individual file checksums](docs/0.10.2-managed.sha256) cover the same managed paths. The digest in the table is the release driver's digest of sorted path and hash pairs.
- Pip dependency checks, Ruff lint and format, Bash syntax, ShellCheck and the repository's user-mode systemd verifier passed. The verifier adjusts paths and removes DynamicUser for user mode. Verify the actual installed units on Ubuntu. The cloud planner had no installed deployment.
- Populated disposable PostgreSQL upgrades from archived 0.8.1, 0.9.1, 0.10.0 and 0.10.1 all preserved synthetic observations, a goal and a preference. Migration replay, backup, isolated restore and managed file rollback passed for each. The driver restored the exact previous file manifest. Real service control and privileged health were replaced with fixtures. Unit-state tests used synthetic service records. No production system, live model, personal account or builder was operated.
- Synthetic capture, conversation, intelligence, usability, menu, proactive, time, chief-of-staff, board, profile, insights, mobile, fitness, import and AI First checks ran. The synthetic loopback Ledger reached startup and was stopped. Ledger tests covered the existing auth boundary. Scheduled builder simulation and live evaluations were excluded. Builder regression tests were included in the suite.
- A delayed adviser request staged at 23:59 UK time on the spring DST change date was processed at 00:01. Expiry, explicit revocation, edit, deletion and Local mode each prevented submission in independent mocked tests. The adviser accepts “Try a fixed exercise window” and “Compare the two options” with appropriate references. Neither qualitative screening nor a valid reference proves a conclusion.
- A deliberate adversarial fixture used “Spent 45 minutes running.” Local and Smart selected Health and energy, one session, 45 minutes, zero provider calls. First accepted a deliberately conflicting mocked Software development result with engineering and sport none. The database, /today, Fitness Coach and Ledger projection kept that decision, with zero sessions and 45 minutes after one mock call. This checks whether the selected mapping survives. Live accuracy remains unknown.
- Additional isolated checks confirmed that a protected workout can be given a 45-minute duration by button without an HTTP submission. Local numerical checks preserved 100 known minutes and an untimed third observation, counted two separate 45-minute spans and computed 90 minutes for 13:15 to 14:45. An ambiguous 9 to 10:30 requires clarification.

### Defects reproduced before editing

The prior validator accepted 45 for both 145 minutes and 1 hour 45 minutes. It accepted a run and silently lost 30 minutes of gardening. The start contract rejected ongoing runs. Both questioning and negating “unnecessary” triggered elimination. The patch validates entire recognised duration spans, rejects incomplete batches, keeps sport across completion and stores the model’s opportunity selection. The revoked-before-send test checks that the reservation disappears in a separate transaction with zero provider posts.

## Remaining limits

Coverage is bounded by recognised units and clock formats. It cannot prove a model found untimed activities or labelled a target correctly. Use explicit 24-hour times for ambiguous clocks and clarify ranges. A single current timer can be finished within 12 hours. More complicated edits may require /edit. The retry menu checks minimum budget headroom. Actual reservation can still deny a larger request. The privacy gate deliberately offers local options even for harmless provider mentions. The schema and transport tests use fixtures. The offline check verifies local construction and estimates a small sample reservation.

Ordinary First input uses the [mapping contract](docs/SEMANTIC_ROUTING.md). Active interviews, explicit commands, scoped workflows, Workday, historical participation, opportunity scoring and mail classification retain local rules. Secondary intents are descriptive. Timers, relative dates, multi-item corrections and historical questions have bounded support. A reminder or commitment proposal requires explicit follow-through. Review actual /why and /pending results during an owner trial. No paid inference, provider schema acceptance, invoice accuracy, production integration health or live Telegram behaviour was verified. No merge or deployment.
