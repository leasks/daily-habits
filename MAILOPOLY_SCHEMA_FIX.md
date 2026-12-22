# Mailopoly schema investigation · Aurora 0.4.3

**Keep search verification and scheduling off.** The Ubuntu trace establishes that the SDK authenticated, found the selected mailbox and returned a row. Keep the working key, Bearer header, endpoint, SDK and selected test address. Changing login addresses cannot supply missing response properties.

## What changed in Day 4.3

The second operator trace identified a zoned ISO 8601 timestamp_received on both representations, with no date or source. Aurora now uses timestamp_received when date is absent. Both must agree when present. The meaning for sent mail remains an operator assumption. Check the order and UTC day against sent and received examples.

**An omitted source defaults to rejection.** To accept it for one email-only mailbox, set MAILOPOLY_EMAIL_ONLY_ACCOUNT to that exact address after upgrade. The address must independently appear in MAILOPOLY_ALLOWED_ACCOUNTS and on the row. An explicit null, empty or non-email source still fails, as do conflicting channel fields, app context or ambiguous metadata. The normalised message marks the channel as assumed_email. No additional field is stored in the database.

This exception depends on the operator keeping the connection email-only. Unlabelled app messages could be misclassified. Clear the setting, disable scheduling and restart any active worker before connecting another channel. Repeat verification after changes.

The structured response showed null coverage and next_call where textual JSON omitted both. Aurora accepts that difference only at the search envelope. The raw schemas may differ while Representations conflict is False. Other differences still block the page, including different values under redacted labels. The connector describes coverage_note as explanatory text. Aurora accepts that string and still rejects any non-null coverage or next_call, ignored filters, gaps in indexed history and incomplete results.

Verification and runtime use the same normaliser. A rejected page cannot advance its checkpoint. The verifier opens no database and stores no mail or progress. Development tests used synthetic messages only.

## Upgrade a managed Ubuntu Day 4.2 installation

Use a private terminal as the normal deployment user. Run each block separately in the same shell. Stop on any error, unexpected files, divergent history, unhealthy installation or mismatch. Start from a clean Day 4.2 checkout with the development venv. For an unmanaged installation see [Git migration](docs/MIGRATE_TO_GIT.md).

```bash
cd ~/aurora-source
git status --short --branch
git remote get-url origin
make version
make health
sudo systemctl list-timers --all 'aurora*' --no-pager
git fetch origin refs/heads/feature/aurora-day-four:refs/remotes/origin/feature/aurora-day-four
pin=$(git rev-parse origin/feature/aurora-day-four)
printf '%s\n' "$pin"
git log --oneline HEAD.."$pin"
git diff HEAD "$pin" -- Makefile scripts app tests requirements.txt requirements-mailopoly.txt sql systemd
```

