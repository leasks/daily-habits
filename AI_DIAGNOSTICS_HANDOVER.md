QUICK START FOR STEPHEN
=======================

**I recommend a controlled upgrade from managed 0.11.2 after review, host preflight and a verified restore.** [Draft PR #31](https://github.com/leasks/daily-habits/pull/31) publishes `fix/aurora-ai-diagnostics` against `feature/aurora-day-eleven` at `9cccc4164a2eedb5d37aeedd6eb0c0abf8db1ddc`. Use the executable pin below. Leave temporary capture off for normal operation.

| Check | Expected |
|---|---|
| Deployed | 0.11.2 · schema 18 · e74c0743c6e53c4e8abc01717ee987d2e346d32c |
| Executable candidate | 0.11.2.1 · schema 19 · 6ef1fb792165ce1c236f8b6bebd096b7465a7a66 |
| Managed fingerprint | 23c30b4455c19fdcecc379f42102636e327555952f4dcd9e0975bda9d2b55291 |

The patch records where an AI call failed. It does not change prompts, model choices, validation thresholds, permissions, charges or retries. Migration 019 adds nullable diagnostic JSON on the existing owner-isolated ai_usage table. The validated result remains reserved for the current cache and recovery mechanism. Rejected output is never written to that field.

**The previous 48 hours cannot be reconstructed.** An existing invalid_output row can show model, timing and token usage where recorded. Neither a length violation nor a token ceiling can be inferred from those figures alone. The rejected text and precise reason were never stored. The examples below are synthetic.

## 1. Managed upgrade after publication

Use an ordinary Ubuntu SSH session. Keep the same Bash shell throughout. Drain pending replies, wait for idle jobs and stop sending messages during maintenance. Preserve the existing mode, prices, budgets, Telegram binding, calendar, Mailopoly, Ledger and builder settings. Stop on any failure, unexpected installation or unreviewed difference.

~~~bash
cd "$HOME/aurora-source"
umask 077
sudo cat /opt/aurora/DEPLOYED
sudo test -f /etc/aurora/.managed && sudo test -s /etc/aurora/.database
sudo -u postgres psql -XAt -d aurora -c 'SELECT max(version) FROM aurora_versions'
systemctl is-active aurora.service
systemctl list-timers --all 'aurora*' --no-pager
installed() { sudo -u aurora make -s -C /opt/aurora "$@"; }
installed polling-status
git status --short --branch
git remote get-url origin
~~~

Require the deployed pin above, schema 18, healthy service, clean checkout and leasks/daily-habits as origin. Fetch the reviewed branch and inspect the exact executable before running its code.

~~~bash
pin=6ef1fb792165ce1c236f8b6bebd096b7465a7a66
old=e74c0743c6e53c4e8abc01717ee987d2e346d32c
test -z "$(git status --porcelain)" &&
git fetch --no-tags origin fix/aurora-ai-diagnostics &&
git merge-base --is-ancestor "$pin" FETCH_HEAD &&
git merge-base --is-ancestor "$old" "$pin" &&
git diff "$old" "$pin"
~~~

Use the existing source venv. The installation venv and dependencies are unchanged.

~~~bash
git switch --detach "$pin" && test "$(git rev-parse HEAD)" = "$pin" &&
.venv/bin/python -m pip check && make lint && scripts/verify_units.sh &&
make ai-diagnostics-demo && make upgrade-plan TARGET="$pin" && make health
sudo systemd-analyze --man=no verify systemd/aurora.service
~~~

Require the fingerprint above, passing tests, Dry run complete and normal health. Take a private optional-unit snapshot and verify the new archive in isolation. Keep a separate protected copy of the backup.

~~~bash
work=$(mktemp -d "$HOME/aurora-maintenance.XXXXXXXX")
echo "$work"
units() { /usr/bin/python3 -I scripts/maintenance.py "$1" "$work/units.json"; }
units record &&
sudo sha256sum /etc/aurora/aurora.env > "$work/settings" &&
sudo -u postgres env RETENTION_DAYS=9999 /opt/aurora/scripts/backup.sh
archive=$(sudo find /var/backups/aurora -maxdepth 1 -name 'aurora-*.dump' -type f | sort | tail -1)
echo "$archive"
~~~

Match that path to the new trusted backup. Require PASS before proceeding.

~~~bash
test -n "$archive" && sudo cat "$archive" > "$work/backup.dump" &&
scripts/restore.sh --trust-dump "$work/backup.dump"
~~~

Only after review, type TEST and confirm **6ef1fb792165** when prompted.

~~~bash
test "$(git rev-parse HEAD)" = "$pin" && test -z "$(git status --porcelain)" &&
units pause && make upgrade TARGET="$pin" &&
make version && make health && sudo sha256sum -c "$work/settings" &&
installed polling-status && units ledger
sudo -u postgres psql -XAt -d aurora -c 'SELECT max(version) FROM aurora_versions'
installed ai-capture-status
installed ai-errors HOURS=48
~~~

Expect 0.11.2.1, schema 19, normal polling, zero capture time and unchanged settings. Check /version and /ai privately. The worker now has a private systemd runtime directory under /run. No new service. If supervised builder sockets were already active, review their unchanged configuration and use `units sockets` to restore only that recorded subset. Leave commissioning and scheduled execution disabled. Do not change authentication or API fallback.

## 2. Evidence to collect

After the next failure send /why immediately. Note the role, field, limit and D reference. Keep /why private because it also shows existing personal evidence. The operator commands below do not make AI calls.

**Copy this block for a shareable report.** Inspect the output before sharing. It contains UTC times, model names, opaque references, reasons, latency, costs and usage. Remove timestamps or model names if you prefer.

~~~bash
sudo -u aurora make -s -C /opt/aurora ai-errors HOURS=48
~~~

For one role, a single incident including its repair, or a comparison with successful requests, replace the example ID with a real one.

~~~bash
sudo -u aurora make -s -C /opt/aurora ai-errors HOURS=48 ROLE=adviser
sudo -u aurora make -s -C /opt/aurora ai-error ID=D9975219A9E49
sudo -u aurora make -s -C /opt/aurora ai-diagnostics HOURS=48
~~~

Use ROLE=review or ROLE=semantic for the other reported failures. Default 48 hours, permitted range 1–720. The summary groups the latest 500 matching calls. Reply route counts cover the selected time window separately. A budget block, privacy decision or cache reuse can occur without a fresh usage row. No new charge is implied. A missing diagnostic may also indicate the feature was disabled or a request was interrupted. Do not share credentials, raw captures, a journal dump, the database, private chat, calendar or email.

* Provider status and incomplete reason are distinct from receiving a response. The old provider_completed flag retains its accounting meaning. Unknown metadata stays unknown. A refusal count or flag does not include refusal text.
* Decode and schema failures report a safe location and first error where available. Unknown field names are hidden. Numeric path positions start at zero. Telegram sections start at one.
* The application stage identifies the rejecting role. For example, item_too_long compares one section with 1,600 characters. The 3,200-character total is a different limit. Missing category, unknown completion and unaccounted duration evidence are distinct. A restricted follow-up may never reach the provider.
* Either request ID retrieves its linked repair where recorded. Compare both reasons. Tokens and estimated charges are summed separately from reservations. Never add the reservation to the estimate. No repair row means no separately metered repair was found. A successful repair can coexist with an initial invalid_output.
* Run `make ai-diagnostics-demo` in the source checkout for a free mocked rejection and two possible repair outcomes. The model returns a synthetic 1,847-character section. This example does not diagnose gpt-6-luna.

## 3. Optional private inspection

Leave this off for ordinary use. **Only exact synthetic adviser probes qualify.** No general recording of live questions. A private interactive terminal is required for starting and viewing. Avoid shared terminals, session recording, redirection and screen sharing.

~~~bash
sudo -u aurora make -s -C /opt/aurora ai-capture-status
sudo -u aurora make -s -C /opt/aurora ai-capture-start
~~~

Type CAPTURE. The command prints the allowed test questions. If desired, send exactly one in Telegram as a fresh subject. This is a normal potentially paid interaction under existing permissions and budgets. Do not change permissions for capture. Use /why or ai-errors to find the real ID.

~~~bash
sudo -u aurora make -s -C /opt/aurora ai-capture-show ID=D9975219A9E49
sudo -u aurora make -s -C /opt/aurora ai-capture-stop
sudo -u aurora make -s -C /opt/aurora ai-capture-status
~~~

Both stop and `ai-capture-purge` disable and erase the session. It expires after one hour. The active worker checks expiry around once a minute, and each access rechecks. Stopping the systemd service removes its private directory. Files are 0600 under /run/aurora-diagnostics (0700), at most eight responses of 8 KiB each. No database or managed backup copies.

The view shows the parsed, rejected adviser answer, not the HTTP envelope. Only selected application rejections following successful schema decoding qualify. No audio, provider reasoning, prompt, previous recommendation, approved wording, personal evidence, successful reply, semantic or review payload is captured. Existing activity evidence, restricted wording, cached answers, changed questions, oversized results and other restrictions can all leave no capture. Use structured diagnostics in those cases. Treat even synthetic output as sensitive. Never paste it unreviewed.

## 4. Disable and recover

AI_DIAGNOSTICS_ENABLED defaults to true. It adds redacted metadata only and has no AI cost. Stop capture first. To stop new diagnostic collection set this single key to false with `sudoedit /etc/aurora/aurora.env`, then `sudo systemctl restart aurora.service`. Timer jobs reload on their next invocation. Historical metadata and ordinary accounting remain. No provider setting needs changing.

If upgrade fails, inspect `make version` and `make health` before further action. The driver may already have restored the prior code. For a deliberate rollback stop capture, drain messages, verify the previous release marker is the expected 0.11.2 and repeat the backup and restore check. Record fresh optional-unit state in a new private work directory for a later maintenance window. Never replace a snapshot while units are paused.

~~~bash
prior=$(sudo cat /opt/aurora-releases/previous)
if [[ "$prior" =~ ^[0-9]+T[0-9]+Z-previous$ ]]; then
  sudo cat "/opt/aurora-releases/$prior/DEPLOYED"
fi
~~~

Only if the previous marker is correct, confirm ROLLBACK at the prompt.

~~~bash
test "$(git rev-parse HEAD)" = "$pin" && units pause && make rollback &&
make version && make health && installed polling-status && units ledger
~~~

Retain schema 19 and the earlier usage history. Use the patch source driver for health. Resume only previously approved sockets as above. Do not restore over the live database or downgrade the schema.

## 5. Verification

The local executable above passed **1,278 tests** in 167.49 seconds, including 36 focused diagnostic cases. There was one Starlette test client deprecation warning. Ruff, formatting, Bash syntax, ShellCheck, pip check, the repository's user-mode systemd verifier, mocked diagnostics demo, ordinary demo, conversation, passive capture and synthetic week passed. All 12 guide command blocks passed Bash syntax checks. The local manifest covers 158 files.

A separate disposable PostgreSQL rehearsal used archived SQL from the deployed pin, retained a historical failure with no diagnostic, a goal and board state, verified fixture backup and isolated restore with data transfer, replayed migration to schema 19 twice and exercised the old runtime's reservation path alongside new metadata. Service rotation and rollback were simulated. An earlier development run detected files changing while it staged a copy. The full rerun above used frozen executable files.

The remote pinned upgrade planner verified the manifest above and completed its dry run with 1,278 tests passing in 179.99 seconds and the same warning. No live paid model, real user data, actual Telegram delivery, production backup, systemd service change or deployment was involved. Real rejection causes remain unknown until new calls are observed. The local operator commands require the installed owner's configuration and database. Capture expiry and permissions were exercised using a temporary test directory.

## Subsequent release

For 0.12.0 use [Day 12](DAY_TWELVE_HANDOVER.md). Direct adviser answers have a separate contract. /why includes linked model estimates and selected tools. ENGINEERING_DIAGNOSTICS controls a new opt-in aggregate projection, independently of local collection. Synthetic capture remains separate and off by default.
