# QUICK START FOR STEPHEN

**Recommendation — controlled pilot after review.** Keep the existing installation running until you verify its marker, health, backup and isolated restore. Read the maintenance and recovery sections together. Start with `/timer`, `/pending` and `/goals`. Nothing in the patch discards a timer, retries an observation, grants AI access or enables the builder during installation.

- [Draft PR #34](https://github.com/leasks/daily-habits/pull/34) remains on `feature/aurora-day-thirteen`, based on unmerged [#33](https://github.com/leasks/daily-habits/pull/33) at `73243a63397791903237e8f776edbbac7a2bc37f`. Main was `ad1166c70e981f8df0723224041bd5407df22aa7`. Do not install by branch name.
- Started from `480a27132f59519c268ccd0ad0e80c795c1a8411`, following the reviewed 0.13.1 executable `e34a1538a1c9e69a1480e8ca407a10902b190db1`.
- **0.13.2 reviewed executable** `664a5a70fa278bb3f0516306ee7d1dda1ce3dbea`. The subsequent handover commit is documentation only.
- **167 managed files** · SHA-256 manifest `55ea42f072db7c2457f984fda9114169d56ff3ad56f52770c01a05776e8bca6c`.
- **Schema 20**. Day 12.1 applies existing migration 020. Day 13 and 13.1 stay on 20. This patch uses owner-scoped preferences and conversation subjects alongside existing tables. No new service, migration, dependency or environment variable. Leave the existing budget, integration and builder permissions intact.

## Findings and acceptance evidence

No live Telegram trace or production database was accessed. The incident descriptions come from the owner. Causes below describe paths verified in this codebase. Actual historic model outputs and the state of any live timer remain unknown. Test names refer to tests/test_experience.py unless specified.

| Before | Finding | Change and expected interaction | Regression |
|---|---|---|---|
| Goal completion returned a running-timer error | The start branch checked for another running row. Whether the live model chose start is unknown. | A separate timing decision and goal operation distinguish the requests. Completing the goal leaves the existing timer alone. | test_timer_and_goal, test_routine |
| A forgotten timer could be hard to close | Finish paths used different age and subject gates. | Local inspection and confirmation work without inference. Supply a bounded duration for an old start or discard without effort. | test_finish, test_timer_and_goal, tests/test_time.py |
| “Completed goal 8” needed a displayed target and /complete failed | The goal change used conversational ordinals. Generic completion lacked a goal route. | Match a unique goal or explicit number, check revision, date the outcome and disambiguate collisions. No workout is created. | test_id, test_named, test_collision |
| “Ten more minutes” went pending | The shared unit grammar rejected the intervening modifier. | Verify the complete duration. A narrowly repairable missing modifier gets an owner confirmation button. | test_amount, test_duration, test_amount_confirmation |
| Holiday interruption produced a long category question | The draft already supported some fields but lacked multiple friction signals. Historical loss cannot be inferred from the prompt alone. | Short category prompt, recent delivered reply and one private activity. The data issue remains suspected. | test_friction, test_opportunity_conversion |
| Routine logging exposed record details | A common receipt served simple and complex logs. | Unplaced single activities show time and category with relevant project or review flags. Wording uses verified fields locally. | test_duration, test_friction |
| Combined productivity and automation question blamed a setting | A shared error covered both role selection and permission. | Strategy can lead a mixed request. Local time and friction remain visible if the adviser cannot run. | test_productivity, test_local_review |
| Cleared blocker still counted as active | Text replacements could leave a non-null field. | Explicit clear operations write SQL null and revise the project. A new blocker can return to attention. | test_clear, tests/test_patch131.py |
| Financial incidents stayed open indefinitely | Generic recovery required successful-call samples absent from the accounting queries. | Separate financial evidence gates permit owner resolution after recovery. Acknowledgement never settles billing. | test_budget, test_holds |
| Specialist access required precise syntax | The prior grant flow required an ID and revision command. | Delivered offer supports a single request, revision grant, local review or cancellation. | test_permission, test_permission_callback, tests/test_patch131.py |
| An interruption could be lost in review | The queue lacked a leave-interruption source. | Optional weekly attention, local Board and Ledger visibility. Existing quiet periods apply. Discretionary ceiling is two. | test_friction plus existing attention, holiday and Ledger suites. The complete cross-view journey still needs operator review. |

## Ubuntu maintenance after separate approval

Use the ordinary source account in one Bash session. Read the whole section before starting. Run one block at a time and verify every result. PostgreSQL 14 or later is required. Use this path for managed Day 12.1 on 19 or Day 13.0 or 13.1 on 20. The synthetic suite covers older release paths, including 0.12.0 on 19 and additive upgrade from 18. Reconcile older installations against their own handovers first. Preserve the source venv, owner, host-specific grants and backups. Never run setup or bind again. Stop on any unexpected output. Check there is no pending builder activity, capture session, outstanding conversation approval or queued reply.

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
pin=664a5a70fa278bb3f0516306ee7d1dda1ce3dbea
base=73243a63397791903237e8f776edbbac7a2bc37f
# For a managed Day 13 installation use the following base instead.
# base=6394ea57e7fac49100d9641edbb4cdaf700327f1
# For a managed Day 13.1 installation use this base.
# base=480a27132f59519c268ccd0ad0e80c795c1a8411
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

Require PASS. The optional unit snapshot expires after 24 hours. Pause stops previously active Ledger and builder sockets without changing enablement. Only after approval, review the target again and respond to the TEST and 664a5a70fa27 prompts.

~~~bash
test "$(git rev-parse HEAD)" = "$pin" && # For a managed Day 13.1 installation use this base.
# base=480a27132f59519c268ccd0ad0e80c795c1a8411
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

## Pilot settings and operating controls

Preserve /etc/aurora/aurora.env. Do not copy the example file over it. The existing owner mode and proactive preferences can override environment defaults. Inspect /ai and /proactive separately. /ai first, /ai smart and /ai local select processing. /mode changes style. Response style is independent. If settings are changed later with approval, use sudoedit /etc/aurora/aurora.env and restart aurora.service in a maintenance window. Check effective preferences again. The jobs service reads configuration at each run.

| Control | Default and suggested trial |
|---|---|
| IDEA_ADVICE_ENABLED | false. Start with local /assessment. Review the grant below before any change. |
| ENGINEERING_MONITORING | false. If desired, pilot true by itself after project bootstrap. This is now required for scheduled collection even if PORTFOLIO_ATTENTION was already enabled. /incidents still refreshes on demand. |
| PORTFOLIO_ATTENTION | Existing false default. Start with /proactive briefings_only when enabling it. Local board counts and a discussion question need this flag. |
| PROJECT_INTERRUPTIONS and INCIDENT_INTERRUPTIONS | Both false. Test one at a time only after reviewing the queue. Require PORTFOLIO_ATTENTION and effective /proactive proactive. Ordinary idea capture never interrupts. |
| PERSONAL_HOLIDAY_PROMPTS | Existing false default. Opt-in applies to eligible personal reviews on ordinary days off. Work exclusions, full holiday mode, occupied time, protected time, quiet mode, briefing collisions and reminder reservation still apply. |
| DISCRETIONARY_LIMIT and PROACTIVE_COOLDOWN_MINUTES | The application caps discretionary interventions at two. Keep 2 per local day and 180 minutes, subject to the existing shared notification limit. The new prompts use local data. No extra AI call on the 15-minute tick. |
| INCIDENT_THRESHOLD | Existing 5, permitted 3–1000. A 24-hour signal is evidence for investigation. It does not diagnose a cause. |
| Financial controls | Preserve prices, models, role overrides, API access, daily and monthly limits, conversation and proactive caps, voice limits and reserve. Use /budget for UTC reconciliation and /why after a request. Unpriced exposure stays reserved. |

**Optional project setup.** Compare /labels and /portfolio with the /bootstrap preview. /bootstrap apply adopts the exact legacy Aurora label or creates the project with leasks/daily-habits metadata. /bootstrap apply backlog also inserts three optional proposals once per retained source key. Review an existing association before changing it. Nothing runs on installation. A repository name cannot prove access.

**Specialist permission.** In addition to IDEA_ADVICE_ENABLED, review ADVISER_AI_ENABLED, ADVISER_CONTEXT_MODE=approved_personal, ADVISER_QUESTION_CONTEXT=screened_personal, effective AI First, configured prices, model access and enabled roles. Engineering requires PROFESSIONAL_QUESTIONS=true. These settings affect other adviser paths too. Do not expand existing permissions just to try the demo.

Inspect /ideashare 1. After reviewing the exact item, an example approval is /ideashare 1 v3 engineering. Substitute the displayed ID and revision. Strategy, fitness and learning are also available. One grant covers repeated requests for that version and role until revoked or invalidated. Only project name, original and up to four additions or corrections are eligible, with a 2,000-character serialised evidence limit and a screened current question up to 600 characters. Screening has limits. Never approve sensitive material. No historical project notes, mailbox, related backlog, profile or repository contents are included. Current messages remain subject to normal classification and separate voice permissions.

Use /idearevoke 1 to stop sharing. Changes to the idea or project invalidate the grant. With insufficient permission the app can show a local review. A failed inference can incur cost. Check /why for role, scope, attempts and cost. A repair is bounded to one extra attempt. Only /keepassessment immediately after a delivered proposal retains it in idea history. /assessments 1 shows the latest three, including stale versions. Retention leaves the owner estimate and stage untouched. Revocation cannot recall transmitted data. Backups and Telegram history have separate lifetimes.

**Engineering.** The collector requires an active Aurora project with the exact repository association. It monitors retained AI failures, budget denials and unfinished unpriced holds over one hour old. It reads at most 64 role/model groups per failure type. A matching 24-hour window clear of that symptom needs at least the threshold of validated calls spanning one hour before /resolveincident ID vREV is available. An unrelated success or budget reset cannot resolve an incident. Review /incidents, then /brief ID vREV. Only the existing policy-checked /draftincident ID vREV path can create an investigation assignment, still a draft. Keep the separately supervised ChatGPT CLI, execution off, scheduling off and API fallback off. Do not restart paused builder sockets during this pilot.

## Recovery

Use /idearevoke ID for each pilot grant before rollback. Drain replies, finish or abandon pending approvals, and keep the builder stopped. Check version and health before rollback in case automatic recovery already ran. Keep the same pinned 0.13.2 source driver for health and rollback on schema 20. For a later window repeat the preflight and backup with a fresh directory. Never overwrite the saved unit state while paused.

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

## First ten Telegram checks

Use genuine records only. Prefer the offline demo for writes. Existing AI First questions can cost money when live.

1. `/version` should identify 0.13.2 and the pin prefix.
2. “What’s running?” shows the local start date, title and minutes. Use `/timerdiagnostics` to inspect questionable rows.
3. `/pending` shows observations requiring a decision. Check for an earlier copy before logging anything again.
4. `/goals` shows stable numbers. Boundaries and ambitions cannot be completed as goals.
5. “I've completed goal 8” for an actual completed goal, substituting its number. The reliable local equivalent is `/completegoal 8` or `/complete goal 8`.
6. “Show me the goals I've achieved.” Check `/achievements` and confirm the running timer is unaffected.
7. “Log ten more minutes working on Aurora developments.” Check the project and duration in `/today`.
8. “What frustrated me this week?” opens the recent friction review. Use `/friction` when offline.
9. “Have I been productive today? Anything I should be looking to automate or delegate?” Compare the answer with known gaps in coverage.
10. `/why` explains the eligible turn. A delivered response can describe a failed action.

### Recovery and ordinary controls

- `/timer` lists up to eight current timers. Keep running changes nothing. `/stop` finishes using elapsed time. `/stop 35 minutes` uses actual duration from the start, `/stop 20 minutes ago` uses an offset, and `/stop at 14:30` uses local wall time on the start date or the next day. Include the displayed number for multiple records, e.g. `/stop #2 35 minutes`. Intervals must be at least one minute and at most twelve hours, without a future end. A time in a repeated or missing hour needs a duration. For abandoned timers use the actual bounded duration or `/canceltimer #2` and confirm discard. Unlink related records first. Imported anomalies require source review. Do not use SQL to clear ordinary timers.
- `/complete 8` checks for activity ID collisions. Use the goal button or `/done 8` only for the intended commitment. `/pausegoal 8`, `/retiregoal 8` and `/reopengoal 8` preserve dated history. Reopen an inactive goal before marking it achieved. Existing progress links remain separate from achievement. The recent history view displays up to 20 dated events from the past ten years using the current goal wording. Earlier completions without dates remain in memory.
- A pending category reply can use the label in any case with ordinary terminal punctuation. Reply to the delivered prompt. More categories expands the list. Resolved drafts retain the original day, source and verified fields and stay excluded from external activity context. The missing-modifier repair handles one otherwise valid new activity with matching minutes. It requires confirmation and costs no second inference. Other invalid outputs can remain pending. Never treat time left, planned effort or comparisons as evidence of elapsed time.
- `/friction` shows up to eight recent manual observations from seven dates. It can include single interruptions. Counts use the same topic within a bounded sample of 30, so they cannot prove the same cause. Explicit vetoes and protected activities still matter. `/frictionidea 12` creates one linked investigation idea for an eligible unprotected activity, with generic wording and its unambiguous registered project if available. No duplicate effort. Use `/week` and `/insights` for existing opportunity and experiment controls. An estimate, approval or change alone establishes no measured recovery.
- Select with `/portfolio Aurora` before saying “Clear the blocker on Aurora.” For precision use `/clearproject 1 v3 blocker` with current details. The other choices are milestone, next_action and review_on. Replace using `/editproject 1 v4 next_action Test the import`. Free text remains literal. Clear historical “resolved” strings explicitly. Reopen the Board to review current evidence before acting on older proposals.
- With the existing specialist gates satisfied, request assessment of a selected idea. Respond to the delivered offer within two hours on the same local day with “Allow once”, “Allow for this revision”, “Keep local” or “Cancel”. One-time authority binds to one resumed request including its bounded repair. It uses a separate preference key that the previous release cannot interpret as persistent permission. Approval and provider success are separate. Review exact scope before approving.
- `/ackincident 1 v2` suppresses further attention for that episode while leaving it open. Check `/budget` and `/incidents`. Budget recovery requires no subsequent denials, current headroom for the largest observed reserve or configured minimum, and threshold priced validations for each captured role and model spanning an hour in the last day after denial. The model is inferred from configuration at detection. Aged holds require retained estimates for all tracked request references and no remaining aged unfinished positive holds. Missing evidence or oversized samples can prevent recovery. Recheck the revision before `/resolveincident 1 v3`. Only owner resolution closes an incident. No billing data is changed.

## Productivity and privacy

Keep PRODUCTIVITY_CONTEXT=false for the first pilot. Inspect /ai and /why. AI First may still classify the eligible current question. With the productivity tool selected, local review shows recorded manual effort and possible improvements. No model can establish productivity from a time total. When Strategy is among multiple requested advisers, it can lead a single review subject to professional-question restrictions. Unsupported selections, permission failures and missing records have separate responses.

Only after operator review, PRODUCTIVITY_CONTEXT=true allows the Strategy tool packet with ADVISER_AI_ENABLED, screened personal questions, the enabled specialist and normal AI, pricing and spend gates. It adds date range, confirmed and additional approximate clock minutes, overlap, unplaced and estimated minutes, recorded effort, enabled domain participation, configured category totals, days with accepted plans, agreed outcome count, eligible open due count and end-date away flag. Manual confirmed text and voice records exclude cancelled, AI-excluded, restricted, locally mapped and unconfigured categories. Work-domain logs additionally require WORKDAY_AI_ENABLED. The ordinary scoped adviser evidence, permitted profile and conversational context rules still apply. The new local friction list and employer narratives are outside the tool packet. Existing current-message and voice processing policies still apply. Keep employer details out of general questions.

## Before and after in the offline demo

Reported earlier behaviour appears in the findings above. These excerpts come from separate synthetic worker runs with mocked HTTP. The database checks are assertions on disposable PostgreSQL.

~~~text
Owner   Ok I've started the upper body strength exercises so that goal is achieved
Aurora  Goal achieved · Start an upper body strength routine
Owner   /stop
Aurora  Timer unchanged. Check /timer or supply the actual duration with /stop 35 minutes.
Owner   /canceltimer
Aurora  Discard timer #1 without logging any time?
DB      After confirmation, one cancelled timer and no workout or elapsed effort.

Owner   Log ten more minutes working on Aurora developments.
Aurora  Logged 10 minutes · Software development · project Aurora · engineering
DB      Exactly 10 minutes and no pending entry.

Owner   [30-minute unresolved work interruption during leave]
Aurora  Which category fits 30 minutes? It’s pending until you reply or choose below.
Owner   Career and Leadership.
Aurora  Logged 30 minutes · Career and leadership · work · holiday interruption flagged for review
DB      One private activity. Suspected data issue preserved. No job or commitment.
~~~

## Offline verification

~~~bash
make lint
.venv/bin/python -m pip check
scripts/verify_units.sh
make cos-experience-demo
make day131-demo day13-demo reliability-demo conversational-chief-demo chief-of-staff-week-demo
make day12-acceptance day131-acceptance
make upgrade-plan TARGET=664a5a70fa278bb3f0516306ee7d1dda1ce3dbea
~~~

**Final remote rehearsal** · Git fetched `664a5a70fa278bb3f0516306ee7d1dda1ce3dbea`. The manifest matched. The isolated archive passed 1,492 tests with zero skips, zero failures and one existing Starlette TestClient deprecation warning in 342.03 seconds. The planner reported dry run complete without privileged operations.

The prior remote baseline had 1,456 passing tests. Added 34 experience cases and two release rotations. A preliminary archive exposed nine failures in local timer selection because the anomaly check consumed the cursor. The corrected pin materialises the locked rows once. All nine passed on rerun along with a synthetic backup and isolated restore. The experience demo passed all 34 cases on the corrected pin. Earlier demos passed 42, 28, 1, 1 and 2 cases respectively and the overlapping acceptance targets passed 70 and 183. These counts are subsets of the full suite.

Replayed the current migrations twice on each populated archived SQL baseline from Day 12.1, 13 and 13.1 in separate throwaway databases. Confirmed schema 20, legacy investment, unknown reservations, existing portfolio revisions where present and owner isolation. Managed rotations and rollback are fixture simulations. Development unit verification, Ruff lint and formatting, Bash syntax, ShellCheck and dependency checks passed. No production verification, paid evaluation, live personal integration or builder activation occurred.

Seven additional throwaway checks passed outside the tracked suite. They exercised clearing all four fields with stale write rejection, explicit overnight finish, acknowledgement without releasing six reservations, and weekly interruption evidence with a redacted Ledger projection. Bash syntax checks also passed on the handover command blocks.

## Limits and Day 14

- The live model, actual damaged records, operator settings, mobile display, host systemd, filesystem permissions, real integrations and actual installation remain unverified. The examples use test data. The new semantic fields require a provider that supports the existing strict structured response mechanism. No live wording or intent accuracy claim follows from a mock.
- Use exact recovery commands in local mode or after an outage. The older local start grammar and older decision formats remain compatible, including some “started working” phrases. AI First relies on a valid model decision for paraphrases. A wrong decision can still require manual recovery. The explicit commands and bound controls are the most dependable path. A direct cancellation of a recently selected timer can complete without another tap. The discard button asks for confirmation.
- Goal recognition uses an explicit number, a unique quoted substring or a recent target. It cannot resolve arbitrary paraphrases. Achievement dates start with this release. An old meeting or previously delivered prompt can still refer to earlier evidence. Review the current record before action. There is no general long-plan expansion interface.
- Friction is an attributed observation. Local views and receipts use short summaries, without a new generative writing call. Repeated topics may represent unrelated issues. Wider pattern analysis, harmonising historical friction corrections and measuring verified benefit across projects need additional work. Existing experiments and opportunity calculations remain separate. No direct external sharing of the new annotations is introduced.
- The budget collector observes local symptoms. It cannot prove a billing correction or reconstruct missing model history. Samples beyond 500 outstanding identities or incomplete routes need investigation. An acknowledgement remains attached to the open episode. Configuration changes alone cannot confirm resolution.
- Prioritise broader real-world language validation using newly approved sanitised examples, more precise attribution of denial causes, richer dated outcome history, and privacy-reviewed cross-project measurement. Keep external writes and autonomous engineering outside this pilot.
