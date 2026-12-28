QUICK START FOR STEPHEN
=======================

**Recommendation — review first, then use a supervised maintenance window for a controlled pilot.** Keep the two new sharing permissions off until you have checked the local application, permission scope and pricing. No merge, deployment, paid call, account connection or builder launch was performed.

| Item | Value |
|---|---|
| Draft review | [PR #33](https://github.com/leasks/daily-habits/pull/33) · feature/aurora-day-twelve into main |
| Exact executable | `14ff2a82438f5c96705fa49d7d5e759e456d1d04` |
| Managed manifest SHA-256 | `1c3699845ea1767b781b36ee71b2eb68eb4c79956f2f6fd740433b38b53f7dd2` |
| Result | 0.12.0 · schema 19 · no migration after 019 |
| Supported starting points rehearsed | 0.11.2.1 / 19 or 0.11.2 / 18 |

Direct adviser answers can include numbers and paragraphs. Failed validation can request one targeted correction. The Chief checks a separate quoted authorisation for operations. Short adviser conversations survive a worker reconnect. A confirmed private note can accompany a family commitment. Validated pending activities retain known details. New typed reads cover common reports, domain totals and two optional specialist analyses. [Command inventory](docs/CAPABILITY_REGISTRY.md) · [Real worker demonstration with synthetic data](docs/DAY_TWELVE_DEMO.md).

## 1. Ubuntu preflight

Use the ordinary source account in a single Bash session. Stop sending messages, drain replies and wait for jobs to finish. Keep the existing source venv, service account, database and owner. Never run setup or bind again. Stop on any error, surprising marker, dirty checkout or changed digest.

~~~bash
cd "$HOME/aurora-source"
umask 077
installed() { sudo -u aurora make -s -C /opt/aurora "$@"; }
sudo test -f /etc/aurora/.managed && sudo test -s /etc/aurora/.database
sudo cat /opt/aurora/DEPLOYED
sudo -u postgres psql -XAt -d aurora -c 'SELECT max(version) FROM aurora_versions'
systemctl is-active aurora.service
systemctl list-timers --all 'aurora*' --no-pager
installed polling-status
git status --short --branch
git remote get-url origin
df -h /opt /var/backups
~~~

Require healthy polling, leasks/daily-habits origin and a matching reviewed installation. The earlier diagnostic executable was 6ef1fb792165ce1c236f8b6bebd096b7465a7a66. The earlier 0.11.2 executable was e74c0743c6e53c4e8abc01717ee987d2e346d32c. If running diagnostics, stop any inspection session with `installed ai-capture-stop`. Keep the commissioning timer disabled and all builder work idle.

## 2. Select and check the exact executable

The merged diagnostics commits have different IDs from the original branch. The tree of 624c5a13bd6e5e0568d87c00714306499c294068 equals that of main ad1166c70e981f8df0723224041bd5407df22aa7. The Day 11.2 documentation commit 9cccc4164a2eedb5d37aeedd6eb0c0abf8db1ddc is an ancestor. The earlier diagnostic pin has the same managed code as this base. A Git ancestry test against the pre-merge diagnostic SHA alone would be misleading.

~~~bash
pin=14ff2a82438f5c96705fa49d7d5e759e456d1d04
base=ad1166c70e981f8df0723224041bd5407df22aa7
test -z "$(git status --porcelain)" &&
git fetch --no-tags origin feature/aurora-day-twelve &&
git merge-base --is-ancestor "$pin" FETCH_HEAD &&
git merge-base --is-ancestor "$base" "$pin" &&
git diff "$base" "$pin"
~~~

If starting on 0.11.2, also review `git diff e74c0743c6e53c4e8abc01717ee987d2e346d32c "$base"` including additive migration 019. Only proceed after inspecting the changes.

~~~bash
git switch --detach "$pin" && test "$(git rev-parse HEAD)" = "$pin" &&
.venv/bin/python -m pip check && make lint && scripts/verify_units.sh &&
make day12-acceptance && make conversational-chief-demo &&
make upgrade-plan TARGET="$pin" && make health
sudo systemd-analyze --man=no verify systemd/aurora.service
~~~

Check the exact fingerprint above, passing tests, Dry run complete and normal health. Do not continue through failed host checks.

## 3. Protect the installation

~~~bash
work=$(mktemp -d "$HOME/aurora-maintenance.XXXXXXXX")
echo "$work"
units() { /usr/bin/python3 -I scripts/maintenance.py "$1" "$work/units.json"; }
units record &&
sudo sha256sum /etc/aurora/aurora.env > "$work/settings" &&
sudo -u postgres env RETENTION_DAYS=9999 /opt/aurora/scripts/backup.sh
archive=$(sudo find /var/backups/aurora -maxdepth 1 -type f -name 'aurora-*.dump' | sort | tail -1)
echo "$archive"
~~~

Check the path matches the newly created archive. Keep an independent protected copy. Only restore a trusted dump. The following command verifies it in a throwaway cluster as your ordinary user.

~~~bash
test -n "$archive" && sudo cat "$archive" > "$work/backup.dump" &&
scripts/restore.sh --trust-dump "$work/backup.dump"
~~~

Require PASS. Preserve the private work directory and unit snapshot throughout the maintenance window.

## 4. Upgrade and verify

Only after review, type TEST and then 14ff2a82438f when prompted.

~~~bash
test "$(git rev-parse HEAD)" = "$pin" && test -z "$(git status --porcelain)" &&
units pause && make upgrade TARGET="$pin" &&
make version && make health && sudo sha256sum -c "$work/settings" &&
installed polling-status && units ledger
sudo -u postgres psql -XAt -d aurora -c 'SELECT max(version) FROM aurora_versions'
installed ai-capture-status
installed ai-errors HOURS=48
systemctl list-timers --all 'aurora*' --no-pager
~~~

Expect the executable marker, schema 19, unchanged settings, healthy polling and no capture. Check /version, /ai, /goals, /commitments, /calendarstatus and /emailstatus in the private chat. Check the existing private Ledger. Preserve timer states, Mailopoly attestations, holiday rules, work exclusions, profile grants and Telegram binding. Optional builder sockets remain paused. Do not start the builder, change Codex authentication, enable scheduled execution or API fallback.

## 5. AI configuration

Preserve the existing environment on upgrade. For the pilot, compare the following with the installed values. Edit only selected settings with `sudoedit /etc/aurora/aurora.env`. Never source or replace the file. Keep verified prices, credentials, model overrides and other existing grants unchanged. The model below is Stephen’s configured choice.

~~~dotenv
AI_PROCESSING_MODE=ai_first
LLM_MODEL=gpt-6-luna
DAILY_BUDGET=1
MONTHLY_BUDGET=15
CONVERSATION_DAILY_CAP=0.60
ADVISER_AI_ENABLED=true
ADVISER_QUESTION_CONTEXT=screened_personal
PROFESSIONAL_QUESTIONS=true
AI_DIAGNOSTICS_ENABLED=true
ENGINEERING_DIAGNOSTICS=false
PRODUCTIVITY_CONTEXT=false
EVALUATION_MAX_USD=0
~~~

Use /ai first if the owner override is different. CLASSIFICATION_MODEL, CONVERSATIONAL_MODEL, REASONING_MODEL and REVIEW_MODEL remain optional. No subscription change is required. Preserve existing BOARD_AI_ENABLED, COUNCIL_AI_ENABLED, PLANNING_AI_ENABLED, context modes, voice and work grants. Do not enable paid roles just to run verification. A normal log usually makes one classification call. Advice can add a generation and one repair. Council uses separate calls. Each reservation consumes available headroom. An unknown cost can remain held.

The only new environment switches are ENGINEERING_DIAGNOSTICS and PRODUCTIVITY_CONTEXT. After reviewing [the permitted fields](docs/ADVISER_TOOLS.md), I recommend testing one at a time. Set the former true for grouped Engineering diagnostics and the latter true for Strategy time aggregates. Neither grants profile text. Professional questions additionally permit eligible wording to reach Engineering or Work. First classification is a separate disclosure. Keep approvals for profile text narrow and time limited. A private memory does not grant sharing. Restart after deliberate changes with `sudo systemctl restart aurora.service`, then check `make health` and `installed polling-status`. Turn a switch off and restart to revoke future use.

## 6. First 48 hours

**First hour.** Ask “Which release is this?” and “What have I promised?” Compare with /version and /commitments. Ask “What does the Engineering Manager recommend for validation failures?” Check the commitment list again. No task should appear. Check /why immediately after a questionable result. Inspect existing commitment 14863 manually. The upgrade does not edit it.

**First day.** Log a real activity with its duration and ask for this week’s domain total in the same message. Inspect /today and /unplaced. Correct a category and confirm only the intended change. Ask the Fitness Coach for a home routine. If asked, answer with actual equipment. Check sets, repetitions and rests. Try “Make it shorter.” If requesting memory, inspect the proposed text before confirming. Use /profile review to inspect grants.

**Second day.** With the relevant opt-in, ask “Was today productive and is there anything I could have spent less or more time on?” Compare the judgement with actual logs and agreed outcomes. Ask “Investigate Aurora’s validation failures over the last 48 hours with the Engineering Manager.” Compare with local commands below. Distinguish original requests, repairs, missing data and user turns. For numerical advice try explicitly identifying a hypothetical sample of five failures in six requests.

~~~bash
installed ai-errors HOURS=48
installed ai-errors HOURS=48 ROLE=adviser
installed ai-diagnostics HOURS=48
~~~

Use `installed ai-error ID=D85686B466737` only if that incident is still retained. Keep private reports local. Record first-pass usefulness, successful repair, partial answers, unresolved clarifications, wrong writes, turnaround and cost. Stop the pilot on any unintended write or disclosure. Use /ai local for text and independently disable voice processing if needed.

**Optional evaluation.** These previews show configured models, conservative reservations, maximum requests and cap. They never invoke a paid model.

~~~bash
installed ai-evaluation-preview CASE=day12-smoke
installed ai-evaluation-preview CASE=day12
~~~

Only if deliberately authorising a paid synthetic trial, use verified prices, review the applicable permissions, set a positive EVALUATION_MAX_USD sufficient for the displayed reservation and use an interactive terminal. Other spending caps still apply. Run one suite, evaluate it and reset the evaluation cap to zero. The prompt requires PAY FOR SYNTHETIC TEST.

~~~bash
installed ai-evaluation CASE=day12-smoke
# Separately optional
installed ai-evaluation CASE=day12
~~~

The smoke maximum is four requests and the broader maximum is eighteen. These replay isolated packet snapshots captured from the mocked production routes. They validate typed answers and show synthetic output for human judgement. They write usage metering only. No real account or Telegram action is exercised. The broader trial does not feed a live model’s decisions into a new simulated database. Use the offline worker suite to verify execution and proposal controls. The 95% useful completion goal is unmeasured.

## 7. Rollback

Drain work, disable paid processing and stop capture. Recheck health in case automatic rollback already ran. For a new maintenance window repeat the private snapshot, backup and isolated restore above with a new work directory. Never overwrite an existing snapshot while optional units are paused.

~~~bash
prior=$(sudo cat /opt/aurora-releases/previous)
if [[ "$prior" =~ ^[0-9]+T[0-9]+Z-previous$ ]]; then
  sudo cat "/opt/aurora-releases/$prior/DEPLOYED"
fi
~~~

Verify the previous marker matches the expected earlier runtime. Only then confirm ROLLBACK.

~~~bash
test "$(git rev-parse HEAD)" = "$pin" && units pause && make rollback &&
make version && make health && installed polling-status && units ledger
~~~

Keep schema 19 and all records. Do not restore over production. Use the pinned Day 12 driver for health. Earlier runtimes lack these authority and conversation checks. Review pending messages and access before resuming any enhanced processing.

## 8. Evidence and limitations

| Production observation | Cause or uncertainty | Change and offline check | Still to validate |
|---|---|---|---|
| Adviser, review and semantic failure counts | Counts include individual calls. Older causes unknown | Grouped diagnostic query and /why. test_conversation verifies five synthetic invalid calls | Collect new labelled samples and compare like periods |
| Fitness D85686B466737 and D4047030A3CDF | Reference and numerical validation. Rejected wording unavailable | Direct wire schema, scoped prior question and targeted repair. test_conversation and test_repair_details deliver equipment-specific numerical advice and reject invalid references | Model quality, first-pass rate and actual programme safety |
| Engineering D3BCE8334184D and D80FBE4EE9D77 | Numerical restriction then missing reference. Original wording unavailable | Same schema, separate diagnostic grant. test_conversation verifies evidence, repair and a numerical proposal | Real classification and interpretation of denominators |
| Unintended commitment 14863 | Immediate consultation classified as act. Task quote alone previously sufficed | consult intent plus permission and clause checks. test_wrong_write and test_conversation show no Engineering commitment | A model can still misclassify both action and permission |
| Family reply | Receipt lacked a bound private follow-up | Revision-checked local offer. test_conversation verifies zero provider calls and one commitment | Fixed note may not fit. Decline if unsuitable |
| Audiobook | Exact rejected fields unknown. Manual recovery discarded mapped duration | test_recover_and_correct verifies three paths, title, duration and correction. test_completion_undo verifies uncertain completion | Real transcription, category and completion choices |
| Productivity | Day allocation absent from generic Strategy packet. Exact validation error unknown | test_conversation verifies the requested date and 25 minutes of learning with no title exposure | Relevance against Stephen’s priorities and incomplete records |

Baseline on merged main was 1,255 passed and 23 skipped before installing the optional Mailopoly test dependency. The remote executable planner passed 1,310 tests with one Starlette deprecation warning, no skips and the fingerprint above. This covers populated schema 18 and 19 replay, real synthetic backup and isolated restore, mocked host rotation and rollback, calendar and mocked Mailopoly. Additional overlapping runs passed AI First 196, Chief 165, Day 12 including diagnostics and approval cases 70, Ledger 27, diagnostic demonstration 2, synthetic week 2 and new conversation 1. Ruff, format, Bash syntax, ShellCheck, dependency check, Chief readiness, both evaluation previews and development systemd verification passed. No host systemd rotation or paid evaluation occurred.

The release remains bounded. The [inventory](docs/CAPABILITY_REGISTRY.md) distinguishes views and partial equivalents from explicit commands. Read routing can be blocked by private wording. Classification can still select the wrong role. No general workflow planner handles every combination of a write, specialist advice and amended plan. Use explicit time and an existing commitment for reminders. Domain totals depend on manual domain mappings. Missing dates, unsupported compound activities and completely failed mappings may still require manual correction. Strategy lacks complete historical calendars, work summaries and goal-by-goal progress. Engineering does not compute automatic before/after comparisons. No direct specialist tool loop, new Ledger drill-down or end-to-end interaction success dashboard was added. The new [routing guide](docs/CONVERSATIONAL_ROUTING.md) explains what /why links. Manual review remains necessary.
