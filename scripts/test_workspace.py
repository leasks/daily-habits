"""Linux, ordinary-user supervisor for synthetic tests and isolated restore checks."""

import fcntl
import json
import os
import re
import secrets
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

MIB = 1024**2
BOOT = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
UID = os.geteuid()
MARK = ".aurora-disposable-v1"
RUN = re.compile(r"run-[a-f0-9]{24}")
SOCKET = re.compile(r"/tmp/aurora-s-[a-f0-9]{24}")
RESERVED = (
    "/tmp",
    "/etc",
    "/opt",
    "/usr",
    "/var",
    "/proc",
    "/sys",
    "/dev",
    "/run",
    "/boot",
    "/root",
)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def private(path):
    s = path.lstat()
    require(
        stat.S_ISDIR(s.st_mode)
        and s.st_uid == UID
        and stat.S_IMODE(s.st_mode) == 0o700,
        f"Expected private owned directory (0700): {path}",
    )
    return [s.st_dev, s.st_ino]


def root_path(create=False):
    require(UID != 0, "Use the ordinary deployment user")
    path = Path(
        os.environ.get(
            "AURORA_TEST_ROOT", Path.home() / ".local/share/aurora/test-runs"
        )
    )
    require(
        path.is_absolute()
        and len(path.parts) >= 3
        and path != Path.home()
        and path.resolve() == path
        and not any(path.is_relative_to(p) for p in RESERVED)
        and not any(ch in str(path) for ch in "\n\r:\t'\"\\$" + chr(96)),
        "Unsafe test root. Use an absolute physical directory outside system paths",
    )
    for parent in (path, *path.parents):
        require(
            not any(
                (parent / name).exists()
                for name in (".git", "PG_VERSION", "pyvenv.cfg", MARK, "DEPLOYED")
            )
            and parent.name not in ("backups", "aurora-releases")
            and not parent.is_symlink(),
            "Refusing checkout, installation, backup, database or nested workspace",
        )
        if parent.exists():
            s = parent.stat()
            require(
                s.st_uid in (0, UID) and not s.st_mode & 0o022,
                f"Unsafe writable parent: {parent}",
            )
    if create:
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.exists():
        private(path)
    return path


def process(pid):
    try:
        fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        return int(fields[1]), int(fields[19])
    except FileNotFoundError:
        return None


def ancestor(pid):
    current = os.getpid()
    while current > 1:
        if current == pid:
            return True
        current = (process(current) or (0, 0))[0]
    return False


@contextmanager
def locked(path, shared=False):
    fd = os.open(path, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, (fcntl.LOCK_SH if shared else fcntl.LOCK_EX) | fcntl.LOCK_NB)
        yield fd
    finally:
        os.close(fd)


def identify(path):
    require(RUN.fullmatch(path.name), "Unknown run name")
    identity = private(path)
    file = path / MARK
    s = file.lstat()
    require(
        stat.S_ISREG(s.st_mode)
        and s.st_uid == UID
        and s.st_nlink == 1
        and s.st_size < 2048
        and not s.st_mode & 0o077,
        "Invalid marker",
    )
    data = json.loads(file.read_text())
    require(
        data["path"] == str(path)
        and data["uid"] == UID
        and data["identity"] == identity
        and data["pid"] > 1
        and data["start"] > 0
        and re.fullmatch(r"[a-f0-9-]{36}", data["boot"]),
        "Mismatched marker",
    )
    return data


def alive(data):
    return (
        data["boot"] == BOOT and (process(data["pid"]) or (0, None))[1] == data["start"]
    )


def create_run(root):
    path = root / ("run-" + secrets.token_hex(12))
    path.mkdir(mode=0o700)
    try:
        data = {
            "path": str(path),
            "identity": private(path),
            "uid": UID,
            "boot": BOOT,
            "pid": os.getpid(),
            "start": process(os.getpid())[1],
        }
        with (path / MARK).open("x") as f:
            json.dump(data, f)
    except BaseException:
        (path / MARK).unlink(missing_ok=True)
        path.rmdir()
        raise
    return path


def inspect_tree(path):
    """lstat every entry. rmtree also uses fd-based traversal and unlinks symlinks."""
    device = path.stat().st_dev
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        mount = Path(line.split()[4].replace("\\040", " "))
        require(not mount.is_relative_to(path), "Nested mount")
    for base, dirs, files in os.walk(path, onerror=raise_error):
        require(
            "postmaster.pid" not in files and ".retain" not in files,
            "Postmaster PID or retention marker present",
        )
        for name in dirs + files:
            child = Path(base) / name
            s = child.lstat()
            require(s.st_uid == UID and s.st_dev == device, "Foreign file or mount")


