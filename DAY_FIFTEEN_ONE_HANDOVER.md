QUICK START FOR STEPHEN
=======================

**Aurora 0.15.1 · supervised pilot candidate.** Keep the Day 14 tools dispatcher. Check the proposed result before confirming, especially when two similar records exist. Begin with owner confirmation for all new measures. The installation instructions below are for a separately approved Ubuntu maintenance window. This work did not change the server, access private data, use paid providers, merge or deploy.

**No recreation of existing goals or commitments is required.** A promise can now be found when you call it an outcome. Completing it leaves a related goal, Board action or weekly result alone. Older measures keep excluding estimated durations until you approve a policy change. Older gym labels alone cannot establish resistance training. Review individual ambiguous records only if they matter to a decision.

| Release detail | Value |
|---|---|
| Repository | [leasks/daily-habits](https://github.com/leasks/daily-habits) |
| Branch | [feature/aurora-day-fifteen](https://github.com/leasks/daily-habits/tree/feature/aurora-day-fifteen) · [open draft #36](https://github.com/leasks/daily-habits/pull/36) targeting main |
| Reviewed Day 15 HEAD | `918713aa50b148eb60779807f9400302f0c921c1` · matched GitHub and the remote branch before edits |
| Previous executable pins | 0.14.0 · `3716d0293141063f48c6fa3bf8548e3c5f6e133f` · 0.15.0 · `43a0ede699bd8e27b2fecec01166c86c8dc38485` |
| Typed effort and migration | `fb1afd44e50d21592a8849544aec99bd80223b49` |
| Continuity and decisions | `88c3373ceef0bf6bced30db6b6fd7197491d73aa` |
| Initial patch tests and evaluation | `493ac11b5a94c553940b167caf80985fe0ead3ac` · superseded after the menu check |
| Executable and tests to install | `0cd18efddbc4db4f00881532bb6c12d62b5de60d` · schema 22 |
| Managed files | 175 · `d2f798950c117573d6d8bd62449e0dcdf84525013366ca011024f220f18df4f5` · [individual hashes](docs/0.15.1-managed.sha256) |

The executable includes the tests. Later documentation commits can move the branch head. Use the exact executable pin in the operator commands.

## What changed and why

- Title filters confused approximate training and exercising with a coach with non-participation. A phrase such as “discussing strength training” could pass them. The same bounded model selection now classifies each activity. Strength requires a completed personal session with a coherent gym and fitness classification or an explicit owner assessment. Discussing, studying, watching, planning, coaching someone else and ongoing sessions receive no session credit. Unknown enrichment can still leave a valid activity receipt.
- The calculator previously rejected both estimated clocks and approximate duration. It now separates occurrence, timing and duration. Minute rules show reported, estimated and total eligible effort, plus the unplaced portion and minutes removed for overlap. Placed time splits at local midnight. Source IDs, revisions, exclusions and UTC interval coverage protect totals. A single log may support several different objectives.
- The old target list excluded existing promises. The new local projection uses native activity and commitment revisions, knowledge goals, accepted daily plans, weekly outcomes and visible Board choices. It preserves the native completion and undo semantics. Where a type or title could refer to several results, pick one of the displayed choices.
- The former clarification copied only part of the original proposal. A delivered draft now retains its fields across restarts. Local answers and typed model amendments return a revised preview before installation. Pending text stays local. The scope expires after two hours or a local day change. After an unrelated log, reply directly to the original question. Use /new to retire outstanding drafts.
- The earlier limit let completed goals crowd out current outcomes. The default review ranks overdue and current results, then decisions and progress, before achievements. Request a filtered view or use /outcomes 2 to continue. A bounded productivity supplement includes local results, priorities and protected time. Missing coverage cannot establish inactivity.
- Previously the first matching row could get the only prompt. All eligible measures now update before Aurora favours a daily or weekly decision. A suppressed suggestion leaves the calculation and automatic policy intact. A measured completion rechecks the source, revision and entire threshold. Correcting a different session can invalidate the offer.
- The application supplies numbers and confirmation wording from persisted results. The optional existing acknowledgement service retains its disclosure and spending controls. Optional analysis remains isolated from capture by a savepoint.

## Try these conversations

| Stephen | Expected behaviour or example response |
|---|---|
| “I want to complete two strength sessions every week for eight weeks.” | “Should those 8 weeks be consecutive?” Answer “Yes.” Check that the preview still says two per week for eight consecutive weeks and check its dates. Choose Agree. |
| “I did about 25 minutes of dumbbell presses.” | With one of two sessions recorded, expect “1/2 sessions” and “One more session this week will meet your weekly target.” |
| “I spent 20 minutes discussing strength training.” | The conversation can be logged. The session count stays unchanged. |
| “I've completed the outcome for having fun with the family.” | Check the displayed commitment and choose Completed. Expect “Completed commitment” with its original wording. A similar goal stays open. |
| “How am I doing against my objectives?” | The first page shows outstanding results, measured progress, decisions and any relevant evidence warnings. |
| “Include estimated minutes in my Aurora target.” | Check the current policy, proposed policy, target, dates and recalculation warning. Agree only if correct. “Exclude estimated durations from my Aurora goal” reverses the policy through a new version. |
| “How much project work have I done this week?” | With 155 reported and 45 estimated eligible minutes against a 180-minute time target, a new qualifying log can produce “3h 20m this week, including 45 estimated minutes. You’ve reached your 180-minute target.” |

Use /measures to inspect existing definitions or discuss one unmeasured goal. “I'll decide when I've achieved it” keeps human judgement. “From next Monday” can refine a preview. A change to the numeric target starts with new evidence. A change solely to the estimate policy recalculates the existing range with its original activity floor and rejections. New time measures include estimates. Confirmation remains necessary when estimates make the difference unless the preview explicitly permits automatic closure with them.

Use /evidence to choose one of six recent completed activities. For an older activity, use /evidence 12 with its actual number. Review the local title, then choose Strength, Run or Other. /undo reverses that assessment. Review /outcomes afterwards. No paid reprocessing runs. For deferred choices, use /outcomes. “Progress only” leaves the result open, “Unrelated” rejects the association and “Stop suggesting” suppresses prompts.

See [objectives](docs/OBJECTIVES.md), [measurement](docs/GOAL_MEASUREMENT.md), [continuity](docs/CONVERSATION_CONTINUITY.md) and [evaluation](docs/CONVERSATIONAL_EVALUATION.md).

## Prerequisites

Use an existing managed Day 14 or Day 15 installation with Python 3.11+, PostgreSQL 14+, systemd, the existing service account, the private source and installed virtual environments, and the original pinned dependencies. Keep the optional Mailopoly SDK in the development environment for the offline handshake test. Ruff, ShellCheck and PostgreSQL client and server binaries are needed for verification. No new service or dependency is required.

## Before installation on Ubuntu

These are operator instructions for a separate maintenance window. Use the ordinary deployment account in one Bash session. Preserve the private environment, database identity, service state, source venv and installed venv. Do not run setup or bind. Drain queued messages and close pending approvals. Check there is no active builder or diagnostic capture. Stop on any unexpected result.

~~~bash
cd "$HOME/aurora-source"
umask 077
installed() { sudo -u aurora make -s -C /opt/aurora "$@"; }
sudo test -f /etc/aurora/.managed && sudo test -s /etc/aurora/.database
sudo cat /opt/aurora/DEPLOYED
sudo -u postgres psql -XAt -d aurora -c 'SHOW server_version_num' -c 'SELECT max(version) FROM aurora_versions'
systemctl is-active aurora.service
systemctl list-timers --all 'aurora*' --no-pager
installed polling-status
df -h /opt /var/backups
git status --short --branch
git remote get-url origin
~~~

Require a clean leasks/daily-habits checkout, a managed 0.14.0 installation on schema 20 or 0.15.0 on schema 21 and a healthy worker. Verify local unit customisations separately. The development venv needs the pinned optional Mailopoly SDK for full offline coverage.

~~~bash
pin=0cd18efddbc4db4f00881532bb6c12d62b5de60d
base=3716d0293141063f48c6fa3bf8548e3c5f6e133f
test -z "$(git status --porcelain)" &&
git fetch --no-tags origin feature/aurora-day-fifteen &&
git merge-base --is-ancestor "$pin" FETCH_HEAD &&
git merge-base --is-ancestor "$base" "$pin" &&
deployed=$(sudo awk 'NR==1 {print $1}' /opt/aurora/DEPLOYED) &&
[[ "$deployed" =~ ^[0-9a-f]{40}$ ]] &&
git merge-base --is-ancestor "$base" "$deployed" &&
git merge-base --is-ancestor "$deployed" "$pin" &&
git diff "$deployed" "$pin"
~~~

Review the diff. Check the following offline demonstration, systemd checks and exact remote plan before proceeding. The detached checkout is intentional.

~~~bash
git switch --detach "$pin" &&
test "$(git rev-parse HEAD)" = "$pin" &&
.venv/bin/python -m pip check && make lint && scripts/verify_units.sh &&
make dispatcher-demo && make objectives-demo &&
make upgrade-plan TARGET="$pin" && make health
sudo systemd-analyze --man=no verify systemd/aurora.service
~~~

Require the fingerprint above, no failed or skipped tests, and “Dry run complete”. A remote rehearsal does not prove the host is ready.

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

Check that the archive is the newly created trusted backup. Keep an independent protected copy. A dump can contain executable code.

~~~bash
[[ "$archive" =~ ^/var/backups/aurora/aurora-[0-9]+T[0-9]+Z.dump$ ]] &&
sudo cat "$archive" > "$work/backup.dump" &&
scripts/restore.sh --trust-dump "$work/backup.dump"
~~~

Require the isolated restore PASS. The optional unit snapshot expires in 24 hours. Preserve it while paused.

## Upgrade only after separate approval

Leave optional Builder sockets paused. If a socket was previously active, restore that exact state with `units sockets` only after separately checking the supervised Builder configuration and approving resumption. No automatic service should be enabled.

The driver prompts for TEST and then the reviewed commit prefix `0cd18efddbc4`. Verify both before continuing.

~~~bash
test "$(git rev-parse HEAD)" = "$pin" &&
test -z "$(git status --porcelain)" &&
test -s "$work/backup.dump" &&
units pause && make upgrade TARGET="$pin" &&
make version && make health && sudo sha256sum -c "$work/settings" &&
installed polling-status && units ledger
sudo -u postgres psql -XAt -d aurora -c 'SELECT max(version) FROM aurora_versions'
installed budget-report
systemctl list-timers --all 'aurora*' --no-pager
~~~

Check polling, /version, /ai, /budget, /status, /calendarstatus, /emailstatus, Ledger refresh and the private Portfolio and Time views. Verify the previous unit states and schema 22. Leave builder services idle. If any check fails, investigate before enabling the pilot.

## Migration and settings

The transactionally versioned runner applies 021 if upgrading from schema 20. This adds the ongoing flag and forced-RLS weekly outcomes, rules and evidence links. Both starting points apply 022 once. It adds nullable effort_kind and effort_source with paired validation to activities and estimate_policy to objective_rules. Existing rows use exclude. The same owner grants and forced row security apply. No down migration, data copy, new user setting or automatic historical classification is required.

**Cost and disclosure.** The effort field increases request size slightly. It adds no per-log call. A natural follow-up can use the usual metered selection. Direct local choices, arithmetic, the one-record /evidence review and approval are local. The classifier never receives the saved draft text. It can see the type, displayed position and missing-field metadata. Approved goal sharing remains opt-in. The general tools rollback mode remains legacy. No budget, reminder, email, calendar, Builder or authentication setting has been changed.

**Immediate suggestions are local and active for eligible logs.** No new proactive service or additional outbound message is needed. Quiet mode, full leave and protected activity suppress immediate choices. Use Stop suggesting on a link to silence that target. /ai local keeps local controls. For ordinary language, keep the existing Day 14 tools mode and /ai first if already enabled. COS_DISPATCH_MODE still defaults to legacy.

After checking the unchanged configuration, use sudoedit /etc/aurora/aurora.env only for deliberate changes. The recommended starting values for a tools pilot are below.

~~~text
COS_DISPATCH_MODE=tools
COS_OBJECTIVE_CONTEXT=false
ENGINEERING_PROFILE_ENABLED=false
COS_ACKNOWLEDGEMENT_MODE=local
EVALUATION_MAX_USD=0
~~~

Keep existing provider, prices, budgets, project labels, adviser permissions and voice choice. Do not enable execution, builder scheduling, fallback, diagnostic capture or external writes. Restart aurora.service only during approved maintenance after a configuration change and check /ai and polling-status.

COS_OBJECTIVE_CONTEXT enables an optional semantic suggestion in the same classification call. It permits up to eight currently shared and screened goal descriptions. Leave it off for private goals. The local matcher works independently. ENGINEERING_PROFILE_ENABLED permits the bounded [engineering profile](docs/ENGINEERING_PROJECT_PROFILE.md) with an authorised Engineering Manager idea packet for the registered Aurora repository. Existing grants and owner controls still apply. The profile identifies the development version and leaves deployment unverified.

## Diagnostics

Use /why immediately after the turn. Check the selection, receipt, matched records, measured updates, confirmation and delivery separately. The local reports below require the installed account. Counts reflect retention. Selection spend includes combined activity calls. It cannot isolate marginal objective cost. The completion rate counts successful completion replies among retained continuations of a completion question. It excludes unanswered prompts and includes intermediate selections.

~~~bash
installed objectives-report
installed dispatcher-report
installed budget-report
~~~

For “Anything need my attention from email” expect the local important view or an explanation that the index is unavailable. /new cannot authorise sharing. Check /emailstatus. For a productivity judgement, expect a private factual supplement. The model may only have limited context. Do not infer inactivity or absence of goals from missing evidence.

## Rollback

For immediate interpretation rollback, edit COS_DISPATCH_MODE to legacy in the existing file and check /ai after restarting.

~~~bash
sudoedit /etc/aurora/aurora.env
sudo systemctl restart aurora.service && installed polling-status
~~~

If you changed the configuration deliberately, record the new settings hash before a separate file rollback. This retains records and uses the existing AI processing preference. Revoke pilot grants with /idearevoke ID as needed.

Before code rollback finish or cancel pending approvals, use /ai local and /new, drain replies, preserve the backup and optional unit state, and keep the builder stopped. Use the same pinned 0.15.1 driver on schema 22. For a later maintenance window repeat the preflight and backup using a fresh directory. Check version and health in case automatic rollback already ran.

~~~bash
prior=$(sudo cat /opt/aurora-releases/previous)
if [[ "$prior" =~ ^[0-9]+T[0-9]+Z-previous$ ]]; then
  sudo cat "/opt/aurora-releases/$prior/DEPLOYED"
fi
~~~

Confirm the prior snapshot is the intended 0.14.0 or 0.15.0 installation. Only after approval, type ROLLBACK when requested.

~~~bash
test "$(git rev-parse HEAD)" = "$pin" && units pause && make rollback &&
make version && make health && installed polling-status && units ledger &&
sudo sha256sum -c "$work/settings"
~~~

Code rollback preserves the database. It does not reverse owner writes. Use [backup and recovery](docs/BACKUP_AND_RECOVERY.md) for a separately reviewed disaster recovery exercise.

The restored application still uses schema 22. Day 14 ignores the new outcome and ongoing fields. Day 15 uses its earlier wording and time rules, ignores the new participation and policy columns and can therefore produce different totals or automatic decisions. Keep intake and AI processing paused for review if relying on automatic rules. Avoid new objective decisions until back on the current code. Use the 0.15.1 source driver for later health and recovery. A dump restore can invalidate PostgreSQL row revision stamps, so check outstanding confirmations again.

## Telegram pilot checklist

1. Check /version, /ai, /budget, /context and /why. Confirm the existing provider, prices and caps before any authorised real-model trial.
2. Inspect /measures and /outcomes. Check that a current weekly priority is visible ahead of historical achievements. Ask for outstanding and achieved results separately.
3. Try a short measurement conversation on a disposable personal test goal. Check all preview fields and the week boundary. Test “Cancel that” before agreeing to a fresh preview.
4. Log a genuine approximate session, a reading activity and a session with a coach. Check that only actual exercise counts. Check a single receipt per log and the result of correcting one session.
5. Inspect a family promise via ordinary outcome language. Cancel if the result is not unambiguously correct. Confirm a real completed promise only when appropriate. Check /commitments, /goals and the weekly plan independently.
6. Check that protected time suppresses unsolicited choices and a deliberate /outcomes review exposes any deferred choice. Check the AI spend report before extending the pilot.

## Verification and limits

The test counts below overlap. The full archive run is the release gate. All data was synthetic.

| Check | Result |
|---|---|
| Remote release plan | Passed at 0cd18ef. All 1,749 tests passed in 625.56 seconds on disposable PostgreSQL. One existing Starlette TestClient deprecation warning, no skips. The archive’s managed digest was unchanged. No privileged deployment phase ran. |
| Day 15.1 deterministic | 16 cases passed in tests/test_patch151.py without provider calls, including local family capture, budget fallback, DST boundaries, owner corrections, conflicting evidence and estimate policy arithmetic. |
| Day 15.1 mocked AI | 38 worker cases passed in the same file with mocked HTTP and real PostgreSQL. Duplicate ingress, execution, persistence, delivery, pending decisions and restart use application code. |
| Focused checks | 309 integrated tests passed during development. The final objectives demo passed 77 tests and the dispatcher demo passed 38 with its corpus cases excluded by the demo target. |
| Additional offline probes | Four separate checks passed and were added to the mocked suite for typed numeric collision, retained rejection on policy revision, manual completion after a stale measured offer, and local productivity context withheld from the selection request. |
| Evaluation | 406 distinct prompts, up from 367. The new effort and stabilisation groups have 17 and 22. Dry runs planned 38 provider selections and one protected local route. Zero paid calls. No live accuracy, latency or expenditure conclusion. |
| Migration and rollback | Populated 20 and 21 were each migrated twice. Both original applications logged a synthetic observation before and after upgrade. Concurrent logging with a replay produced two sessions. Both backups passed isolated restore and data-only export. Upgrade fixtures also exercise preservation of an automatic schema 21 rule and a rejection. Host rotation tests simulate system boundaries. |
| Engineering | Ruff lint and format, Bash syntax, ShellCheck, pip check and user-mode systemd verification passed. Repeat original unit and host health checks on Ubuntu. |
| Demonstrations | All 27 offline targets ran, including capture, conversation, prior-day regressions, Board, advisers, fitness, dispatcher and objectives. Ledger was stopped after synthetic server startup. Builder ran as a simulation only. |

The initial full run passed 1,742 tests and found a missing response for /evidence in the Goals menu. The final pin offers a short local activity picker and checks source revisions again. The menu regression and 54 patch tests passed together. An early check caught the old profile schema assertion. The new journeys then exposed punctuation affecting candidate recall, a false negative on a stored suppression decision and a privacy block on ISO date text. The first two were corrected in code. The existing conservative phone-number screen remains in place. The test supplies unambiguous written dates and verifies both persisted ISO boundaries. For conversation use “next Monday” or a written month if a numeric date triggers privacy screening.

### Remaining limits

- Model selection and participation classification can still be wrong. Mocked choices test validation and execution. Private descriptions stay local. Short references can require a button, a direct reply or a more distinctive title. The application can ask for the local /log path if a provider is unavailable or a personal message is protected.
- Automatic calculation covers the finite rules described in the measurement guide. A subjective judgement, exercise quality, lifted weight or business milestone needs owner confirmation. Approximate minutes can overlap in real life even when there are no clock placements. Two unplaced manual reports under different identities cannot reliably be proved duplicates. Imported workouts and calendar records are excluded.
- The Board projection covers current visible actions. Old achievements without reliable dates cannot be assigned to a week. Expiry, a changed parent plan revision or a restore can require reopening a decision. Outstanding counts indicate missing recorded evidence. A partial week alone does not establish that a goal will be missed.
- No live Telegram conversation, real provider, mailbox, calendar, Ledger client or production server was tested. Verify actual response quality and the permitted context before relying on unattended completion. Keep scheduled execution off.

**Recommendation.** Ready for a supervised production pilot after the Ubuntu preflight, backup and isolated restore pass on the intended host. Start with owner confirmation, leave objective wording disclosure off and check both false positives and missed sessions before considering automatic completion. Stop the pilot for unexpected writes, disclosure, duplicate credit or changed financial controls.
