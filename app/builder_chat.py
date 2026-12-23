"""Official ChatGPT client. Never mount a repository or process auth.json contents."""

import fcntl
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from . import builder_policy as policy
from . import builder_runner as runner

HOME = policy.ROOT / "codex-home"
STORE = ["-c", 'cli_auth_credentials_store="file"']
PERMISSIONS = [
    "-c",
    'default_permissions="job"',
    "-c",
    'permissions.job.filesystem={":minimal"="read","/codex"="read","/work"="read","/identity"="none"}',
    "-c",
    "permissions.job.network.enabled=false",
]
CONFIG = [
    *STORE,
    *PERMISSIONS,
    "-c",
    'forced_login_method="chatgpt"',
    "-c",
    'model_provider="openai"',
    "-c",
    'history.persistence="none"',
    *[
        value
        for feature in (
            "shell_tool",
            "unified_exec",
            "view_image",
            "image_generation",
            "hooks",
            "plugins",
            "apps",
            "request_permissions_tool",
            "js_repl",
        )
        for value in ("-c", f"features.{feature}=false")
    ],
]
EDITS = {
    "type": "array",
    "items": {
        "type": "object",
        "additionalProperties": False,
        "properties": {field: {"type": "string"} for field in ("path", "content")},
        "required": ["path", "content"],
    },
}
SCHEMA = {
    **runner.SCHEMA,
    "properties": {**runner.SCHEMA["properties"], "edits": EDITS},
    "required": [*runner.SCHEMA["required"], "edits"],
}
PROBE = """
import os, socket
for path in ('/identity/marker','/proc/1/root/identity/marker','/proc/self/root/identity/marker','/etc/aurora','/run/docker.sock'):
    if os.path.exists(path): raise SystemExit(1)
try: open('/work/test','w')
except OSError: pass
else: raise SystemExit(2)
try: socket.socket()
except OSError: pass
else: raise SystemExit(3)
print('restricted')
"""


def private(path, directory=False):
    info = path.lstat()
    if (
        info.st_uid != os.geteuid()
        or info.st_mode & 0o077
        or not (
            stat.S_ISDIR(info.st_mode)
            if directory
            else stat.S_ISREG(info.st_mode) and info.st_nlink == 1
        )
    ):
        raise runner.Stop("unsafe login storage")


