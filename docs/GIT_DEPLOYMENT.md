# Reviewed upgrades

For a manually installed host start with [the transition](MIGRATE_TO_GIT.md). Run from the trusted, clean ordinary-user checkout. No cron upgrades. Review the local release driver as well as remote commits. A candidate includes executable tests and a migration running under the database administrator. Only validate trusted code. A pinned hash ensures consistency, not author identity.

```bash
cd ~/aurora-source
make version
make check-update
make upgrade-plan
make upgrade
make health
```

The default remote branch is the current branch. The driver fetches a commit without switching or resetting your checkout. For a new driver, inspect git fetch origin and git diff HEAD origin/feature/aurora-day-three first, then git merge --ff-only origin/feature/aurora-day-three if approved. Refresh the development venv when requirements change.

Use TARGET=feature/aurora-day-three, TARGET=refs/heads/feature/aurora-day-three, TARGET=refs/tags/v0.3.0 (only if published) or TARGET followed by an equals sign and a full 40-character commit. Specify the same reviewed SHA in plan and upgrade to avoid a moving branch. There is no release tag yet. Move to reviewed main or tagged releases only after merge and testing. This driver accepts only 0.3.0-compatible candidates and installed schemas 8 or 9. For Week 1 use the historical Day 2 driver first. Change branches with a clean checkout before running the new driver. [Day 3 instructions](../DAY_THREE_HANDOVER.md) include the optional, constrained SDK installation. The main requirements manifest must remain identical.

- check-update checks the repository, working tree and remote commit. The initial Git summary covers the target commit only. upgrade-plan also compares live file hashes, checks free space and unchanged requirements, extracts regular Git archive files into a temporary directory and runs pip check and tests with your development venv. It never invokes sudo. Ignored local files are outside the archive.
- upgrade repeats validation with TEST approval before testing and twelve SHA characters before sudo. The local driver checks database identity, schema, permissions, account, calendar configuration, backup capacity and tools, service definitions and installed packages. It copies approved code paths to timestamped directories in /opt/aurora-releases and verifies the candidate against its manifest. The existing venv is reused. Changed runtime dependencies require a separately reviewed upgrade.
- The root-only previous directory contains code, previous version and ACTIVE list. Active managed timers and worker stop briefly. Backup and transactional migration run as postgres. Only application files and marked service definitions are replaced. Existing timer units, overrides, data, configuration and identity markers stay in place. Previously active units resume. Health checks precede writing /opt/aurora/DEPLOYED and the previous pointer. Keep snapshots private and monitor free space. There is no automatic snapshot pruning.
- This is a file-by-file install. A power loss may need manual recovery. Run one upgrade at a time, with no separate webhook or foreground worker. See [rollback](ROLLBACK.md).
