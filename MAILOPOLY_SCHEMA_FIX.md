# Mailopoly schema investigation · Aurora 0.4.2

**Keep search verification and scheduling off.** The Ubuntu trace establishes that the SDK authenticated, found the selected mailbox and returned a row. Keep the working key, Bearer header, endpoint, SDK and selected test address. Changing login addresses cannot supply missing response properties.

## What failed

The trace showed account, answered, email_id, folder, read, sender_email, sender_name, subject and to. Four names were hidden. The earlier validator stopped at the missing source and the verifier suggested checking credentials. The row also lacked date. Neither the four names nor the actual MCP representations can be recovered from that output. The regression fixture uses four invented placeholders. No live mailbox was accessed during development.

The earlier client preferred structuredContent and only tried textual JSON when structured content was absent. The new probe shows both shapes and any advertised outputSchema. A single JSON object can stand alone. If both forms exist they must agree in fields, types and values. Conflicting or multiple JSON results are rejected without joining records. The SDK can reject a response before Aurora sees it. In that case review the advertised schema and seek a provider clarification.

Verification and runtime now share one conversion in app/email_sync.py. It preserves the original message ID, checks the selected account on each row, requires source=email and rejects conflicting channel evidence. Sender, subject, email_id, mailbox selection and a local index result cannot prove email origin. A rejected page cannot advance its checkpoint. Runtime may still record failure backoff. The verifier opens no database and stores no mail or progress.

## Upgrade a managed Ubuntu Day 4.1 installation

Use a private terminal as the normal deployment user. Run each block separately in the same shell. Stop on any error, unexpected files, divergent history, unhealthy installation or mismatch. Start from a clean Day 4.1 checkout with the development venv. For an unmanaged installation see [Git migration](docs/MIGRATE_TO_GIT.md).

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

Check the origin is leasks/daily-habits. Compare the full SHA with the reviewed 0.4.2 commit on [PR 20](https://github.com/leasks/daily-habits/pull/20). Stop if the branch has moved beyond the reviewed candidate. Fast-forward the local checkout and inspect the plan.

```bash
git switch feature/aurora-day-four
git merge --ff-only "${pin:?Review the fetched commit}"
test "$(git rev-parse HEAD)" = "$pin"
.venv/bin/python -m pip check
make version
make upgrade-plan TARGET="${pin:?Review the fetched commit}"
```

Expect source 0.4.2, deployed 0.4.1, schema 11, a reviewed manifest and passing offline tests. No package reinstall or migration is needed. Back up and rehearse recovery using only a trusted dump.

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

Require deployed 0.4.2 at the reviewed SHA, schema 11 and the previous service and timer states. For rollback after a completed upgrade, verify the pointer identifies the intended Day 4.1 snapshot. Skip rollback if automatic recovery already restored it. Drain pending work, run the following from the 0.4.2 checkout and confirm ROLLBACK only for the correct snapshot.

```bash
cd ~/aurora-source
sudo cat /opt/aurora-releases/previous
sudo ls -la /opt/aurora-releases
make rollback
make version
make health
```

Rollback restores code and managed service files. Leave schema 11 and existing records intact. See [recovery](docs/ROLLBACK.md) if checks fail.

## Run the diagnostic privately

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

### Example excerpt from a synthetic response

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
| Timestamp | Only date is mapped. Supported formats include zoned ISO 8601/RFC 3339, RFC 2822 with numeric zone or GMT/UTC, and 10 or 13 digit Unix integers in seconds or milliseconds within the requested UTC dates. Unknown zones, invalid dates and out-of-range results fail. |
| Channel and direction | Only an explicit email source qualifies. Direction uses sent_by_user, then email_type, then sender comparison. Aliases can mislead. Verify manually. |
| Coverage and pagination | Check indexed_history_start covers the window, no coverage warnings or ignored filters, correct offsets, coherent total_count and distinct rows. A coverage_note can block ingestion. The index boundary cannot date an individual message. |

## Evidence still needed and safe retest

Share only reviewed, sanitised field paths, types, timestamp classifications, representation comparison and check statuses. Omit values, identifiers, URLs, private labels, screenshots and raw responses. Request Mailopoly documentation for the per-message delivery or sent time, timezone and units, and a positive email-only discriminator or guaranteed email-only contract excluding messaging apps. Ask whether the same guarantees apply to both representations. An aware timestamp candidate could still be an update time. No alternative names have been promoted to verified mappings.

Once the evidence supports the mapping and a tested build accepts the sample, repeat steps 1–4 and then run the full controlled probe.

```bash
sudo -u aurora make -C /opt/aurora email-verify STAGE=search
```

Confirm READ ONLY then SEARCH SYNTHETIC. Compare offsets 0, 1 and 0 with the native lists. Type MATCH only if ordering, folders and directions agree. Type UNCHANGED only if flags including the unread example are unchanged. Report CHANGED otherwise. Leave both switches off for any discrepancy. Even a successful sample leaves scheduling at WARN. Follow [the integration guide](docs/MAILOPOLY.md) for separate preview and operational review.
