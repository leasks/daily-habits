QUICK START FOR STEPHEN
=======================

**Recommendation — supervised pilot after review and a matching local dry run.** The offline checks support a controlled upgrade. Keep the current model, pricing, grants and limits. Monitor the first two days before relying on conversational writes. Two decisions by the same configured model can still agree on a mistake. A prose guard can miss a claim or reject useful wording. Live model quality, Ubuntu service behaviour and real Telegram delivery remain unverified.

| Release detail | Reviewed value |
|---|---|
| Branch and review | `feature/aurora-day-twelve` into `main` · [draft PR #33](https://github.com/leasks/daily-habits/pull/33) |
| Remote starting point | `f7b4d894bf7c62b23e4dd4f0dc4528610dc0f7bc` · reviewed 0.12.0 |
| Exact executable pin | `2b853b9dfb7dd2e9de20c458fb99ef07b7b05916` |
| Managed manifest SHA-256 | `1821dbe681e170ecd53c151ffe0dcd6ef5fd5e32f87679aa830126e02ade7703` · 161 files |
| Result | 0.12.1 · schema 19. No new migration, service, permission, environment variable or dependency |
| Starting points | 0.12.0 or AI diagnostics 0.11.2.1 on 19. Original 0.11.2 on 18 takes the existing additive migration 019 |

Chief operations get a separate authorisation check. Adviser replies can use natural numerical advice and exact user attribution. Aurora calculates the diagnostic report locally. Private family answers can become confirmed, editable notes. Participation counts concurrent learning without extending a run. [Worker transcript and database outcomes](docs/DAY_TWELVE_DEMO.md) · [command inventory](docs/CAPABILITY_REGISTRY.md) · [routing](docs/CONVERSATIONAL_ROUTING.md) · [tool scope](docs/ADVISER_TOOLS.md).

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

Require healthy polling, leasks/daily-habits origin and a matching reviewed installation. The earlier diagnostic executable was 6ef1fb792165ce1c236f8b6bebd096b7465a7a66. The earlier 0.11.2 executable was e74c0743c6e53c4e8abc01717ee987d2e346d32c. The earlier 0.12.0 executable was 14ff2a82438f5c96705fa49d7d5e759e456d1d04. If running diagnostics, stop any inspection session with `installed ai-capture-stop`. Keep the commissioning timer disabled and all builder work idle.

## 2. Select and check the exact executable

This pin is the executable commit. The later handover commit changes documentation only. Use the same shell for the maintenance commands. If any check fails, stop and investigate before running another block.

~~~bash
pin=2b853b9dfb7dd2e9de20c458fb99ef07b7b05916
base=f7b4d894bf7c62b23e4dd4f0dc4528610dc0f7bc
test -z "$(git status --porcelain)" &&
git fetch --no-tags origin feature/aurora-day-twelve &&
git merge-base --is-ancestor "$pin" FETCH_HEAD &&
git merge-base --is-ancestor "$base" "$pin" &&
git diff "$base" "$pin"
~~~

If starting on diagnostics, also review `git diff ad1166c70e981f8df0723224041bd5407df22aa7 "$base"`. From 0.11.2 review `git diff e74c0743c6e53c4e8abc01717ee987d2e346d32c "$base"` including additive migration 019. Only proceed after inspecting the changes.

~~~bash
git switch --detach "$pin" && test "$(git rev-parse HEAD)" = "$pin" &&
.venv/bin/python -m pip check && make lint && scripts/verify_units.sh &&
make reliability-acceptance && make reliability-demo &&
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
sudo -u postgres env RETENTION_DAYS=9999 /opt/aurora/scripts/backup.sh > "$work/backup.log" &&
cat "$work/backup.log" &&
archive=$(awk '/^PASS backup / {print $3}' "$work/backup.log")
echo "$archive"
~~~

Check the path matches the newly created archive. Keep an independent protected copy. Only restore a trusted dump. The following command verifies it in a throwaway cluster as your ordinary user.

~~~bash
[[ "$archive" =~ ^/var/backups/aurora/aurora-[0-9]+T[0-9]+Z.dump$ ]] && sudo cat "$archive" > "$work/backup.dump" &&
scripts/restore.sh --trust-dump "$work/backup.dump"
~~~

Require PASS. Preserve the private work directory and unit snapshot throughout the maintenance window.

## 4. Upgrade and verify

Only after review, type TEST and then 2b853b9dfb7d when prompted.

~~~bash
test "$(git rev-parse HEAD)" = "$pin" && test -z "$(git status --porcelain)" &&
test -s "$work/backup.dump" &&
units pause && make upgrade TARGET="$pin" &&
make version && make health && sudo sha256sum -c "$work/settings" &&
installed polling-status && units ledger
sudo -u postgres psql -XAt -d aurora -c 'SELECT max(version) FROM aurora_versions'
installed ai-capture-status
installed ai-errors HOURS=48
systemctl list-timers --all 'aurora*' --no-pager
~~~

Expect the executable marker, schema 19, unchanged settings, healthy polling and no capture. Check /version, /ai, /goals, /commitments, /calendarstatus and /emailstatus in the private chat. Check the existing private Ledger and the manual participation rows under Time. Preserve timer states, Mailopoly attestations, holiday rules, work exclusions, profile grants and Telegram binding. Optional builder sockets remain paused. Do not start the builder, change Codex authentication, enable scheduled execution or API fallback.

## 5. Preserve configuration and control spending

Leave the managed file in place. No application setting needs changing for this upgrade. Check the existing values privately with `sudoedit /etc/aurora/aurora.env` if required. Do not paste credentials into a terminal transcript. Stephen’s intended configuration includes the following values. They are operator choices, independent of the source defaults.

~~~dotenv
AI_PROCESSING_MODE=ai_first
LLM_MODEL=gpt-6-luna
DAILY_BUDGET=1
MONTHLY_BUDGET=15
CONVERSATION_DAILY_CAP=0.60
EVALUATION_MAX_USD=0
BUILDER_SCHEDULED_ENABLED=false
BUILDER_ALLOW_API_FALLBACK=false
~~~

Preserve model overrides, verified pricing, the provider key and voice settings. Keep existing grants and data sources intact. Keep the supervised builder idle with execution disabled. Leave its credentials and login alone. No Hermes service is required.

* Check /ai for the saved owner mode. ADVISER_AI_ENABLED and ADVISER_QUESTION_CONTEXT=screened_personal allow screened direct questions. CLASSIFICATION_MODEL selects the semantic role when set. REASONING_MODEL can override the adviser. Existing conversational and review overrides remain available.
* Professional wording still requires PROFESSIONAL_QUESTIONS for the adviser. To analyse real usage, Engineering also needs ENGINEERING_DIAGNOSTICS and AI_DIAGNOSTICS_ENABLED. PRODUCTIVITY_CONTEXT separately permits the Strategy time breakdown. Both optional tools default off. Enable only after deliberately approving the [fields](docs/ADVISER_TOOLS.md). After a deliberate change restart with `sudo systemctl restart aurora.service` and repeat the health and polling checks. Existing profile grants are separate.
* In AI First a normal log usually costs one classifier call. A candidate chief change with a valid quotation can add one metered check for the batch. The verifier receives the screened current message, time, subject summary and proposed effects. The same configured model may be used. A consultation can add generation and one repair. Each call must fit the existing caps. Reservations and missing costs can reduce available headroom. Failure to verify blocks the change.
* A voice message can leave the server for separately authorised transcription before text screening. For sensitive material use private text controls and omit names. A confirmed family note stores the owner’s exact wording. Deleting the attachment leaves normal short-lived conversation copies, Telegram history and earlier backups subject to their own retention policies.

## 6. What changed and how it was checked

The starting worker reproduced the unintended commitment with the supplied erroneous classifier output. The isolated direct validator reproduced all seven wording cases. An included learning activity gave zero under the previous filtered accounting. Other rows describe code-path findings or risks. No rejected production response was reconstructed.

| Before | 0.12.1 behaviour | Offline evidence and remaining check |
|---|---|---|
| Verbatim “Ask my Engineering Manager…” accepted as commitment authority | A separate request checks each effect. Consult suppresses the write, confirm offers one explicit choice, decline and failures block it | test_no_authority_by_default, test_misclassified, test_confirmation, test_verifier_budget. Check both model judgements live. Existing #14863 stays untouched |
| Reported, quoted, hypothetical and negative wording could be mistaken for consent | Verifier sees the whole screened input. A restricted family projection also rejects embedded directives | test_projection_cannot_elevate_reported_speech and test_misclassified. Screening cannot capture every paraphrase |
| Clear future instructions and combined requests risked unnecessary friction | A verified explicit instruction can proceed immediately. A separate consultation keeps its own target. Missing reminder time prompts clarification | test_authorised, test_one_write_one_consult, test_no_time_invented and test_eleven.test_reminder. Confirm actual dates and target |
| “Try 3 sets of 8 reps.” accepted | Still accepted | test_proposals runs across six roles. Review actual programme suitability |
| “There are 3 changes worth trying.” rejected | Accepted as general advice | test_proposals. Try a fresh engineering question |
| “You could try 2 sessions of twenty minutes each.” rejected | Direct recommendations permit written durations | test_proposals. Check variants and rest intervals |
| “You reported 5 failures in 6 adviser requests.” rejected | Allowed with exact current attribution. Altered values rejected | test_attribution_worker and test_unsupported. Paraphrases can need repair |
| “Aurora rejected 97 of 100 adviser requests yesterday.” accepted | Unsupported history rejected. Local renderer supplies actual totals | test_unsupported and test_metrics. Compare real request samples |
| “Your failure rate is 93%.” accepted | Rejected and targeted for repair | test_repair_restart and test_demo. Check /why |
| “Yesterday’s run lasted 75 minutes.” accepted | Unsupported personal measurements rejected | test_unsupported. Other language remains fallible |
| False receipts and claims of inspecting logs | Reject known high-risk claims. Only executed application operations produce trusted receipts | test_unsupported and test_competing_question. Confirm the saved state independently |
| Restart lost targeted repair context | Rebuild feedback from allowlisted metadata and reuse the single repair key | test_repair_restart interrupts the worker before repair. No raw rejected output is needed |
| Completed-only filter missed real invalid outputs. Group limit biased rates | Whole-window totals include provider responses, invalid output, transport failures, labelled repairs and unknown attempts. The leading ten groups and eight reasons are detail only | test_metrics uses 46 distinct groups, 41/45 validated responses and two successes in four resolved repairs. test_diagnostic_revoke and test_evidence_survives_generation_failure cover withdrawal and fallback |
| Included activity disappeared under another domain | Keep established clock unions and effort. Show manual participation separately, including unplaced, estimated, concurrent and unresolved evidence | test_domain_clock, test_estimates_cross_day, test_midnight_parent, test_revise_parent and test_combined. Verify real domain selection |
| Fixed outdoor suggestion for every family reply | Ask to attach the actual owner note locally. Confirmation, revision, replacement, cancellation and deletion are explicit | test_local_family, test_no_family_note and test_family_consult. Check one current family item |
| Shortening could lose the goal or equipment and propose remembering the wrong turn | Carry the two prior eligible turns, then display the proposed preference before saving | test_continuity reconnects before refinement. No automatic profile sharing |
| Concurrent logging plus a goal check and a coach request could leave progress unaddressed | Both logs persist first. A local review reports confirmed links and leaves new progress unconfirmed. Advice failure preserves the receipt | test_combined and make reliability-demo. Check for missed secondary intents |

## 7. Telegram acceptance and /why

Use genuine activities and intended changes on the home server. The offline demos are preferable for invented records. With a paid configuration, normal AI First messages incur usage.

1. In the first hour compare /version, /ai, /commitments, /goals and /intelligence today with the preflight state. Ask “Ask my Engineering Manager to review Aurora’s reliability.” Expect advice when authorised, with no new commitment. Inspect /why immediately, then compare /commitments. Decline any unwanted save prompt.
2. Ask the Fitness Coach for an upper-body programme. If asked, give your actual equipment. Try “Make that a little shorter so I can fit it around running.” Check goal, equipment, sets, reps, rest and absence of a workout receipt. “Remember that equipment for next time” should show the intended preference. Decline unless it is correct.
3. After a real family commitment asks about enjoyment, try a general suggestion. Confirm only if the exact wording should persist. Check /commitments, then “change the note” or “remove the note” on a single current family item. /familyforget ID removes the attachment. Say cancel to leave the private flow.
4. On the first day, log an actual concurrent activity. For a 40-minute run including 25 minutes of listening, ask for weekly learning time. Expect 25 minutes of additional learning participation if mapped to learning. A positioned run contributes 40 minutes to the clock union. A duration with no placement stays unplaced. Check /timeline, /unplaced and the Ledger. Ask “Was today productive?” with the Strategy grant if desired.
5. During the second day, ask “Ask my Engineering Manager to review Aurora’s AI reliability over the last 48 hours. Explain the main failure categories, how successful automatic repairs have been and recommend the three highest priority improvements.” Check for a local report or a specific permission explanation. Separate a proposed 95% target from actual results.

Use /why on the most recent eligible turn. Look for the intent, attempted operations, record or no record, tool, model, costs and validation outcome. When metadata is enabled, an initial rejection and automatic repair have separate entries with the failed field or reason. A budget block, provider timeout, disabled permission or missing evidence has a distinct explanation. Older unlabelled calls cannot recover a missing reason. Read the local reports for more detail.

~~~bash
installed ai-errors HOURS=48
installed ai-errors ROLE=adviser HOURS=48
installed ai-diagnostics HOURS=48
# Replace the example with a retained diagnostic ID from the report
installed ai-error ID=D85686B466737
~~~

A reporting window closes before its adviser reply and any repair. The report counts individual requests, including separate authorisation checks. The validation denominator is completed responses. Repair success uses labelled resolved repairs. The current installed version does not identify the version behind every historical request. Compare equivalent periods and inspect sample sizes. Track unexpected writes, missing intents, useful first answers, repairs, latency and estimated spend separately. Stop the pilot and use /ai local for text on any unexpected write or disclosure. Voice remains separately controlled.

## 8. Optional operator evaluation

These previews are free. They show configured models, permission state, request ceiling, reservation and cap. The development checkout had no configured prices and reported unpriced with a zero cap. No paid evaluation ran.

~~~bash
installed ai-evaluation-preview CASE=day12-smoke
installed ai-evaluation-preview CASE=day121
installed ai-evaluation-preview CASE=day12
~~~

The smoke suite allows at most four requests. Day 12.1 allows eleven across eight synthetic packets, including three possible repairs. The broader Day 12 suite allows eighteen. The new suite checks positive and negative authority, diagnosis, equipment and combined logging. It replays captured mock worker inputs independently, with no owner data retrieval, real execution, Telegram delivery or builder invocation. It records metering in the normal usage ledger. These test calls can therefore appear in later usage reports.

For a deliberately paid run only, verify prices and the necessary existing grants. For example, set EVALUATION_MAX_USD=0.10 with `sudoedit /etc/aurora/aurora.env` only if USD 0.10 is your chosen maximum and the preview fits. Recheck the preview using the installed command. Stop if pricing is absent or the reservation exceeds that ceiling. Existing conversation, daily and monthly budgets still apply. The interactive command asks for PAY FOR SYNTHETIC TEST.

~~~bash
installed ai-evaluation CASE=day121
~~~

Reset EVALUATION_MAX_USD to zero immediately afterwards and verify with the preview. Inspect the synthetic answers, role and route choices, independent verdicts, validation and repair results, estimated costs and latency. An accepted schema cannot demonstrate usefulness. There is no measured live completion rate for this build.

## 9. Rollback and recovery

Drain work and turn off paid processing and private capture. Review `make version` and `make health` first in case automatic recovery already ran. Use the same pinned 0.12.1 checkout. For a later maintenance window, repeat the preflight and section 3 with a fresh private directory, log and isolated restore. Do not overwrite a snapshot while optional units are paused.

~~~bash
prior=$(sudo cat /opt/aurora-releases/previous)
if [[ "$prior" =~ ^[0-9]+T[0-9]+Z-previous$ ]]; then
  sudo cat "/opt/aurora-releases/$prior/DEPLOYED"
fi
~~~

Verify that marker is the intended compatible release. Only then type ROLLBACK when prompted.

~~~bash
test "$(git rev-parse HEAD)" = "$pin" && units pause && make rollback &&
make version && make health && installed polling-status && units ledger
~~~

This restores managed code and leaves the schema at 19. Keep the backup, marker and unit snapshot until verified. An older worker lacks independent verification, can display the new note representation differently, and cannot safely resolve new pending confirmations. Discard outstanding prompts before rollback and recheck access before resuming. If health fails, leave affected services stopped, keep the failed snapshot and verify the trusted dump in isolation. Do not overwrite the live database or rebind Telegram.

## 10. Verification and remaining risks

The remote release planner fetched the executable SHA above and ran its archive against disposable native PostgreSQL. It checked the managed manifest before and after testing. **1,377 passed, zero skipped, one warning** in 146.73 seconds. The warning concerns the Starlette test client’s deprecated httpx integration. The additional named checks below overlap with the complete suite.

| Check | Outcome |
|---|---|
| make reliability-acceptance and reliability-demo | 65 and 1 passed |
| make day12-acceptance and conversational-chief-demo | 70 and 1 passed |
| make ai-first-acceptance and chief-of-staff-acceptance | 196 and 165 passed |
| make chief-of-staff-week-demo and ai-diagnostics-demo | 2 and 2 passed |
| make ledger-test | 27 passed, same deprecation warning |
| make lint, pip check, scripts/verify_units.sh, make chief-of-staff-check | Passed. Ruff, format, shell syntax and ShellCheck included. Systemd used development user-mode verification |
| Calendar, Mailopoly, Strava, owner isolation, permission changes and existing safety tests | Included in the full suite. Synthetic records and mocked integrations |
| Populated upgrades, migration replay, backup and restore | Existing schema 18 to 19 and 19 replay passed. Real synthetic custom dump verified in an isolated cluster |
| Managed upgrade and rollback | Host operations simulated for supported releases including 0.11.2, 0.11.2.1 and 0.12.0, with and without Ledger. No actual host rotation |
| make upgrade-plan with the full remote pin | Passed. Dry run only. Fingerprint also calculated independently from the managed files |
| Free previews | day12-smoke, day121 and day12 passed. No provider request or live evaluation |

The review compared the production changes with the original remote tip. The independent check is limited to typed chief effects. Routine activity capture and timer handling retain their existing paths. Slash commands and local confirmations retain their own authority. The private note flow can intercept an unrelated reply. Say cancel before a new topic. Notes can become hidden after a commitment revision or restore. Use /familyforget ID to remove the attachment. Reminder scheduling needs an existing commitment and an explicit time. A model that omits a secondary intent entirely leaves nothing for the dispatcher to report.

Counts cover eligible, retained records only. A domain total measures participation, which can overlap even within a domain. Standalone specialist sessions and the older Ledger effort series still exclude included links. A new progress link requires owner review. An ambiguous or missing parent cannot be reconstructed from a duration. General advice without a diagnostic grant cannot establish a cause. Numeric and historical prose checks remain conservative and incomplete. The separate authorisation request can raise cost and latency. No live provider pass rate or production improvement is claimed.

For Day 13, compare labelled, consenting live samples with the synthetic replay. Prioritise independent checks for high-risk semantic disagreements, broader structured attribution, unambiguous reminder follow-ups and a clearer display of concurrent intervals. Keep billing coverage and user-level completion measurements distinct. No merge, deployment, production inspection, account connection, paid model call or builder launch formed part of this release.
