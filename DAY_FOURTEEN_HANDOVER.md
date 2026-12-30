QUICK START FOR STEPHEN
=======================

**0.14.0 is a draft for supervised evaluation.** Keep legacy interpretation during installation. Run the offline demo first. Use a small, separately approved synthetic trial before trusting model selection on real updates. No production changes have been made.

| Item | Reviewed value |
|---|---|
| Executable commit | `3716d0293141063f48c6fa3bf8548e3c5f6e133f` |
| Remote | [feature/aurora-day-fourteen](https://github.com/leasks/daily-habits/tree/feature/aurora-day-fourteen) · [draft PR #35](https://github.com/leasks/daily-habits/pull/35) |
| Base | [Open #34](https://github.com/leasks/daily-habits/pull/34) · feature/aurora-day-thirteen · `7fd403cfc82551e6a2f0e4fcab4fa8abfdb03631` |
| Prior executable | `9c6c46345a562a63dcadad77b322baedca0d83c5` · 0.13.3 · schema 20 |
| Remote baseline | Main `ad1166c70e981f8df0723224041bd5407df22aa7` had merged #31. Day 12 #33 and Day 13 #34 remained open. |
| Day 14 manifest | 171 managed files · `21e9e9829bcfd53c2f55613e37efa7020f9119359017207729a4811ff6d4b735` · [file digests](docs/0.14.0-managed.sha256) |
| Upgrade | Managed Day 13.3 on schema 20, PostgreSQL 14 or later. No migration, new dependency or service. Documentation commits are outside the executable pin. |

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

Require a clean leasks/daily-habits checkout, the expected managed 0.13.3 installation, schema 20 and a healthy worker. Verify local unit customisations separately. The development venv needs the pinned optional Mailopoly SDK for full offline coverage.

~~~bash
pin=3716d0293141063f48c6fa3bf8548e3c5f6e133f
base=9c6c46345a562a63dcadad77b322baedca0d83c5
test -z "$(git status --porcelain)" &&
git fetch --no-tags origin feature/aurora-day-fourteen &&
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
make dispatcher-demo && make cos-experience-demo &&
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

The driver prompts for TEST and then the reviewed commit prefix `3716d0293141`. Verify both before continuing.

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

Check polling, /version, /ai, /budget, /status, /calendarstatus, /emailstatus, Ledger refresh and the private Portfolio and Time views. Verify the previous unit states and schema 20. Leave builder services idle. If any check fails, investigate before enabling the pilot.

## Pilot controls

Use `sudoedit /etc/aurora/aurora.env` after verifying the unchanged configuration. Suggested opt-in settings follow.

~~~text
COS_DISPATCH_MODE=tools
COS_PROJECT_LABELS=
COS_ACKNOWLEDGEMENT_MODE=local
~~~

The second line permits only labels already mentioned in the screened message. To approve the public label Aurora for other turns too, set COS_PROJECT_LABELS=Aurora. Do not add confidential names. Keep existing keys, voice choice, models, model prices, reservations, UTC spending limits, adviser settings, family and work restrictions, polling, Ledger and mailbox settings. Leave builder execution and scheduling false. Leave Codex authentication and API fallback unchanged. No acknowledgement charge is needed for tool receipts.

Restart with `sudo systemctl restart aurora.service` and check `installed polling-status`. Use /ai to verify mode. If already authorised and intended, /ai first selects AI First. /ai local retains offline text controls. Transcription has separate permission. See [dispatcher policy](docs/AI_DISPATCHER.md).

### Optional synthetic trial

Run `installed dispatcher-eval-plan GROUP=owner-regressions SAMPLE=3`. Check the declared maximum and configured prices. The default EVALUATION_MAX_USD=0 prevents expenditure. Only after deciding a separate trial ceiling, set that temporary limit, repeat the plan, then use `installed dispatcher-eval GROUP=owner-regressions SAMPLE=3` and enter the displayed approval phrase if acceptable. Reset the cap to zero afterwards. No automatic trial, production history or business execution. See [scoring, costs and larger samples](docs/CONVERSATIONAL_EVALUATION.md).

### Initial Telegram checks

Use real writes only when actually intended. Check /why immediately after each turn.

1. Try “What’s outstanding today?” Check coverage against the diary and commitments.
2. After a protected question, try “What’s outstanding today?” and inspect /context. Use /new for a clean break.
3. When appropriate, try “Been preparing dinner for twenty minutes.” Check /today and /timer for exactly one duration and no new timer.
4. If Aurora is registered, try “Add an idea for project Aurora to improve voice recognition.” Check /backlog and /incubator.
5. Ask “Can Engineering assess that idea?” Verify the restriction or approval options before sharing. Look for the actual specialist attribution. No job should exist.
6. Try a speculative idea and reply “Just capture that” only if the Incubator is wanted. Confirm the single result.

For an unresolved target use /portfolio NAME, /idea ID or /goals. Review /timer before retrying. A delivered error does not establish execution. Check /why, /budget, `installed dispatcher-report` and `installed ai-errors ROLE=semantic`. A financial hold can outlast a timeout. Do not raise limits or resend a successful part of a combined request.

## Rollback

For immediate interpretation rollback set COS_DISPATCH_MODE=legacy, restart aurora.service and check /ai. This retains records and uses the existing AI processing preference. Revoke pilot grants with /idearevoke ID as needed.

For code rollback drain replies, finish pending approvals, preserve the backup and optional unit state, and keep the builder stopped. Use the same pinned 0.14.0 driver on schema 20. For a later maintenance window repeat the preflight and backup using a fresh directory. Check version and health in case automatic rollback already ran.

~~~bash
prior=$(sudo cat /opt/aurora-releases/previous)
if [[ "$prior" =~ ^[0-9]+T[0-9]+Z-previous$ ]]; then
  sudo cat "/opt/aurora-releases/$prior/DEPLOYED"
fi
~~~

Confirm the prior snapshot is the intended 0.13.3 installation. Only after approval, type ROLLBACK when requested.

~~~bash
test "$(git rev-parse HEAD)" = "$pin" && units pause && make rollback &&
make version && make health && installed polling-status && units ledger
~~~

Code rollback preserves the database. It does not reverse owner writes. Use [backup and recovery](docs/BACKUP_AND_RECOVERY.md) for a separately reviewed disaster recovery exercise.

## Operation coverage

The [full 104-operation matrix](docs/CAPABILITY_REGISTRY.md#day-14-tools-coverage-matrix) lists each registration, its closest local control, availability, permission, adapter and test level. The same document inventories explicit controls and operator boundaries. The default synthetic catalogue offers 101 operations. Three mail views require configured mailboxes. Registration permits a request to be considered. It grants no permission to execute or disclose.

| Existing control | Model choice | Natural access and permission | Execution | Tests |
|---|---|---|---|---|
| /log | log_activity | Screened owner evidence | semantic.records and semantic_dispatch.save | test_corpus_elapsed, test_multi |
| /timer, /stop | timer, start_timer, finish variants | Owner timer and checked quantity | semantic_dispatch.execute and owner_controls.timers | test_elapsed, test_corpus_reads |
| /completegoal | achieve_goal | Unique named or displayed goal, independent authorisation | chief.write and owner_controls.goal | test_goal |
| /commitments | commitments, waiting_commitments | Local owner records | tools.read or promises.respond | test_corpus_reads |
| /project, /portfolio | create_project, select_project | Verified change or local view | portfolio.apply or project_detail | test_current_project, existing portfolio suite |
| /idea | capture_idea | Verified target or delivered acceptance | portfolio.apply, capture and dispatch.confirm | test_ideas, test_reply |
| /assessment | assess_idea | Specialist request with separate grants | idea_review.read, accept and adviser_ai | test_assessment, test_unapproved_specialist |
| /attention and agenda | outstanding | Local owner views | chief.agenda, portfolio.projects and attention.candidates | test_protected, test_repair_and_report |
| /new, /context | Explicit only | Authenticated local controls | activities.handle and memory.recent | test_protected, code review |
| /commission, builder operations | No execution tool | Existing approval controls only | Unchanged local boundary | Existing builder tests |

## Reported failures and regression evidence

All unqualified test names below refer to tests/test_dispatch.py.

| Owner experience | Change | Evidence |
|---|---|---|
| “Add an idea for project Aurora” landed in the Incubator | Approved or mentioned labels, local lookup, reject missing or competing names before capture | test_ideas, test_missing, test_ambiguous_project, test_stale_resource |
| “Add this to Aurora” lost the subject | Bind the original proposal and verify the new project | test_reply, test_current_project |
| “Just capture that” failed authority | Consume the delivered offer once, without another model decision | test_offer, test_reply, test_ambiguous_confirm |
| An advice request became a commitment | Separate specialist choices, independent verifier for task proposals | test_assessment, existing Day 12 authority tests |
| A goal achievement started a timer | Unique goal and revision check, separate timing evidence | test_goal |
| “Been preparing the dinner for 20 minutes” failed completion checks | Allow evidenced ongoing elapsed effort, keep a single backdated running row only for explicit timing | test_elapsed, test_corpus_elapsed |
| Protected prior work or mail blocked a standalone question | Screen a limited independent message with no earlier subject, keep ambiguous replies local | test_protected, test_corpus |
| Engineering returned a low-confidence local review | Surface disabled gate or obtain approval and resume the requested specialist | test_assessment, test_unapproved_specialist |
| Several requests lost one operation | Bounded pairs, whole-quantity validation, checked source link and partial receipts | test_multi, test_goal, test_partial, test_repair_and_report |
| Failure created a pending observation for a question | Separate clarification and privacy response path | test_protected, test_unrequested |
| Technical or invented success wording | Verbatim activity label, application-supplied quantities and constrained openings | test_elapsed, test_corpus_elapsed |

## Verification record

**Final remote rehearsal passed.** The clean detached Day 14 driver fetched and archived `3716d0293141063f48c6fa3bf8548e3c5f6e133f`. The pinned upgrade plan passed pip check and **1,651 tests, 0 failures, 0 skips** in 387.64 seconds. One existing Starlette test-client deprecation warning remains. The managed digest matched before and after testing. The planner finished with “Dry run complete” without sudo or service changes. Disposable database coverage includes backup, isolated restore, migration, owner isolation, concurrency, replay, voice recovery and release rotation from 0.13.3 and back. Host health remains an installation check.

- Baseline archive from 7fd403c with the pinned optional SDK installed passed 1,537 tests, zero skips. An earlier run in the changing development tree failed its anti-change copy guard and skipped 23 optional tests. The clean archive supersedes it.
- The first remote candidate 1b7f38e passed 1,649 tests. Review then improved ambiguous name rejection, independent partial capture and activity wording. Use only the newer pin above.
- `make dispatcher-demo` passed 38 tests with 74 deselected. The demo uses synthetic Telegram input and real disposable PostgreSQL tables. Its mocked selections test execution. The [evaluation guide](docs/CONVERSATIONAL_EVALUATION.md) distinguishes the 253-message corpus, mocked worker cases, measured local overhead and unmeasured live accuracy.
- Additional development checks outside the release test count validated the generated JSON schema, matched the 101 enabled names in 21 parameter groups and exercised all 36 enabled parameter-free fixed views. Another three isolated checks simulated a restart after paid-selection caching using mocked HTTP, malformed optional wording, wrong-message and repeated callback attempts, and refusal before transmission at zero daily budget. The restart produced one log from one mocked call. Two more checks used simultaneous owner transactions for the same update and /context between an offer and acceptance. Concurrent handlers returned the same receipt with one activity, one turn and one usage row. Inspecting context preserved the proposal and /new left the saved idea intact.
- The offline plan across all 253 cases handled 20 locally and matched all 20 expected local outcomes. The other 233 would require model selection. None was sent. The development preview was unpriced with a zero trial cap.
- Ruff, formatting, Bash syntax, ShellCheck, pip check, the development systemd verification script and the managed digest check passed. Existing offline demos were run, including the Day 13 series. The synthetic Ledger demo was stopped after startup. Native host units, mobile rendering and live credentials were not checked.
- Review followed the outbound payload through strict validation, local resource lookup, the independent effect check, transaction commit and outbox. Corrections included the shared Incubator fallback, preserving original /context bindings, separate non-mail waiting commitments, approval resumption, repair scope and partial writes. This was self-review, with no external reviewer.

## Remaining limits and readiness

This is an opt-in pilot. The live model may omit a request, choose a wrong tool or return an unsupported combination. The strict provider schema has been checked locally only. Some controls, including destructive changes, explicit approval and account management, remain manual. Project labels are bounded. Most non-project references use counts, displayed positions or locally checked excerpts. Private text is never needed to discover a tool. Local privacy screening can reject a genuine change of topic. Use /new if needed. The standalone exception does not cover arbitrary speech. Generic factual retrieval is assembled locally, with existing authorised synthesis only on supported specialist and planning paths. The report cannot infer true correctness or complete downstream spending from an execution label.

No paid model trial, server access, live Telegram delivery, real calendar or mailbox operation, builder run, deployment or merge occurred. Before broad use, verify provider schema support, the owner’s model, privacy decisions, actual billing and latency, approval expiry, production service recovery and the pilot thresholds in the evaluation guide.
