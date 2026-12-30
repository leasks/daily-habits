QUICK START FOR STEPHEN
=======================

**Keep PR #34 in draft.** The recommended next step is a supervised pilot after code review, a matching server preflight and successful isolated restore. Start with project capture and local assessment. Keep new sharing and interruptions off until you have checked the receipts. No merge, deployment, paid evaluation, live integration, production data access, permission change or builder activation occurred during this work.

| Release item | Reference |
|---|---|
| Existing branch and PR | [feature/aurora-day-thirteen · #34](https://github.com/leasks/daily-habits/pull/34) |
| Starting point | 0.13.0, schema 20, executable 40b8f5cfa8e915264d44dc3aabfda9ab9bf4ff9e followed by documentation 6394ea57e7fac49100d9641edbb4cdaf700327f1 |
| Dependency | [#33](https://github.com/leasks/daily-habits/pull/33) remains open and unmerged. Keep the base feature/aurora-day-twelve at 73243a63397791903237e8f776edbbac7a2bc37f. Remote main was ad1166c70e981f8df0723224041bd5407df22aa7. Recheck ancestry and the complete diff before any retargeting. |
| Reviewed executable | **e34a1538a1c9e69a1480e8ca407a10902b190db1** · 0.13.1 |
| Managed SHA-256 | **91a7aff6f77c8f7ec2b14ebc461dc0cd2ebc5f124584bac623c265cc530702bb** · 165 files |
| Database | Schema 20 unchanged. The Day 12.1 path applies the existing additive 020_portfolio.sql. The Day 13 path replays migration checks. No new production dependency, listener, service or credential. |

For a synthetic preview run `make day131-demo` in a prepared checkout. After a separately approved installation check /version, /budget, /labels and /bootstrap. The last command is a preview. Reopen old contextual selections after upgrading. Check [the portfolio guide](docs/DAY_THIRTEEN.md) and [specialist disclosure](docs/ADVISER_TOOLS.md) before granting access.

## Findings and disposition

The original worker run against 6394ea5 failed four of five initial cases. Garden time and a run were attributed to Aurora, an unrelated idea received an activity link, and an Aurora extension wrote to the displayed Garden idea. Assertions inspect the persisted rows after duplicate Telegram ingestion.

| Finding | Before | 0.13.1 outcome |
|---|---|---|
| Cross-project attribution | A capture operation could supply the activity project first | Implemented and tested. Each activity resolves its configured identity or own verbatim quote. A conflict leaves the activity unassigned with a clarification. The idea resolves independently. |
| Shared and unrelated activities | Co-occurrence could attach an unrelated activity | Implemented and tested. Matching registered projects and a verified origin proposal are required. A narrow older packet conversion can propose a link to the independent verifier. No historical backfill. |
| Partial success and retry | A receipt could obscure the destination | Implemented and tested. Receipts show project destinations. Declined capture preserves the valid log. Duplicate updates and retry after timeout preserve one activity. |
| Contextual target mismatch | A previous idea could bypass an explicit conflicting project | Implemented and tested. Context checks owner visibility, delivery, expiry, subject, idea and project revisions, explicit project, ID and phrase. A different existing project cannot be silently replaced. |
| Similar names | No conversational disambiguation for existing ideas | Implemented with limits. Open a unique phrase from the original or an I-number. Choose among the first three matches by ordinal or button. For a refused edit, reopen and restate it. |
| Specialist assessment | Local classifier hypothesis or generic advice | Implemented and tested with mocked HTTP. The configured adviser receives one approved idea, uses the direct contract and bounded repair. /assessment stays local. No proof of live model quality. |
| Permission and retention | No separate idea grant or versioned specialist proposal | Implemented and tested. Operator gate plus role-specific revision grant, withdrawal checks during inference and before delivery, /why accounting, explicit /keepassessment, visible stale proposals. |
| Development brief | Incident drafts only | Implemented with limits. A specialist can generate a proposed idea brief for private review. No idea-to-assignment conversion. The supervised incident draft path remains separate. |
| Project editing | Most metadata changes required commands | Implemented. Open the project, then set outcome, milestone, blocker, numeric priority or review date. The original independent authorisation check is mandatory. |
| Backlog editing and arithmetic | Owner estimates and most stages required commands | Implemented and tested. Quoted quantities and terms, supported stages, dated parking and appended corrections. Re-price a stale estimate. No verified savings or completion inferred. |
| Comparison | Recent 25 and incomparable effort values | Implemented with limits. Filter before limiting, show eligible count, keep unknown net unpriced, separate owner-estimated effort thresholds from AI scope. Delegation and owner routing are proxies for review. |
| Incident monitoring | Collection depended on attention | Implemented. Independent local jobs flag, on-demand /incidents, repeated budget-block and aged-hold signals. No new privileged telemetry. |
| Recovery | Success elsewhere could suggest recovery | Implemented with limits. Require clean matching role/model evidence and owner resolution. Prior linked assignment IDs remain available on reopening. Legacy unscoped and financial signals lack a safe recovery test and stay open. |
| Proactive recommendations | Mainly due personal goals | Implemented locally. Contextual goal prompts, opt-in project blockers and open incident prompts, no new periodic inference. Keep work exclusions, full quiet mode, delivery recheck and shared limits. |
| Feedback | Primarily buttons | Implemented for a recent single delivered discretionary prompt. Short replies can snooze, dismiss, mute a project or explain the suggestion. No activity or task completion. |
| Board | Counts alone | Implemented locally. At most one additional discussion question about an incident, blocked or due project, or candidate idea. Acceptance and the maximum priority count stay unchanged. Broader AI portfolio comparison is deferred pending its own consent design. |
| External integrations | Existing read-only boundaries | Preserved. No new email, calendar, Apple Reminder, Strava or builder authority. Dedicated external work is deferred to Day 14. |

## Ubuntu maintenance after separate approval

Use the ordinary source account in one Bash session. Read the whole section before starting. Run one block at a time and verify every result. PostgreSQL 14 or later is required. Use this path for managed Day 12.1 on 19 or Day 13 on 20. The synthetic suite covers older release paths, including 0.12.0 on 19 and additive upgrade from 18. Reconcile older installations against their own handovers first. Preserve the source venv, owner, host-specific grants and backups. Never run setup or bind again. Stop on any unexpected output. Check there is no pending builder activity, capture session, outstanding conversation approval or queued reply.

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
pin=e34a1538a1c9e69a1480e8ca407a10902b190db1
base=73243a63397791903237e8f776edbbac7a2bc37f
# For a managed Day 13 installation use the following base instead.
# base=6394ea57e7fac49100d9641edbb4cdaf700327f1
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
make day131-demo && make upgrade-plan TARGET="$pin" && make health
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

Require PASS. The optional unit snapshot expires after 24 hours. Pause stops previously active Ledger and builder sockets without changing enablement. Only after approval, review the target again and respond to the TEST and e34a1538a1c9 prompts.

~~~bash
test "$(git rev-parse HEAD)" = "$pin" && test -z "$(git status --porcelain)" &&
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
| DISCRETIONARY_LIMIT and PROACTIVE_COOLDOWN_MINUTES | Keep 2 per local day and 180 minutes, subject to the existing shared notification limit. The new prompts use local data. No extra AI call on the 15-minute tick. |
| INCIDENT_THRESHOLD | Existing 5, permitted 3–1000. A 24-hour signal is evidence for investigation. It does not diagnose a cause. |
| Financial controls | Preserve prices, models, role overrides, API access, daily and monthly limits, conversation and proactive caps, voice limits and reserve. Use /budget for UTC reconciliation and /why after a request. Unpriced exposure stays reserved. |

**Optional project setup.** Compare /labels and /portfolio with the /bootstrap preview. /bootstrap apply adopts the exact legacy Aurora label or creates the project with leasks/daily-habits metadata. /bootstrap apply backlog also inserts three optional proposals once per retained source key. Review an existing association before changing it. Nothing runs on installation. A repository name cannot prove access.

**Specialist permission.** In addition to IDEA_ADVICE_ENABLED, review ADVISER_AI_ENABLED, ADVISER_CONTEXT_MODE=approved_personal, ADVISER_QUESTION_CONTEXT=screened_personal, effective AI First, configured prices, model access and enabled roles. Engineering requires PROFESSIONAL_QUESTIONS=true. These settings affect other adviser paths too. Do not expand existing permissions just to try the demo.

Inspect /ideashare 1. After reviewing the exact item, an example approval is /ideashare 1 v3 engineering. Substitute the displayed ID and revision. Strategy, fitness and learning are also available. One grant covers repeated requests for that version and role until revoked or invalidated. Only project name, original and up to four additions or corrections are eligible, with a 2,000-character serialised evidence limit and a screened current question up to 600 characters. Screening has limits. Never approve sensitive material. No historical project notes, mailbox, related backlog, profile or repository contents are included. Current messages remain subject to normal classification and separate voice permissions.

Use /idearevoke 1 to stop sharing. Changes to the idea or project invalidate the grant. With insufficient permission the app can show a local review. A failed inference can incur cost. Check /why for role, scope, attempts and cost. A repair is bounded to one extra attempt. Only /keepassessment immediately after a delivered proposal retains it in idea history. /assessments 1 shows the latest three, including stale versions. Retention leaves the owner estimate and stage untouched. Revocation cannot recall transmitted data. Backups and Telegram history have separate lifetimes.

**Engineering.** The collector requires an active Aurora project with the exact repository association. It monitors retained AI failures, budget denials and unfinished unpriced holds over one hour old. It reads at most 64 role/model groups per failure type. A matching 24-hour window clear of that symptom needs at least the threshold of validated calls spanning one hour before /resolveincident ID vREV is available. An unrelated success or budget reset cannot resolve an incident. Review /incidents, then /brief ID vREV. Only the existing policy-checked /draftincident ID vREV path can create an investigation assignment, still a draft. Keep the separately supervised ChatGPT CLI, execution off, scheduling off and API fallback off. Do not restart paused builder sockets during this pilot.

## Telegram acceptance and offline transcripts

Use the offline demo first. These excerpts come from separate synthetic fixtures in `make day131-demo`. Tests use the real worker or local job handlers, disposable PostgreSQL and mocked HTTP and Telegram. Numbering resets between cases. These are example classifications and responses, with no claim about live model quality.

~~~text
Owner  I spent 30 minutes on Garden and had an idea for Aurora to detect subscription renewals.
Bot    Logged #1 · Software development · 30 minutes · project Garden · engineering · duration
       Captured I1 v1 · Aurora · captured
       detect subscription renewals
DB     Garden 30 minutes, Aurora idea, no activity link

Owner  I ran for 30 minutes and had an idea for Aurora to detect subscription renewals.
Bot    Logged #1 · Health and energy · 30 minutes · run · fitness · duration
       Captured I1 v1 · Aurora · captured
       detect subscription renewals
DB     No activity project, Aurora idea, no activity link

Owner  Ask the Engineering Manager to assess that idea.
Bot    I1 v3 · Engineering Manager · AI assessment · estimate
       Start with a read-only prototype using synthetic renewal notices. Test duplicate detection and missing dates before estimating savings.
       /keepassessment to retain. No assignment created.
DB     One approved idea with an annual-totals addition, no commitment or engineering job

Owner  I think that would take an hour to implement and save me about 20 minutes a week. It's low risk and should be suitable for Codex.
Bot    I1 v2 · Incubator · assessed
       Develop a prototype
       Estimate · Owner estimate · 60 min effort, 20 min returned weekly · net 200 min over 13 weeks (1 once, 13 weekly or 3 monthly returns) · low risk · codex. No verified savings.

Board  P1 · investment unknown. Should we clear the blocker or pause?
Bot    Coming up
       A1 · Blocker recorded · Project P1 → Decide whether to unblock or pause · /portfolio
Owner  Already done.
Bot    Feedback recorded. Suggestion dismissed. No activity or completion recorded.
~~~

For a later authorised owner trial, use a disposable project or genuine records you intend to keep. Plain English in AI First can spend money and authorised edits persist.

1. “Open Aurora.” Then “Make subscription monitoring the next Aurora milestone.” Verify /portfolio Aurora. “Set the Aurora project review for next Sunday.” Check the date.
2. “Show me the renewal idea.” Choose a displayed item. If Garden is selected, “Extend the Aurora idea to include monthly expenditure” must never update Garden. Select the right item and retry the addition. If only the activity succeeded, repeat only the idea.
3. “Mark that idea as ready for development.” Then “Park it until March.” Verify the review date. “Which Aurora items could I complete in an hour?” Only numerical owner effort can satisfy an exact time limit. Try “Which items are suitable for Codex?” No commissioning follows.
4. With appropriate consent ask for an assessment, then “Prepare a development brief for that.” Read it as a proposal. No inspection or execution is implied. Reopen the item after revoking access and check for a local-only response.
5. “Which incidents are recurring?” With a single displayed issue, “Prepare an investigation brief for that issue.” Otherwise use /brief ID vREV. The two brief types have different evidence.
6. For a recent single discretionary prompt, try “Why did you suggest this?”, “Later”, “Remind me tomorrow”, “Don't suggest that again this week” or “Stop interrupting me about this project”. Snoozing changes eligibility. It does not guarantee delivery. Use /unmuteproject 1 to clear a project mute.

## Recovery

Use /idearevoke ID for each pilot grant before rollback. Drain replies, finish or abandon pending approvals, and keep the builder stopped. Check version and health before rollback in case automatic recovery already ran. Keep the same pinned 0.13.1 source driver for health and rollback on schema 20. For a later window repeat the preflight and backup with a fresh directory. Never overwrite the saved unit state while paused.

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

## Verification and review

Run at the executable pin, with the optional Mailopoly test requirements installed. The final command fetches the pin from origin, archives it, runs dependency checks and the full suite against a private temporary database, and rechecks the managed fingerprint. It requires a clean source checkout. The other checks below use local tools and synthetic data.

~~~bash
.venv/bin/python -m pip check
make lint
scripts/verify_units.sh
make day131-demo day131-acceptance
make day13-demo day13-acceptance
make day12-acceptance reliability-acceptance reliability-demo
make conversational-chief-demo chief-of-staff-week-demo
make upgrade-plan TARGET=e34a1538a1c9e69a1480e8ca407a10902b190db1
~~~

| Check | Observed result |
|---|---|
| Starting 6394ea5 archived suite | 1,412 passed, zero skipped. One Starlette TestClient deprecation warning. |
| Final remote planner | 1,456 passed, zero skipped in 404.49 seconds. Same Starlette warning. Dry run complete, fingerprint matched after the tests. |
| Day 13.1 demo and acceptance | 42 and 183 passed |
| Day 13 demo and acceptance | 28 and 141 passed |
| Day 12 acceptance and reliability acceptance | 70 and 65 passed |
| Reliability, conversational Chief and weekly demonstrations | 1, 1 and 2 passed |
| Code quality | Ruff lint and format, Bash syntax, ShellCheck, pip check and development systemd verification passed. Development verification substitutes temporary paths and omits DynamicUser for the user manager. Real unit startup remains unverified. |
| Database and release | Suite covers populated 19, repeated migrations, synthetic backup and isolated restore, read-only Ledger, owner isolation, mocked managed rotation including the 0.13.0 starting marker, and rollback checks. No live installation or service rotation. |
| Additional isolated review | Two throwaway migration checks using actual SQL archived at 73243a6 and 6394ea5 passed. Both retained populated historical time and unknown holds through two replays. Schema 20 also retained project and idea revisions, notes and incident counts, hidden from a second owner. Four additional checks passed for blocked adviser spending, role withdrawal, incident holiday suppression and stale selection button replay. |

The base, conversation and passive capture demos also completed. The existing synthetic Ledger demo briefly served on loopback and was stopped. No new endpoint was installed.

Counts overlap. The archive suite is the release total. Additional isolated checks were run separately in development. A separate review pass checked the production diff, owner guards, provider boundaries, grant reuse, notification scheduling, replay, estimate arithmetic and release packaging. It found an implicit same-project origin when a relationship was omitted and a substring time-filter risk. The final pin requires an explicit relationship proposal at verification and whole duration evidence. Three regression cases cover the changes. There was no external reviewer sign-off.

## Remaining limits and Day 14

* Verify the model’s ability to choose the new operations with separately authorised, capped synthetic evaluation. No paid model was used here. Semantic interpretation and the independent verifier can both err. Read receipts. Register aliases carefully. Historical mistakes require owner reconciliation.
* A grant covers one idea and role. The broader adviser configuration can affect other conversations. Long, restricted or unsupported requests may stay local. Advisers cannot inspect source or mail for this assessment. The brief is a separate request about the approved idea. It does not reuse previous adviser prose. Retained proposals are absent from general chat and board packets.
* The shortlist uses evidence and simple filters. An owner time estimate is a hypothesis. Real return needs a baseline, owner investment and measured benefit. Add measured outcomes, explicit decision flags, richer comparison and a separate board consent model later.
* The local portfolio question considers at most 30 listed projects. Role visibility filters the question. The summary counts can cover a wider set. New prompt wording is deterministic. Feedback replies recognise a small exact set. A snooze is conditional and a parked date is recorded without guaranteed resurfacing. Review these behaviours on a quiet pilot before widening them.
* The collector lacks reliable host, polling, mailbox, backup and calendar health signals. Aged holds and budget blocks need manual investigation. The Ledger’s generic incident count can include signals that are not proven provider failures. Design evidence-based resolution for legacy and financial incidents and separately verified local telemetry next.
* Preserve the current read-only Mailopoly, Ledger and calendar boundaries. External Apple Reminders, mailbox housekeeping writes, calendar changes and automatic engineering execution remain outside this release.
