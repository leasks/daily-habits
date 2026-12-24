"""Unprivileged single-use runner. Never imports Aurora settings or connects to PostgreSQL."""

import json
import os
import re
import selectors
import shutil
import signal
import stat
import subprocess
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

from . import builder_policy as policy
from .builder_proxy import gateway

CLI = Path("/opt/aurora-builder/codex")
SOURCES = Path("/opt/aurora-builder/sources")
ENV = {
    "PATH": "/usr/bin:/bin",
    "HOME": "/nonexistent",
    "LANG": "C.UTF-8",
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_TERMINAL_PROMPT": "0",
    "GIT_NO_REPLACE_OBJECTS": "1",
}
FIELDS = ("summary", "assumptions", "defects", "decisions")
SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        **{k: {"type": "string"} for k in FIELDS},
        "status": {
            "type": "string",
            "enum": ["complete", "partial", "clarification", "permission required"],
        },
    },
    "required": [*FIELDS, "status"],
}
FLAGS = (
    "--sandbox",
    "--ephemeral",
    "--ignore-user-config",
    "--ignore-rules",
    "--json",
    "--output-schema",
    "--web-search",
    "--model",
    "--no-read-memories",
    "--no-subagents",
)
TEST = ["/usr/bin/python3", "-B", "-m", "unittest", "discover"]


CHECKS = {
    "unittest": TEST,
    "pytest": ["/usr/bin/python3", "-B", "-m", "pytest", "-p", "no:cacheprovider"],
    "python_static": [
        "/usr/bin/python3",
        "-I",
        "-B",
        "-c",
        "import ast,pathlib; paths=list(pathlib.Path('.').rglob('*.py')); assert paths; [ast.parse(p.read_bytes()) for p in paths]",
    ],
    "node_test": ["/usr/bin/node", "--test"],
    "typescript": [
        "/usr/bin/tsc",
        "--noEmit",
        "--incremental",
        "false",
        "--pretty",
        "false",
        "--project",
        "tsconfig.json",
    ],
}


class Stop(Exception):
    """Only fixed, safe reason codes cross the handoff."""


def command(args, cwd, deadline, cancel, input_data=b"", limit=2_000_000, env=None):
    # Always drain both streams with a shared cap. Never emit raw stderr.
    if cancel():
        raise Stop("cancelled")
    if time.monotonic() >= deadline:
        raise Stop("timeout")
    with tempfile.TemporaryFile() as stdin, selectors.DefaultSelector() as selector:
        stdin.write(input_data)
        stdin.seek(0)
        proc = subprocess.Popen(
            args,
            cwd=cwd,
            stdin=stdin,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env or ENV,
            start_new_session=True,
        )
        out, err = bytearray(), bytearray()
        try:
            selector.register(proc.stdout, selectors.EVENT_READ, out)
            selector.register(proc.stderr, selectors.EVENT_READ, err)
            while selector.get_map() or proc.poll() is None:
                if time.monotonic() >= deadline:
                    raise Stop("timeout")
                if cancel():
                    raise Stop("cancelled")
                for k, _ in selector.select(0.15):
                    data = os.read(k.fd, 65536)
                    if not data:
                        selector.unregister(k.fileobj)
                    k.data.extend(data)
                    if len(out) + len(err) > limit:
                        raise Stop("output limit")
            return proc.returncode, bytes(out), bytes(err)
        finally:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
            proc.stdout.close()
            proc.stderr.close()


def discover(cli):
    if not cli.is_file() or not os.access(cli, os.X_OK):
        raise Stop("missing CLI")
    for args, flags in [
        (["--version"], ["codex-cli " + policy.VERSION]),
        (["exec", "--help"], FLAGS),
        (["--help"], ["--ask-for-approval"]),
        (["login", "--help"], ["--device-auth", "status"]),
        (["logout", "--help"], ["codex logout"]),
    ]:
        code, out, _ = command(
            [cli, *args], "/", time.monotonic() + 8, lambda: False, limit=100000
        )
        if (
            code
            or not all(flag.encode() in out for flag in flags)
            or (args == ["--version"] and out.decode().strip() != flags[0])
        ):
            raise Stop("unsupported CLI")


def jail(work, extras=(), readonly=False, *, proc=True):
    # Never bind /etc, /home, /run, the real /tmp, local installations or credentials.
    return [
        "/usr/bin/bwrap",
        "--die-with-parent",
        "--unshare-all",
        "--new-session",
        "--ro-bind",
        "/usr",
        "/usr",
        "--tmpfs",
        "/usr/local",
        "--symlink",
        "usr/bin",
        "/bin",
        "--symlink",
        "usr/lib",
        "/lib",
        "--symlink",
        "usr/lib64",
        "/lib64",
        "--proc" if proc else "--dir",
        "/proc",
        "--dev",
        "/dev",
        "--tmpfs",
        "/tmp",
        "--tmpfs",
        "/session",
        "--dir",
        "/etc",
        "--ro-bind" if readonly else "--bind",
        str(work),
        "/work",
        "--ro-bind",
        str(work / ".git"),
        "/work/.git",
        "--chdir",
        "/work",
        "--setenv",
        "HOME",
        "/session/home",
        "--setenv",
        "CODEX_HOME",
        "/session/home",
        *extras,
        "--",
    ]


