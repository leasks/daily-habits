"""Read-only compatibility probe and explicitly confirmed disposable subscription smoke test."""

import json
import os
import platform
import pwd
import shutil
import sys
import tempfile
from pathlib import Path

from . import builder_chat as chat
from . import builder_policy as policy
from . import builder_runner as runner
from .builder_service import credential
from .version import VERSION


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
        for p in [policy.ROOT, policy.ROOT / "results", chat.HOME]:
            print(
                p,
                "private",
                p.stat().st_uid == account.pw_uid and not p.stat().st_mode & 0o077,
            )
    except (KeyError, OSError):
        print("Account or protected directories absent")
    runner.discover(runner.CLI)
    print("CLI", policy.VERSION, "required flags present")
    print("Automatic API fallback disabled. Use builder-status for core settings.")
    if pwd.getpwuid(os.geteuid()).pw_name == "aurora-builder":
        try:
            chat.manage("status")
        except runner.Stop as exc:
            print("Subscription login unavailable", str(exc))
    probe()


def probe():
    import time

    runner.discover(runner.CLI)
    restriction = Path("/proc/sys/kernel/apparmor_restrict_unprivileged_userns")
    if restriction.exists():
        print("AppArmor user namespace restrictions", restriction.read_text().strip())
    with tempfile.TemporaryDirectory() as d:
        work = Path(d)
        (work / ".git").mkdir()
        check = 'test ! -e /proc/self && test ! -e /identity && test ! -e /etc/aurora && test ! -e /run/docker.sock && test ! -e /gateway && test ! -e /var/lib/aurora-builder && test -z "${OPENAI_API_KEY-}${CODEX_API_KEY-}"'
        code, _, err = runner.command(
            runner.validation_jail(work) + ["/bin/sh", "-ec", check],
            work,
            time.monotonic() + 10,
            lambda: False,
        )
        if code and b"mount proc" in err:
            raise runner.Stop("validation proc mount denied")
        if code or any(k.endswith("_API_KEY") for k in runner.ENV):
            raise runner.Stop("validation sandbox failed")
        print("PASS disconnected validation. No API env or gateway mounts.")
    print("Checking isolated systemd client and standalone Codex child")
    chat.probe(time.monotonic() + 45, lambda: False)
    print("PASS native child denied private marker, work writes and sockets")


def smoke(model):
    from .builder_demo import project

    if pwd.getpwuid(os.geteuid()).pw_name != "aurora-builder":
        raise PermissionError
    os.umask(0o077)
    probe()
    print("Provider openai · forced ChatGPT · gateway excluded · no publication")
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        p = policy.validate(
            {**project(root), "model": model, "minutes": 2, "write": ["planner.py"]}
        )
        brief = policy.build(
            p,
            "PROTOTYPE",
            "Implement missing(team, replies) in planner.py to return team members who have not replied, in original order.",
            2,
            "chatgpt",
            "supervised",
        )
        job = {"brief": brief, "policy": p, "id": 1, "revision": 1}
        result = runner.execute(
            job,
            root / "planner.git" / ".git",
            root,
            runner.CLI,
            None,
            lambda: False,
            lambda: True,
            seconds=120,
        )
        print(json.dumps(result))
        print(
            "Check plan and API usage separately. Billing and remaining allowance unknown."
        )
        if (
            result["status"] != "complete"
            or result["files"] != ["planner.py"]
            or result["tests"] != "passed"
        ):
            sys.exit(1)


if __name__ == "__main__":
    try:
        os.umask(0o077)
        if len(sys.argv) == 2 and sys.argv[1] in (
            "login",
            "logout",
            "status",
            "verify",
        ):
            if pwd.getpwuid(os.geteuid()).pw_name != "aurora-builder":
                raise PermissionError
            if sys.argv[1] == "verify":
                probe()
            else:
                chat.manage(sys.argv[1])
        elif sys.argv[1:] == ["doctor"]:
            doctor()
        elif sys.argv[1:] == ["version"]:
            runner.discover(runner.CLI)
            print("Codex", policy.VERSION, "· Aurora", VERSION)
        elif sys.argv[1:] == ["auth"]:
            credential()
            print("Dedicated API credential present. Provider validity untested.")
        elif len(sys.argv) == 4 and sys.argv[1:3] == ["smoke", "CONFIRM-SUBSCRIPTION"]:
            smoke(sys.argv[3])
        else:
            raise ValueError
    except runner.Stop as e:
        print("FAIL", str(e))
        if str(e) in {"missing TLS roots", "invalid TLS roots"}:
            print(
                "Check ca-certificates and the read-only /ca-bundle.crt service mount."
            )
        if str(e) == "client unavailable":
            print(
                "Check aurora-codex.socket and the aurora-codex@ service journal. No model retry."
            )
        if str(e) in {"native namespace denied", "validation sandbox failed"}:
            print(
                "Check kernel AppArmor denials for bwrap. Keep execution disabled and host protections intact."
            )
        sys.exit(1)
    except Exception as e:
        print("FAIL", type(e).__name__)
        sys.exit(1)