def raise_error(error):
    raise error


def sockets(path, pattern="pg-*"):
    for area in path.glob(pattern):
        private(area)
        item = area / "socket.json"
        if not item.exists() and not item.is_symlink():
            continue
        require(not item.is_symlink() and item.is_file(), "Invalid socket marker")
        record = json.loads(item.read_text())
        target = Path(record["path"])
        require(SOCKET.fullmatch(str(target)), "Unexpected socket path")
        if target.exists() or target.is_symlink():
            require(
                private(target) == record["identity"] and not any(target.iterdir()),
                "Socket directory in use or unrecognised",
            )
            yield target


def verify(path):
    require(shutil.rmtree.avoids_symlink_attacks, "FD-safe deletion unavailable")
    inspect_tree(path)
    # Supplement the run lock, tree and postmaster.pid checks. Ubuntu can
    # deny cwd access even to unrelated processes belonging to this UID.
    # Never suppress a failure to inspect the workspace itself.
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            if proc.stat().st_uid == UID and Path(
                os.readlink(proc / "cwd")
            ).is_relative_to(path):
                raise RuntimeError("Process still using workspace")
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue
    return list(sockets(path))


def remove(path, owner=False, preview=False):
    with locked(path):
        data = identify(path)
        require(
            (owner and data["pid"] == os.getpid() and alive(data))
            or (not owner and not alive(data)),
            "Active workspace",
        )
        targets = verify(path)
        if not preview:
            for target in targets:
                target.rmdir()
            shutil.rmtree(path)


def usage(path):
    totals = {
        key: 0
        for key in (
            "total",
            "postgres",
            "wal",
            "pgsql_tmp",
            "pytest",
            "archives",
            "candidate",
            "restore",
            "inodes",
        )
    }
    for base, dirs, files in os.walk(path):
        rel = Path(base).relative_to(path).parts
        for name in [".", *files]:
            try:
                size = (Path(base) / name).lstat().st_blocks * 512
            except FileNotFoundError:
                continue
            totals["inodes"] += 1
            totals["total"] += size
            if "cluster" in rel:
                totals["postgres"] += size
                if "pg_wal" in rel:
                    totals["wal"] += size
                if "pgsql_tmp" in rel:
                    totals["pgsql_tmp"] += size
                if "pg-restore" in rel:
                    totals["restore"] += size
            if "pytest" in rel:
                totals["pytest"] += size
            if "candidate" in rel:
                totals["candidate"] += size
            if name.endswith((".dump", ".tar", ".zip", ".gz")):
                totals["archives"] += size
    return totals


def runs(root, action):
    if not root.exists():
        return
    for path in sorted(root.iterdir()):
        if not RUN.fullmatch(path.name):
            print("Unidentified entry preserved", path.name)
            continue
        try:
            data = identify(path)
            size = usage(path)["total"] // 1024
            if alive(data):
                print(path.name, size, "KiB active")
                continue
            remove(path, preview=action != "cleanup")
            print(
                path.name,
                size,
                "KiB",
                "removed" if action == "cleanup" else "abandoned · eligible",
            )
        except (OSError, RuntimeError, ValueError, KeyError, TypeError) as exc:
            print(
                path.name,
                "preserved · active lock or ownership/stop unverified",
                type(exc).__name__,
            )


def setting(key, default):
    value = int(os.environ.get("AURORA_TEST_" + key, default))
    require(value > 0, "Thresholds must be positive")
    return value


def capacity(path, preflight=False, report=False):
    v = os.statvfs(path)
    free = v.f_bavail * v.f_frsize // MIB
    nodes = v.f_favail if v.f_files else None
    reserve = setting("RESERVE_MB", 512)
    estimate = setting("REQUIRED_MB", 320)
    spare = setting("RESERVE_INODES", 10000)
    needed = setting("REQUIRED_INODES", 24000)
    if report:
        dev = path.stat().st_dev

        def shared(other):
            try:
                return "shared" if Path(other).stat().st_dev == dev else "separate"
            except OSError:
                return "unknown"

        mount = next(p for p in (path, *path.parents) if p.is_mount())
        tmp = subprocess.check_output(
            ["/usr/bin/stat", "-f", "-c", "%T", "/tmp"], text=True
        ).strip()
        print(
            f"Mount {mount} · root {shared('/')} · /tmp {tmp} {shared('/tmp')} · /var/lib/postgresql {shared('/var/lib/postgresql')} (actual database mount unverified)"
        )
        print(
            f"Free {free} MiB / {nodes} inodes · estimated need {estimate} MiB / {needed} inodes · reserve {reserve} MiB / {spare} inodes",
            flush=True,
        )
    require(
        free >= reserve + estimate * preflight
        and (nodes is None or nodes >= spare + needed * preflight),
        "Insufficient free space or inodes. Check make test-storage and select a larger AURORA_TEST_ROOT",
    )