def validation_jail(work):
    # No process metadata is needed to run checks. Never bind host procfs.
    return jail(
        work,
        ["--setenv", "PYTEST_DISABLE_PLUGIN_AUTOLOAD", "1"],
        readonly=True,
        proc=False,
    )


def arguments(cli, b, schema):
    return [
        str(cli),
        "--ask-for-approval",
        "never",
        "exec",
        "--sandbox",
        "workspace-write" if b["writable"] else "read-only",
        "--web-search",
        "disabled",
        "--ignore-user-config",
        "--ignore-rules",
        "--ephemeral",
        "--json",
        "--model",
        b["model"],
        "--output-schema",
        str(schema),
        "-c",
        'model_provider="aurora"',
        "-c",
        'model_providers.aurora={name="Aurora",base_url="http://127.0.0.1:17841/v1",wire_api="responses",request_max_retries=0,stream_max_retries=0}',
        "-c",
        "sandbox_workspace_write.network_access=false",
        "-",
    ]


def parse(out, schema=SCHEMA):
    try:
        events = [json.loads(x) for x in out.splitlines()]
        if (
            not events
            or events[-1]["type"] != "turn.completed"
            or any(e["type"] in ("error", "turn.failed") for e in events)
        ):
            raise ValueError
        messages = [
            e["item"]["text"]
            for e in events
            if e["type"] == "item.completed" and e["item"]["type"] == "agent_message"
        ]
        final = json.loads(messages[-1])
        if (
            set(final) != set(schema["required"])
            or final["status"] not in SCHEMA["properties"]["status"]["enum"]
            or not all(
                isinstance(final[k], str)
                and len(final[k]) <= 2000
                and not policy.PRIVATE.search(final[k])
                for k in FIELDS
            )
            or not final["summary"].strip()
        ):
            raise ValueError
        usage = events[-1].get("usage")
        if usage:
            counts = [usage[k] for k in ("input_tokens", "output_tokens")]
            if not all(type(n) is int and 0 <= n <= 10**9 for n in counts):
                raise ValueError
            final["tokens"] = sum(counts)
        return final
    except (KeyError, ValueError, IndexError, TypeError, RecursionError) as exc:
        raise Stop("invalid result") from exc


def checked(data):
    if len(data) > 256000 or b"\0" in data or policy.PRIVATE.search(data.decode()):
        raise Stop("unsafe content")
    return data


def seed(p, source, work, git):
    # Source is an operator-prepared bare mirror. No checkout filters, remotes or submodules.
    def read(*args):
        return git("--git-dir=" + str(source), *args)

    base = p["base"]
    if (
        read("rev-parse", "--verify", "refs/heads/" + p["branch"] + "^{commit}")
        .decode()
        .strip()
        != base
    ):
        raise Stop("base changed")
    git("init", "-q", "--template=")
    for name in p["files"]:
        entry = read("ls-tree", "-z", base, "--", name)
        if not entry and name in p["write"]:
            continue
        if not entry.startswith((b"100644 blob ", b"100755 blob ")):
            raise Stop("invalid source")
        dest = work / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(checked(read("cat-file", "blob", base + ":" + name)))
        dest.chmod(0o700 if entry.startswith(b"100755") else 0o600)
    git("add", "-f", ".")
    git(
        "-c",
        "user.name=Aurora",
        "-c",
        "user.email=offline@example.invalid",
        "commit",
        "--allow-empty",
        "-qm",
        "Scoped snapshot " + base,
    )


def collect(work, brief, git):
    for root, dirs, files in os.walk(work, onerror=lambda e: (_ for _ in ()).throw(e)):
        if Path(root) == work:
            dirs.remove(".git")
        for name in dirs + files:
            path = Path(root) / name
            rel = str(path.relative_to(work))
            st = path.lstat()
            if stat.S_ISDIR(st.st_mode) and any(
                n.startswith(rel + "/") for n in brief["scope"]
            ):
                continue
            if (
                rel not in brief["scope"]
                or not stat.S_ISREG(st.st_mode)
                or st.st_nlink != 1
                or st.st_size > 256000
            ):
                raise Stop("out of scope")
            checked(path.read_bytes())
    git("add", "--all", "-f", ".")
    names = (
        git("diff", "--cached", "--name-only", "-z").decode().strip("\0").split("\0")
    )
    names = [n for n in names if n]
    if not set(names) <= set(brief["writable"]):
        raise Stop("out of scope")
    patch = git("diff", "--cached", "--no-ext-diff", "--no-textconv", "--binary")
    if patch:
        git("apply", "--check", "--reverse", "-", data=patch)
    return names, patch


