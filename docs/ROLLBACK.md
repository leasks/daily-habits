# Recover an upgrade

For 0.16.1 follow [the pinned rollback procedure](../DAY_SIXTEEN_ONE_HANDOVER.md#recovery). Schema 22 remains. Revoke matching grants, remove specialist grants that should not reach the Board, disable legacy objective context, scheduled inference and voice, drain pending work and disable paid calls before reverting. Prior workers cannot enforce the new pause or Board split. Keep the reviewed source driver and verify health and timer progress after rollback.

On schema 22, use the [0.15.1 rollback procedure](../DAY_FIFTEEN_ONE_HANDOVER.md#rollback). Keep that driver for health and recovery. Older binaries ignore the participation evidence and estimate policy. Drain pending decisions and review automatic rules before rotation.

On schema 21, follow the [Day 15 rollback procedure](../DAY_FIFTEEN_HANDOVER.md#rollback). Keep the 0.15.0 source driver even when restoring 0.14.0 code. Clear pending decisions and drain delivery before rotating files. No down migration.

**0.12.1** · Use the pinned 0.12.1 source driver. Stop paid processing and drain pending messages first. Preserve schema 19. Previous runtimes lack the independent write check and the new private note format. Follow the [controlled rollback steps](../DAY_TWELVE_ONE_HANDOVER.md). Earlier release notes follow.

**0.11.2** · Use the 0.11.2 pinned source for maintenance. Turn off paid paths, revoke temporary wording grants, drain pending messages and take a fresh backup before rotation. Retain schema 18 and user data. Older runtimes lack the new safeguards. See the [installation and activation guide](../DAY_ELEVEN_TWO_HANDOVER.md). Older release instructions below are historical.

**0.11.1 review candidate.** Use the 0.11.1 source driver. Roll back code while retaining schema 18 and all user records. Disable new controls and drain pending work first. Older code cannot enforce new review or approval behaviour. See [current operating instructions](../DAY_ELEVEN_ONE_HANDOVER.md) and [scope and limits](CHIEF_OF_STAFF.md). Earlier release notes below apply to their respective versions.

For 0.11.0 use the [Day 11 guide](../DAY_ELEVEN_HANDOVER.md) and [Chief of Staff changes and limits](CHIEF_OF_STAFF.md). Earlier release instructions below remain historical.

**0.10.2** · Use the [pinned upgrade and recovery guide](../DAY_TEN_TWO_HANDOVER.md) from managed 0.8.1, 0.9.1, 0.10.0 or 0.10.1. Migration 016 adds a nullable checked opportunity to activities under existing forced owner security. The migration ledger makes replay safe. Keep schema 16 during rollback and use the 0.10.2 driver. Stop timers cleanly and resolve pending turns first. Old code can ignore structured choices or apply previous opportunity rules. Preserve backups and permissions, keep AI local and review reports before relying on earlier code.

**Working 0.7.1.1 or 0.8.0 → 0.8.1** Use the [complete Day 8 operator procedure](../DAY_EIGHT_HANDOVER.md) for upgrade and recovery. The Day 8 source driver understands schema 14. Pause active optional units before either rotation. Keep keys, binding, environment and enablement. Resume a fresh Ledger and only previously authorised supervised sockets after verification. Leave autonomous commissioning off. A rollback restores compatible files while retaining schema 14. Never rerun setup or bind.

## Earlier paths only

**Existing 0.7.0 or 0.7.1 → 0.7.1.1** Follow [the pinned upgrade and rollback procedure](../DAY_SEVEN_ONE_HANDOVER.md). Stop the refresh timer, web service and refresh service before either rotation. Leave enablement untouched. Keep both environment files, the authentication digest, owner and port. Refresh before restoring previously active units. No installation, key generation, database restore or builder activation is required. Use the 0.7.1.1 source driver for rollback. The older instructions below concern other installation paths.

For schema 12 see [Day 5](../DAY_FIVE_HANDOVER.md). Only for a database still on schema 11 see the [Day 4.1 handover](../DAY_FOUR_ONE_HANDOVER.md) for private menu removal and the schema 11 rollback driver.
If the plan fails, no service was stopped. Investigate the reported check. A backup or migration exception during rotation attempts to resume prior units. Installation, restart and health failures attempt to put back the previous files and resume those units. Read the actual result. Do not reflexively roll back twice.

Inspect first from the ordinary checkout.
```bash
cd ~/aurora-source
make version
make health
```
Inspect the recorded snapshots and worker as administrator.
```bash
sudo ls -la /opt/aurora-releases
sudo cat /opt/aurora-releases/previous
sudo journalctl -u aurora.service -n 50 --no-pager
```

For a **completed** deployment whose previous pointer matches the intended snapshot, restore compatible application files as your login user.
```bash
cd ~/aurora-source
make rollback
make version
make health
```
Review the marker and type ROLLBACK. The command requests sudo, snapshots current files, checks schema 12 and dependency compatibility, backs up again, replaces application files and managed services and resumes previously active units. Use the Day 5 checkout for rollback and later health checks. Older code ignores new AI privacy settings. Set DAILY_BUDGET=0, COACHING=false and drain pending interactions before rollback. Day 3 runs on the additive schema but cannot enforce selective sharing. Turn off both options first, let in-flight work finish and drain pending interactions. Old buttons will no longer work. Earlier code may show work entries as observations. The optional SDK remains in the venv. A manual original will show an unknown commit. Check /today and scheduled jobs. The pointer now refers to the release you just replaced.

No command here restores an old database. If compatibility checks fail, the pointer is missing or stale, recovery fails or power was lost, stop. Preserve dumps, markers, ACTIVE lists and snapshots. Stop the affected worker and timers if files are inconsistent. Have an administrator compare the last known-good snapshot with installed files and the current schema, repair the code under maintenance and resume only recorded units. Do not bypass identity checks, drop tables or overwrite recent data. Rehearse database recovery on a separate host using [backup instructions](BACKUP_AND_RECOVERY.md).

On schema 13 stop and revoke builder work as described in [Day 6.1.1 rollback](../DAY_SIX_ONE_ONE_HANDOVER.md#stop-and-roll-back). Use the Day 6 driver. A code rollback retains schema 13 but older workers ignore Holiday Mode. Recreate essential leave exclusions manually before restarting old code.

For 0.7.0 follow [Day 7 recovery](../DAY_SEVEN_HANDOVER.md). Disable Ledger and its refresh timer before rotation. The Day 7 driver knows its static assets and restores earlier code on schema 13. Keep optional units disabled after core rollback.

For 0.9.0 → 0.8.1 follow [Day 9 recovery](../DAY_NINE_HANDOVER.md). Disable private Serve and board scheduling first. Drain or let scheduled board deliveries expire and wait for old inline actions to expire. Schema remains 14. Previous code ignores board records and does not support the remote origin.

For 0.9.1 use [the pinned operator guide](../DAY_NINE_ONE_HANDOVER.md) and the 0.9.1 source driver. Disable both new AI switches, scheduling and any new private mapping before reverting. Pick the recorded previous installation, including 0.8.1 directly. Leave the database at schema 14. Older applications cannot enforce or display all newer preferences. Review retained settings and queues before resuming any external processing.

For 0.10.0 use the [Day 10 source driver and recovery procedure](../DAY_TEN_HANDOVER.md). Keep schema 14. Earlier releases ignore ranking feedback, adviser grants and review reminders. Drain outstanding deliveries before switching. Keep external processing off until previous permissions are reviewed. Preserve offline workout files separately.

## Day 14

Set COS_DISPATCH_MODE=legacy in the protected environment and restart the worker for immediate selection rollback. For full code rollback on schema 20, use the reviewed Day 14 driver and [maintenance sequence](../DAY_FOURTEEN_HANDOVER.md). Drain outstanding replies, revoke unwanted grants and preserve optional unit state. Code rollback does not undo writes.

## Day 16

The 0.16.0 draft uses schema 22. Before rolling back, select strict, revoke grants, clear pending approvals with /new, turn off optional assessment and drain pending deliveries. Keep the reviewed source driver for make rollback and verify the deployed manifest and scheduler. A previous executable cannot interpret new controls or enforce the new temporary holds. Preserve the isolated backup.
