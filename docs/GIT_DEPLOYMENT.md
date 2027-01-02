# Reviewed upgrades

Use the [Day 16.1 draft handover](../DAY_SIXTEEN_ONE_HANDOVER.md) for the executable pin and limitations. The parent is the unmerged Day 15.2 tip of feature/aurora-day-fifteen. Keep the source driver at the reviewed commit, use upgrade-preview for a quick inspection and keep the full upgrade gate. No database migration or dependency change.

For a single full test run during installation use `make upgrade-preview TARGET="$pin"` for a quick read-only review, then follow the backup, restore and approval steps in the handover for the selected release before `make upgrade TARGET="$pin"`. The optional `upgrade-plan` is a separate full rehearsal. The installation gate never skips tests.

**0.15.2** · Follow [the reviewed procedure](../DAY_FIFTEEN_TWO_HANDOVER.md) for schema 22. Update the ordinary user's source checkout to the executable pin first. The source driver admits a [private workspace](TEST_WORKSPACE.md) before archive extraction. Both upgrade-plan and upgrade independently verify the full offline suite. The development subset never satisfies a release gate.

**0.12.0 candidate** · Use the [controlled Ubuntu upgrade](../DAY_TWELVE_HANDOVER.md). Keep the managed environment and PostgreSQL identity. Do not rerun setup or bind. [Day 12 guide](../DAY_TWELVE_HANDOVER.md). Earlier release notes follow.

**0.11.2** · Use the exact 0.11.2 executable in the handover. The source and remote target must match. Upgrade from schema 16, 17 or 18 without intermediate installations. Check the separate manifest before rotation. See the [installation and activation guide](../DAY_ELEVEN_TWO_HANDOVER.md). Older release instructions below are historical.

**0.11.1 review candidate.** The source driver and remote executable must both be the reviewed 0.11.1 pin. Keep the planning and council settings disabled during maintenance. See [current operating instructions](../DAY_ELEVEN_ONE_HANDOVER.md) and [scope and limits](CHIEF_OF_STAFF.md). Earlier release notes below apply to their respective versions.

For 0.11.0 use the [Day 11 guide](../DAY_ELEVEN_HANDOVER.md) and [Chief of Staff changes and limits](CHIEF_OF_STAFF.md). Earlier release instructions below remain historical.

**Working 0.7.1.1 or 0.8.0 → 0.8.1** Use the [complete Day 8 operator procedure](../DAY_EIGHT_HANDOVER.md) for upgrade and recovery. The Day 8 source driver understands schema 14. Pause active optional units before either rotation. Keep keys, binding, environment and enablement. Resume a fresh Ledger and only previously authorised supervised sockets after verification. Leave autonomous commissioning off. A rollback restores compatible files while retaining schema 14. Never rerun setup or bind.

## Earlier paths only

**Existing 0.7.0 or 0.7.1 → 0.7.1.1** Follow [the pinned upgrade and rollback procedure](../DAY_SEVEN_ONE_HANDOVER.md). Stop the refresh timer, web service and refresh service before either rotation. Leave enablement untouched. Keep both environment files, the authentication digest, owner and port. Refresh before restoring previously active units. No installation, key generation, database restore or builder activation is required. Use the 0.7.1.1 source driver for rollback. The older instructions below concern other installation paths.

For a manually installed host start with [the transition](MIGRATE_TO_GIT.md). Run from the trusted, clean ordinary-user checkout. No cron upgrades. Review the local release driver as well as remote commits. A candidate includes executable tests and a migration running under the database administrator. Only validate trusted code. A pinned hash ensures consistency, not author identity.

```bash
cd ~/aurora-source
make version
make check-update
make upgrade-plan
make upgrade
make health
```

The default target is the current branch. Use the [Day 5.1 handover](../DAY_FIVE_ONE_HANDOVER.md) to inspect feature/aurora-day-five against 16dfcde, then pin the same full SHA for plan and upgrade. The 0.5.1 driver accepts an unchanged main requirements manifest and installed schemas 8 through 12. The candidate must declare 0.5.1 and schema 12. Rehearse older installations separately. Use this driver for rollback and subsequent health checks on 12. A manual installation needs the [Git transition](MIGRATE_TO_GIT.md) first.

- check-update checks the repository, working tree and remote commit. The initial Git summary covers the target commit only. upgrade-plan also compares live file hashes, checks free space and unchanged requirements, extracts regular Git archive files into a temporary directory and runs pip check and tests with your development venv. It never invokes sudo. Ignored local files are outside the archive.
- upgrade repeats validation with TEST approval before testing and twelve SHA characters before sudo. The local driver checks database identity, schema, permissions, account, calendar configuration, backup capacity and tools, service definitions and installed packages. It copies approved code paths to timestamped directories in /opt/aurora-releases and verifies the candidate against its manifest. The existing venv is reused. Changed runtime dependencies require a separately reviewed upgrade.
- The root-only previous directory contains code, previous version and ACTIVE list. Active managed timers and worker stop briefly. Backup and transactional migration run as postgres. Only application files and marked service definitions are replaced. Existing timer units, overrides, data, configuration and identity markers stay in place. Previously active units resume. Health checks precede writing /opt/aurora/DEPLOYED and the previous pointer. Keep snapshots private and monitor free space. There is no automatic snapshot pruning.
- This is a file-by-file install. A power loss may need manual recovery. Run one upgrade at a time, with no separate webhook or foreground worker. See [rollback](ROLLBACK.md).

For a managed 0.5.0 host use the new source driver. The prior driver pins 0.5.0. The hotfix adds app/polling.py to the normal Python manifest and no migration, unit or package. Existing environment files work unchanged. Check the snapshot after a full poll and keep the source driver for rollback to the previous application on schema 12. A healthy process and database lock do not establish Telegram connectivity.

## Day 6

Use [Day 6.1.2](../DAY_SIX_ONE_TWO_HANDOVER.md) from a managed 0.6.1.1 host. The 0.6.1.2 driver expects schema 13 on the candidate. It accepts prior managed schemas 8–12 or 13 with unchanged requirements. Rehearse other paths separately. Stop the optional commission timer, dispatcher, engineering socket, Codex socket and active instances before rotating files or rolling back. The optional runner installation is versioned separately and never refreshed by make upgrade. Use the Day 6 driver for health on 13.

After the core upgrade, compare the optional installation from the reviewed checkout with make builder-check-update. If installed, update separately with make builder-upgrade and verify isolation before reactivating. Authentication material remains outside the release and PostgreSQL backup. Revoke pending approvals before switching versions or billing methods. Missing mode defaults to disabled even on a previously enabled API host.

For 0.7.0 use the [pinned Day 7 procedure](../DAY_SEVEN_HANDOVER.md). Stop Ledger and its independent refresh units before rotation. The reviewed manifest stages inactive templates and static assets. The operator installs the optional units separately.

For managed 0.13.3 to 0.14.0 use the [Day 14 pin, backup and rehearsal](../DAY_FOURTEEN_HANDOVER.md). Schema 20 and required dependencies remain unchanged. Do not use the old driver to stage a newer release.