def execute(
    job, source, results, cli, key, cancel, authorise, *, fixture=False, seconds=None
):
    b = job["brief"]
    start = time.monotonic()
    started = datetime.now(UTC).isoformat()
    deadline = start + min(b["minutes"] * 60, seconds if seconds is not None else 3600)
    mode = b.get("auth_mode")
    if mode not in ("api_key", "chatgpt") or (
        mode == "chatgpt" and (key is not None or fixture)
    ):
        raise Stop("authentication disabled")
    if mode == "api_key" and not key:
        raise Stop("missing credentials")
    discover(cli)
    if shutil.disk_usage(results).free < 512 * 1024**2:
        raise Stop("low disk")
    with tempfile.TemporaryDirectory(prefix="engineering-") as temp:
        folder = Path(temp)
        work = folder / "work"
        work.mkdir()

        def run(args, data=b""):
            return command(args, work, deadline, cancel, data)

        def git(*args, data=b""):
            code, out, _ = run(
                [
                    "/usr/bin/git",
                    "-c",
                    "core.hooksPath=/dev/null",
                    "-c",
                    "safe.directory=" + str(source),
                    *args,
                ],
                data,
            )
            if code:
                raise Stop("git failure")
            return out

        seed(job["policy"], source, work, git)
        if mode == "chatgpt":
            from . import builder_chat

            result = builder_chat.execute(b, work, deadline, cancel, authorise)
        else:
            schema = folder / "schema.json"
            schema.write_text(json.dumps(SCHEMA))
            sock = folder / "gateway"
            if fixture:
                args = arguments(cli, b, schema)
            else:
                mounts = [
                    "--ro-bind",
                    str(cli),
                    "/codex",
                    "--ro-bind",
                    str(schema),
                    "/schema",
                    "--ro-bind",
                    str(sock),
                    "/gateway",
                    "--ro-bind",
                    str(Path(__file__).with_name("builder_proxy.py")),
                    "/relay.py",
                ]
                args = jail(work, mounts, not b["writable"]) + [
                    "/usr/bin/python3",
                    "-I",
                    "/relay.py",
                    *arguments("/codex", b, "/schema"),
                ]
            if not authorise():
                raise Stop("approval withdrawn")
            with gateway(sock, key, b["model"]) as server:
                code, out, err = run(args, policy.payload(b).encode())
                if server.failure:
                    raise Stop(server.failure)
                if code:
                    raise Stop(
                        "sandbox failed"
                        if re.search(b"sandbox|bwrap|namespace", err, re.IGNORECASE)
                        else "CLI failed"
                    )
            result = parse(out)
        names, patch = collect(work, b, git)
        result.update(
            files=names,
            tests="not run",
            cli=policy.VERSION,
            model=b["model"],
            auth_mode=mode,
            launch=b["launch"],
            base=b["base"],
            revision=job["revision"],
            assignment=job["id"],
            workspace=folder.name,
            started=started,
            project=b["project"],
            validation=b["validation"],
        )
        if b["writable"] and not names and result["status"] == "complete":
            result["status"] = "no changes"
        target = results / f"{job['id']}-v{job['revision']}"
        target.mkdir(mode=0o700)
        (target / "changes.patch").write_bytes(patch)
        profile = b["validation"]
        if profile != "inspect" and result["status"] == "complete":
            check = CHECKS[profile]
            result["test_command"] = check
            code, stdout, stderr = run(
                check if fixture else validation_jail(work) + check
            )
            count = None
            verified = not code
            if profile == "unittest":
                count = re.search(rb"Ran ([1-9]\d*) tests? in ", stderr)
                verified = verified and bool(count)
            elif profile == "node_test":
                count = re.search(rb"^# pass ([1-9]\d*)$", stdout, re.MULTILINE)
                verified = verified and bool(count)
            result["test_exit"] = code
            result["test_count"] = int(count[1]) if count else None
            result["tests"] = "passed" if verified else "failed"
            if result["tests"] == "failed":
                result["status"] = "tests failed"
        result.update(
            seconds=round(time.monotonic() - start, 2),
            completed=datetime.now(UTC).isoformat(),
        )
        (target / "result.json").write_text(json.dumps(result, indent=2) + "\n")
        return {
            k: result[k]
            for k in ("status", "tests", "files", "seconds", "tokens")
            if k in result
        }
