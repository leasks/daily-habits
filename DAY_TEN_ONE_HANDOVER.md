# QUICK START FOR STEPHEN

Aurora 0.10.1 · schema 15 · [stacked PR #29](https://github.com/leasks/daily-habits/pull/29)

**Recommendation** — review the stack first. Select /ai local before the maintenance window, particularly if you already chose First. An existing First preference would expand the number of personal messages sent for classification immediately on upgrade. Keep voice settings under separate review. Start with local /profile, /fitness, /board preview and /insights. No API key, additional service or mobile configuration is needed for those. Keep the SSH tunnel and existing authentication. No production installation has been performed.

| Release evidence | Value |
|---|---|
| Development branch | feature/aurora-day-ten |
| Main | a6437735378382e5d26573a3920ab10a76a1f3e3, 0.8.1 |
| Reviewed Day 9.1 executable | e5d8a45000fc734b4353037353064bfa31a6636d |
| Stack base | 77289e5e95e97b24d27bc1f89cbb2172a287f5e7, documentation only after that executable |
| Day 10 executable | b963784c38557e5498edfa958866a76302860ab6 · 0.10.0 |
| Day 10.1 parent | d347aa1a4adcd68712fa6c7830508a65aa80ff83 · reviewed Day 10 tip |
| **Installation pin** | **ae46b63545d368f47049909741e347129cdf0c94** |
| Managed SHA-256 manifest | **43001622daf61d176d04b5fcfb52ebe5afa7e63f715db15d32f7dd8a8418adeb** |

[PR #28](https://github.com/leasks/daily-habits/pull/28) and #29 were open on 27 December 2026. #29 still targets feature/aurora-day-nine. Main was the merge base and lacked the implementation. Merge #28 first after review. For a history-preserving merge retarget #29 to main and rerun checks. For a squash or rebase compare trees, then replay only commits after 77289e5 on a fresh branch from updated main and review the resulting diff. Preserve subsequent changes. Never force push. Re-pin and revalidate any changed executable. Branch merge order is independent of installation order. Managed 0.8.1, 0.9.1 and 0.10.0 on schema 14 were rehearsed directly. Dependencies are unchanged. Transactional migration 015 adds four activity columns and two indexes under existing owner RLS. It preserves historical rows and requires no rebind. Allow for the schema lock during rotation. Next migration is 016.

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

Require managed schema 14, expected origin, clean source checkout and known healthy worker. Review the fetched files before running them. The following works with the exact candidate even after the documentation commit, while that commit is reachable on origin.

~~~bash
candidate=ae46b63545d368f47049909741e347129cdf0c94
base=d347aa1a4adcd68712fa6c7830508a65aa80ff83
test -z "$(git status --porcelain)" &&
git fetch --no-tags origin "$candidate" &&
test "$(git rev-parse FETCH_HEAD)" = "$candidate" &&
git merge-base --is-ancestor "$base" "$candidate" &&
git diff --stat "$base" "$candidate"
git diff "$base" "$candidate" -- app scripts sql tests Makefile .env.example 'requirements*.txt'
~~~

For 0.8.1 also review git diff a643773 "$base". For 0.9.1 review git diff e5d8a45 "$base". The base used by these inspection commands is the reviewed Day 10 tip. If the pin is unavailable or a newer installation is present, stop and obtain a newly reviewed pin.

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
make ai-first-demo profile-demo insights-demo board-demo fitness-demo fitness-import-demo &&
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

Review the pin and manifest again. Type TEST at the test prompt and only confirm **ae46b63545d3** after success. On failure use section 8. Never substitute a moving branch tip.

~~~bash
make version && make health &&
fingerprints > "$maintenance/settings.after" &&
cmp "$maintenance/settings.before" "$maintenance/settings.after"
counts
aurora_sql 'SELECT max(version) FROM aurora_versions'
sudo -u aurora make -s -C /opt/aurora polling-status
~~~

Require verified 0.10.1, schema 15, matching settings, expected counts and normal polling. Restore only previously active Ledger units. Confirm a fresh report, private loopback binding and HTTP 401 before login. Verify SSH access and existing login privately. No builder start or commission is required. If supervised sockets were previously active, keep them paused until separately authorised and follow [Day 9.1 step 14](DAY_NINE_ONE_HANDOVER.md) with pre-maintenance fingerprints.

~~~bash
optional_services ledger
systemctl list-timers --all 'aurora*' --no-pager
sudo ss -ltnp 'sport = :8787'
if systemctl is-active --quiet aurora-ledger.service; then
  sudo stat -c '%U:%G %a %y %n' /run/aurora-ledger/report.json
  curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8787/
fi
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

Open http://127.0.0.1:8787/ on the client and verify Today, Board, System and logout with the existing key. Retire the temporary dump securely after recovery checks according to your private backup policy.

## 2. Optional AI context

Preserve settings during upgrade. For balanced use start with /ai local and inspect /ai. Once project access, structured output support, rates and hard limits are verified, consider ADVISER_AI_ENABLED=true with aggregates and /ai smart. Review /why and /aiusage week after a question before enabling any other sharing. Add approved_personal only for the desired role and grant individual statements separately. Keep scheduled synthesis off initially.

To deliberately activate First, verify the selected classification model accepts strict Responses schemas, review CATEGORIES and PROJECTS for sensitive names, and verify prices and remaining budget. In private Telegram send /ai first and /ai. Use /mode balanced. This choice is persistent and immediate. Expect at least a classification attempt for each eligible natural message, even a short log. Additional chat, adviser or opportunity work can cost another request. Use /ai smart for fewer calls or /ai local to disable external text processing. Never raise limits to clear a backlog. Voice transcription is separately controlled.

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
| LLM_MODEL | Text fallback | gpt-4.1-mini | verified existing model | billed according to role, check access and lifecycle | worker | fallback |
| CLASSIFICATION_MODEL | Semantic and older note classification | empty | verified structured model or inherit | eligible input and taxonomy, paid | worker | inherits LLM_MODEL |
| CONVERSATIONAL_MODEL | Chat and coaching | empty | inherit initially | eligible wording and context, paid | worker | inherits LLM_MODEL |
| CATEGORIES | Personal taxonomy | empty uses built-in labels | review names | options included in classification | worker | yes |
| PROJECTS | Personal projects | Aurora | review names | screened choices included in First | worker | yes |
| RESPONSE_MODE | Response style | balanced | balanced | style in prompts, no independent call | worker or /mode | yes |
| RESPONSE_TOKENS | Output cap | 4096 | preserve | affects reservation | worker | yes |
| AI_TIMEOUT | Provider seconds | 35 | preserve | failed attempts can retain holds | worker | yes |
| CONTEXT_CHARS | Chat context | 1800 | preserve | extra evidence can cost tokens | worker | yes |
| REASONING_CONTEXT_CHARS | Deep context allowance | 8000 | preserve | eligible context and cost | worker | yes |
| COACHING | Separate explicit coaching and legacy advice | false | preserve, prefer off | paid context | worker | yes |
| OPPORTUNITY_AI_ENABLED | Trial assessment | false | off | paid summary via reasoning | worker | yes |
| EMAIL_AI_ENABLED | Explicit mail counts | false | off | paid aggregate only | worker | yes |
| BRIEFING_AI_ENABLED | Scheduled synthesis | false | off | paid eligible briefings | worker | yes |
| PROACTIVE_DAILY_CAP | Extra USD ceiling | 0 | preserve | zero blocks proactive model requests | worker | yes |
| VOICE_ENABLED | Transcription switch | true | retain only if wanted | audio goes to provider even in Local with key and budget | worker | independent |
| TRANSCRIPTION_MODEL | Speech role | gpt-4o-mini-transcribe | verify existing model | paid audio | worker | with voice |
| VOICE_USD_PER_MINUTE | Speech rate | unset | verify actual price | audio estimate, no extra disclosure | worker | with voice |
| RAW_DAYS | Raw retention | 30 | preserve | unresolved turns last at most seven days | next tick | yes |
| ADVISER_CONTEXT_MODE | On-demand context | aggregates | aggregates | approved_personal can add approved wording and tokens | worker | yes |
| BOARD_CONTEXT_MODE | First meeting context | aggregates | aggregates | same, independent of adviser setting | worker | yes |
| ADVISER_AI_ENABLED | Single opinion | false | off then opt in | paid aggregate or approved context | worker | yes |
| BOARD_AI_ENABLED | Single synthesis | false | off | paid on first eligible meeting | worker | yes |
| AI_PROCESSING_MODE | Initial text routing | legacy | preserve, use /ai smart after review | eligible conversation may be external | worker for env | yes |
| WORKDAY_AI_ENABLED | Employment aggregates | false | preserve, prefer off | shares eligible totals only | worker | yes |
| REASONING_MODEL | Opinion model | empty | preserve | inherits conversational role, billed | worker | yes |
| REVIEW_MODEL | Meeting model | empty | preserve | inherits reasoning role, billed | worker | yes |
| INPUT_USD_PER_MILLION | Input rate | unset | verified upper bound | shared pricing, no content | worker | needed for First and coordinator |
| OUTPUT_USD_PER_MILLION | Output rate | unset | verified upper bound | shared pricing, no content | worker | needed for First and coordinator |
| DAILY_BUDGET | UTC daily USD | 0 | preserve | zero blocks paid calls | worker | positive for paid use |
| MONTHLY_BUDGET | UTC monthly USD | 0 | preserve or tighten | zero means uncapped month | worker | yes |
| CONVERSATION_DAILY_CAP | Conversation USD | 0 | preserve or tighten | zero adds no sub-cap | worker | yes |
| REQUEST_RESERVE | Minimum hold USD | 0.05 | preserve | larger computed reservation can apply | worker | yes |
| BOARD_ENABLED | Replace weekly briefing | false | off | local unless separately authorised | worker | yes |
| BOARD_DAY | Week start | 6 | Sunday | changes meeting boundary | worker | yes |
| BOARD_TIME | Local schedule | 18:00 | preserve | no extra slot | worker | yes |
| BOARD_MAX_PRIORITIES | Visible decisions | 3 | 3 | local | worker | yes |
| SPECIALISTS_DISABLED | Excluded domains | empty | preserve | reduces eligible sources | worker | yes |

Existing Telegram mode overrides the initial mode. /ai local leaves separate voice permissions intact. ADVISER_QUESTION_CONTEXT is the only new variable since 0.10.0. The listed defaults apply to omitted settings. The example file chooses local. Check both text rates against the maximum applicable rates across all roles. No automatic price lookup or per-role billing table is used. No price estimate is possible without the selected models and actual usage. See [cost controls](docs/AI_COSTS.md) and [routing](docs/AI_ROUTING.md).

## 3. Personal profile and first week in private Telegram

Use your own words, goals and real IDs. The following are examples. No example was seeded in production.

1. Day one — /profile review, /onboard, answer a question, then yes or no. /onboard pause and /onboard resume are optional. Try “I prefer exercising in daylight” if true.
2. Day two — /profile preferences and /profile goals. /remember 17 Replacement wording corrects an entry. /forget 17 needs confirmation. /profile allow 17 fitness permits eligible wording only in authorised modes. /private 17 revokes specialist and general sharing.
3. Day three — /fitness goal run three times a week, confirm only if appropriate. /fitness is local. “How many runs have I completed this month?” uses First interpretation and local arithmetic.
4. Day four — /timeline then /correct 42 Administration for a wrongly classified log or /correct 42 35 minutes to amend duration. /undo reverses the last eligible change.
5. Day five — /profile depth balanced, “How is my running going?”, “Why?”, “Challenge that”, /why and /aiusage week. /ask What competing priority should I reconsider? uses general chat permissions.
6. Day six — /insights, /assess and the workout-file demo below. Compare illustrative estimates with /experiments before accepting a claim.
7. Day seven — /board preview, then /board if ready to save. “What about the second one?”, “Challenge that”, /board details and /board review. See [synthetic transcript and limitations](docs/DAY_TEN.md).

### Check classifications before relying on them

Send “Spent 45 minutes running with my Apple Watch.” Then /why and /fitness. Next try “Spent 45 minutes running tests on the server.” Inspect /why, /today, /timeline and the next Ledger snapshot. Only real participation should count. Use /correct 42 sport none or /correct 42 sport run independently of category. Use actual IDs and remove test entries with /skip ID. /why explains the latest non-control turn. /aiusage week separates classification, validation failures, reservations and remaining budget. Assess actual errors and expense before retaining First.

If a message is pending, use /pending and /interpret 123 show, replacing 123 with its update ID. /interpret 123 local or /interpret 123 category Administration saves local evidence. Manual category alone leaves minutes unknown. /interpret 123 dismiss clears pending status. Private items cannot be externally retried. Wait for UTC budget renewal or correct pricing, then /interpret 123 retry deliberately attempts one new classification. Only activity logs can be resolved by retry. Re-ask questions separately. No automatic fallback. Resolve within the shorter of seven days and RAW_DAYS. See [full controls](docs/AI_FIRST.md) and [mapping limits](docs/SEMANTIC_ROUTING.md).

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

A failed plan stops nothing. After a failed rotation inspect make version, make health and the installed marker before doing anything else. If the driver recovered the known earlier release, verify counts and settings then resume recorded Ledger state. Do not blindly roll back a second time.

For deliberate rollback resolve /pending, select /ai local, turn off enhanced advice, board AI and new scheduling in the environment, restart and check health. Disable incompatible mobile exposure. Wait for old buttons and pending deliveries to expire or drain. Older code cannot enforce newer context or feedback choices. Back up again as in section 1. Use the same 0.10.1 source pin. For a later maintenance window take a fresh optional_services record while healthy. Never replace an active-unit record with paused states.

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

Earlier code ignores new participation and provenance fields and can classify titles differently. Keep AI local until reviewed. Confirm the previous marker and retained schema 15 before optional_services ledger. Keep the database intact. If uncertain, leave optional units paused and preserve backups and snapshots. [Recovery guide](docs/ROLLBACK.md).

## Verification record

- Baseline at d347aa1 passed 1,055 tests. The remote planner fetched the exact installation pin, verified the managed manifest, checked dependencies and completed the disposable suite with **1,107 passed**, no skips and one Starlette test-client deprecation warning. The [individual file checksums](docs/0.10.1-managed.sha256) cover the same managed paths. The digest in the table is the release driver's digest of sorted path and hash pairs.
- Pip dependency checks, Ruff lint and format, Bash syntax, ShellCheck and the repository's user-mode systemd verifier passed. The verifier adjusts paths and removes DynamicUser for user mode. Verify the actual installed units on Ubuntu. The cloud planner had no installed deployment.
- Populated disposable PostgreSQL upgrades from archived 0.8.1, 0.9.1 and 0.10.0 all preserved synthetic observations, a goal and a preference. Migration replay, backup, isolated restore and managed file rollback passed for each. The driver restored the exact previous file manifest. Real service control and privileged health were replaced with fixtures. Unit-state tests used synthetic service records. No live system, provider, personal account or builder was operated.
- Synthetic capture, conversation, intelligence, usability, menu, proactive, time, chief-of-staff, board, profile, insights, mobile, fitness, import and AI First checks ran. The loopback Ledger demo reached startup and was stopped. Ledger tests covered the existing auth boundary. The builder demo was excluded after automatic approval review blocked its simulated scheduled execution. Builder regression tests were included in the suite.
- A delayed adviser request staged at 23:59 UK time on the spring DST change date was processed at 00:01. Expiry, explicit revocation, edit, deletion and Local mode each prevented submission in independent mocked tests. The adviser accepts “Try a fixed exercise window” and “Compare the two options” with appropriate references. Neither qualitative screening nor a valid reference proves a conclusion.
- A deliberate adversarial fixture used “Spent 45 minutes running.” Local and Smart selected Health and energy, one session, 45 minutes, zero provider calls. First accepted a deliberately conflicting mocked Software development result with engineering and sport none. The database, /today, Fitness Coach and Ledger projection kept that decision, with zero sessions and 45 minutes after one mock call. This checks whether the selected mapping survives. Live accuracy remains unknown.

## Remaining limits

Ordinary First input uses the [mapping contract](docs/SEMANTIC_ROUTING.md). Active interviews, explicit commands, scoped workflows, Workday, historical participation, opportunity scoring and mail classification retain local rules. Secondary intents are descriptive. Timers, relative dates, multi-item corrections and historical questions have bounded support. A reminder or commitment proposal requires explicit follow-through. Review actual /why and /pending results during an owner trial. No paid inference, provider schema acceptance, invoice accuracy, production integration health or live Telegram behaviour was verified. No merge or deployment.