Check the origin is leasks/daily-habits. Compare the full SHA with the reviewed 0.4.3 commit on [PR 20](https://github.com/leasks/daily-habits/pull/20). Stop if the branch has moved beyond the reviewed candidate. Fast-forward the local checkout and inspect the plan.

```bash
git switch feature/aurora-day-four
git merge --ff-only "${pin:?Review the fetched commit}"
test "$(git rev-parse HEAD)" = "$pin"
.venv/bin/python -m pip check
make version
make upgrade-plan TARGET="${pin:?Review the fetched commit}"
```

Expect source 0.4.3, deployed 0.4.2, schema 11, a reviewed manifest and passing offline tests. No package reinstall or migration is needed. Back up and rehearse recovery using only a trusted dump.

```bash
sudo -u postgres env RETENTION_DAYS=9999 /opt/aurora/scripts/backup.sh
sudo ls -lt /var/backups/aurora
umask 077
rehearsal=$(mktemp -d)
latest=$(sudo find /var/backups/aurora -maxdepth 1 -type f -name 'aurora-*.dump' | sort | tail -1)
sudo cat "${latest:?No backup found}" > "$rehearsal/backup.dump"
scripts/restore.sh --trust-dump "$rehearsal/backup.dump"
```

Verify counts, secure the private rehearsal copy and keep an encrypted backup separately. **Only the next upgrade command changes the deployed release.** Use a maintenance window. Enter TEST and then the first twelve characters of the reviewed SHA when prompted.

```bash
make upgrade TARGET="${pin:?Repeat the reviewed plan}"
make version
make health
sudo systemctl status aurora.service --no-pager
sudo systemctl list-timers --all 'aurora*' --no-pager
```

Require deployed 0.4.3 at the reviewed SHA, schema 11 and the previous service and timer states. For rollback after a completed upgrade, verify the pointer identifies the intended Day 4.2 snapshot. Skip rollback if automatic recovery already restored it. Drain pending work, run the following from the 0.4.3 checkout and confirm ROLLBACK only for the correct snapshot.

```bash
cd ~/aurora-source
sudo cat /opt/aurora-releases/previous
sudo ls -la /opt/aurora-releases
make rollback
make version
make health
```

Rollback restores code and managed service files. Leave schema 11 and existing records intact. See [recovery](docs/ROLLBACK.md) if checks fail.

## Configure the exception and test privately

Run `sudoedit /etc/aurora/aurora.env`. Replace the example below with the exact address already selected for testing. Do not copy the example address literally or use a wildcard. The verifier reads the file on each invocation.

```dotenv
MAILOPOLY_EMAIL_ONLY_ACCOUNT=synthetic@example.invalid
MAILOPOLY_SEARCH_VERIFIED=false
MAILOPOLY_SCHEDULED=false
```

Leave the existing key, endpoint and allowlist intact. To revert to strict handling, remove MAILOPOLY_EMAIL_ONLY_ACCOUNT. Remove it before rolling back to Day 4.2 as well. Restart the worker after changing settings used by the running service.


1. Inspect the existing configuration with `sudoedit /etc/aurora/aurora.env`. Keep MAILOPOLY_ENABLED=true, MAILOPOLY_SEARCH_VERIFIED=false, MAILOPOLY_SCHEDULED=false and MAILOPOLY_CONTENT_MODE=metadata. MAILOPOLY_ALLOWED_ACCOUNTS must select exactly one active, isolated personal test mailbox containing only synthetic mail. Exclude employer systems from the connection. Confirm read permission alone in Mailopoly Security. Never paste the configuration or secret.
2. Prepare two indexed examples dated today UTC at different times, one received and unread and one sent. Disable automatic mark-read previews. Record order, folders, direction and flags privately without opening either item.
3. Run the local check and then discovery. Type READ ONLY when prompted after checking the grant. Require one selected active mailbox and compatible search inputs.

```bash
sudo -u aurora make -C /opt/aurora email-verify
sudo -u aurora make -C /opt/aurora email-verify STAGE=discover
```

4. Run the single-row diagnostic. Type READ ONLY then SEARCH SYNTHETIC. It requests offset 0, limit 1, oldest first, today UTC. Refresh the native list and verify flags after every attempt, including failures.

```bash
sudo -u aurora make -C /opt/aurora email-schema
```

5. If needed, run the optional private variant. This repeats the live read. Type READ ONLY, LOCAL NAMES and SEARCH SYNTHETIC in order. It allows more short combinations of reviewed schema words. Unknown or suspicious names remain redacted. Keep local output private.

```bash
sudo -u aurora make -C /opt/aurora email-schema-local
```

### Example excerpt from a synthetic response missing both timestamps with the exception disabled

```text
Advertised outputSchema · absent
structuredContent present · True
root.results[].account str
root.results[].read bool
root.results[].email_id str
root.results[].[redacted] int
Missing required row fields · date, source
Textual JSON present · False
Schema comparison · unavailable
PASS Authentication
PASS Mailbox discovery
PASS Selected account match
PASS Search request
PASS Message identifier
FAIL Timestamp mapping
FAIL Email channel identity
PASS Unread indicator present
PASS Account filtering
FAIL Message schema
BLOCKED Pagination
BLOCKED Scheduled sync
Production ingestion · DISABLED in verifier
```

### Read the evidence

| Report | Meaning and action |
|---|---|
| PASS / FAIL | A specific check succeeded or failed. Read each independently. A successful search can return an unusable row. |
| BLOCKED / NOT VERIFIED | A prerequisite or further sample is needed, or the check was outside this stage. A single page cannot establish repeated pagination. |
| ABSENT / OPERATOR REQUIRED / PASS (operator) | No recognised boolean flag, a manual check remains, or you confirmed it for this run. Verify flags in the native mailbox. |
| WARN / DISABLED | Review the limitation. The verifier cannot enable ingestion. Check the actual configuration separately. |
| Advertised properties and representations | Direct field-set comparison includes optional fields. Missing declarations or withheld references limit comparison. Schemas differ compares structure. Representations conflict also checks values. Stop on conflict. |
| Account and identifier | Discovery checks active selection. Filtering compares the returned address. A present ID still needs a repeat search to establish stability. |
| Timestamp | Aurora prefers date and accepts timestamp_received when date is absent. Supported formats include zoned ISO 8601/RFC 3339, RFC 2822 with numeric zone or GMT/UTC, and 10 or 13 digit Unix integers in seconds or milliseconds within the requested UTC dates. Unknown zones, invalid dates and out-of-range results fail. |
| Channel and direction | ASSUMED means the mailbox exception was used. Direction uses sent_by_user, then email_type, then sender comparison. Aliases can mislead. Verify manually. |
| Coverage and pagination | Check indexed_history_start covers the window, no coverage warnings or ignored filters, correct offsets, coherent total_count and distinct rows. A text coverage_note is informational. The index boundary cannot date an individual message. |

## Repeat the full controlled probe

Expect PASS Timestamp mapping and PASS Message schema if all other checks succeed. ASSUMED indicates reliance on the configured mailbox or timestamp fallback. These are operator choices without provider guarantees. The raw schema can still list source as missing. If Representations conflict remains True, share only the reviewed diagnostic labels and statuses. Never share values, secrets, message IDs, addresses or raw responses.

After the single-row check succeeds, run the following against the same two synthetic messages.

```bash
sudo -u aurora make -C /opt/aurora email-verify STAGE=search
```

Confirm READ ONLY then SEARCH SYNTHETIC. Compare offsets 0, 1 and 0 with the native lists. Type MATCH only if ordering, folders and directions agree. Type UNCHANGED only if flags including the unread example are unchanged. Report CHANGED otherwise. Leave both switches off for any discrepancy. Even a successful sample leaves scheduling at WARN. Follow [the integration guide](docs/MAILOPOLY.md) for separate preview and operational review.