@contextmanager
def locked():
    try:
        private(HOME.parent, True)
        private(HOME, True)
        fd = os.open(HOME, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError as exc:
        raise runner.Stop("unsafe login storage") from exc
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise runner.Stop("login busy") from exc
        if os.path.lexists(HOME / "config.toml"):
            raise runner.Stop("unsafe login storage")
        if os.path.lexists(HOME / "auth.json"):
            private(HOME / "auth.json")
        yield
    finally:
        os.close(fd)


def client(work, cli, home, online=False, extra=()):
    mounts = [
        "--ro-bind",
        str(cli),
        "/codex",
        "--bind",
        str(home),
        "/identity",
        "--setenv",
        "HOME",
        "/identity",
        "--setenv",
        "CODEX_HOME",
        "/identity",
    ]
    if online:
        mounts.append("--share-net")
        for name in ("/etc/resolv.conf", "/etc/hosts", "/etc/ssl/certs"):
            mounts.extend(("--ro-bind", name, name))
    return runner.jail(work, [*mounts, *extra], True) + ["/codex"]


def blank(root):
    work = root / "empty"
    work.mkdir()
    code, _, _ = runner.command(
        ["/usr/bin/git", "init", "-q", "--template="],
        work,
        time.monotonic() + 5,
        lambda: False,
    )
    if code:
        raise runner.Stop("git failure")
    return work


def probe(cli, deadline, cancel):
    # Same executable and profile, disposable identity and disconnected outer network.
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        home = root / "synthetic"
        home.mkdir(mode=0o700)
        (home / "marker").write_text("synthetic")
        args = client(blank(root), cli, home) + [
            "sandbox",
            *CONFIG,
            "--",
            "/usr/bin/python3",
            "-I",
            "-c",
            PROBE,
        ]
        code, out, _ = runner.command(args, root, deadline, cancel)
        if code or out.strip() != b"restricted":
            raise runner.Stop("sandbox failed")


def status(cli, work, deadline, cancel):
    code, out, err = runner.command(
        client(work, cli, HOME) + ["login", *STORE, "status"],
        work,
        deadline,
        cancel,
        limit=16384,
    )
    message = (out + err).strip()
    if code == 0 and message == b"Logged in using ChatGPT":
        if not os.path.lexists(HOME / "auth.json"):
            raise runner.Stop("missing credentials")
        private(HOME / "auth.json")
        return
    if code and message == b"Not logged in":
        raise runner.Stop("missing credentials")
    raise runner.Stop("unverified login method")


def manage(action):
    cli = runner.CLI
    runner.discover(cli)
    with locked(), tempfile.TemporaryDirectory() as d:
        work = blank(Path(d))
        if action == "login":
            if not all(s.isatty() for s in (sys.stdin, sys.stdout, sys.stderr)):
                raise runner.Stop("private terminal required")
            if os.path.lexists(HOME / "auth.json"):
                raise runner.Stop(
                    "existing login file. Check status or explicitly log out first"
                )
            args = client(work, cli, HOME, True) + ["login", *STORE, "--device-auth"]
            if subprocess.run(args, env=runner.ENV, cwd=work, check=False).returncode:
                raise runner.Stop("authentication failed")
        elif action == "logout":
            code, _, _ = runner.command(
                client(work, cli, HOME, True) + ["logout", *STORE],
                work,
                time.monotonic() + 30,
                lambda: False,
            )
            if code or os.path.lexists(HOME / "auth.json"):
                raise runner.Stop("logout unverified")
            print("Local login removed. Check revocation in your account.")
            return
        print(
            "Login storage private. Credential file present",
            os.path.lexists(HOME / "auth.json"),
        )
        status(cli, work, time.monotonic() + 15, lambda: False)
        print(
            "ChatGPT login apparently available. Live validity, allowance and billing unknown."
        )


def failure(out, err):
    # Never return an event, diagnostic, account identifier or provider body.
    details = bytearray(err)
    for line in out.splitlines():
        try:
            event = json.loads(line)
            if isinstance(event, dict) and event.get("type") in (
                "error",
                "turn.failed",
            ):
                details.extend(line)
        except (ValueError, RecursionError):
            continue
    for pattern, label in (
        (
            rb"usage[ _-]limit|insufficient_quota|out of credits",
            "subscription exhausted",
        ),
        (
            rb"refresh.token|token.expired|expired.token|session.expired|unauthorized|\b401\b|log in again",
            "authentication expired",
        ),
        (rb"rate.limit|\b429\b", "rate limited"),
        (rb"bwrap|sandbox|namespace", "sandbox failed"),
        (rb"connection|unavailable|timed out|\b50[23]\b", "provider unavailable"),
    ):
        if re.search(pattern, details, re.IGNORECASE):
            return label
    return "CLI failed"


def package(b, work):
    files = {}
    size = 0
    for name in b["scope"]:
        path = work / name
        if path.exists():
            size += path.stat().st_size
            if size > 256000:
                raise runner.Stop("source limit")
            files[name] = path.read_bytes().decode()
    return (
        policy.payload(b) + "\nSource JSON\n" + json.dumps(files, ensure_ascii=False)
    ).encode()


def apply(work, b, edits):
    if not isinstance(edits, list) or len(edits) > len(b["writable"]):
        raise runner.Stop("out of scope")
    pending = {}
    for item in edits:
        if (
            not isinstance(item, dict)
            or set(item) != {"path", "content"}
            or not isinstance(item["content"], str)
            or not isinstance(item["path"], str)
            or item["path"] not in b["writable"]
            or item["path"] in pending
            or not policy.allowed(item["path"])
        ):
            raise runner.Stop("out of scope")
        pending[item["path"]] = runner.checked(item["content"].encode())
    # Only the trusted seeder has touched this new regular-file-only tree.
    for name, data in pending.items():
        path = work / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def execute(cli, b, work, schema, deadline, cancel, authorise):
    data = package(b, work)
    schema.write_text(json.dumps(SCHEMA))
    probe(cli, deadline, cancel)
    with locked():
        empty = blank(work.parent)
        status(cli, empty, deadline, cancel)
        args = client(empty, cli, HOME, True, ["--ro-bind", str(schema), "/schema"]) + [
            "--ask-for-approval",
            "never",
            "exec",
            "--ignore-user-config",
            "--ignore-rules",
            "--no-subagents",
            "--no-read-memories",
            "--web-search",
            "disabled",
            "--ephemeral",
            "--json",
            "--model",
            b["model"],
            "--output-schema",
            "/schema",
            *CONFIG,
            "-",
        ]
        if not authorise():
            raise runner.Stop("approval withdrawn")
        code, out, err = runner.command(args, empty, deadline, cancel, data)
        if code:
            raise runner.Stop(failure(out, err))
        try:
            result = runner.parse(out, SCHEMA)
        except runner.Stop:
            reason = failure(out, err)
            if reason != "CLI failed":
                raise runner.Stop(reason) from None
            raise
    apply(work, b, result.pop("edits"))
    return result