@contextmanager
def workspace():
    os.umask(0o077)
    root = root_path(True)
    existing = os.environ.get("AURORA_TEST_RUN")
    if existing:
        path = Path(existing)
        data = identify(path)
        require(
            path.parent == root and alive(data) and ancestor(data["pid"]),
            "Invalid nested run",
        )
        try:
            with locked(root):
                raise RuntimeError("Nested run missing admission lock")
        except BlockingIOError:
            pass
        with locked(path, shared=True):
            yield path
        return
    with locked(root):
        print("Aurora test root", root)
        runs(root, "preview")
        capacity(root, True, True)
        path = create_run(root)
        print("Workspace", path, flush=True)
        saved = {
            k: os.environ.get(k) for k in ("TMPDIR", "TMP", "TEMP", "AURORA_TEST_RUN")
        }
        temp = tempfile.tempdir
        try:
            for key in saved:
                os.environ[key] = str(path)
            tempfile.tempdir = str(path)
            with locked(path, shared=True):
                yield path
        finally:
            tempfile.tempdir = temp
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
            failing = sys.exc_info()[0] is not None
            try:
                remove(path, owner=True)
                print("Cleanup verified · remaining run storage 0 bytes", flush=True)
            except Exception as exc:
                print(
                    f"WARNING preserved {path} ({type(exc).__name__}). Verify processes and ownership before make test-cleanup-preview.",
                    file=sys.stderr,
                )
                if not failing:
                    raise


