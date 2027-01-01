QUICK START FOR STEPHEN
=======================

**Aurora 0.16.0 is a draft. Hold installation.** The most useful changes to try on a disposable copy are /privacy, remembering a specialist preference, matching an activity to an explicitly shared objective and confirming a proposed backlog idea. Leave scheduled AI off while evaluating disclosure and recommendation quality. No production system was changed.

**Executable pin** `369de8f4f1e418be014947a54ba36f24de478401` · [draft PR #37](https://github.com/leasks/daily-habits/pull/37) · 180 [managed files](docs/0.16.0-managed.sha256) · manifest `e89fc48fa7c7a6e47a862163e4213c3bdc2e357e1635a01dab9d4c02bc38c276`. Documentation follows the executable. Use the full SHA for verification.

The verified main tip was `10fa756801b85b08555313c33c2dbdcaae8431ad`. Day 15.2 was still unmerged. The branch `feature/aurora-day-sixteen` depends on `feature/aurora-day-fifteen` at `7f58f4c02ac6ac1e71ddf72cb77e4ea56a77d4c0`, including the Ubuntu workspace cleanup patch. The prior executable is `126f977d26e7702f7ac565765fa325b63ee3c434`. Preserve the parent before changing the PR base.

## Owner choices

Start with /ai, /privacy, /profile and /proactive. Only select trusted if you accept sharing routine personal messages and previously authorised transcripts. Use the local commands below before enabling any additional paid processing.

| Mode | Eligible additional content in AI First tools mode |
| --- | --- |
| strict (upgrade default) | Retains conservative checks and local family handling |
| balanced | Screened family and ordinary at-work references |
| trusted | Balanced plus ordinary workplace and colleague references |

The screen is conservative. Ordinary purchases, travel, fitness and similar personal text already eligible remain eligible. The relaxed path has a 450-character limit. Credentials, sensitive employer material, imported messages and other restricted patterns remain excluded. Keep confidential records out of the chat. A pattern screen cannot detect every secret.

**Recommended environment after deliberate trusted-mode approval.** Merge only these settings into the existing protected file. To remain strict omit PRIVACY_MODE or set it to strict and check the saved preference. This block does not change pricing, models, transcription consent, mail, calendar, notification ceilings or Builder.

~~~dotenv
PRIVACY_MODE=trusted
PRIVACY_ALLOW_ONE_TIME_OVERRIDE=true
PRIVACY_OVERRIDE_TIMEOUT_MINUTES=10
COS_PROACTIVE_AI_ENABLED=false
COS_PROACTIVE_AI_TIMES=11:30,16:30
~~~

These are all five new keys. Except for strict as the installed default, the block shows their defaults. The timeout range is 1–120 minutes. One or two different HH:MM times use the configured local timezone. Existing COS_DISPATCH_MODE=tools and /ai first are required for the new catalogue. Preserve existing settings until you have reviewed the following.

| Control | Use and reversal |
| --- | --- |
| Saved privacy mode | /privacy strict, /privacy balanced or /privacy trusted opens a confirmation. /privacy default restores environment precedence after confirmation. |
| Temporary processing | /privacy next or /privacy local holds processing. /new ends the hold and clears draft approvals without deleting saved knowledge. /ai local selects the existing persistent local mode. Voice transmission has its own VOICE_ENABLED setting. |
| One use | Choose Allow once on the original approval prompt. Keep private, Edit message and Privacy settings consume the prompt. Set PRIVACY_ALLOW_ONE_TIME_OVERRIDE=false to disable. |
| Objective context | /privacy objectives displays eligible titles. Tap Allow beside each intended title. Reopen to revoke or use /privacy unlink. Goals also need /share ID. Existing COS_OBJECTIVE_CONTEXT is independent. Turn it off to disable the older shared-goal projection and optional strength assessment. |
| Adviser scope | /profile, /profile review and /memory show facts. /private 3 removes external grants. /profile allow 3 fitness replaces the permitted recipient. /profile also 3 strategy adds one. /profile revoke 3 strategy removes that recipient. Use real numbers from your own list. |
| Fitness restriction | /privacy fitness-off clears fitness grants and matching titles and blocks fitness consultations and strength check-ins. /privacy fitness-on needs confirmation and does not restore deleted grants. General user messages and summaries still follow general AI controls. |
| Processing and notifications | Saved /ai first or /ai local overrides AI_PROCESSING_MODE. Saved /proactive proactive, /proactive balanced, /proactive briefings_only or /proactive off overrides PROACTIVE_MODE. Inspect /mode for response style. Scheduled AI also requires its environment switch. |
| Wording and feedback | COS_ACKNOWLEDGEMENT_MODE=local disables optional wording calls. Omit feedback or decline the suggested improvement. No separate switch disables the feedback tool or local profile storage. |

For direct specialist advice review ADVISER_AI_ENABLED, ADVISER_CONTEXT_MODE=approved_personal and ADVISER_QUESTION_CONTEXT=screened_personal. Board access is separately gated by BOARD_AI_ENABLED and BOARD_CONTEXT_MODE. Keep aggregate modes to withhold approved personal facts. No role is enabled by a profile grant. Work, engineering and specialist constraints stay local. Keep optional professional and imported-data permissions unchanged.

## Changes and root causes

* The conservative text screen blocked ordinary annual leave requests before classification. The new panel explains scope. A one-use callback references the exact typed inbox update and digest. It requires a delivered owner keyboard, original time and unedited input. The classifier gets the message, timing metadata and empty previous adviser list. Authority checking can see the proposed effect. No other conversation, labels or imported material accompanies it. Successful resumption is limited to one log or new commitment under existing authorisation. Ordinary retention still covers original inbox and reply copies.
* A single shared word could cause an unrelated completion question. The tools classifier now accepts empty relationships. It can select up to six links against at most twelve approved, screened goal, commitment, outcome or Board titles. Revisions and measurement policy versions stay local. Only high-confidence results with rationale and current references qualify. A proposed subjective completion requires an owner decision. Local processing retains limited heuristics. Existing structured effort and arithmetic remain independent.
* A measured achievement was being reviewed against the new week. The calculation now uses the stored achievement date, rereads original evidence in that period and avoids inventing dates for legacy goals.
* The dispatcher had no specialist memory operation. New proposals reuse knowledge and revision-bound context permissions. Changes, including replacements and forgetting, have a local preview. One slot per role covers each of equipment, preference, programme, schedule, constraint and priority. The equipment value is verbatim text, including its units. A clear list edit can update it in place.
* An idea with an independent authority verdict of confirm was refused outright. The verifier now distinguishes backlog capture from implementing the feature. A single named project with a confirmed draft supports Save idea, Edit and Cancel. “Go ahead” and “Forget it” resolve the active idea draft. Existing project revisions and Incubator rules still apply.
* Existing logging already supported simultaneous frustration signals. Classification guidance now emphasises this and a regression verifies one record, no fabricated duration and no recovered minutes. Local receipts and optional acknowledgement controls remain in place.
* Reply /feedback to a recent delivered response, or tell Aurora the prior suggestion was unrelated. /feedback alone shows recent counts. A rating attaches to the prior turn and can be replaced. When Aurora is an active registered project, a button can save a fixed synthetic regression description once per label. Personal text does not enter the proposed idea. Normal correction and undo commands remain available. No code generation follows.

**Schema 22 is unchanged.** No migration, new service or application dependency. New items use knowledge with a profile-prefixed kind, user_preferences, conversation_turns, existing owner-scoped objective_links and proactive_runs. Negative slot numbers separate assessments from existing Unix interval slots. No changes to database binding, RLS, historical tables, calendar state, identities, offsets or Ledger. Clear pending controls before downgrading.

## Optional scheduled reasoning and cost

Leave it off for the initial review. To enable later, explicitly choose /ai first and /proactive proactive, verify existing positive input/output pricing, daily, monthly, conversation and proactive caps, then change only COS_PROACTIVE_AI_ENABLED to true. The worker reads the environment on restart and the jobs timer on the next invocation. To stop, reverse the switch and restart the worker. A zero proactive cap also blocks this paid path.

The same jobs invocation attempts the optional assessment after essential processing and scheduled mail. Quiet periods, occupied or protected time, leave, cooldown and reservation limits can veto it. No catch-up. Up to two checks daily can choose silence, defer until evening or select a grounded local template. Counts cover accepted plan presence, manual activity, due commitments and eligible options for strength, interruptions and unassessed ideas. Strength requires shared goal context. Idea counts need portfolio attention and project interruptions. No raw project descriptions, events, messages or private records enter this assessment. A fingerprint suppresses unchanged evidence and dismissal suppresses that topic for the day. Existing discretionary limit and notification capacity are shared. Keep DISCRETIONARY_LIMIT at two or less.

Ordinary link selection and specialist proposals reuse the classifier. A verified change can add its existing authority call and an eligible repair. No new scheduled calls by default. A model-silent result still costs inference. Inspect make dispatcher-report, the existing budget report and jobs-report on the installed account. Group proactive_runs by result on an authorised reporting copy with `slot < 0 AND (ref IS NULL OR ref LIKE 'job:attention:checkin:%')`. Watchdog alerts also use negative slots and can reduce remaining checks. Use the token delta formula in [AI costs](docs/AI_COSTS.md). Synthetic provider token values are fixtures. There were no measured live tokens, owner prices or invoices, so no credible incremental dollar figure.

An offline o200k_base count on one synthetic serialised classification payload rose from 8,223 to 9,047 tokens. At illustrative rates of USD 1 per million input and USD 2 per million output tokens, the extra 824 input tokens and roughly three output tokens for empty links would cost about USD 0.00083 per request. A sample assessment with a silent result was about USD 0.00030. These are local sizing estimates, not the configured bill. See [calculation notes](docs/AI_COSTS.md).

## Verification

* Deterministic coverage includes populated upgrades, RLS, cancellation, historical period changes, backup and isolated restore, and workspace teardown. In an additional disposable probe, the archived 0.15.2 application wrote a 20-minute log and memory, the current migration driver reran on that populated schema, Day 16 added a specialist entry and preference, and the prior application read memory and added 30 minutes. The total remained 50 minutes. This was an application compatibility probe, not a real service rotation.
* Mocked HTTP journeys exercise Telegram ingestion, replayed updates, validation, owner approval, writes, subsequent reads and receipts. The final focused Day 16 file passed 45 cases in 9.95 seconds. Five deterministic cases checked settings and date boundaries without provider fixtures. Forty cases used a mocked HTTP boundary, including cases where no request was permitted. The offline context evaluation plan identified nine model cases and one local case. No live Telegram, Mailopoly, calendar, AI or Builder evaluation ran.
* The initial development run exposed a regression in a test relying on title matching and skipped 23 MCP fixtures. The revised test grants the daily title and supplies its relationship while retaining measured totals and confirmation assertions. Installed the repository-pinned MCP dependency in the development virtual environment. A subsequent full make test-profile passed 1,832 tests with no skips in 315.07 seconds before final hardening and 13 added tests. Supervised elapsed time 320.2 seconds. Sampled peak 142,660 KiB and 8,831 inodes. Cleanup left zero run bytes.
* **Pinned remote upgrade-plan passed 1,845 tests with zero skips** in 299.42 seconds on 369de8f. The supervised run took 303.2 seconds. Sampled peaks were 155,748 KiB total, 142,068 KiB PostgreSQL, 58,984 KiB restore, 17,348 KiB candidate and 8,339 inodes. Components overlap. One existing Starlette test-client deprecation warning. Zero remaining run bytes. Cleanup preview found no abandoned run and no disposable PostgreSQL process or owner socket remained. The development machine had no installed Aurora deployment. This dry run verifies the remote archive and test gate, not production state.
* make lint passed Ruff checks, formatting, Bash syntax and ShellCheck. scripts/verify_units.sh passed the development user-mode check. Direct system-mode systemd-analyze verification was denied permission to create /run/systemd. Verify original units on the Ubuntu host. The sandbox mapped root-owned ancestors to nobody. Managed verification ran as the ordinary user outside that sandbox with the default private root and all safeguards intact.

## Supervised Ubuntu procedure after approval

These instructions assume the reviewed 0.15.2 deployment on schema 22 and an existing ordinary-user source checkout. Do not proceed from an unexpected version, an unhealthy scheduler, dirty checkout, low disk space, an active engineering job or a failed restore. No setup, bind or production restore is needed. Run each block in the same Bash session and stop on any error. Review before approving either prompt.

~~~bash
cd "$HOME/aurora-source"
umask 077
pin=369de8f4f1e418be014947a54ba36f24de478401
prior_pin=126f977d26e7702f7ac565765fa325b63ee3c434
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

Require the reviewed manifest, the preview-only message and clean storage. The shorter make test-fast is useful only in development. The service must have no active assignment or diagnostic capture. Finish or cancel pending approvals. Preserve optional unit state.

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

After approval, review the TEST prompt and then the exact prefix `369de8f4f1e4`. At the second prompt, confirm the full suite passed with no skips and the pin matches before continuing. The driver then backs up and rotates managed files. Keep Builder sockets paused. Do not start commissions or enable additional timers.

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

If a gate fails, inspect version, health and unit status before taking further action. For application rollback use the same source driver and maintenance session. Confirm strict, clear pending permissions with /new, revoke new grants, disable assessment and drain pending deliveries. The older worker ignores these new controls. Review the previous snapshot and settings checksum before approving ROLLBACK.

~~~bash
sudoedit /etc/aurora/aurora.env
sudo systemctl restart aurora.service
sudo sha256sum /etc/aurora/aurora.env > "$work/settings"
prior=$(sudo cat /opt/aurora-releases/previous)
if [[ "$prior" =~ ^[0-9]+T[0-9]+Z-previous$ ]]; then
  sudo cat "/opt/aurora-releases/$prior/DEPLOYED"
fi
~~~

Verify the previous snapshot is the intended Day 15.2 pin. Type ROLLBACK only after approval.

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

## Telegram pilot on synthetic data

1. Select strict. Ask to be reminded on Tuesday to arrange leave at work. Verify the disclosure preview, use Allow once and check /commitments. Try a second press. No second item should appear. Use /privacy to confirm strict persisted.
2. Approve one test commitment title with /privacy objectives. Log train research mentioning the same day. Expect a plain receipt. Log the actual payment, confirm the matching item and check /outcomes. Also test an unapproved title.
3. Say “Fitness coach, remember my home kit, 2, 4 and 6kg weights and 15lb bands.” Inspect the preview and save. Ask “What does my fitness coach know about me?” Request a short routine. Append an 8kg weight, inspect again, then revoke with /private ID. Ask to forget the equipment list and confirm. Check a new consultation after restart.
4. Capture a settings-control idea for a synthetic Aurora project. Review /ideas and /privacy independently. Correct an activity with /correct ID and the desired field. Reply /feedback to the original message. Check the proposed improvement contains no original text.
5. In a separate approved assessment pilot, compare eligible and protected periods and a dismissed suggestion. Review scheduled diagnostics, spending and actual delivery. Never infer complete availability from absent calendar events.

## Remaining risks and Day 17

The full 70-journey product matrix has not been established. Passing offline tests does not establish model judgement, live delivery or pilot percentages. See [the acceptance register](docs/DAY_SIXTEEN_ACCEPTANCE.md). Prioritise these items before promoting the draft.

* Review end-to-end privacy on both transports, including simultaneous edits and provider requests. A delivered edit cannot recall data already sent. Explicit grants for one-time input, profile and objective scope are intentionally separate. Arbitrary language for settings and source-specific exclusions is incomplete. Do not rely on a temporary hold to suppress other scheduled processing.
* Exercise more multi-turn clarifications and failures. The draft does not universally preserve missing project parameters or support in-place idea editing. Diagnostic coverage of late delivery and database failures is incomplete.
* Add scoped semantic candidates for project and friction relationships beyond the existing separate project and signal fields. Extend unit-aware editing beyond exact items and simple lists. Validate contradiction handling, cross-role coordination, question suppression and retrieval on real approved consultations.
* Review the assessment context and wording with the owner. It deliberately uses a small set of aggregate options. There is no open-ended schedule reasoning, comprehensive specialist context, semantic clustering of ideas or guarantee of deduplication across every local attention source. Assessment templates ask a question and never execute its implied action.
* Feedback aggregates have conversation retention. Backlog deduplication is per label, which can conflate separate causes. There is no dedicated Engineering Manager aggregate reasoning tool or automatic capture of personal regression examples. Validate the full operator experience and failure taxonomy before broadening access.

**Decision requested before installation** — review and accept the remaining gaps, confirm the desired privacy and adviser scope, and approve a supervised host rehearsal. Keep paid assessments disabled until separately approved.
