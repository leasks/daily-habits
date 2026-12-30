# QUICK START FOR STEPHEN

**Recommendation — proceed with a supervised pilot after the host checks and isolated restore pass.** Use the executable pin below. Start with local receipts and leave live permissions, prices, spending limits and integrations as they are. Inspect `/version`, `/timerdiagnostics`, `/pending`, `/goals`, `/ai` and `/budget` before logging more time. Compare a few real logs with `/today`. Use the offline demo for invented examples.

- Branch `feature/aurora-day-thirteen`, [draft #34](https://github.com/leasks/daily-habits/pull/34), still based on the open [#33](https://github.com/leasks/daily-habits/pull/33) branch `feature/aurora-day-twelve`. Do not merge for this rehearsal.
- Verified starting tip `f36620e34c2348ef1786b167a3e993812cd21269` following executable `664a5a70fa278bb3f0516306ee7d1dda1ce3dbea`. Its remote rehearsal passed 1,492 tests. No intervening changes on the branch.
- **0.13.3 executable** `9c6c46345a562a63dcadad77b322baedca0d83c5`. The later documentation commit is outside the managed manifest.
- **168 managed files** · SHA-256 `7f07eeffcbd6fb6058f1715af05bfc76a1d28814bb2e78412dba9a027cf0d396`.
- Schema **20**. No new migration. Managed Day 12.1 on 19 uses existing migration 020. Day 13.0, 13.1 and 13.2 on 20 retain the schema. No backfill, timer deletion, provider replay, automatic grant or change to operator configuration. Review earlier logs manually if their minutes look wrong.

## Pilot choices

`COS_ACKNOWLEDGEMENT_MODE` defaults to `local` and serves as the enable switch. Local receipts require no extra model call. `COS_ACKNOWLEDGEMENT_DAILY_CAP` defaults to **0 USD**. Both changes below are optional and require a separate operator decision. Use the existing secure environment file only after the initial pilot and restart the worker during a maintenance window.

~~~text
COS_ACKNOWLEDGEMENT_MODE=selective
COS_ACKNOWLEDGEMENT_DAILY_CAP=0.10
~~~

Start with selective for a few days if that cap can cover the calculated reservation. It considers an eligible log with a project, explicit frustration, protection or enjoyment. Always mode (`always`) considers even a simple eligible log. Both can return a local receipt alone. Quiet response mode, local or Smart processing, missing prices or permissions, stale or changed records, private material and financial restrictions can prevent a call. Keep existing AI First preferences, models and prices. Never raise the existing daily or monthly limits to enable wording.

The application commits the activity first. It renders the operational statement and any observed count locally. An optional single model call can add a short sentence. Only the current single confirmed AI-mapped text or voice log with minutes is eligible. No combined action, retry, private category resolution, older backlog or historical sweep. The input is four booleans for project association, frustration, protection and enjoyment. No wording, names, dates, minutes, earlier logs, family narrative, work content, calendar or mailbox is included. Work and family domains and screened content are excluded. This optional path does not change the separate classification and voice policies. No generated comment is routed as a command.

The acknowledgement uses role `ack`, the configured conversational model or LLM default, at most 160 output tokens, and a 140-character comment limit. It shares the existing reservation lock, daily, monthly and conversation budgets. The additional cap applies to this role on the UTC day. A timeout can leave a full reservation. Check `/ai` for mode, call count and accounted USD, `/why` after an eligible log for the outcome, `/budget` for global exposure and `make ai-errors ROLE=ack` on the installed system for diagnostic records. The mode and cap have no new Telegram override.

**Cost illustration.** The synthetic fixture in tests/test_intelligence.py configures USD 1 per million input tokens and USD 2 per million output tokens. The mock reports 120 input and 40 output tokens. The estimate is (120 × 1 + 40 × 2) / 1,000,000 = USD 0.00020 per call, or USD 0.002 for ten such calls. This is a test calculation. No live prices, credentials or typical provider usage were read. Substitute the verified operator rates. The reservation can be much higher than the final estimate.

Keep PRODUCTIVITY_CONTEXT=false initially. It is independent of optional wording. For approved Strategy aggregate reviews see [exact data scope](DAY_THIRTEEN_TWO_HANDOVER.md#productivity-and-privacy). Keep builder execution and scheduled operation disabled and API fallback off. Preserve ChatGPT authentication, owner binding, calendar, Mailopoly and private Ledger settings.

## Recovery and local review

Use `/timer` to inspect active owner timers, `/timerdiagnostics` to also count excluded imports. Only non-cancelled text and voice running records qualify. Imported rows are isolated at query time and never rewritten. Review them at their source. AI First refuses a second owner timer. Legacy local mode retains explicitly distinguishable parallel sessions and rejects a duplicate title or a malformed active session. Multiple matches require selection.

Use `/stop`, `/stop 35 minutes`, `/stop at 14:30`, or `/stop #2 1.5 more hours` with the actual ID and time. The end must follow the start, be in the past or present and cover at most twelve hours. An abandoned timer can take an explicit valid duration. For an erroneous owner start use `/canceltimer #2` and confirm. This discards without creating elapsed work. Inspect linked activities in `/timeline` first. A malformed start, existing end or existing minutes prevents ordinary finish. Keep the record if unsure. Use a fresh button after any change. A separate goal completion still uses `/completegoal ID`.

AI First selects a friction subject and period. Explicit local reports use `/friction report FILTER PERIOD`. Plain `/friction` still reviews the rolling seven dates. Use the explicit forms offline. `/friction TEXT` remains a capture command.

| Question | Local equivalent |
|---|---|
| What frustrated me today? | /friction report frustrated today |
| What frustrated me this week? | /friction report frustrated this week |
| What work interrupted my holiday? | /friction report leave |
| What repeatedly interrupted me last week? | /friction report repeated last week |
| What should I delegate? | /friction report delegate |
| What could I automate? | /friction report automate |
| What could I simplify? | /friction report simplify |
| What have I flagged for improvement? | /friction report all rolling seven days |
| Show me my unresolved frustrations. | /friction report unresolved |
| How much time have I spent on avoidable interruptions? | /friction report avoidable 2026-06-01 to 2026-06-10 |

This week begins on Monday. Last week ends on Sunday. The default is seven local dates through today. For a longer holiday give the actual ISO range. The report prints its dates and uses only explicit leave-interruption evidence. It does not infer a holiday from a blank diary. Repetition requires matching topic, project, category and structured signals. Treat similar observations as leads for review. Recorded minutes omit included children and may overlap. They establish neither waste nor savings. Negative choices and protection matter when offering delegation or automation. Review a recent eligible entry before using `/frictionidea ID`. The existing investigation link never starts work.

## Duration regression matrix

The worker, strict semantic records and local parser were exercised with the same input quantities. Decimal conversion multiplies before rounding to the nearest minute, with ties rounded up. The written-word sweep covers 1–120 including spaced and hyphenated compounds.

| Input | Verified minutes | Prior failure where reproduced |
|---|---:|---|
| Twenty-five more minutes on Aurora | 25 | 5 |
| Twenty five minutes reading | 25 | 5 |
| Thirty-five minutes on administration | 35 | |
| Fifty five minutes in meetings | 55 | |
| Sixty minutes walking | 60 | |
| Seventy-five minutes coaching | 75 | |
| One hundred and twenty minutes working | 120 | |
| 1.5 more hours on Aurora | 90 | 60 |
| 0.5 more hours reading | 30 | 0 |
| 2.25 more hours on the project | 135 | |
| Another half an hour | 30 | |
| An additional quarter of an hour | 15 | |
| An hour and twenty-five minutes | 85 | |
| Two hours and thirty minutes | 150 | |
| About twenty-five more minutes | 25 estimated | |
| Spent another 10 minutes working on Aurora | 10 | |
| 1.125 more hours | 68 | half-minute tie |

Cropped evidence, mismatched totals, an unsupported thousand prefix and an explicit target misreported as effort left no saved activity. Swapped and reused quotes failed validation. The existing one-tap missing-modifier confirmation remains restricted to a fully revalidated matching amount.

## Ubuntu maintenance after separate approval

Use the ordinary source account in one Bash session. Read the whole section before starting. Run one block at a time and verify every result. PostgreSQL 14 or later is required. Use this path for managed Day 12.1 on 19 or Day 13.0, 13.1 or 13.2 on 20. The synthetic suite covers older release paths, including 0.12.0 on 19 and additive upgrade from 18. Reconcile older installations against their own handovers first. Preserve the source venv, owner, host-specific grants and backups. Never run setup or bind again. Stop on any unexpected output. Check there is no pending builder activity, capture session, outstanding conversation approval or queued reply.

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

Require a healthy matching installation and clean checkout with leasks/daily-habits origin. A detached checkout is intentional. The later documentation tip is outside the executable fingerprint.

~~~bash
pin=9c6c46345a562a63dcadad77b322baedca0d83c5
base=73243a63397791903237e8f776edbbac7a2bc37f
# For a managed Day 13 installation use the following base instead.
# base=6394ea57e7fac49100d9641edbb4cdaf700327f1
# For a managed Day 13.1 installation use this base.
# base=480a27132f59519c268ccd0ad0e80c795c1a8411
# For managed Day 13.2 use this base.
# base=f36620e34c2348ef1786b167a3e993812cd21269
test -z "$(git status --porcelain)" &&
git fetch --no-tags origin feature/aurora-day-thirteen &&
git merge-base --is-ancestor "$pin" FETCH_HEAD &&
git merge-base --is-ancestor "$base" "$pin" &&
deployed=$(sudo awk 'NR==1 {print $1}' /opt/aurora/DEPLOYED) &&
[[ "$deployed" =~ ^[0-9a-f]{40}$ ]] &&
git merge-base --is-ancestor "$deployed" "$pin" &&
git diff "$deployed" "$pin"
~~~

Stop if the installed marker is missing, manual or outside the verified ancestry. Review any differences from that exact SHA, including local unit customisations. After reviewing the diff, rehearse the pin. The demo uses disposable PostgreSQL and mocked HTTP. Ensure the source venv has the development dependencies including requirements-mailopoly.txt for complete test coverage. No application dependency upgrade is required.

~~~bash
git switch --detach "$pin" && test "$(git rev-parse HEAD)" = "$pin" &&
.venv/bin/python -m pip check && make lint && scripts/verify_units.sh &&
make cos-experience-demo && make upgrade-plan TARGET="$pin" && make health
sudo systemd-analyze --man=no verify systemd/aurora.service
~~~

Check the fingerprint, zero failures or skips and Dry run complete. Preserve optional unit state and rehearse a trusted backup before installation.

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

Verify this is the newly created backup and keep an independent protected copy. Never restore an untrusted archive.

~~~bash
[[ "$archive" =~ ^/var/backups/aurora/aurora-[0-9]+T[0-9]+Z.dump$ ]] &&
sudo cat "$archive" > "$work/backup.dump" &&
scripts/restore.sh --trust-dump "$work/backup.dump"
~~~

Require PASS. The optional unit snapshot expires after 24 hours. Pause stops previously active Ledger and builder sockets without changing enablement. Only after approval, review the target again and respond to the TEST and 9c6c46345a56 prompts.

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

Require the pinned marker, schema 20, normal polling, unchanged configuration and expected timer state. Check /version, /ai, /status, /budget, /goals, /commitments, /calendarstatus and /emailstatus. Verify the existing private Ledger refresh, Portfolio, Time and System. Leave builder units idle. A failed verification requires investigation before resuming use.

## Rollback

Use /idearevoke ID for each pilot grant before rollback. Drain replies, finish or abandon pending approvals, and keep the builder stopped. Check version and health before rollback in case automatic recovery already ran. Keep the same pinned 0.13.3 source driver for health and rollback on schema 20. For a later window repeat the preflight and backup with a fresh directory. Never overwrite the saved unit state while paused.

~~~bash
prior=$(sudo cat /opt/aurora-releases/previous)
if [[ "$prior" =~ ^[0-9]+T[0-9]+Z-previous$ ]]; then
  sudo cat "/opt/aurora-releases/$prior/DEPLOYED"
fi
~~~

Verify the prior marker is the intended compatible snapshot. Only after approval type ROLLBACK when prompted.

~~~bash
test "$(git rev-parse HEAD)" = "$pin" && units pause && make rollback &&
make version && make health && installed polling-status && units ledger
~~~

Rollback restores managed files. Schema 20 and records remain. Day 12.1 cannot manage the portfolio and uses older reservation accounting. Day 13.0 lacks these target checks and does not recognise the new accounting symptoms in its brief renderer. Avoid those previews and new contextual operations on the older release. Do not replay queued specialist replies across a downgrade. Previously stored grants may become usable again after a subsequent upgrade. Discard stale approvals, check saved preferences and keep the builder stopped. Preserve the backup, failed snapshot and logs if recovery fails. Verify in isolation before any separate database recovery decision.

Day 13.2 ignores the acknowledgement settings and lacks the new duration protections. Preserve the installation’s original configuration separately. Avoid logging compound amounts on downgraded code until you have checked their interpretation.

## Offline before and after

These are synthetic worker observations. The mocked categories are fixed in several quantity and signal tests to isolate the behaviour under test. They do not demonstrate live category selection.

| Scenario | Before | After |
|---|---|---|
| Twenty-five more minutes on Aurora | A five-minute suffix could pass | “Logged 25 minutes on Aurora (Software development).” One row for 25 minutes. |
| Model returns only five minutes | Cropped evidence could validate | Pending with no activity. A mismatched total cannot trigger the modifier confirmation. |
| Logging frustration | Deterministic receipt only | “Logged 25 minutes on Software development · flagged for review. A short break might help.” The final sentence used a mocked model. |
| Wording times out | No optional stage | Local receipt, one activity, one queued reply. Uncertain cost stays reserved. |
| Holiday interruption review | Same broad list as other friction questions | Two matching interruptions, 40 minutes recorded. Two unrelated observations excluded. |
| Imported running row | Could block an owner timer indefinitely | Diagnostic count shows one import. A new owner timer can start. The import cannot be discarded through owner controls. |

## Verification

Run these commands from the clean pinned source checkout with development dependencies and disposable PostgreSQL available.

~~~bash
make lint
.venv/bin/python -m pip check
scripts/verify_units.sh
make cos-experience-demo
make day131-acceptance
make upgrade-plan TARGET=9c6c46345a562a63dcadad77b322baedca0d83c5
~~~

**Final pinned rehearsal** · 1,537 passed, 0 failed, 0 skipped, one existing Starlette TestClient deprecation warning in 451.15 seconds. The increase over 1,492 comprises 43 focused cases and two additional managed upgrade and rollback rotations. The remote planner fetched the exact executable, verified the managed fingerprint, ran the full suite in an isolated archive and reported dry run complete. The suite included synthetic backup, isolated restore, migration replay, permissions, Telegram replay and simulated managed release recovery. The final documentation and sample settings do not change any managed file.

The combined Chief of Staff demo passed 77 cases, including the prior 34 and 43 new cases. Day 13.1 acceptance passed 183 cases. Counts overlap the full suite. Ruff, formatting, Bash syntax, ShellCheck, pip dependency checks and development systemd verification passed.

Separate disposable runs applied the current SQL twice to populated archive fixtures for 12.1, 13.0, 13.1 and 13.2. All four passed with legacy activity minutes and reservations preserved, and portfolio data checked where present. Six extra throwaway checks passed covering a mid-call switch to local mode, held cost and duplicate-call suppression, stale discard, linked timer protection and excluded imports in local and zero-budget modes. No paid model, personal integration or production service was used.

## Operational limits

- Exact local controls remain preferable when AI is unavailable. The model still selects meaning. Quantity checks verify spans and supported forms, not arbitrary spoken intent. Review uncertain targets, ranges, transcription errors and ambiguous subjects. Use whole phrases, such as “twenty-five minutes”, when correcting.
- Selective wording uses only the four flags above. No goal history, project names or personal anecdotes are supplied. A model may return nothing useful or fail validation. The optional step can add latency up to the configured provider timeout. Local mode is the fastest option. Screening and prose checks cannot guarantee perfect contextual judgement.
- Friction matching is conservative and has no root-cause model. The date span is limited to 366 elapsed days. Narrow a report above 300 matches. Up to eight entries are displayed with totals for the matched set. The receipt’s similar-observation counter scans only the latest 30 candidates over seven dates. Cancelling a row removes it from current views. Editing minutes changes the effort shown. Current signals do not automatically reinterpret old text.
- The operator still needs to verify the real host, private Ledger, polling, mobile controls, live language accuracy and costs. No deployment, external writes, autonomous engineering or scheduling changes occurred.
