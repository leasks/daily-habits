"""Release planner runs as the operator. The privileged phase never fetches code or installs packages."""

import datetime
import grp
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

LIVE = Path("/opt/aurora")
STORE = Path("/opt/aurora-releases")
ETC = Path("/etc/aurora")
UNITS = Path("/etc/systemd/system")
BACKUPS = Path("/var/backups/aurora")
SERVICES = [
    "aurora.service",
    "aurora-jobs.timer",
    "aurora-calendar-sync.timer",
    "aurora-backup.timer",
]
JOBS = [name.replace(".timer", ".service") for name in SERVICES[1:]]
ALLOWED = re.compile(
    r"(?:app/aurora(?:192|512)\.png|app/ledger\.css|app/landscape\.svg|ledger/aurora-ledger(?:-refresh)?\.(?:timer|service)|app/\w+\.py|sql/(?:migrations/)?[\w.-]+\.sql|scripts/[\w-]+\.(?:sh|py)|systemd/aurora[\w-]*\.(?:timer|service)|Makefile|requirements\.txt)"
)
REMOTES = {
    "git@github.com:leasks/daily-habits",
    "https://github.com/leasks/daily-habits",
    "ssh://git@github.com/leasks/daily-habits",
}


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def output(*args, cwd=None):
    return subprocess.check_output(args, text=True, cwd=cwd).strip()


def run(*args, cwd=None):
    subprocess.run(args, check=True, cwd=cwd)


def version(root=None):
    # Resolve the same installation as the manifest check, including in isolated tests.
    if root is None:
        root = LIVE
    marker = root / "DEPLOYED"
    if marker.is_file():
        return marker.read_text().strip()
    return "manual (unknown commit)" if (root / "app").exists() else "no deployment"


