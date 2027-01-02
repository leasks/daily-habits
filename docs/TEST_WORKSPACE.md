# Offline verification storage

For 0.16.1 use [the patch pin and runbook](../DAY_SIXTEEN_ONE_HANDOVER.md#supervised-ubuntu-procedure-after-approval). Retain the supervised root and run the two full gates sequentially if rehearsing the remote archive. The optional `chief` evaluation plan uses no provider. Use managed PostgreSQL for `tests/test_chief161.py`.

For a single full test run during installation use `make upgrade-preview TARGET="$pin"` for a quick read-only review, then follow the backup, restore and approval steps in the Day 15.2 handover before `make upgrade TARGET="$pin"`. The optional `upgrade-plan` is a separate full rehearsal. The installation gate never skips tests.

Use an ordinary Linux deployment account and the reviewed source checkout, including its virtual environment. Existing release drivers allocate their own temporary candidate before the new test runner can take control. **Check out the new driver before running upgrade-plan.** See the [Day 15.2 handover](../DAY_FIFTEEN_TWO_HANDOVER.md) for exact pins and results.

| Command | Purpose |
|---|---|
| `make test-storage` | Report the effective root, nearest existing mount, filesystem sharing, free blocks and inodes, requirements and known runs. A preflight failure exits nonzero. |
| `make test-cleanup-preview` | Inspect markers and locks without creating the root or deleting files. |
| `make test-cleanup` | Remove verified abandoned runs only, under the admission lock. |
| `make test-fast` | Development subset covering scheduler, storage, RLS, essential jobs and Day 15.1 regressions. |
| `make test` | Complete mandatory synthetic regression suite. |
| `make test-profile` | Same full suite with peak sampling. Use `AURORA_TEST_PROFILE=1 make upgrade-plan TARGET="$pin"` to include the extracted candidate. |
| `scripts/disposable.sh tests/test_scheduler152.py` | Run an individual suite independently with a real synthetic PostgreSQL server. |

## Choosing a location

The default root is `$HOME/.local/share/aurora/test-runs`. Optionally set `AURORA_TEST_ROOT` in the deployment shell. Do not add it to the service environment. Choose a new absolute path on a local filesystem with flock, executable files and enough space. Use an ordinary-user-owned directory with mode 0700 and physical ancestors owned by the account or root, without group or other write access. Spaces are supported. Avoid shell metacharacters. System paths, symlinks, checkouts, managed releases, virtual environments, backup directories and nested runs are unsuitable. Never change permissions on a shared directory just to pass preflight.

~~~bash
cd "$HOME/aurora-source"
umask 077
export AURORA_TEST_ROOT="$HOME/.local/share/aurora/test-runs"
make test-storage
df -h / /tmp "$HOME"
df -i / /tmp "$HOME"
findmnt -T /tmp
findmnt -T "$HOME"
make test-cleanup-preview
~~~

For a custom mount check its actual location with df and findmnt. The report compares devices with /tmp, / and the conventional PostgreSQL directory where visible. A separate tablespace, cluster directory, container, quota or shared storage pool can invalidate a device comparison. On the host, check the real data directory with `sudo -u postgres psql -XAt -d aurora -c 'SHOW data_directory'` and inspect its filesystem separately. The development tools never connect to production to determine this.

## Capacity protection

| Ordinary shell variable | Default | Meaning |
|---|---:|---|
| AURORA_TEST_REQUIRED_MB | 320 | Estimated additional MiB at admission |
| AURORA_TEST_RESERVE_MB | 512 | MiB to leave available during the run |
| AURORA_TEST_REQUIRED_INODES | 24000 | Additional free inodes at admission |
| AURORA_TEST_RESERVE_INODES | 10000 | Free inode floor on reporting filesystems |
| AURORA_TEST_TIMEOUT_SECONDS | 3600 | Per supervised child, including a release gate |
| AURORA_TEST_PROFILE | unset | Set to 1 to sample the suite |

The default admission budget is 832 MiB and 34,000 free inodes. It allows headroom above measured synthetic peaks, including a second restore cluster. These are starting estimates. Raise the reserve when sharing with system services or PostgreSQL. Increase the requirement for real restore rehearsals to cover expanded data, indexes, WAL, and another copy for optional transfer validation. Reserve additional space separately for the operator's input and export destinations, production backups and release snapshots. Use positive integers. Increase the timeout on a slower machine after checking progress. Filesystem limits are sampled about every half second during supervised work. Rapid writes can outpace sampling. Do not rely on it as a hard quota.

A run holds an exclusive lock on the chosen root. Use one root per operator and run verifications serially. Separate roots or other users on the same device do not coordinate. The supervisor sets a private umask, TMPDIR, TMP, TEMP, Python's tempfile directory and pytest base inside the unique run. Nested synthetic restore and release tests share admission. The PostgreSQL and Builder test sockets occupy short private directories under /tmp. That filesystem still needs room for socket entries. Pytest frees successful temporary fixtures promptly. Migration databases are dropped after their own tests. On completion the entire run is discarded, including failed fixtures. Keep a bounded text report separately if needed.

Only a newly initialised synthetic server receives 4 MiB WAL segments, 8 and 48 MiB WAL sizing targets, minimal WAL with replication senders disabled, and a 64 MiB per-process temporary-file limit. The WAL target is soft. Fsync remains on. The administrative fixture uses one verified connection for resets and requests a checkpoint every 32 resets to release deferred relation files. TRUNCATE, identity resets, actual commits, role separation, independent connections and locking tests remain. Restore verification uses its own server with standard durability and WAL settings.

Profiles sample allocated blocks approximately once per second. PostgreSQL includes WAL and the nested restore. Named categories can overlap. Peaks need not coincide. Short events and in-memory Git archives may not appear. The reported elapsed test time includes server setup and ordinary cleanup for a standalone run. Compare successive runs and check `make test-storage` afterwards.

## Interruption and recovery

Use Ctrl-C once and allow the supervisor to terminate its own group and wait for fast PostgreSQL shutdown. The direct runner retains the child's exit code. GNU Make may report its own nonzero result. Inspect after interruption or reboot.

~~~bash
make test-storage
make test-cleanup-preview
# Only after confirming the listed abandoned runs
make test-cleanup
make test-storage
~~~

Cleanup checks the exact marker, boot and process identity, UID, inode and device, exclusive lock, tree ownership, mounts, postmaster PID files, active working directories and registered empty socket directories. Symlinks are never traversed. Unknown, locked or ambiguous runs are preserved. A power loss can leave a PID file. A killed supervisor can leave a real process. Do not delete PID files, stop system PostgreSQL or use a wildcard to clear /tmp. Check the exact reported path and PID with the following read-only checks, substituting the verified paths.

~~~bash
read -r -p 'Full reported run path ' run
ls -lad -- "$run" "$run"/pg-*
cat -- "$run/.aurora-disposable-v1"
for dir in "$run"/pg-*/cluster; do
  if test -f "$dir/postmaster.pid"; then
    head -n 1 "$dir/postmaster.pid"
    pg_ctl -D "$dir" status
  fi
done
~~~

Use the matching PostgreSQL binary directory if pg_ctl is outside PATH. Compare the PID owner, process start time, command and /proc/PID/cwd with the exact disposable cluster. Only a positively identified orphaned disposable server may be stopped by its owner with `pg_ctl -D "$dir" -m fast -w stop` using that verified directory. Re-run preview afterwards. Leave any ambiguity, unexpected socket entries or stale PID files for administrator review. Unmarked historical temporary folders are outside this cleaner's scope.

Both upgrade-plan and upgrade run the full suite against the exact fetched archive and verify the managed manifest after testing. A prior success cannot prove unchanged tools, dependencies, environment or checkout. No result cache or skip switch is used.

## Day 16 verification

Install requirements-dev.txt and requirements-mailopoly.txt in the ordinary user's source virtual environment before offline verification. A missing MCP package can skip the correspondence fixtures. Check for zero skips. Keep the previous release probe, full profile and pinned upgrade-plan sequential. The latter extracts its own candidate and runs the gate again.
