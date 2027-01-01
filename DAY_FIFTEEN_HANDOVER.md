QUICK START FOR STEPHEN
=======================

**Aurora 0.15.0 is a draft for supervised review.** The branch is pushed. No production service, owner configuration, mailbox or paid provider was used. Start with `make objectives-demo` in a private development venv. This runs synthetic owner conversations against disposable PostgreSQL.

| Item | Value |
|---|---|
| Branch | [feature/aurora-day-fifteen](https://github.com/leasks/daily-habits/tree/feature/aurora-day-fifteen) |
| Review | [Draft PR #36](https://github.com/leasks/daily-habits/pull/36) against main |
| Executable | `43a0ede699bd8e27b2fecec01166c86c8dc38485` |
| Managed files | 174 files · `e76cf7a42c912515f109b7ad20b557f95775b4041738032a419e7eb500f50eea` · [individual hashes](docs/0.15.0-managed.sha256) |
| Verified base | `10fa756801b85b08555313c33c2dbdcaae8431ad` · main contains merged #35 via #34 and #33. Its tree matched `3a104172a77932ae2dde34e0a3da352bc8d2cc84`. |
| Previous executable | `3716d0293141063f48c6fa3bf8548e3c5f6e133f` · 0.14.0, schema 20 |
| Prerequisites | Existing managed Day 14 host, Python 3.11+, PostgreSQL 14+, systemd, pinned project requirements and the existing service account. No new service or runtime dependency. |

## First conversation after an approved upgrade

1. Open /measures to see existing objectives. The adviser can ask one measurement question. Use “I'll decide when I've achieved it” for personal judgement. The next preview needs approval.
2. Say “Track two strength sessions a week for eight consecutive weeks.” Check the date and the distinction between consecutive weeks and any qualifying weeks before choosing Agree.
3. Say “I want to do my upper body workout today.” Approve the displayed result. Log “I completed 25 minutes of dumbbell exercises.” Check the calculated session count, then choose Yes, completed, Progress only or Unrelated. The week and the longer-term goal remain separate.
4. Ask “Have I made any progress towards my goals?” or use /outcomes. A correction can reduce measured progress. A prior decision stays visible with a review warning where evidence conflicts.
5. If a completion is ambiguous, choose the result by its displayed description or number. Reply “Completed” to the single remaining choice. Reply directly to distinguish open offers. /new clears pending objective choices without deleting any saved records.

See [objectives](docs/OBJECTIVES.md), [goal measurement](docs/GOAL_MEASUREMENT.md) and [continuity](docs/CONVERSATION_CONTINUITY.md).

## Before installation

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

Require a clean leasks/daily-habits checkout, the expected managed 0.14.0 installation, schema 20 and a healthy worker. Verify local unit customisations separately. The development venv needs the pinned optional Mailopoly SDK for full offline coverage.

~~~bash
pin=43a0ede699bd8e27b2fecec01166c86c8dc38485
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

The driver prompts for TEST and then the reviewed commit prefix `43a0ede699bd`. Verify both before continuing.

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

Check polling, /version, /ai, /budget, /status, /calendarstatus, /emailstatus, Ledger refresh and the private Portfolio and Time views. Verify the previous unit states and schema 21. Leave builder services idle. If any check fails, investigate before enabling the pilot.

## Migration and settings

The transactional migration runner applies 021 once. It adds an ongoing effort flag to activities plus forced-RLS weekly_outcomes, objective_rules and objective_links. Old goals, plans, commitments, progress preferences and knowledge history stay in place. No historical AI pass runs. The next revision of a measure starts from new activity only. The installed deployment marker should show schema 21 after upgrade.

**Immediate suggestions are local and active for eligible logs.** No new proactive service or additional outbound message is needed. Quiet mode, full leave and protected activity suppress immediate choices. Use Stop suggesting on a link to silence that target and rule. /ai local keeps local controls. For ordinary language, keep the existing Day 14 tools mode and /ai first if already enabled. COS_DISPATCH_MODE still defaults to legacy.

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

For immediate interpretation rollback set COS_DISPATCH_MODE=legacy, restart aurora.service and check /ai. This retains records and uses the existing AI processing preference. Revoke pilot grants with /idearevoke ID as needed.

For code rollback drain replies, finish pending approvals, preserve the backup and optional unit state, and keep the builder stopped. Use the same pinned 0.15.0 driver on schema 21. For a later maintenance window repeat the preflight and backup using a fresh directory. Check version and health in case automatic rollback already ran.

~~~bash
prior=$(sudo cat /opt/aurora-releases/previous)
if [[ "$prior" =~ ^[0-9]+T[0-9]+Z-previous$ ]]; then
  sudo cat "/opt/aurora-releases/$prior/DEPLOYED"
fi
~~~

Confirm the prior snapshot is the intended 0.14.0 installation. Only after approval, type ROLLBACK when requested.

~~~bash
test "$(git rev-parse HEAD)" = "$pin" && units pause && make rollback &&
make version && make health && installed polling-status && units ledger
~~~

Code rollback preserves the database. It does not reverse owner writes. Use [backup and recovery](docs/BACKUP_AND_RECOVERY.md) for a separately reviewed disaster recovery exercise.

Day 14 cannot manage the new rules or standalone weekly results and ignores ongoing_effort. Use /new and drain pending keyboards before downgrade. Keep using the pinned Day 15 driver for health and recovery on schema 21. Restored source revision stamps may require review.

## Verification

**Final remote rehearsal** · `make upgrade-plan TARGET=43a0ede699bd8e27b2fecec01166c86c8dc38485` fetched the exact GitHub archive. All 1,691 tests passed in 612.03 seconds, with no skips or failures and one existing Starlette TestClient warning. The 174-file fingerprint matched before and after testing. Dry run completed without sudo or service changes. The earlier remote rehearsal at 49fef34 also passed all 1,690 tests before the comparison fix. Counts below overlap the suite.

The starting suite reported 1,651 passing tests and one Starlette TestClient deprecation warning. The development environment used Python 3.12, the project development dependencies, the optional Mailopoly SDK and pgserver's disposable PostgreSQL binaries. Synthetic Telegram tests use mocked HTTP. No accuracy, cost or latency claims about a live provider follow from these tests.

| Check | Evidence |
|---|---|
| Objective journeys | 23 passed. Covers family activity without provider disclosure, three-turn clarification, strength, linked results, holiday productivity, optional Engineering Manager evidence, expiry, replay, savepoint recovery and both UK clock transitions. |
| Nine-week experiment | Eight qualifying weeks with a gap yielded a longest streak of six. Removing one session reduced the qualifying count to seven. A separate measured trial had three before and two after observations. Only owner verification exposed 40 net minutes. Editing a sample then required review. |
| Dispatcher | The corpus grew from 253 to 367 distinct utterances. The 42 annotated elapsed-time cases passed, including the audiobook title. Both new trial groups were previewed offline with the cap at zero. |
| Upgrade and continuity | A separate synthetic rehearsal executed Day 14 from Git, migrated twice, logged two distinct sessions across three concurrent calls with one replay, accepted a linked next-week proposal, deferred it, and logged again with the old application on 21. |
| Archive | The resulting fixture passed backup, isolated restore and transfer to another new schema. Two weekly rows, two rules and two evidence links survived. No production archive was read. |
| Engineering | Ruff check and format, Bash syntax, ShellCheck, pip check and scripts/verify_units.sh passed. The unit check uses a temporary user manager. Repeat original unit verification on the actual host. |
| Existing demos | Ran capture, conversation, passive, intelligence, usability, proactive, builder simulation, time, inbox, Board, routing, profile, insight, fitness, AI First, Chief of Staff, diagnostics, reliability, Day 13, experience and dispatcher demos. The synthetic Ledger server was stopped after startup. No real browser or mobile acceptance was performed. |

A working-tree run during editing failed one release rotation assertion because source hashes changed while the fixture copied the tree. The isolated test and a 217-test focused regression run passed. The immutable remote archive is the release gate. Review also identified an incorrect insufficient-evidence label on verified experiment comparisons. The executable above fixes it and distinguishes verified change from owner-confirmed achievement.

## Limits and remaining checks

- This is a bounded pilot. It does not provide arbitrary measurement expressions, a general historical rescore, a full history of overwritten daily drafts, or reliable identification of duplicate floating manual reports. Imported workouts stay outside the measure. Overlap handling is conservative.
- Frequency rules count eligible strength or running sessions. Project minutes require a registered identity. Other quantities, quality judgements and business milestones need the owner. Verified experiment net is over its samples. It does not prove a sustained weekly saving.
- The local summary is bounded. Dated plans and accepted Board choices keep their own lifecycles. Standalone outcomes do not update every older plan view. Revisit a deferred or reopened measure. The original /progress path still handles commitment links. Switching a clarification to a commitment requires selecting the promise there.
- Candidate matching is conservative. A simple family log can stay local. More complex sensitive statements can require /log. Generic protected reads cover the documented questions and explicit local controls. Ask later records the decision without creating a reminder.
- No deployed version, bot delivery, real calendar, live mailbox coverage, provider accuracy or owner spending has been verified. Recheck these independently after explicit approval. Start with synthetic questions and the local views, verify /why and spend, then consider a separately authorised capped trial. Keep the evaluation ceiling at zero otherwise.
