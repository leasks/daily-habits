QUICK START FOR STEPHEN
=======================

**Aurora 0.16.1 · supervised pilot candidate · draft PR [#37](https://github.com/leasks/daily-habits/pull/37)**

Keep paid check-ins off for the first pilot. Test the privacy controls with invented messages first. Inspect `/privacy`, `/ai`, `/profile`, `/privacy objectives` and `/privacy audit` before enabling AI First. Use `/privacy pause` to suspend new provider requests, including voice. Leave the Builder off. Approval of this draft, the live server checks and a verified backup are still required before installation.

**Use executable `7b8b8abb13fe86e2b8262b92b7c65b199fd3deb3`** with its release driver. The later documentation commit is deliberately separate. Schema stays **22**. The [181 managed file hashes](docs/0.16.1-managed.sha256) give manifest digest `41cfbb2df754f22c445e314e8ce184eee16c9f22618426ef61b5b9da2792dd0b`. No SQL changes, database reset, new service or automatic permission conversion.

## Baseline and review findings

The fetched Day 16 branch `feature/aurora-day-sixteen` started at `23729612f85cc1ca0016e6bba9106acb76941f98` with executable `369de8f4f1e418be014947a54ba36f24de478401`. Its managed files matched the prior manifest. The PR still depends on unmerged `feature/aurora-day-fifteen` at `7f58f4c02ac6ac1e71ddf72cb77e4ea56a77d4c0`. Main was `10fa756801b85b08555313c33c2dbdcaae8431ad`. Preserve Day 15.2 scheduler isolation and managed workspace fixes when integrating.

Two baseline regressions were reproduced in disposable PostgreSQL.

* A generally shared goal leaked into the tools request via the old `approved_goals` projection when COS_OBJECTIVE_CONTEXT was true. It bypassed the newer matching grant. That projection and the parallel `related_goal` result are retired. The model can select only scoped relationship references.
* A branch assigned automatic progress to almost every unmeasured relationship. Even friction acquired a positive decision. Only direct progress can now take that path. Possible completion requires an explicit owner choice. Preparation has zero contribution. Blockers are excluded for that source revision. An independently completed session can still have a frustration flag. Context, uncertain responses and empty matches create no automatic credit. Subjective objectives stay open. Corrected evidence is recalculated.

`/privacy audit` lists up to 20 historical automatic friction/progress combinations. They no longer confer progress. No historical decisions were rewritten. Older generic links do not reliably identify preparation, so review suspect records manually. Existing achievement periods, estimate policy and revision-bound decisions remain in force.

Two additional pilot tests caught stale state after the first rehearsal. A reminder clears its timestamp when queued. Assessment selection now checks the same-day scheduled reminder record as well. An access preview opened on a local-only fact could previously survive /private because both grant sets were empty. Revocation now removes pending controls for that fact even when there was no grant to delete. Use only the final executable above.

## Three configuration choices

These are overlays on an existing managed installation. Preserve the owner ID, tokens, provider, model, price settings and budgets. Review existing optional permissions separately. The examples below do not set a new spending limit. Edit with `sudoedit /etc/aurora/aurora.env` only after verifying installation. Replace existing assignments, avoid duplicate keys and restart `aurora.service`. The timer reads the environment on the next run.

### 1. Conservative installation

Use this starting policy. Confirm `/ai local` and `/privacy strict` as well. Use `/privacy pause` to include voice and independent scheduled inference in a temporary stop.

~~~dotenv
AI_PROCESSING_MODE=local
COS_DISPATCH_MODE=tools
PRIVACY_MODE=strict
PRIVACY_ALLOW_ONE_TIME_OVERRIDE=true
PRIVACY_OVERRIDE_TIMEOUT_MINUTES=10
COS_OBJECTIVE_CONTEXT=false
ADVISER_AI_ENABLED=false
BOARD_AI_ENABLED=false
COS_PROACTIVE_AI_ENABLED=false
COS_PROACTIVE_AGGREGATES=false
~~~

### 2. Recommended supervised AI-first pilot

Use only if comfortable sending screened manual wording, screened adviser questions and individually approved personal facts to the configured provider. Review old specialist grants before enabling this block. Confirm `/ai first` and `/privacy trusted`, then inspect the result. Voice permission is independent.

~~~dotenv
AI_PROCESSING_MODE=ai_first
COS_DISPATCH_MODE=tools
PRIVACY_MODE=trusted
PRIVACY_ALLOW_ONE_TIME_OVERRIDE=true
PRIVACY_OVERRIDE_TIMEOUT_MINUTES=10
COS_OBJECTIVE_CONTEXT=false
ADVISER_AI_ENABLED=true
ADVISER_CONTEXT_MODE=approved_personal
ADVISER_QUESTION_CONTEXT=screened_personal
BOARD_AI_ENABLED=false
COS_PROACTIVE_AI_ENABLED=false
COS_PROACTIVE_AGGREGATES=false
~~~

### 3. Optional later assessment activation

Apply over the pilot only after reviewing the packet below. Requires positive existing PROACTIVE_DAILY_CAP, daily, monthly and conversation headroom, configured prices and a provider key. A zero cap remains a stop. Review `/proactive` and choose `/proactive proactive` deliberately. For the original, narrower counts leave COS_PROACTIVE_AGGREGATES false.

~~~dotenv
PROACTIVE_MODE=proactive
DISCRETIONARY_LIMIT=2
COS_PROACTIVE_AI_ENABLED=true
COS_PROACTIVE_AI_TIMES=11:30,16:30
COS_PROACTIVE_AGGREGATES=true
~~~

## Which permissions win

Saved `/ai`, `/privacy` and `/proactive` choices override their environment defaults. `/privacy default` previews the environment selection and clears the saved mode after confirmation. Application switches still gate each optional workflow. No owner command can supply missing prices, lift a budget or turn on a disabled provider integration.

| Control | Effect and recovery |
| --- | --- |
| `/privacy strict` | Conservative work and family checks. Eligible original typed messages can receive a one-use preview. |
| `/privacy balanced` | Also admits screened short routine family and at-work wording through the tools dispatcher. |
| `/privacy trusted` | Adds ordinary workplace and colleague references. Sensitive material, imports and credentials retain separate protections. Screening is heuristic. |
| `/privacy next`, `/privacy local` | Hold the next ordinary message or hold conversation processing until `/new`. Privacy controls remain available. Use text. A held voice note is skipped. Scheduled processing remains independent. |
| `/privacy pause`, `/privacy resume` | Pause new AI calls across roles, including transcription. Confirm resume using the delivered button. The pause survives restart and `/new`. Local jobs, Telegram and authorised sync still operate. |
| `/privacy objectives` | Allow or revoke one screened title at its current revision and policy. Up to 12 candidates. A goal also needs `/share ID`, which separately enables general AI memory. If that broader sharing is unacceptable, leave the goal private. |
| `/privacy unlink` | Remove all matching grants, including those outside the displayed list. Neither COS_OBJECTIVE_CONTEXT nor an old general grant restores them. Check matching count again. Separate general chat and adviser grants remain. |
| `/private ID` | Turn off general and profile sharing for the fact. For active goals also invalidate the matching permission. Review other independently stored copies. |
| `/privacy fitness-off` | Stop fitness AI and strength check-ins and clear fitness profile grants and all matching titles. `/privacy fitness-on` needs confirmation. Review grants again. |

A revised list cannot inherit positional references after a crash. The worker checks eligibility before sending, checks again on return and drops revoked links. The owner’s separately shared general fact can still be used in authorised chat. The legacy environment flag can still gate a title-free strength count when expanded assessments are off.

**Allow once** is limited to one original, authenticated, eligible Telegram text and purpose. No imported text, forwards, reply history, stored facts, project options or objective titles are supplied. Normal authorisation may require another call with the original input and proposed effect. Only an eligible single log or reminder may proceed. A voice note has its own transcription permission and cannot inherit a typed override. Cancellation, timeout, changed policy and edits observed before transmission stop approval. An edit received during the call can prevent a write. It cannot recall data already sent. Normal inbox, Telegram and backup retention still apply.

## Adviser memory and the Board

Choose Save locally or Save and allow after checking the proposed value. A specialist grant no longer grants the Board visibility. Older individual approvals remain individual. Work, engineering and constraint slots stay local. The Board must be enabled and use approved personal context for its separately authorised facts to be included. Chief of Staff access here means planning under the existing planning permissions.

* “What does my Fitness Coach know about me?” shows current values and recipients. Inspect all facts with `/profile`.
* “Remember my home equipment for the Fitness Coach, 3kg weights and 16 and 32 pound bands.” Review before saving. Try “Replace 16lb with 18lb”, “Add a 12kg weight” or “Forget the equipment list”. Always check the complete replacement. Ambiguous corrections need both units or a revised list.
* “Share my training preference with Strategy.” “Let my Chief of Staff use my training preference.” “Keep my equipment with Fitness only.” “Don’t share my equipment with the Board.” Confirm the exact access preview. Ambiguous facts require selection by ID.

For a fact numbered 7, `/profile allow 7 fitness` directly replaces the recipients with Fitness. `/profile also 7 strategy` and `/profile also 7 planning` add direct recipients. These explicit commands apply immediately. `/profile also 7 board-fitness` previews sharing in an authorised meeting with Fitness present. Everyone in that meeting may see it. Use `/profile revoke 7 board-fitness` and confirm, or `/profile revoke 7 strategy` for individual access. Check `/profile` again. `/private 7` clears all sharing. Access changes do not erase older messages or backups. Replacing a memory resets previous grants.

## Conversations and feedback

Try “I have an idea for simpler settings”, “Use the second project”, then “Change the title to clearer permissions”. The local draft can show up to 16 active projects. Only approved or explicitly mentioned names are projected to the model, with ordinals. The stored idea stays local during selection. Review the destination and press Save idea. The Incubator is an explicit destination. Editing, cancelling, superseding, changing a project revision or reaching two hours prevents the earlier confirmation being used. After a topic change reply to the draft itself. A general yes to another topic is insufficient. Assessment and execution remain separate.

Try “Those two items only shared a date” in reply to a suggestion. `/feedback` reviews the last seven days of retained feedback. Reply with `/feedback` to rate a specific response. Confirm Save idea only after reviewing the synthetic scenario, stage, selected tool, execution result and occurrence count. The fingerprint uses those classifications and the cause, excluding counts and text. The Engineering Manager view is a local report. No external issue is sent. Use `/why` after a failure, check recent records before retrying, and verify any proposed correction separately.

## Paid assessments and costs

`COS_PROACTIVE_AGGREGATES` is the only new environment switch. It defaults false. Both modes reuse the existing jobs timer after essential jobs and mail. The new switch alone cannot trigger a call. `/proactive proactive` selects discretionary mode. `/proactive briefings_only` stops discretionary contact. Set COS_PROACTIVE_AI_ENABLED false to disable scheduled reasoning independently.

The base packet uses manual activity and due counts, accepted-plan presence, repeated interruption counts, permitted captured-idea counts and an optional strength count. The expanded option replaces the legacy strength path with up to eight objective summaries. It includes eligible shared goals, daily and weekly outcomes, date-only approaching commitments outside the reminder route, family flags, relative deadlines, target and remaining quantities, periods met, estimates, limited project counts, recent suggestions and dismissals. Project targets require PORTFOLIO_ATTENTION. Blocker and backlog counts also require PROJECT_INTERRUPTIONS. Records use stable pseudonymous references. Calendar context reports a possible one-hour window and protection counts with coverage explicitly incomplete. These are still personal metadata. No titles, profile facts, employer documents, imported descriptions or conversation text enter this packet.

* With 140 eligible project minutes against 180, the application calculates 40 remaining. The model can propose a short session. A possible gap never proves availability. Review now or a current yes opens tomorrow’s plan for review. No session is automatically inserted.
* For recurring interruptions the review opens local friction evidence. For a backlog it prepares inspection of the first eligible idea and the existing specialist sharing path. Review the other ideas separately.
* Silence, deferral to a briefing and suppression are valid. Quiet periods, leave, busy time, cooldown, shared caps, evidence fingerprints and pre-delivery checks remain active. At most two additional discretionary notifications per day under these settings. Negative scheduler slots include other health work, which can conservatively reduce opportunities.

No extra model call is needed for ordinary matching. Offline o200k_base tokenisation of the same synthetic dinner dispatch request grew from 9,047 to 9,943 tokens including the serialised schema. At input price P USD per million, incremental uncached input is approximately 896 × P / 1,000,000 per such request. A small strength assessment measured 355 input tokens. A synthetic expanded project, family and interruption packet measured 519 input tokens. A silent reply measured 21 output tokens. Add generated tokens at the configured output price. These are estimates, not invoices. Review `/budget` and usage by role. No production model, budget or provider setting changed.

## Verification

The focused release set passed 85 checks, including both regressions, delivered follow-ups, pause across /new and approval cancellation. Lint, Ruff formatting, Bash syntax, ShellCheck and pip consistency passed. All three environment blocks round-tripped through Settings.load with a synthetic owner and all 12 Ubuntu shell blocks passed Bash syntax validation. The nine refinement prompts were planned offline with zero provider calls.

The release suite includes the populated migration matrix through schema 22, backup with isolated restore, RLS, scheduler and resource guards. A separate local archive probe used the previous Day 16 application to populate a disposable database, applied the unchanged migration driver, checked the data, wrote a new profile and reopened with the previous application for a read and activity write. That probe ran before the final UI and reminder fixes. No schema or migration edits followed.

scripts/verify_units.sh passed in user mode. Original system-mode verification, including a separate root fixture attempt, failed while creating /run/systemd/ with Permission denied. The container has no sudo. Verify original units, mount capacity, role and identity, service health, timer progress and rollback snapshots on the actual Ubuntu host before approval.

Final verification is pending on this pin. Do not install before the results are recorded.

## Pilot limits and decision

Use the [acceptance register](docs/DAY_SIXTEEN_ACCEPTANCE.md). No live AI calls, delivery, production database, upgrade, deployment or merge were performed. The owner should choose whether to enable trusted wording, individually approve memory and later decide on aggregate assessments. Start with synthetic tests of unlink, expired confirmation, local voice holds, a blocked workout, a real workout with frustration, a draft edit, a Board exclusion and a dismissed check-in. Look for repeated prompts, missing receipts or stale suggestions. Pause immediately on unexpected disclosure.

* General natural-language quality is unmeasured. A wrong high-confidence model judgement or a misclassified effort can still mislead. Screening cannot detect all names or copied material. Do not send confidential content.
* Draft recovery covers backlog capture, not every incomplete operation. Project choices and matching candidates are bounded. Complex equipment conversions and generic contradiction resolution require a replacement list. Permission previews for natural requests may require fact IDs.
* Recommendations use verified local wording and optional proposed minutes. Free-form provider claims, inferred calendar availability, multi-idea assessment and automatic plan insertion are deliberately excluded. Cross-source semantic duplicate detection is partial. Test overlapping interventions under supervision.
* Engineering previews are fixed templates. Reject a poor preview and report a more specific cause. There is no arbitrary text export or external Engineering Manager call. A privacy pause covers Aurora provider calls, not independently managed integrations or already transmitted requests.
* For Day 17, exercise full live-style transport races on a staging host, validate opt-in model selection against the synthetic corpus, connect proposal-specific plan edits, expand per-source suppression and improve owner selection for multiple conflicting facts.

## Supervised Ubuntu procedure after approval

These instructions assume the reviewed 0.16.0 deployment on schema 22 and an existing ordinary-user source checkout. Do not proceed from an unexpected version, an unhealthy scheduler, dirty checkout, low disk space, an active engineering job or a failed restore. No setup, bind or production restore is needed. Run each block in the same Bash session and stop on any error. Review before approving either prompt. If the server is still on the reviewed Day 15.2 executable, check that /opt/aurora/DEPLOYED shows exactly `126f977d26e7702f7ac565765fa325b63ee3c434` and substitute that full value for prior_pin below. Never substitute a moving branch name. The independent previous-application rehearsal for this patch used Day 16. For a different production pin, stop and establish its compatibility first.

~~~bash
cd "$HOME/aurora-source"
umask 077
pin=7b8b8abb13fe86e2b8262b92b7c65b199fd3deb3
prior_pin=369de8f4f1e418be014947a54ba36f24de478401
git status --short --branch
git remote get-url origin
df -h / /tmp "$HOME" /opt /var/backups
df -i / /tmp "$HOME" /opt /var/backups
findmnt -T /tmp
findmnt -T "$HOME"
~~~

Require the expected leasks/daily-habits origin and no uncommitted work. Review the diff before switching.

~~~bash
test -z "$(git status --porcelain)" &&
git fetch --no-tags origin feature/aurora-day-sixteen &&
git merge-base --is-ancestor "$pin" FETCH_HEAD &&
git merge-base --is-ancestor "$prior_pin" "$pin" &&
git diff "$prior_pin" "$pin"
~~~

~~~bash
git switch --detach "$pin" &&
test "$(git rev-parse HEAD)" = "$pin" &&
export AURORA_TEST_ROOT="$HOME/.local/share/aurora/test-runs" &&
make test-storage
make test-cleanup-preview
~~~

Use the default when suitable. To choose another filesystem, set AURORA_TEST_ROOT to a new absolute directory on a private writable local mount before checking again. The supervisor creates a missing root privately. Avoid group-writable parents, symlinks, managed paths, source and backups. Never change the global TMPDIR. The conventional PostgreSQL path in the report is only an indication. Verify the actual host volume.

~~~bash
pgdata=$(sudo -u postgres psql -XAt -d aurora -c 'SHOW data_directory') &&
sudo findmnt -T "$pgdata" &&
sudo df -h "$pgdata" && sudo df -i "$pgdata"
make test-storage
make test-cleanup-preview
~~~

Review [storage safeguards](docs/TEST_WORKSPACE.md). Never run two full suites concurrently. Keep the old protected settings file and database identity. Verify the source virtual environment includes requirements-dev.txt and requirements-mailopoly.txt.

## Check the installation and rehearse

~~~bash
installed() { sudo -u aurora make -s -C /opt/aurora "$@"; }
sudo test -f /etc/aurora/.managed && sudo test -s /etc/aurora/.database
sudo cat /opt/aurora/DEPLOYED
sudo -u postgres psql -XAt -d aurora -c 'SHOW server_version_num' -c 'SELECT max(version) FROM aurora_versions' -c 'SELECT pg_size_pretty(pg_database_size(current_database()))'
systemctl is-active aurora.service aurora-jobs.timer
systemctl show aurora-jobs.service -p Result -p ExecMainExitTimestamp
systemctl list-timers --all 'aurora*' --no-pager
installed polling-status
make health
~~~


~~~bash
test "$(sudo awk 'NR==1 {print $1}' /opt/aurora/DEPLOYED)" = "$prior_pin" &&
.venv/bin/python -m pip check && make lint &&
scripts/verify_units.sh &&
make upgrade-preview TARGET="$pin" &&
make test-storage
sudo systemd-analyze --man=no verify systemd/aurora.service systemd/aurora-jobs.service systemd/aurora-jobs.timer
~~~

Check the candidate manifest against the digest above. To rerun the separate full non-installing rehearsal use `AURORA_TEST_PROFILE=1 make upgrade-plan TARGET="$pin"` and wait for cleanup before continuing. Require the preview-only message and clean storage. The shorter make test-fast is useful only in development. The service must have no active assignment or diagnostic capture. Finish or cancel pending approvals. Preserve optional unit state.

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

Verify the new trusted archive. Keep a separate protected recovery copy. A dump can run code. Reserve space on the workspace volume for expanded data, indexes and WAL, and on the home volume for the protected input copy. The following estimate uses the larger of the default test requirement and three times the current database size in MiB. Increase it for large or unusual installations.

~~~bash
db_mb=$(sudo -u postgres psql -XAt -d aurora -c 'SELECT 1+pg_database_size(current_database())/1048576') &&
restore_mb=$((3 * db_mb)) &&
restore_mb=$((restore_mb > 320 ? restore_mb : 320)) &&
AURORA_TEST_REQUIRED_MB="$restore_mb" make test-storage &&
[[ "$archive" =~ ^/var/backups/aurora/aurora-[0-9]+T[0-9]+Z.dump$ ]] &&
sudo cat "$archive" > "$work/backup.dump" &&
AURORA_TEST_REQUIRED_MB="$restore_mb" scripts/restore.sh --trust-dump "$work/backup.dump"
~~~

Check the counts and require isolated restore PASS. Protect the operator-held copy outside disposable cleanup. Retire it securely after review under your backup policy. Keep the private maintenance directory and shell variables until the work is complete. The optional unit snapshot expires after 24 hours.

## Supervised installation

After approval, review the TEST prompt and then the exact prefix `7b8b8abb13fe`. At the second prompt, confirm the full suite passed with no skips and the pin matches before continuing. The driver then backs up and rotates managed files. Keep Builder sockets paused. Do not start commissions or enable additional timers.

~~~bash
test "$(git rev-parse HEAD)" = "$pin" &&
test -z "$(git status --porcelain)" &&
test -s "$work/backup.dump" &&
units pause && make upgrade TARGET="$pin" &&
make version && make health && sudo sha256sum -c "$work/settings" &&
installed polling-status && units ledger
sudo -u postgres psql -XAt -d aurora -c 'SELECT max(version) FROM aurora_versions'
~~~

## Check scheduled execution

~~~bash
systemctl is-active aurora.service aurora-jobs.timer
systemctl list-timers --all aurora-jobs.timer --no-pager
installed jobs-report
sleep 130
installed jobs-report
systemctl show aurora-jobs.service -p Result -p ExecMainStatus -p ExecMainExitTimestamp
sudo journalctl -u aurora-jobs.service --since '10 minutes ago' --no-pager
~~~

Verify the heartbeat advances, schema stays 22, expected notifications arrive once and the mail schedule remains healthy. Keep optional Builder sockets paused. If settings are intentionally changed later, edit with sudoedit /etc/aurora/aurora.env and run sudo systemctl restart aurora.service. Recheck /privacy and /ai.

## Recovery

If a gate fails, inspect version, health and unit status before taking further action. For application rollback use the same source driver and maintenance session. Confirm strict, clear pending permissions with /new, revoke new grants, disable assessment and drain pending deliveries. Before switching back, use /ai local, /privacy unlink, /proactive briefings_only and /private ID on any fact whose Board access must stay restricted. Explicitly turn off COS_OBJECTIVE_CONTEXT, COS_PROACTIVE_AI_ENABLED, BOARD_AI_ENABLED and VOICE_ENABLED and set DAILY_BUDGET to zero in the protected environment. Record the prior settings securely. The old worker ignores the pause and can reuse general titles and specialist grants more broadly. Keep paid calls off until reviewing those permissions. Review the previous snapshot and settings checksum before approving ROLLBACK.

~~~bash
sudoedit /etc/aurora/aurora.env
sudo systemctl restart aurora.service
sudo sha256sum /etc/aurora/aurora.env > "$work/settings"
prior=$(sudo cat /opt/aurora-releases/previous)
if [[ "$prior" =~ ^[0-9]+T[0-9]+Z-previous$ ]]; then
  sudo cat "/opt/aurora-releases/$prior/DEPLOYED"
fi
~~~

Verify the previous snapshot is the intended previous application pin. Type ROLLBACK only after approval.

~~~bash
test "$(git rev-parse HEAD)" = "$pin" &&
[[ "$prior" =~ ^[0-9]+T[0-9]+Z-previous$ ]] &&
test "$(sudo awk 'NR==1 {print $1}' "/opt/aurora-releases/$prior/DEPLOYED")" = "$prior_pin" &&
units pause && make rollback &&
make version && make health && installed polling-status && units ledger &&
sudo sha256sum -c "$work/settings"
sudo journalctl -u aurora-jobs.service --since '10 minutes ago' --no-pager
~~~

Rollback keeps schema 22 and owner data. If identity or schema checks fail, preserve the installation and backups and follow [disaster recovery](docs/BACKUP_AND_RECOVERY.md). Never overwrite a live database to undo application code.
