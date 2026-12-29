QUICK START FOR STEPHEN
=======================

**Recommendation — keep this as a draft for review.** The first useful pilot is local budget reporting and project capture. Keep additional attention disabled until the project list, recovery procedure and existing permissions have been checked. Do not enable builder execution or scheduling. No deployment, merge, personal data inspection, paid evaluation or live integration test took place.

| Item | Verified reference |
|---|---|
| Remote main at branch selection | ad1166c70e981f8df0723224041bd5407df22aa7 |
| Actual base | feature/aurora-day-twelve at 73243a63397791903237e8f776edbbac7a2bc37f, directly following 2b853b9dfb7dd2e9de20c458fb99ef07b7b05916, 0.12.1 on schema 19 |
| Dependency | [PR #33](https://github.com/leasks/daily-habits/pull/33) was unmerged. [Draft PR #34](https://github.com/leasks/daily-habits/pull/34) targets that branch from feature/aurora-day-thirteen. Recheck ancestry and review the diff before retargeting after #33 lands. |
| Exact executable pin | 40b8f5cfa8e915264d44dc3aabfda9ab9bf4ff9e |
| Managed SHA-256 | 45a43ee03cb90207c0c76006910f6bb1bcbd969cfe94b9e9f1ee2fe51248ecdf · 164 files |
| Proposed installation | 0.13.0, schema 20, additive sql/migrations/020_portfolio.sql. No new production dependency, service, credential or listener. |

Read [pilot usage](docs/DAY_THIRTEEN.md), [AI costs](docs/AI_COSTS.md) and [device feasibility](docs/APPLE_ACTIONS.md). For the first trial send /budget, /labels and /bootstrap. The last command previews. Do not send apply until you have reviewed the exact name and repository. /bootstrap apply registers Aurora. /bootstrap apply backlog also inserts three optional proposals. The installer does neither.

## Implementation matrix

| Workstream | Delivery | Evidence and boundary |
|---|---|---|
| Budget reconciliation | Implemented and tested | 20 rejected requests at $0.001 each with $0.10 holds reproduced $2.00 accounted instead of $0.02 on the base. Known estimates now replace reservations. Synthetic concurrency, rollover, uncertain calls and actual classifier reservation checked. No live incident attribution or invoice validation. |
| Adviser grounding | Implemented with limitations | Existing record renderers, bounded repair, revised direct prompt and conservative period-label check. Six new negative and six positive examples, including both reported misses. Prose can still mislead or be falsely rejected. |
| Project register | Implemented with limitations | Adopt exact labels, create and select, alias, priority, outcome, milestone, blocker, review date, monthly minutes and latest activity references. No automatic knowledge merge, dependency graph, many-adviser assignment or scheduled resume. |
| Ideas and backlog | Implemented with limitations | Independent verifier, speculative offer, append, versioned edits, parking, single-project association, Incubator and one combined activity. Constrained initial AI estimates and local comparison. No cross-project merge, duplicate clustering or complete union of commitments, assignments and opportunities. Assessment is local after capture. No autonomous delivery. |
| Proactive Chief | Implemented with limitations | Existing queue, review dates, progress links, project and engineering candidates, optional personal prompts during work leave, shared limits and feedback. No adaptive frequency learning, full natural preference language or new recovery-aware training planner. |
| Engineering levels 1–5 | Implemented with limitations | Retained invalid outputs, timeouts and provider errors only. Single host collector, project-linked grouped incidents, low-confidence cause, draft criteria and conditional supervised investigation assignment. No automatic resolution. No general infrastructure collector, verification of remote source or execution. |
| Private Ledger | Implemented with limitations | Authenticated read-only Portfolio overview and System budget status. No raw ideas or email. No dedicated project drill-down or iPhone device test. |
| Mail intelligence | Implemented with limitations | Local latest notice per retained thread/sender/kind, tentative calendar comparison, volume report. No independent tracking state, time-window extraction, guaranteed cancellation handling, external model disclosure, reminder creation or mailbox change. |
| Coordinated advice | Deferred extension | Existing bounded council, independent authorisation and privacy projection preserved and regression tested. New portfolio and watchlist evidence is local pending explicit minimised grants. Mixed family requests may be minimised or blocked. |
| Board | Implemented with limitations | Local portfolio counts in existing board with pilot enabled. No generated portfolio ranking or automatic priorities. |
| Apple Reminders and calendar writes | Documentation only | Device permissions, duplicate prevention, read-back and offline proof proposed. No adapter or live proof. |
| Return on time | Implemented with limitations | Owner estimates over 13 weeks and manual investment. Existing opportunity measurements remain separate. No new verified savings total or cross-domain attribution. |
| Release engineering | Implemented and tested offline | Updated planner, restore allowlist, populated upgrades, replay, forced RLS, simulated rotation and rollback. Real Ubuntu maintenance remains unverified. |

## Ubuntu maintenance after separate approval

Use the ordinary source account in one Bash session. This path is for the managed Day 12.1 installation on schema 19. The synthetic suite covers older release paths, including 0.12.0 on 19 and additive upgrade from 18. Reconcile older installations against their own handovers first. Preserve the source venv, owner, host-specific grants and backups. Never run setup or bind again. Stop on any unexpected output. Check there is no pending builder activity, capture session, outstanding conversation approval or queued reply.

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
pin=40b8f5cfa8e915264d44dc3aabfda9ab9bf4ff9e
base=73243a63397791903237e8f776edbbac7a2bc37f
test -z "$(git status --porcelain)" &&
git fetch --no-tags origin feature/aurora-day-thirteen &&
git merge-base --is-ancestor "$pin" FETCH_HEAD &&
git merge-base --is-ancestor "$base" "$pin" &&
git diff "$base" "$pin"
~~~

After reviewing the diff, rehearse the pin. The demo uses disposable PostgreSQL and mocked HTTP. Ensure the source venv has the development dependencies including requirements-mailopoly.txt for complete test coverage. No application dependency upgrade is required.

~~~bash
git switch --detach "$pin" && test "$(git rev-parse HEAD)" = "$pin" &&
.venv/bin/python -m pip check && make lint && scripts/verify_units.sh &&
make day13-demo && make upgrade-plan TARGET="$pin" && make health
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

Require PASS. Only after approval, review the target again and respond to the TEST and 40b8f5cfa8e9 prompts.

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

## Pilot settings and acceptance

Keep actual configured models, overrides, pricing, voice, REQUEST_RESERVE, daily, monthly, conversation and proactive limits. The reported values are historical. Check the saved Telegram /ai mode separately from /mode response style and /proactive notification preference. /ai first enables eligible paid interpretation. /ai local keeps local controls. Do not expand data grants. Never post environment contents.

* Start with PORTFOLIO_ATTENTION=false and PERSONAL_HOLIDAY_PROMPTS=false. DISCRETIONARY_LIMIT defaults to 2 and INCIDENT_THRESHOLD to 5. Keep PROACTIVE_COOLDOWN_MINUTES at least 180. No extra timer. After a private review, enable portfolio attention with /proactive briefings_only first, then try /proactive proactive. Personal prompts during work-only leave require the second opt-in. /proactive off disables discretionary checks. It does not cancel explicit reminders or disable the separate local incident collector. Restart aurora.service after deliberate environment changes and repeat health checks.
* Ask “How much of my budget is reserved?” or “Why are my AI requests being blocked?” The four specified questions and /budget are local. Other wording may need classification. Unknown costs retain their reservation. Use /pending to review local recovery. A retry can incur new usage. An authority or repair request needs its own headroom.
* After authorised bootstrap try “I've had an idea for Aurora. Identify annual subscriptions.” Then “Also calculate annual expenditure.” and “Assess that idea.” Check /ideas, /idea ID and /portfolio Aurora. Verify one record, no task and no execution. Use /estimate to supply effort, recurrence and risk before relying on /compareideas. Check the exact name and recorded minutes after a combined log.
* Try “I've been thinking about creating a service for small businesses.” If offered, say “Just capture that for now.” Check /incubator. Use /idea TEXT for recovery if the classifier did not offer capture. Verify before repeating.
* Review /attention and /incidents. Use /brief ID vREV for proposed scope. /draftincident ID vREV is a separate deliberate draft request only. Leave BUILDER_EXECUTION_ENABLED, BUILDER_SCHEDULED_ENABLED and BUILDER_ALLOW_API_FALLBACK false. No new Codex credentials, runtime fallback or scheduling. Check /watchlist and /mailvolume only against the existing verified selection. Source notices are untrusted.
* Optional future evaluation is separate from installation. Use installed ai-evaluation-preview CASE=day121 to review the existing synthetic suite. This does not evaluate all Day 13 intents. Keep EVALUATION_MAX_USD=0 unless deliberately authorising a priced run. Verify upper-bound rates, remaining allowances and previewed ceiling against a personal cap. Only then use installed ai-evaluation CASE=day121 and the explicit payment confirmation. Restore the cap to zero immediately and verify. No such paid run was performed.

## Recovery

Drain replies and stop ongoing approvals. Check version and health before rollback in case automatic recovery already ran. Keep the same pinned 0.13.0 source driver for health and rollback on schema 20. For a later window repeat the preflight and backup with a fresh directory. Never overwrite the saved unit state while paused.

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

Rollback restores managed files. Schema 20 and records remain. Earlier code cannot manage portfolio records, may charge failed validations at the old rate and may misunderstand new conversation turns. Discard stale approvals, check saved preferences and keep the builder stopped. Preserve the backup, failed snapshot and logs if recovery fails. Verify in isolation before any separate database recovery decision.

## Verification and review

* The isolated, unmodified 73243a6 archive passed 1,377 tests. The first in-place attempt encountered missing optional MCP tests and migration fixture drift during edits. The clean rerun used the pinned optional dependency in the development venv.
* The remote planner fetched the full executable pin above, checked the managed archive and completed its dry run. **1,412 passed, zero skipped, one Starlette test-client deprecation warning in 288.07 seconds** on disposable PostgreSQL 16.2. A second digest calculation over the archive's managed file hashes matched the 164-file fingerprint. No privileged installation ran.
* make lint passed Ruff, formatting, bash syntax and ShellCheck. pip check and scripts/verify_units.sh passed. Unit verification used the development user-mode checker. Host installation, optional service rotation and rollback were simulated. Synthetic custom dump, isolated restore and data transfer rehearsal included three bootstrap ideas. Populated migration and replay, prior release tests including 0.12.1 with and without Ledger, owner isolation, worker replay and provider mocks are part of the full run.
* make day13-demo passed 28 cases including both historical misses, combined activity, unassigned capture, independent refusal, scoped edits, budget concurrency, personal holiday eligibility, grouped failures, supervised drafts, email replay, possible match and Ledger escaping. make day13-acceptance passed 141. make day12-acceptance passed 70. make reliability-acceptance passed 65. make reliability-demo and make conversational-chief-demo passed one each. make chief-of-staff-week-demo passed two. Counts overlap. The free and live evaluation commands are distinct. No paid evaluation was used.
* Separate temporary PostgreSQL review exercised timeout detection, a clean window, owner resolution, reopening under the same ID and rejection of another owner's incident insert. It passed separately from the pinned suite. The production diff review here was a second pass by the implementing agent. No independent human sign-off is implied. Review fixes included Ledger command-line definition order, stale undelivered references, explicit holiday gating and repository matching.
* Treat A and C as partial. A supports capture, extension, initial hypothesis, local assessment and a single linked backlog entry. It does not run a fresh Engineering Manager analysis of prior idea text. C compares estimated items, without an all-project optimisation. D and E cover due goals, potential windows, cooldown and holiday controls. F and G are tentative watch projections. H exercises grouped invalid responses and a draft against a synthetic policy. I and J cover accounting and mixed capture. K retains existing limited family projection and council coverage. The complete family/fitness/project conversation is unverified. L is sampled across new tests and earlier suites. No claim of exhaustive language, replay or security coverage.

## Day 14 priorities

1. With separate consent, evaluate real classifier and verifier disagreements using a small capped synthetic run first. Review false acceptance and false rejection together. Keep diagnostics and invoice reconciliation distinct.
2. Add explicit owner-controlled context grants for assessment and council. Extend linking to commitments and opportunities, deduplicate ideas through reversible proposals and validate measured benefit with a baseline.
3. Trial priority feedback and recovery-aware suggestions. Add collectors only with narrowly defined aggregate inputs. Require service-specific recovery evidence and verify source identity before extending to other applications.
4. Verify cancellation, supersession, mailbox permission changes and stable IDs before persistent watch actions. Test Apple drafts against fake stores, then use a separately approved iPhone proof. Keep live writes and scheduled development off.
