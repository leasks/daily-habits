# Aurora 0.3.0 · Day 3 handover

> Historical instructions for 0.3.0. [Day 4](DAY_FOUR_HANDOVER.md) supersedes the key-format uncertainty and separate-client steps below. Mailopoly support confirmed Bearer authentication and Read-only key setup. Live mailbox verification is still required.

**Review [PR #19](https://github.com/leasks/daily-habits/pull/19) against main. No production changes were made.** You can upgrade the core and try Workday independently. Both new inputs default off. The [official Mailopoly guides](docs/MAILOPOLY.md) were accessible on 22 December 2026. No live account was used.

**Mailopoly decision.** The public endpoint, Streamable HTTP and developer keys in the Authorization header are documented. Keep message searches off until you confirm the exact Bearer format, read-only key scope, personal mailbox identity and unread-state preservation. Section 7 now includes a check that validates search inputs without retrieving messages.

## QUICK START FOR STEPHEN

Use a private Ubuntu SSH session as your ordinary login user. Run each block separately. Stop on an error, unexpected deployment, missing marker, dirty tree, unfamiliar commit or changed requirement. Keep this session open so the reviewed pin stays available.

### 1. Check the installed release first

```bash
cd ~/aurora-source && make version
```

Read the deployed marker separately from the source version. Expect Day 2, schema 8, an existing bound worker and your original timers. If still on Week 1, follow [the historical transition](docs/MIGRATE_TO_GIT.md) with the Day 2 checkout before proceeding. Do not rerun setup, deploy, bind or webhook removal.

```bash
git status --short --branch
make health
sudo systemctl list-timers --all 'aurora*' --no-pager
sudo -u postgres psql -X -h /var/run/postgresql -p 5432 -d aurora -c 'SELECT max(version) FROM aurora_versions' -c 'SELECT count(*) FROM activities' -c 'SELECT count(*) FROM knowledge'
```

Health requests sudo internally. Note the counts privately. Existing credentials, database identity and service state must agree with the running installation.

### 2. Inspect the branch, then switch to the new release driver

```bash
cd ~/aurora-source
git fetch origin refs/heads/feature/aurora-day-three:refs/remotes/origin/feature/aurora-day-three
git log --oneline HEAD..origin/feature/aurora-day-three
git diff --stat HEAD origin/feature/aurora-day-three
git diff HEAD origin/feature/aurora-day-three -- scripts Makefile requirements.txt requirements-mailopoly.txt sql systemd
```

After review, for a clean checkout without an existing local Day 3 branch, run the following. No merge is needed. If the local branch already exists, inspect any divergence before proceeding. Compare the printed full hash to the PR head.

```bash
git switch --create feature/aurora-day-three --track origin/feature/aurora-day-three
pin=$(git rev-parse HEAD)
printf '%s\n' "$pin"
git status --short --branch
make version
```

### 3. Prepare development dependencies, demonstrate and plan

The main runtime requirements are unchanged. Use the existing development venv. A missing one can be recreated here. The optional SDK adds the mock HTTP negotiation test. If restricting the server to Workday, omit the three lines involving devpins. Without the SDK the mock transport and three SDK-dependent schema tests are skipped.

```bash
cd ~/aurora-source
test -x .venv/bin/python || python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
devpins=$(mktemp)
.venv/bin/python -m pip freeze > "$devpins"
.venv/bin/python -m pip install -c "$devpins" -r requirements-mailopoly.txt
.venv/bin/python -m pip check
make workday-preview
make passive-capture-demo
make upgrade-plan TARGET="${pin:?Review the branch first}"
```

Expect synthetic data, five observations from eight search hits, a tentative football match, approximately 7h 15m on Friday and a separate 2–4 hour range. The plan fetches the pinned archive and runs offline tests. Inspect the manifest, changed files and the full proposed SHA. A dependency conflict is a reason to leave Mailopoly off. Never remove the release guard.

### 4. Verify a backup

```bash
sudo -u postgres env RETENTION_DAYS=9999 /opt/aurora/scripts/backup.sh
sudo ls -lt /var/backups/aurora
```

Wait for PASS. For a rehearsal with a trusted local dump, use a private location on a trusted machine with matching PostgreSQL binaries. This block copies sensitive data to your login account. Protect or remove the private copy after review.

```bash
umask 077
rehearsal=$(mktemp -d)
latest=$(sudo find /var/backups/aurora -maxdepth 1 -type f -name 'aurora-*.dump' | sort | tail -1)
sudo cat "${latest:?No dump found}" > "$rehearsal/backup.dump"
scripts/restore.sh --trust-dump "$rehearsal/backup.dump"
```

Expect historical counts and an isolated restore PASS. Keep an independent encrypted recovery copy. See [recovery](docs/BACKUP_AND_RECOVERY.md).

### 5. Upgrade and check existing integrations

Choose a maintenance window outside scheduled jobs. Run as your login user. Enter TEST, then the displayed twelve SHA characters only when the candidate matches the reviewed pin. The driver invokes sudo, verifies the database identity, snapshots files, backs up, migrates transactionally and resumes previously active units.

```bash
cd ~/aurora-source
make upgrade TARGET="${pin:?Repeat the reviewed plan first}"
make version
make health
sudo systemctl status aurora.service --no-pager
sudo systemctl list-timers --all 'aurora*' --no-pager
sudo journalctl -u aurora.service -u aurora-jobs.service -u aurora-calendar-sync.service -n 40 --no-pager
sudo -u postgres psql -X -h /var/run/postgresql -p 5432 -d aurora -c 'SELECT max(version) FROM aurora_versions' -c 'SELECT count(*) FROM activities' -c 'SELECT count(*) FROM knowledge'
```

Expect 0.3.0, schema 9, the same owner and timers, a worker lock and preserved counts allowing for new records. Verify the next calendar import in the journal. In the existing private Telegram chat try /version, /status, /today, /memory and /commitments. Confirm familiar records and that there is no unexpected AI spend. Health reports configuration, not remote availability.

### 6. Enable Workday independently

```bash
sudoedit /etc/aurora/aurora.env
```

Set or replace these keys in the editor. Preserve every existing setting. Change the schedule to suit your week. The jobs timer already runs every minute.

```dotenv
WORKDAY_ENABLED=true
WORKDAY_PROMPT=17:30
WORKDAY_DAYS=0,1,2,3,4
WORKDAY_START=09:00
WORKDAY_END=17:00
```

```bash
sudo -u aurora make -C /opt/aurora workday-preview
sudo systemctl restart aurora.service
make health
```

Use /workday for buttons. For a real working day, give a genuine high-level summary such as “/workday two hours of meetings, 30 minutes strategy”. Use the offline demo for fabricated examples. Try “Only one hour of meetings in the end.” Then /review and /week. Select Day off or /workday skip to suppress a prompt. [Workday guidance](docs/WORKDAY_DEBRIEF.md) covers leave, context and ranges. Text and buttons use local rules. Voice still requires the existing paid transcription setup.

### 7. Optional Mailopoly installation

[Mailopoly’s MCP page](https://www.mailopoly.com/mcp/) and [guide for scheduled jobs](https://www.mailopoly.com/agents/any-agent/) confirm https://mcp.mailopoly.com over Streamable HTTP. A headless client can supply a developer API key in the Authorization header. Aurora uses only that origin. Skip the Switchboard registration steps. Registration requires permission to make changes, which Aurora does not need.

**Before entering a key**, confirm with Mailopoly that the developer key supports `Authorization: Bearer <key>`, reading only and independent revocation. The public pages do not show the literal prefix or key-issuance steps. If any check fails, leave Mailopoly disabled. Use a separate personal-only connection with an active plan or trial. A connection may include all linked mailboxes and apps. Never include employer systems. Your ChatGPT connection cannot authorise Ubuntu. See [provider evidence and limits](docs/MAILOPOLY.md).

If proceeding, install only the optional SDK in the managed venv. First inspect the constrained dry run. Do not accept replacement or removal of existing packages. Use your reviewed dependency file, a trusted package source and a maintenance window. The privileged installation below is an operator step, separate from the release driver.

```bash
cd ~/aurora-source
cat requirements-mailopoly.txt
livepins=$(mktemp)
/opt/aurora/.venv/bin/python -m pip freeze > "$livepins"
/opt/aurora/.venv/bin/python -m pip install --dry-run -c "$livepins" -r requirements-mailopoly.txt
```

After review, use the same constraints and SDK version. Stop if resolution or pip check fails.

```bash
sudo -H /opt/aurora/.venv/bin/python -m pip install -c "${livepins:?Repeat dry run}" 'mcp==1.30.0'
sudo -u aurora /opt/aurora/.venv/bin/python -m pip check
sudoedit /etc/aurora/aurora.env
```

Set MAILOPOLY_API_KEY only in the protected editor. Do not put it in the shell. Set these options alongside the key.

```dotenv
MAILOPOLY_ENABLED=true
MAILOPOLY_MCP_URL=https://mcp.mailopoly.com
MAILOPOLY_ALLOWED_ACCOUNTS=
MAILOPOLY_SEARCH_VERIFIED=false
MAILOPOLY_SCHEDULED=false
MAILOPOLY_CONTENT_MODE=metadata
```

The following commands contact Mailopoly. The second displays private addresses. Check account health, tool discovery and exact mailbox spelling. No message search is enabled yet.

```bash
sudo -u aurora make -C /opt/aurora email-status
sudo -u aurora make -C /opt/aurora email-accounts
```

Enter the exact personal addresses, separated by commas, in MAILOPOLY_ALLOWED_ACCOUNTS. Keep both MAILOPOLY_SEARCH_VERIFIED and MAILOPOLY_SCHEDULED false. Run the next check privately. It retrieves tool definitions and mailbox health and checks two example search pages locally, without making a search.

```bash
sudoedit /etc/aurora/aurora.env
sudo -u aurora make -C /opt/aurora email-status
```

Expect **Local search check · compatible inputs only**. Stop if a selected mailbox is unavailable or the advertised schema rejects the empty query, account, date, sort or pagination inputs. Passing this step establishes input compatibility only.

Follow the [independent operator test](docs/MAILOPOLY.md#operator-verification) on an isolated personal test mailbox containing synthetic messages. Verify the returned mailbox, email source, stable IDs, dates, pagination and unchanged unread flags. Only after success set MAILOPOLY_SEARCH_VERIFIED=true. Keep scheduling off during preview.

```bash
sudoedit /etc/aurora/aurora.env
sudo -u aurora make -C /opt/aurora email-status
sudo -u aurora make -C /opt/aurora email-preview
```

Preview displays counts without committing source records. Investigate any incomplete result. When the preview matches your test mailbox, run one deliberate import and check its status.

```bash
sudo -u aurora make -C /opt/aurora email-sync
sudo -u aurora make -C /opt/aurora email-status
```

To schedule, set MAILOPOLY_SCHEDULED=true in the editor. Defaults are 60 minutes, seven initial UTC dates, up to 50 messages per sync, metadata-only analysis and 30 days of temporary sources. Optional snippet mode can improve sent-promise detection. No full body or email AI support.

```bash
sudoedit /etc/aurora/aurora.env
sudo systemctl restart aurora.service
make health
sudo journalctl -u aurora-jobs.service -n 20 --no-pager
```

Try /emailstatus, /inbox, /followups, /waiting and /commitments. Select an actual entry with “Tell me more about the second one.” Only if appropriate, try “Remind me tomorrow.” Review the three combined previews privately. They send nothing.

```bash
sudo -u aurora make -C /opt/aurora preview MODE=morning
sudo -u aurora make -C /opt/aurora preview MODE=evening
sudo -u aurora make -C /opt/aurora preview MODE=weekly
```

### 8. Disable or recover

To stop Workday set WORKDAY_ENABLED=false. To stop mail set MAILOPOLY_SCHEDULED=false, MAILOPOLY_ENABLED=false and MAILOPOLY_SEARCH_VERIFIED=false. Revoke the key at the provider and remove it locally for complete disconnection. Let an in-flight tick finish. Existing database records remain. See [local deletion](docs/MAILOPOLY.md).

```bash
sudoedit /etc/aurora/aurora.env
sudo systemctl restart aurora.service
cd ~/aurora-source
make version
make health
sudo cat /opt/aurora-releases/previous
```

A failed installation may have recovered automatically. Only for a completed release with the intended previous snapshot, after disabling both inputs and letting outstanding messages drain, use the **Day 3 checkout** and type ROLLBACK after review.

```bash
cd ~/aurora-source
make rollback
make version
make health
```

This restores compatible application code. Schema 9 and new data remain. Day 2 cannot process new buttons or mail. The optional SDK remains installed. Never restore an older database over current records. See [rollback](docs/ROLLBACK.md).

## Implementation and review record

- **Baseline.** GitHub main at 16bfef28913854b5f9c6c45302d70a9013cda14c included merged PR #17. Its tree matched the remote Day 2 tip c3f3b6e67c57245056766fbf1201d6f521d28db4, including engineering memory, conversation, release tooling, migrations through 008 and the sequence fix. The initial checkout was clean.
- **Delivery.** [feature/aurora-day-three](https://github.com/leasks/daily-habits/tree/feature/aurora-day-three) targets main in [PR #19](https://github.com/leasks/daily-habits/pull/19). Key commits are be20ac6 for migration and release checks, faffc32 for Workday, f6e6493 for Mailopoly and follow-ups, ad917e6 for the demo, 6bd0a36 for hardening and upgrade tests, and 9337b17 for the guides. This handover follows those commits. Follow-up 3409351 adds the safe schema check, channel isolation and regression tests. Check the exact tip with git rev-parse HEAD and git ls-remote origin refs/heads/feature/aurora-day-three. No merge, release tag or deployment.
- **Storage.** Migration 009 adds owner-isolated email sources, progress, follow-ups and check-ins. It extends activities with purpose-independent format, range, overlap and useful minutes, and the outbox with inline keyboards. No database recreation, new service or calendar reconfiguration. The existing minute job commits summaries before optional email sync.
- **Review behaviour.** Professional totals use reported components. Meeting time is a second view of the same time. Useful subsets, ranges and possible overlaps are excluded from additional totals. Repeated reporting can produce a proposal. Follow-ups distinguish sent promises from incoming requests and waiting. Calendar reconciliation is advisory. Email never creates activity time, attendance or a confirmed promise.
- **Privacy and cost.** Email analysis, buttons and text debrief interpretation run locally. No extra paid model calls for those paths. Telegram and any paid voice transcription still have their own data handling. The existing AI budget and /status apply. Mailopoly lists MCP as included with an active plan or trial. Check your plan limits. [Mailopoly’s own AI processing](https://www.mailopoly.com/security/ai-email-access/) can involve third-party providers even when Aurora processes email locally. Email subjects and hashed identifiers are personal data. Protect backups. See [privacy](docs/PRIVACY.md).
- **Limitations.** The operator supplies personal-only account selection. Automatic employer detection is unavailable. Only two provider tools are eligible. The app never reads full bodies, downloads attachments or invokes email AI. Selective snippets are optional. Missing per-row account identity or an unsupported filter blocks ingestion. Date recognition, sender direction fallback, thread linkage, calendar matching and workday language are heuristic. No comprehensive inbox, automatic redaction, complete timesheet or guaranteed time saving. Reminders resurface in summaries. No external follow-up is sent. The original Telegram retry ambiguity and file-by-file deployment recovery limits remain.
- **Day 4.** Validate the Ubuntu upgrade and restore privately. Verify the provider contract and read state using an isolated mailbox before considering scheduled mail. Refine corrections and compare a reporting trial with actual recorded time. See [Day 4](docs/DAY_FOUR.md).

## Development verification

The baseline passed 139 tests. The expanded suite passed 220 before the final four scheduling and release checks. Python 3.12.14, disposable socket-only PostgreSQL 16.2, synthetic records and mocked providers were used. Ruff lint and formatting, bash syntax, ShellCheck, user-mode systemd verification, pip check, the original demo, conversation demo, Workday preview and passive capture demo passed. All 20 shell blocks in this revision were syntax-checked. The optional Python MCP 1.30.0 package installed in the development venv with its existing versions constrained. The SDK negotiated a mocked HTTP session and exercised discovery, listing and indexed search.

A populated schema 8 fixture migrated twice to schema 9 with binding, memory, pending reply, promise, activity and polling cursor preserved. A custom archive with Day 3 data restored in isolation and the data-only transfer rehearsal checked counts. A separate smoke test ran the actual 16bfef2 application on schema 9. Day 3 wrote a workday and memory, Day 2 read memory and logged a new activity, then Day 3 read both generations of activity.

**Original release dry run · 224 passed in 217.23 seconds.** The ordinary-user upgrade planner fetched the remote archive at 9337b179582537fafc76e1dc9677069b19f3d46d, checked the dependency environment, exercised the test suite and rechecked the managed-file manifest. Commit f8bd7aa added the original handover. The Cloud machine had no installed /opt/aurora to compare. Repeat the pinned plan on Ubuntu before any upgrade.

**Mailopoly revalidation · 22 December 2026.** All three requested public guides returned HTTP 200. [Email for AI agents](https://www.mailopoly.com/email-for-ai-agents/) and [Connect](https://www.mailopoly.com/connect/) confirm that a connection can span email and other channels. Aurora now requires an explicit mailbox type, matching per-row address and email source. It rejects unknown channel types, conflicting mailbox listings and app context. A rejected page cannot advance the checkpoint.

**236 tests passed** on the updated code with disposable PostgreSQL, including 68 Mailopoly tests. Mocked HTTP exercised SDK discovery, status and account listing without a message search, followed by an explicitly enabled synthetic sync through to a stored request and checkpoint. Cases include unsupported query and offset schemas, account isolation, ignored filters, partial coverage, retries, thread replay and source deletion. Lint, formatting, ShellCheck and user-mode systemd verification passed.

**Still untested** are the home server, privileged installation, real service restart and timer delivery, live Mailopoly authentication, returned schemas, mailbox coverage and unread flags, personal calendar imports, Telegram delivery and paid OpenAI requests. No employer system, live mailbox or production database was accessed.