def files(root):
    result = {}
    for folder in (
        "app",
        "sql",
        "scripts",
        "systemd",
        "ledger",
        "Makefile",
        "requirements.txt",
    ):
        base = root / folder
        require(not base.is_symlink(), "Unexpected symlink")
        for path in sorted(base.rglob("*") if base.is_dir() else [base]):
            name = str(path.relative_to(root))
            if not ALLOWED.fullmatch(name):
                continue
            require(
                not path.is_symlink()
                and path.is_file()
                and root.resolve() in path.resolve().parents,
                "Invalid release path",
            )
            result[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    require(
        {
            "app/worker.py",
            "app/config.py",
            "scripts/backup.sh",
            "sql/migrate.sql",
            "systemd/aurora.service",
        }
        <= result.keys(),
        "Incomplete installation",
    )
    return result


def digest(mapping):
    return hashlib.sha256(repr(sorted(mapping.items())).encode()).hexdigest()


def copy_release_files(source, target):
    manifest = files(source)
    for name in manifest:
        dest = target / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        require(
            not dest.is_symlink() and target.resolve() in dest.resolve().parents,
            "Unsafe destination",
        )
        with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as f:
            tmp = Path(f.name)
            f.write((source / name).read_bytes())
        tmp.chmod(0o755 if name.endswith(".sh") else 0o644)
        tmp.replace(dest)


def copy_release(source, target):
    manifest = files(source)
    copy_release_files(source, target)
    require(digest(files(target)) == digest(manifest), "Copy changed during staging")


def pin(target):
    require(
        output("git", "remote", "get-url", "origin").removesuffix(".git") in REMOTES,
        "Expected leasks/daily-habits origin without embedded credentials",
    )
    require(
        not output("git", "status", "--porcelain"),
        "Review local changes before upgrading",
    )
    require(
        re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", target) and ".." not in target,
        "Invalid target",
    )
    if re.fullmatch("[0-9a-f]{40}", target):
        run("git", "fetch", "--no-tags", "origin", target)
    else:
        target = target.removeprefix("origin/")
        refs = (
            [target]
            if target.startswith(("refs/heads/", "refs/tags/"))
            else ["refs/heads/" + target, "refs/tags/" + target]
        )
        found = output("git", "ls-remote", "--refs", "origin", *refs).splitlines()
        require(
            len(found) == 1,
            "Missing or ambiguous target. Specify refs/heads/... or refs/tags/...",
        )
        run("git", "fetch", "--no-tags", "origin", found[0].split()[1])
    sha = output("git", "rev-parse", "FETCH_HEAD^{commit}")
    metadata = output("git", "show", sha + ":app/version.py").splitlines()
    require(
        'VERSION = "0.16.0"' in metadata and "SCHEMA = 22" in metadata,
        "Expected an Aurora 0.16.0 release",
    )
    return sha


def plan(command, target):
    require(os.geteuid() != 0, "Run make as your ordinary deployment user")
    require(
        Path.cwd() == Path(output("git", "rev-parse", "--show-toplevel")),
        "Start at the repository root",
    )
    sha = pin(target)
    installed = version()
    print("Installed", installed, "\nProposed", sha, "0.16.0 · schema 22")
    previous = installed.split()[0]
    if re.fullmatch("[a-f0-9]{40}", previous):
        run("git", "diff", "--stat", previous, sha)
    else:
        run("git", "show", "--stat", "--oneline", sha)
    if command == "check-update":
        return
    # Imported only in the unprivileged planner, including under python -I.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from test_workspace import full_gate, workspace

    with workspace() as area:
        root = Path(tempfile.mkdtemp(dir=area, prefix="extract-")) / "candidate"
        root.mkdir()
        archive = subprocess.check_output(["git", "archive", "--format=tar", sha])
        import io
        import tarfile

        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            require(
                all(m.isfile() or m.isdir() for m in tar),
                "Symlinks and special files forbidden",
            )
            tar.extractall(root, filter="data")
        candidate = files(root)
        require(
            {
                "app/ledger.css",
                "app/aurora192.png",
                "app/aurora512.png",
                "app/board.py",
                "app/adviser_ai.py",
                "app/family_notes.py",
                "app/tools.py",
                "app/trial_packets.py",
                "app/diagnostics.py",
                "app/diagnostic_capture.py",
                "app/participation.py",
                "app/specialists.py",
                "app/fitness.py",
                "app/profile.py",
                "app/workout_import.py",
                "app/landscape.svg",
                "app/ledger_web.py",
                "app/ledger_view.py",
                "app/ledger_export.py",
                "app/ledger_metrics.py",
                "app/sessions.py",
                "app/durations.py",
                "app/signals.py",
                "app/email_alerts.py",
                "app/email_report.py",
                "sql/migrations/014_inbox.sql",
                "sql/migrations/015_semantics.sql",
                "app/semantic.py",
                "app/quantity.py",
                "sql/migrations/016_opportunity.sql",
                "app/chief.py",
                "app/roles.py",
                "app/council.py",
                "app/followthrough.py",
                "app/claims.py",
                "app/model_trial.py",
                "sql/migrations/019_diagnostics.sql",
                "sql/migrations/020_portfolio.sql",
                "sql/migrations/021_objectives.sql",
                "sql/migrations/022_effort.sql",
                "app/objectives.py",
                "app/owner_controls.py",
                "app/acknowledgements.py",
                "app/dispatch.py",
                "app/dispatch_cases.py",
                "app/dispatch_eval.py",
                "app/friction.py",
                "app/portfolio.py",
                "app/job_health.py",
                "app/privacy.py",
                "app/checkin.py",
                "app/feedback.py",
                "scripts/test_workspace.py",
                "app/idea_review.py",
                "app/incidents.py",
                "sql/migrations/018_reviews.sql",
                "sql/migrations/017_chief.sql",
                "app/semantic_dispatch.py",
                "app/authorisation.py",
                "app/time_demo.py",
                "app/time_audit.py",
                "app/timing.py",
                "app/review.py",
                "scripts/ledger_install.sh",
                "scripts/ledger_key.py",
                "ledger/aurora-ledger.service",
                "ledger/aurora-ledger-refresh.service",
                "ledger/aurora-ledger-refresh.timer",
            }
            <= candidate.keys(),
            "Incomplete Ledger packaging",
        )
        before = files(LIVE) if LIVE.exists() else {}
        for key in sorted(before.keys() | candidate.keys()):
            if before.get(key) != candidate.get(key):
                print("Changed", key)
        if before:
            require(
                not (before.keys() - candidate.keys())
                or all(
                    name in ("scripts/release.py",)
                    for name in before.keys() - candidate.keys()
                ),
                "Extra deployed code. Preserve and review local files before proceeding.",
            )
            require(
                before["requirements.txt"] == candidate["requirements.txt"],
                "Dependency change needs separate reviewed venv upgrade",
            )
        require(
            shutil.disk_usage("/opt").free > 512 * 1024**2, "Insufficient /opt space"
        )
        fingerprint = digest(candidate)
        print("Pinned manifest", fingerprint, flush=True)
        if command == "upgrade":
            require(
                input("Review this commit. Type TEST to run its offline tests: ")
                == "TEST",
                "Cancelled",
            )
        (root / ".venv").symlink_to(Path.cwd() / ".venv", target_is_directory=True)
        run(".venv/bin/python", "-m", "pip", "check", cwd=root)
        if command == "upgrade-preview":
            print(
                "Preview only. No tests or deployment. Run make upgrade with this pin for full verification and approval."
            )
            return
        full_gate(area, root)
        require(fingerprint == digest(files(root)), "Candidate changed in tests")
        if command == "upgrade-plan":
            print(
                "Dry run complete. No sudo or service changes. Run make health on the server for privileged checks."
            )
            return
        require(before, "Expected existing managed installation")
        require(
            input(f"Type {sha[:12]} to back up and deploy this commit with sudo: ")
            == sha[:12],
            "Cancelled",
        )
        run(
            "sudo",
            "/usr/bin/python3",
            "-I",
            Path(__file__).resolve(),
            "apply",
            root,
            sha,
            fingerprint,
            digest(before),
        )


def psql(query):
    return output(
        "runuser",
        "-u",
        "postgres",
        "--",
        "psql",
        "-XqAt",
        "-v",
        "ON_ERROR_STOP=1",
        "-h",
        "/var/run/postgresql",
        "-p",
        "5432",
        "-d",
        "aurora",
        "-c",
        query,
        cwd=LIVE,
    )


def active(unit):
    return (
        subprocess.run(
            ["systemctl", "is-active", "--quiet", unit], check=False
        ).returncode
        == 0
    )


def checks(root, required_schema=None):
    require((ETC / ".managed").is_file(), "Missing managed installation marker")
    expected = (ETC / ".database").read_text().strip()
    require(
        expected
        and expected
        == psql(
            "SELECT system_identifier||':'||oid FROM pg_control_system(),pg_database WHERE datname='aurora'"
        ),
        "Database identity mismatch",
    )
    require(int(psql("SHOW server_version_num")) >= 140000, "PostgreSQL 14+ required")
    schema = int(psql("SELECT max(version) FROM aurora_versions"))
    require(
        schema in (8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22)
        and (
            required_schema is None
            or schema == required_schema
            or (
                required_schema in (10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21)
                and required_schema < schema <= 22
            )
        ),
        "Incompatible schema. Stop and review migrations.",
    )
    cfg = ETC / "aurora.env"
    require(
        cfg.is_file()
        and not cfg.is_symlink()
        and cfg.stat().st_uid == 0
        and cfg.stat().st_gid == grp.getgrnam("aurora").gr_gid
        and cfg.stat().st_mode & 0o777 == 0o640,
        "Check config permissions",
    )
    for key in ("TELEGRAM_USER_ID", "TELEGRAM_BOT_TOKEN"):
        require(
            re.search(r"^" + key + r"=\S+", cfg.read_text(), re.MULTILINE),
            "Missing " + key,
        )
    require(
        BACKUPS.is_dir() and shutil.which("pg_dump") and shutil.which("pg_restore"),
        "Check backup tools",
    )
    run("runuser", "-u", "postgres", "--", "test", "-w", BACKUPS, cwd=LIVE)
    size = int(psql("SELECT pg_database_size(current_database())"))
    require(
        shutil.disk_usage(BACKUPS).free > size + 128 * 1024**2,
        "Insufficient backup space",
    )
    run(
        "runuser",
        "-u",
        "aurora",
        "--",
        LIVE / ".venv/bin/python",
        "-m",
        "app.cli",
        "check",
        cwd=root,
    )
    print(
        "Schema",
        schema,
        "· pending interpretations",
        psql("SELECT count(*) FROM interpretation_queue"),
    )
    backups = sorted(BACKUPS.glob("aurora-*.dump"))
    print("Latest backup", backups[-1].name if backups else "none")
    return schema


def health(expected):
    metadata = (LIVE / "app/version.py").read_text().splitlines()
    require(
        "SCHEMA = 8" in metadata
        or "SCHEMA = 9" in metadata
        or "SCHEMA = 10" in metadata
        or "SCHEMA = 11" in metadata
        or "SCHEMA = 12" in metadata
        or "SCHEMA = 13" in metadata
        or "SCHEMA = 14" in metadata
        or "SCHEMA = 15" in metadata
        or "SCHEMA = 16" in metadata
        or "SCHEMA = 17" in metadata
        or "SCHEMA = 19" in metadata
        or "SCHEMA = 20" in metadata
        or "SCHEMA = 22" in metadata
        or "SCHEMA = 21" in metadata
        or "SCHEMA = 18" in metadata,
        "Unknown installed code",
    )
    checks(
        LIVE,
        22
        if "SCHEMA = 22" in metadata
        else 21
        if "SCHEMA = 21" in metadata
        else 20
        if "SCHEMA = 20" in metadata
        else 19
        if "SCHEMA = 19" in metadata
        else 18
        if "SCHEMA = 18" in metadata
        else 17
        if "SCHEMA = 17" in metadata
        else 16
        if "SCHEMA = 16" in metadata
        else 15
        if "SCHEMA = 15" in metadata
        else 14
        if "SCHEMA = 14" in metadata
        else 13
        if "SCHEMA = 13" in metadata
        else 12
        if "SCHEMA = 12" in metadata
        else 11
        if "SCHEMA = 11" in metadata
        else 10
        if "SCHEMA = 10" in metadata
        else None,
    )
    for unit in SERVICES:
        running = active(unit)
        print(unit, "active" if running else "inactive")
        require(unit not in expected or running, "Service failed to resume")
    if "aurora.service" in expected and (LIVE / "app/version.py").exists():
        import time

        for _ in range(15):
            if (
                psql(
                    "SELECT count(*) FROM pg_locks WHERE locktype='advisory' AND classid=0 AND objid=481053 AND granted AND database=(SELECT oid FROM pg_database WHERE datname=current_database())"
                )
                == "1"
            ):
                break
            time.sleep(1)
        else:
            raise RuntimeError("No Aurora worker session lock")
    run("systemctl", "list-timers", "--all", "aurora*", "--no-pager")


def install(root):
    # Only replace managed files. Keep the venv, credentials and unrelated files.
    surplus = files(LIVE).keys() - files(root).keys()
    copy_release_files(root, LIVE)
    for name in surplus:
        (LIVE / name).unlink()
    for path in (root / "systemd").iterdir():
        if path.suffix == ".service":
            dest = UNITS / path.name
            require(
                not dest.is_symlink()
                and dest.is_file()
                and dest.read_text().startswith("# Aurora managed"),
                "Unmanaged service definition",
            )
            shutil.copyfile(path, dest)
    run("systemctl", "daemon-reload")


def rollback_compatible():
    return psql("SELECT max(version) FROM aurora_versions") in (
        "13",
        "14",
        "15",
        "16",
        "17",
        "18",
        "19",
        "20",
        "21",
        "22",
    )


def rotate(candidate, previous, enabled, migrate):
    try:
        if enabled:
            run("systemctl", "stop", *enabled)
        require(
            not any(active(job) for job in JOBS),
            "A scheduled job is running. Try later.",
        )
        # Scheduled backups own retention. Avoid pruning with a shorter default
        # than an operator's systemd override during an upgrade.
        run(
            "runuser",
            "-u",
            "postgres",
            "--",
            "env",
            "RETENTION_DAYS=9999",
            LIVE / "scripts/backup.sh",
            cwd=LIVE,
        )
        if migrate:
            run(
                "runuser",
                "-u",
                "postgres",
                "--",
                "psql",
                "-X",
                "-h",
                "/var/run/postgresql",
                "-p",
                "5432",
                "-d",
                "aurora",
                "-v",
                "ON_ERROR_STOP=1",
                "-f",
                "sql/migrate.sql",
                cwd=candidate,
            )
    except BaseException:
        if enabled:
            run("systemctl", "start", *enabled)
        raise
    try:
        install(candidate)
        if enabled:
            run("systemctl", "start", *enabled)
        health(enabled)
    except BaseException:
        print("Deployment failed. Recovering previous application files.")
        if enabled:
            run("systemctl", "stop", *enabled)
        require(
            rollback_compatible(),
            "Unexpected database schema. Leave units stopped for recovery.",
        )
        install(previous)
        if enabled:
            run("systemctl", "start", *enabled)
        health(enabled)
        raise


def apply(args):
    import fcntl

    os.umask(0o022)
    os.chdir(LIVE)
    STORE.mkdir(mode=0o755, exist_ok=True)
    lock = (STORE / "lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    require(
        not any(
            active(name)
            for name in (
                "aurora-ledger.service",
                "aurora-ledger-refresh.timer",
                "aurora-ledger-refresh.service",
                "aurora-commission.timer",
                "aurora-commission.service",
                "aurora-engineering.socket",
                "aurora-engineering@*.service",
                "aurora-codex.socket",
                "aurora-codex@*.service",
            )
        ),
        "Stop the optional Ledger and builder before upgrading or rolling back.",
    )
    schema = checks(LIVE)
    require((LIVE / "app/version.py").is_file(), "Install Day 2 first")
    before = files(LIVE)
    for name in [SERVICES[0], *JOBS]:
        dest = UNITS / name
        require(
            not dest.is_symlink()
            and dest.read_bytes() == (LIVE / "systemd" / name).read_bytes(),
            "Review locally customised service " + name,
        )
    stamp = datetime.datetime.now(datetime.UTC).strftime("%Y%m%dT%H%M%S%fZ")
    previous = STORE / (stamp + "-previous")
    previous.mkdir(mode=0o700)
    copy_release(LIVE, previous)
    (previous / "DEPLOYED").write_text(version() + "\n")
    if args:
        source, sha, expected, prior = args
        require(prior == digest(before), "Installation changed during review")
        candidate = STORE / (stamp + "-candidate")
        candidate.mkdir()
        copy_release(Path(source), candidate)
        require(digest(files(candidate)) == expected, "Staged manifest mismatch")
        require(
            files(candidate)["requirements.txt"] == before["requirements.txt"],
            "Dependencies changed",
        )
        label = sha + " 0.16.0"
    else:
        candidate = STORE / (STORE / "previous").read_text().strip()
        require(
            candidate.parent == STORE
            and candidate.name.endswith("-previous")
            and schema == 22
            and (candidate / "app/version.py").is_file(),
            "Review rollback compatibility",
        )
        label = version(candidate).split(" deployed=")[0]
    require(
        files(candidate)["requirements.txt"] == before["requirements.txt"],
        "Venv mismatch",
    )
    run(
        "runuser",
        "-u",
        "aurora",
        "--",
        LIVE / ".venv/bin/python",
        "-m",
        "pip",
        "check",
        cwd=LIVE,
    )
    if args:
        checks(candidate)
    enabled = [unit for unit in SERVICES if active(unit)]
    (previous / "ACTIVE").write_text("\n".join(enabled))
    print("Snapshot", previous, "· previously active", enabled, flush=True)
    rotate(candidate, previous, enabled, bool(args))
    (LIVE / "DEPLOYED").write_text(
        f"{label} deployed={stamp} schema=22 previous={previous.name}\n"
    )
    (STORE / "previous").write_text(previous.name + "\n")
    print("Verified", version())


if __name__ == "__main__":
    try:
        action = sys.argv[1]
        if action == "version":
            print(
                "Aurora 0.16.0 · source",
                output("git", "rev-parse", "--short", "HEAD")
                if Path(".git").exists()
                else "installed files",
                "· deployed",
                version(),
            )
        elif action in ("upgrade", "upgrade-plan", "upgrade-preview", "check-update"):
            plan(
                action,
                os.environ.get("TARGET") or output("git", "branch", "--show-current"),
            )
        elif action in ("health", "rollback"):
            if action == "rollback":
                print("Installed", version())
                require(
                    input("Type ROLLBACK to restore previous compatible code only: ")
                    == "ROLLBACK",
                    "Cancelled",
                )
            run(
                "sudo",
                "/usr/bin/python3",
                "-I",
                Path(__file__).resolve(),
                "inspect" if action == "health" else "revert",
            )
        else:
            require(
                os.geteuid() == 0 and action in ("apply", "revert", "inspect"),
                "Invalid phase",
            )
            os.environ.clear()
            os.environ["PATH"] = "/usr/sbin:/usr/bin:/sbin:/bin"
            if action == "inspect":
                health(["aurora.service"])
            else:
                apply(sys.argv[2:])
    except (RuntimeError, OSError, subprocess.CalledProcessError, ValueError) as exc:
        raise SystemExit(f"Release stopped. {exc}") from None
