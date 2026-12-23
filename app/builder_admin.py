"""Read-only compatibility probe and explicitly confirmed disposable paid smoke test."""

import json
import os
import platform
import pwd
import shutil
import sys
import tempfile
from pathlib import Path

from . import builder_policy as policy
from . import builder_runner as runner
from .builder_service import credential


def doctor():
    print(platform.freedesktop_os_release()["PRETTY_NAME"], platform.machine())
    print(
        next(
            line.strip()
            for line in Path("/proc/meminfo").read_text().splitlines()
            if "MemAvailable" in line
        )
    )
    for path in [Path("/opt"), policy.ROOT / "results"]:
        if path.exists():
            print(path, shutil.disk_usage(path).free // 2**20, "MiB free")
    for name in ["git", "python3", "bwrap", "systemctl"]:
        print(name, shutil.which(name, path=runner.ENV["PATH"]) or "missing")
    print("Registered aliases and keys", len(policy.registry()))
    print("Registry present", policy.REGISTRY.exists())
    try:
        account = pwd.getpwnam("aurora-builder")
        print("Builder UID", account.pw_uid)
        for p in [policy.ROOT, policy.ROOT / "results"]:
            print(
                p,
                "private",
                p.stat().st_uid == account.pw_uid and not p.stat().st_mode & 0o077,
            )
    except (KeyError, OSError):
        print("Account or protected directories absent")
    runner.discover(runner.CLI)
    print("CLI", policy.VERSION, "required flags present")
    probe()


def probe():
    import time

    with tempfile.TemporaryDirectory() as d:
        work = Path(d)
        (work / ".git").mkdir()
        mounts = ["--ro-bind", str(runner.CLI), "/codex"]
        args = runner.jail(work, mounts) + [
            "/bin/sh",
            "-ec",
            "mkdir -m700 /session/home; test ! -e /etc/aurora; test ! -e /run/docker.sock; /codex sandbox -- /usr/bin/true",
        ]
        code, _, _ = runner.command(args, work, time.monotonic() + 20, lambda: False)
        if code:
            raise runner.Stop("sandbox failed")
        print("PASS nested offline sandbox")


def smoke(model):
    from .builder_demo import project

    if pwd.getpwuid(os.geteuid()).pw_name != "aurora-builder":
        raise PermissionError
    os.umask(0o077)
    probe()
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        p = policy.validate(
            {**project(root), "model": model, "minutes": 2, "profile": "inspect"}
        )
        brief = policy.build(
            p,
            "INVESTIGATION",
            "Describe the missing function in one sentence. No changes.",
            2,
        )
        job = {"brief": brief, "policy": p, "id": 1, "revision": 1}
        result = runner.execute(
            job,
            root / "planner.git" / ".git",
            root,
            runner.CLI,
            credential(),
            lambda: False,
            lambda: True,
            seconds=120,
        )
        print(json.dumps(result))
        if result["status"] != "complete":
            sys.exit(1)


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["doctor"]:
            doctor()
        elif sys.argv[1:] == ["version"]:
            runner.discover(runner.CLI)
            print(policy.VERSION)
        elif sys.argv[1:] == ["auth"]:
            credential()
            print("Dedicated API credential present. Provider validity untested.")
        elif len(sys.argv) == 4 and sys.argv[1:3] == ["smoke", "CONFIRM-PAID"]:
            smoke(sys.argv[3])
        else:
            raise ValueError
    except runner.Stop as e:
        print("FAIL", str(e))
        sys.exit(1)
    except Exception as e:
        print("FAIL", type(e).__name__)
        sys.exit(1)
