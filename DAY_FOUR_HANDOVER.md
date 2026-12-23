# QUICK START FOR STEPHEN

Aurora 0.4.0 · [Day 4 PR #20](https://github.com/leasks/daily-habits/pull/20) is stacked on [Day 3 PR #19](https://github.com/leasks/daily-habits/pull/19). Neither branch was merged. No production change was made.

**Start here on Ubuntu.** Use your private SSH session as the ordinary login user. Run blocks separately, in order. Stop on any unexpected result. Keep the session open for the reviewed commit pin. The separate deployed tree is /opt/aurora.

## 1. Check the installed release

```bash
cd ~/aurora-source && make version
```

Compare the deployed marker with the source version. Expect Day 3 on schema 9 or Day 2 on schema 8. If using a manual Week 1 deployment, complete [the Git transition](docs/MIGRATE_TO_GIT.md) first. Never rerun setup, deploy or bind on the existing installation.

```bash
git status --short --branch
git remote get-url origin
make health
sudo systemctl list-timers --all 'aurora*' --no-pager
sudo -u postgres psql -X -h /var/run/postgresql -p 5432 -d aurora -c 'SELECT max(version) FROM aurora_versions' -c 'SELECT count(*) FROM activities' -c 'SELECT count(*) FROM knowledge'
```

Expect leasks/daily-habits, a clean working tree, correct owner, worker lock, original timers and a recognisable release. Record counts privately. Health checks the local machine and uses sudo. Use a source checkout matching your installed driver for this first check.

**Still on Day 2?** The conservative route is [Day 3 sections 1–5](DAY_THREE_HANDOVER.md) from its branch, then return here. Leave both optional inputs off. The 0.4 driver also accepts schema 8 and applies 009 and 010 sequentially. A direct upgrade skips the opportunity to verify Day 3 separately. Day 2 needs the current 0.4 release driver for any later rollback against schema 10.

## 2. Fetch and review without merging

```bash
cd ~/aurora-source
git fetch origin refs/heads/feature/aurora-day-three:refs/remotes/origin/feature/aurora-day-three
git fetch origin refs/heads/feature/aurora-day-four:refs/remotes/origin/feature/aurora-day-four
git log --oneline origin/feature/aurora-day-three..origin/feature/aurora-day-four
git diff --stat HEAD origin/feature/aurora-day-four
git diff HEAD origin/feature/aurora-day-four -- Makefile scripts sql systemd requirements.txt requirements-mailopoly.txt
git diff HEAD origin/feature/aurora-day-four -- app tests .env.example
git rev-parse origin/feature/aurora-day-four
```

Compare the full SHA with PR #20. Tests and migrations execute code. Review before continuing. For a first checkout of the Day 4 branch use the next block. If that local branch already exists, switch to it and inspect any divergence first. Do not reset local changes.

```bash
git switch --create feature/aurora-day-four --track origin/feature/aurora-day-four
pin=$(git rev-parse HEAD)
test "$pin" = "$(git rev-parse origin/feature/aurora-day-four)"
printf '%s\n' "$pin"
git status --short --branch
make version
```

## 3. Run the offline demo and plan

**The offline demo needs no Mailopoly SDK, key or requirements-mailopoly.txt.** If pip reported that file missing after installing the development dependencies, skip the optional install. From the reviewed Day 4 source checkout with a working development venv, run just the demo.

```bash
cd ~/aurora-source && make intelligence-demo
```

Expect 14 simulated exchanges with route labels. If the development venv is absent or incomplete, set it up below and retry the demo. Keep the live venv separate.

```bash
cd ~/aurora-source
test -x .venv/bin/python || python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pip check
make intelligence-demo
```

**Optional Mailopoly test coverage.** The SDK enables the mock transport and discovery tests. Skip this whole block for the ordinary demo. The file is tracked in the Day 4 source root. If it is missing, check `pwd`, `git status --short --branch` and `git ls-tree HEAD -- requirements-mailopoly.txt`. An empty listing means the checked-out commit lacks the file. Return to section 2 to review the branch. If Git lists a locally deleted file, inspect the change before restoring it.

```bash
cd ~/aurora-source
devpins=$(mktemp)
.venv/bin/python -m pip freeze > "$devpins"
.venv/bin/python -m pip install -c "$devpins" -r requirements-mailopoly.txt
.venv/bin/python -m pip check
```

**Upgrade plan.** After the demo, use the reviewed pin from section 2 in the same shell.

```bash
cd ~/aurora-source
make upgrade-plan TARGET="${pin:?Review the target first}"
```

The plan checks a fresh Git archive and the live file manifest where installed. Verify the SHA, changed files, dependencies and offline tests. No sudo or deployment occurs in this step.

**Retrying after a failed test.** If `test_real_git_dry_run` reported `fatal: bad object` in a temporary pytest repository, the earlier test picked up the server's deployed SHA. Keep the DEPLOYED marker intact. In a clean Day 4 checkout, fetch the corrected branch as in section 2, inspect the diff, then run `git merge --ff-only origin/feature/aurora-day-four` on that same branch. Reset the shell variable with `pin=$(git rev-parse HEAD)` and repeat the plan. An old pin reruns the old test. A Git error in the source checkout before tests start needs separate investigation.

## 4. Verify recovery before upgrading

```bash
sudo -u postgres env RETENTION_DAYS=9999 /opt/aurora/scripts/backup.sh
sudo ls -lt /var/backups/aurora
```

Wait for PASS. Use only a trusted local dump. The following rehearsal creates a private copy under your login and a disposable PostgreSQL cluster. Secure the copy after the rehearsal and keep a separate encrypted backup.

```bash
umask 077
rehearsal=$(mktemp -d)
latest=$(sudo find /var/backups/aurora -maxdepth 1 -type f -name 'aurora-*.dump' | sort | tail -1)
sudo cat "${latest:?No backup found}" > "$rehearsal/backup.dump"
scripts/restore.sh --trust-dump "$rehearsal/backup.dump"
```

Review counts and the isolated restore PASS. For issues see [backup and recovery](docs/BACKUP_AND_RECOVERY.md).

## 5. Install the reviewed release and verify continuity

Use a maintenance window between timer runs. No second worker or foreground webhook should be active. Enter TEST and then the displayed twelve SHA characters only when the proposed target matches your reviewed pin. The driver snapshots code, records service states, backs up again, migrates transactionally and restarts previously active units.

```bash
cd ~/aurora-source
make upgrade TARGET="${pin:?Repeat the reviewed plan}"
make version
make health
sudo systemctl status aurora.service --no-pager
sudo systemctl list-timers --all 'aurora*' --no-pager
sudo journalctl -u aurora.service -u aurora-jobs.service -u aurora-calendar-sync.service -u aurora-backup.service -n 40 --no-pager
sudo -u postgres psql -X -h /var/run/postgresql -p 5432 -d aurora -c 'SELECT max(version) FROM aurora_versions' -c 'SELECT count(*) FROM activities' -c 'SELECT count(*) FROM knowledge' -c 'SELECT count(*) FROM work_checkins' -c 'SELECT count(*) FROM email_progress'
sudo -u aurora make -C /opt/aurora intelligence PERIOD=today
```

Expect 0.4.0, schema 10, existing owner, worker, schedules and comparable counts. Check the next backup and calendar job in the journal. In the existing private Telegram chat send these separately.

```text
/version
/status
/today
/commitments
/memory
/emailstatus
/ai
/intelligence today
```

Check familiar data, queue and current processing policy. No AI upgrade consent is inferred. If AI_PROCESSING_MODE was absent, LEGACY retains existing classification, coaching and voice choices. Review old pending items before enabling paid work.

## 6. Choose AI settings and budget

Use the existing protected file. Keep working model settings and secrets. Verify actual account model access, support for structured Responses and current prices using [configuration](docs/AI_CONFIGURATION.md) and [cost controls](docs/AI_COSTS.md). The public OpenAI documentation was blocked in development. Never paste a key into chat or the shell.

```bash
sudoedit /etc/aurora/aurora.env
```

For a cautious initial configuration, edit the relevant lines once. Existing Telegram preferences take precedence over AI_PROCESSING_MODE and RESPONSE_MODE. Keep your existing OPENAI_API_KEY or enter the raw key privately in the editor. Below is an **optional** USD 15 monthly plan. Use only if you choose these limits, preserving any tighter limits you want to retain.

```dotenv
AI_PROCESSING_MODE=local
DAILY_BUDGET=0.75
MONTHLY_BUDGET=15
CONVERSATION_DAILY_CAP=0.60
REQUEST_RESERVE=0.05
WORKDAY_AI_ENABLED=false
BRIEFING_AI_ENABLED=false
```

Set INPUT_USD_PER_MILLION and OUTPUT_USD_PER_MILLION to verified positive rates, using the highest applicable rate for each direction. Set VOICE_USD_PER_MINUTE separately if known. Omit unknown prices. Unpriced attempts keep their reservation. Set VOICE_ENABLED=false if you want no audio sent to OpenAI. Otherwise voice is independent even in LOCAL. COACHING is only needed for the legacy advice path and /coach.

```bash
sudo systemctl restart aurora.service
cd ~/aurora-source
make health
sudo -u aurora make -C /opt/aurora intelligence PERIOD=month
```

**Activation sends eligible personal text and relevant personal history to OpenAI.** It may include manually entered activity titles, transcript-derived activities, open manual commitments, explicitly shared facts and recent eligible exchanges. Remove sensitive inputs first. Use these private Telegram commands one at a time when ready.

```text
/ai first
/mode chief
/ai
/intelligence today
```

Expect AI_FIRST and CHIEF. /ai smart reduces simple capture calls. /ai local stops external conversational processing. To stop all paid processing, set DAILY_BUDGET=0 in the protected file and restart the worker.

## 7. Teach Aurora what matters

```text
/onboard
/onboard pause
/onboard status
/onboard resume
/onboard skip
/profile
/memory
/preferences
/projects
/people
/ambitions
/values
/goals
```

Use the interview controls as needed. Answer one question, check its proposed fact and reply yes or no. Use /onboard resume after an interruption. /share followed by the actual profile number allows that fact into eligible AI context. /private followed by the number withdraws it. /remember ID followed by a correction makes it private again. /forget ID asks for confirmation. See [knowledge](docs/PERSONAL_KNOWLEDGE.md), [onboarding](docs/ONBOARDING.md) and [experiments](docs/EXPERIMENTS.md).

## WHY AI USAGE WAS LOW

The previous design kept most phrases and factual questions local. A note could trigger background classification without changing the visible reply. A narrow set of advice prefixes, COACHING, key and budget checks controlled the “Advice pending.” path. Its structured output often selected prewritten next steps. /coach could generate original text. Full reservations also remained charged after cheaper priced calls. These are code findings. The production key, provider failures and actual spending history were never inspected.

| Before | With enhanced processing |
|---|---|
| Local wording for ordinary conversation | A validated model reply for eligible conversations, plus deterministic receipts where available |
| Prefix-gated advice selection | Open personal questions and /ask with larger evidence budget |
| Limited visibility into useful output | Separate attempted, completed, validated, generated and delivered counts |
| Local Workday and email | Local by default, explicit Workday aggregates only, email excluded |
| Full reservation held for every call | Reconcile valid priced usage, retain unknown spend |

Read [the audit](docs/AI_ARCHITECTURE_AUDIT.md) for route details.

## HOW TO KNOW AI IS ACTUALLY WORKING

This optional acceptance test uses your real Telegram chat and may incur API charges. First run /intelligence today. Use a true low-sensitivity priority and an appropriate existing activity. The following example assumes the prototype really is your priority. Substitute your actual facts.

```text
/priorities Finish the Aurora prototype
/profile
```

Read the actual fact number. For example, only if the number is 3, send /share 3. Then send each line separately, waiting for the preceding reply.

```text
/ask Should I start another software project this week given my current priority?
/why
What would make you change your recommendation?
/why
/intelligence today
/intelligence week
/intelligence month
```

Check that the reasoning reply uses the right evidence and the follow-up understands the trade-off. Expect a new ask and a chat attempt, validated output, delivered AI increments and provider token counts. Check the USD estimate with actual configured rates and compare with provider usage. /why should show generated, delivery and evidence categories. A model can omit a relevant reference or make a mistake. A fallback, missing token data or generic answer needs investigation. /private 3 withdraws the example permission if that is the correct number.

For a privacy check leave WORKDAY_AI_ENABLED=false. If Workday is enabled, use /workday to review an existing debrief, then /why. Check /emailstatus and /why. Expect local routes without a new model call. Do not use a confidential example to test this. Inspect /insights week and /experiments separately. For scheduled synthesis, choose BRIEFING_AI_ENABLED=true only after reviewing privacy, restart aurora.service and compare the next normal digest with /intelligence. No new timer is required.

### Optional controlled model evaluation

From the source checkout, this sends only synthetic examples after showing the estimate. Use a dedicated test key, current rates and a small ceiling at or below USD 0.50. Decline LIVE to cancel. No system configuration or production records are used.

```bash
cd ~/aurora-source
make intelligence-live-eval
```

Read the three actual answers against the criteria in [intelligence](docs/INTELLIGENCE.md). The offline demo uses mocks and cannot establish live quality.

## 8. Guided Mailopoly verification

[Provider support guidance and staged instructions](docs/MAILOPOLY.md) supersede the Day 3 separate-client procedure. Support confirms a developer key with Read only and one Bearer prefix. Permission may cover the entire connection. Never include an employer account. Live success, row identity and read-state safety remain unverified.

If the optional SDK is missing, first review a constrained dry run. Skip installation if already present. Stop on any replacement, removal or conflict.

```bash
cd ~/aurora-source
cat requirements-mailopoly.txt
livepins=$(mktemp)
/opt/aurora/.venv/bin/python -m pip freeze > "$livepins"
/opt/aurora/.venv/bin/python -m pip install --dry-run -c "$livepins" -r requirements-mailopoly.txt
```

Only after a clean dry run, if needed, install the reviewed version.

```bash
sudo -H /opt/aurora/.venv/bin/python -m pip install -c "${livepins:?Repeat dry run}" 'mcp==1.30.0'
sudo -u aurora /opt/aurora/.venv/bin/python -m pip check
```

In Mailopoly Settings → Security → Connected AI assistants, create a named expiring Read-only key without Write or Send. Prepare an isolated personal test mailbox with only synthetic examples, a sent and unread received item today UTC at distinct times. If replacing an active configuration, stop scheduling first, restart the worker and allow any running sync to finish.

```bash
sudoedit /etc/aurora/aurora.env
```

Set MAILOPOLY_API_KEY to the raw key alone and MAILOPOLY_ALLOWED_ACCOUNTS to the single exact test address. Check these values.

```dotenv
MAILOPOLY_ENABLED=true
MAILOPOLY_MCP_URL=https://mcp.mailopoly.com
MAILOPOLY_SEARCH_VERIFIED=false
MAILOPOLY_SCHEDULED=false
MAILOPOLY_CONTENT_MODE=metadata
```

Run the stages separately. The first is local, discovery contacts Mailopoly without search, and the last requires separate confirmation.

```bash
sudo -u aurora make -C /opt/aurora email-verify
sudo -u aurora make -C /opt/aurora email-verify STAGE=discover
```

Check the selected active count and compatible inputs. Record native folders, order and unread flags without opening the messages. Only then continue.

```bash
sudo -u aurora make -C /opt/aurora email-verify STAGE=search
```

Confirm READ ONLY and SEARCH SYNTHETIC only when accurate. Refresh the mailbox list, compare flags and folders, and answer the prompts. Repeated API answers alone do not prove unread preservation. No database rows or checkpoints are written. A missing account cannot be replaced by the requested filter. Leave search off on any uncertainty. Even after a clean sample, scheduling is a separate decision. Read the [readiness guide](docs/MAILOPOLY.md) before manually setting MAILOPOLY_SEARCH_VERIFIED=true, previewing, and later considering a manual sync. The verifier never enables either switch.

## 9. Optional Workday intelligence

Use sudoedit to set WORKDAY_ENABLED=true for local capture. Set WORKDAY_PROMPT=off for manual capture only. To allow selected high-level counts and durations in enhanced modes also set WORKDAY_AI_ENABLED=true and WORKDAY_AI_CONTEXT=aggregates. Keep all work text high-level. Voice transcription is separate.

```bash
sudoedit /etc/aurora/aurora.env
sudo systemctl restart aurora.service
sudo -u aurora make -C /opt/aurora workday-preview
```

Use /workday, then a genuine broad summary. Use /why to check the route. For corrections see [Workday](docs/WORKDAY_DEBRIEF.md).

## 10. Roll back compatible application files only

Inspect the current state first. A failed upgrade may already have recovered automatically. For a completed upgrade verify that the previous snapshot is the intended one. Drain pending interactions. Use /ai local and disable paid processing, optional synthesis and scheduled mail before reverting. Earlier releases ignore Day 4 privacy preferences. Keep DAILY_BUDGET=0 until you have reviewed the older release's exposure. Keep a verified backup.

```bash
cd ~/aurora-source
make version
make health
sudo cat /opt/aurora-releases/previous
sudoedit /etc/aurora/aurora.env
sudo systemctl restart aurora.service
```

Only for an intended rollback, use the **Day 4 checkout** and type ROLLBACK after review.

```bash
make rollback
make version
make health
```

Schema 10 and stored information remain. This never rewinds the database. Earlier code cannot edit the new features. Preserve snapshots after any failed recovery. See [rollback](docs/ROLLBACK.md).

## Review record

Subsequent release fix · the planner reads the deployment marker from the installation selected at runtime. The isolated Git fixture now checks it sees no deployment. The added regression test brings the suite to 350 tests with the optional SDK installed.

- Day 3 base c237b788724b372c81371d31a74799ddb4636367. Branch feature/aurora-day-four. Review [PR #20](https://github.com/leasks/daily-habits/pull/20). After #19 lands, inspect the comparison with main. If only Day 4 remains, use Edit on #20 and change the base to main. If Day 3 was squash-merged and duplicate changes appear, review a separate clean branch carrying the Day 4 commits before changing the PR. Never force-push or merge automatically.
- Static review covered routing, permissions, strict output handling, budget locking, migrations, backup and release controls. The baseline passed 236 tests. The updated suite passed 349 tests with disposable PostgreSQL, including 55 synthetic evaluation cases, 83 Mailopoly tests, a populated Day 3 migration replay, owner isolation and an isolated backup restore and transfer rehearsal.
- make lint, pip check, user-mode systemd verification, Workday preview, original demo, conversation demo, passive capture demo and intelligence demo passed. Providers and Telegram were simulated. No personal data or paid calls were used.
- The unprivileged upgrade planner fetched the remote archive at 0a715008891c256fb04995d1bf3b69be88bc3f2c and passed all 349 tests in 75.33 seconds. The Cloud machine has no installed /opt/aurora to compare. Subsequent changes are documentation only. The 14-turn demo also passed with the optional requirements file absent and MCP imports blocked. All 22 Bash blocks were syntax-checked. Repeat the plan on the target server.
- Outstanding checks include real model availability, rates, semantic quality and latency, Mailopoly account scope and unread flags, Ubuntu identity, privileged deployment, live Telegram, calendar and system timers. No live service was tested or deployed. See [Day 5](docs/DAY_FIVE.md).