def run_child(path, cmd, env, cancel, profile, *, cwd=None, stdout=None):
    start = time.monotonic()
    deadline = start + setting("TIMEOUT_SECONDS", 3600)
    peak = {}
    last = start - 10
    with locked(path, shared=True) as fd:
        p = subprocess.Popen(
            cmd, env=env, cwd=cwd, stdout=stdout, start_new_session=True, pass_fds=(fd,)
        )
        try:
            while p.poll() is None:
                if cancel:
                    return 128 + cancel[0]
                if time.monotonic() > deadline:
                    print("Test timeout", file=sys.stderr)
                    return 124
                capacity(path)
                if profile and time.monotonic() - last >= 1:
                    last = time.monotonic()
                    for key, value in usage(path).items():
                        peak[key] = max(peak.get(key, 0), value)
                try:
                    p.wait(timeout=0.5)
                except subprocess.TimeoutExpired:
                    pass
            return p.returncode if p.returncode >= 0 else 128 - p.returncode
        finally:
            if p.poll() is None:
                try:
                    os.killpg(p.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                try:
                    p.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    os.killpg(p.pid, signal.SIGKILL)
                    p.wait()
            if profile:
                print(
                    "Sampled peaks (KiB except inodes)",
                    {k: v if k == "inodes" else v // 1024 for k, v in peak.items()},
                    f"elapsed {time.monotonic() - start:.1f}s",
                    flush=True,
                )


def full_gate(area, root):
    """Never reuse results. Keep the planner able to interrupt its own make tree."""
    env = os.environ.copy()
    for key in ("MAKEFLAGS", "MFLAGS", "GNUMAKEFLAGS", "MAKEFILES", "MAKEOVERRIDES"):
        env.pop(key, None)
    cancel = []
    handlers = {}
    try:
        for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            handlers[sig] = signal.signal(sig, lambda n, _: cancel.append(n))
        code = run_child(area, ["make", "test"], env, cancel, False, cwd=root)
        require(code == 0 and not cancel, f"Mandatory make test failed ({code})")
    finally:
        for sig, handler in handlers.items():
            signal.signal(sig, handler)


def cluster(path, kind, command, cancel):
    """Own the exact foreground server process. Only the synthetic cluster is tuned."""
    area = path / ("pg-" + kind)
    area.mkdir(mode=0o700)
    identity = private(area)
    data = area / "cluster"
    sock = Path("/tmp") / ("aurora-s-" + secrets.token_hex(12))
    sock.mkdir(mode=0o700)
    server = None
    try:
        (area / "socket.json").write_text(
            json.dumps({"path": str(sock), "identity": private(sock)})
        )
        testing = kind == "test"
        env = os.environ.copy()
        for key in list(env):
            if key.startswith("PG") or key in (
                "PYTEST_ADDOPTS",
                "PYTEST_PLUGINS",
                "AURORA_FIXTURE",
            ):
                del env[key]
        env.update(
            PGHOST=str(sock),
            PGPORT="55741" if testing else "55369",
            PGUSER="postgres",
            PGDATABASE="aurora_test" if testing else "aurora_stage",
            AURORA_PG_AREA=str(area),
        )
        args = [
            "initdb",
            "-U",
            "postgres",
            "-D",
            str(data),
            "--auth-local=trust",
            "--auth-host=reject",
            "-E",
            "UTF8",
            "--no-locale",
        ]
        options = []
        if testing:
            args.append("--wal-segsize=4")
            options = [
                "-c",
                "wal_level=minimal",
                "-c",
                "max_wal_senders=0",
                "-c",
                "min_wal_size=8MB",
                "-c",
                "max_wal_size=48MB",
                "-c",
                "temp_file_limit=65536",
            ]
            env["AURORA_FIXTURE"] = str(area)
        with (area / "log").open("w") as log:
            status = run_child(path, args, env, cancel, False, stdout=log)
            if status:
                return status
            if cancel:
                return 128 + cancel[0]
            # Keep a shared lease across supervisor death and the short
            # startup interval before PostgreSQL creates postmaster.pid.
            with locked(path, shared=True) as lease:
                server = subprocess.Popen(
                    [
                        "postgres",
                        "-D",
                        str(data),
                        "-k",
                        str(sock),
                        "-h",
                        "",
                        "-p",
                        env["PGPORT"],
                        *options,
                    ],
                    env=env,
                    stdout=log,
                    stderr=log,
                    start_new_session=True,
                    pass_fds=(lease,),
                )
            for _ in range(300):
                if cancel:
                    return 128 + cancel[0]
                require(server.poll() is None, "Disposable PostgreSQL startup failed")
                if (
                    subprocess.run(
                        ["pg_isready", "-q", "-d", "postgres"], check=False, env=env
                    ).returncode
                    == 0
                ):
                    break
                time.sleep(0.1)
            else:
                raise RuntimeError("PostgreSQL startup timed out")
            return run_child(
                path,
                command,
                env,
                cancel,
                testing and os.environ.get("AURORA_TEST_PROFILE") == "1",
            )
    finally:
        if server is not None and server.poll() is None:
            server.send_signal(signal.SIGINT)
            try:
                server.wait(timeout=30)
            except subprocess.TimeoutExpired:
                print(
                    f"WARNING stop unconfirmed. Preserve {area}, inspect disposable PID {server.pid}",
                    file=sys.stderr,
                )
        if (server is None or server.poll() is not None) and not (
            data / "postmaster.pid"
        ).exists():
            try:
                require(
                    private(area) == identity, "Disposable cluster identity changed"
                )
                if (area / "socket.json").exists():
                    for target in sockets(path, area.name):
                        if target == sock:
                            target.rmdir()
                else:
                    sock.rmdir()
                verify(area)
                shutil.rmtree(area)
            except (OSError, RuntimeError):
                print(
                    f"WARNING cleanup incomplete for {area}. Check make test-storage",
                    file=sys.stderr,
                )


def main(action, *args):
    if action in ("storage", "preview", "cleanup"):
        root = root_path()
        print("Aurora test root", root)
        if action == "cleanup" and root.exists():
            with locked(root):
                runs(root, action)
        else:
            runs(root, action)
        if action == "storage":
            capacity(next(p for p in (root, *root.parents) if p.exists()), True, True)
        return 0
    require(action in ("test", "restore"), "Unknown workspace mode")
    cancel = []
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, lambda n, _: cancel.append(n))
    start = time.monotonic()
    with workspace() as path:
        code = cluster(path, action, args, cancel)
        if code:
            raise SystemExit(code)
    if action == "test":
        print(f"Supervised test elapsed {time.monotonic() - start:.1f}s", flush=True)
    return code


if __name__ == "__main__":
    try:
        sys.exit(main(*sys.argv[1:]))
    except BlockingIOError:
        sys.exit(
            "Another Aurora verification holds this workspace. Check make test-storage."
        )
    except (OSError, RuntimeError, ValueError) as error:
        sys.exit(f"Verification stopped: {error}")
