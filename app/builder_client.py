"""Single-use subscription client. Only systemd supplies the minimal root and socket."""

import json
import os
import re
import select
import socket
import ssl
import tempfile
import time
from pathlib import Path

from . import builder_chat as chat
from . import builder_runner as runner
from .builder_service import REASONS, receive, send

SOCKET = "/run/aurora-codex.sock"
CLI = Path("/codex")
WORK = Path("/work")
IDENTITY = Path("/identity")
LIMIT = 16_000_000
SCRATCH = Path("/scratch")
SCHEMA_PATH = Path("/tmp/schema.json")


CA_FILE = Path("/ca-bundle.crt")


def verify_roots(path):
    try:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.load_verify_locations(cafile=str(path))
        if not context.get_ca_certs():
            raise runner.Stop("invalid TLS roots")
    except FileNotFoundError as exc:
        raise runner.Stop("missing TLS roots") from exc
    except OSError as exc:
        raise runner.Stop("invalid TLS roots") from exc


def native_env(home):
    return {
        **runner.ENV,
        "HOME": str(home),
        "CODEX_HOME": str(home),
        "SSL_CERT_FILE": str(CA_FILE),
    }


def boundary():
    # Fail closed if launched directly, or an old/partial unit lost confinement.
    if not Path("/.aurora-client-root").is_file():
        raise runner.Stop("client isolation failed")
    status = Path("/proc/self/status").read_text()
    if (
        os.geteuid() == 0
        or not re.search(r"^NoNewPrivs:\s+1$", status, re.MULTILINE)
        or not re.search(r"^CapEff:\s+0+$", status, re.MULTILINE)
        or not os.statvfs(WORK).f_flag & os.ST_RDONLY
        or not (WORK / ".git").is_dir()
        or set(os.listdir(WORK)) != {".git"}
        or not Path("/proc/self/status").is_file()
        or any(
            Path(path).exists()
            for path in (
                "/opt/aurora-builder",
                "/etc/aurora",
                "/var/lib/aurora-builder",
                "/run/docker.sock",
                "/gateway",
            )
        )
        or os.environ.get("CREDENTIALS_DIRECTORY")
    ):
        raise runner.Stop("client isolation failed")
    if not Path("/etc/resolv.conf").is_file():
        raise runner.Stop("missing resolver")
    if os.statvfs(IDENTITY).f_flag & os.ST_RDONLY:
        raise runner.Stop("read-only login mount")
    chat.private(IDENTITY, True)
    verify_roots(CA_FILE)


def native_probe(deadline, cancel):
    with tempfile.TemporaryDirectory(dir=SCRATCH) as d:
        home = Path(d)
        (home / "marker").write_text("synthetic")
        args = [
            CLI,
            "sandbox",
            *chat.CONFIG,
            "--",
            "/usr/bin/python3",
            "-I",
            "-c",
            chat.PROBE,
            str(home / "marker"),
        ]
        code, out, err = runner.command(
            args, WORK, deadline, cancel, env=native_env(home)
        )
        if code or out.strip() != b"restricted":
            if b"mount proc" in err:
                raise runner.Stop("native proc mount denied")
            if re.search(
                rb"namespace|apparmor|operation not permitted", err, re.IGNORECASE
            ):
                raise runner.Stop("native namespace denied")
            raise runner.Stop("native isolation failed")


def verify_login(deadline, cancel):
    code, out, err = runner.command(
        [CLI, "login", *chat.STORE, "status"],
        WORK,
        deadline,
        cancel,
        env=native_env(IDENTITY),
        limit=16384,
    )
    chat.verify_status(code, out, err, IDENTITY)


def turn(packet, cancel):
    model = packet["model"]
    if not re.fullmatch(r"[a-zA-Z0-9][\w.-]{0,79}", model):
        raise runner.Stop("invalid source")
    deadline = min(float(packet["deadline"]), time.monotonic() + 3600)
    env = native_env(IDENTITY)
    verify_login(deadline, cancel)
    schema = SCHEMA_PATH
    schema.write_text(json.dumps(chat.SCHEMA))
    args = [
        CLI,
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
        model,
        "--output-schema",
        str(schema),
        *chat.CONFIG,
        "-",
    ]
    code, out, err = runner.command(
        args, WORK, deadline, cancel, packet["data"].encode(), env=env
    )
    if code:
        raise runner.Stop(chat.failure(out, err))
    try:
        return runner.parse(out, chat.SCHEMA)
    except runner.Stop:
        reason = chat.failure(out, err)
        if reason != "CLI failed":
            raise runner.Stop(reason) from None
        raise


def identity_id(path):
    st = path.stat()
    return [st.st_dev, st.st_ino]


def serve(peer):
    def cancelled():
        return bool(select.select([peer], [], [], 0)[0])

    peer.settimeout(15)
    try:
        boundary()
        runner.discover(CLI)
        native_probe(time.monotonic() + 25, cancelled)
        send(peer, {"ready": identity_id(IDENTITY)})
        packet = receive(peer, LIMIT)
        if packet == "probe":
            return
        if packet != "check login":
            raise ValueError
        verify_login(time.monotonic() + 12, cancelled)
        send(peer, "chatgpt")
        packet = receive(peer, LIMIT)
        if set(packet) != {"model", "deadline", "data"}:
            raise ValueError
        result = turn(packet, cancelled)
        send(peer, {"result": result})
    except ConnectionError:
        return
    except runner.Stop as exc:
        send(
            peer, {"failure": str(exc) if str(exc) in REASONS else "client unavailable"}
        )
    except Exception:
        send(peer, {"failure": "client unavailable"})


def response(peer, deadline, cancel):
    while not select.select([peer], [], [], 0.15)[0]:
        if cancel():
            raise runner.Stop("cancelled")
        if time.monotonic() >= deadline:
            raise runner.Stop("timeout")
    message = receive(peer, LIMIT)
    if isinstance(message, dict) and "failure" in message:
        reason = message["failure"]
        raise runner.Stop(reason if reason in REASONS else "client unavailable")
    return message


def request(deadline, cancel, *, model=None, data=None, authorise=None):
    with socket.socket(socket.AF_UNIX) as peer:
        peer.settimeout(5)
        try:
            peer.connect(SOCKET)
            ready = response(peer, min(deadline, time.monotonic() + 40), cancel)
            if ready != {"ready": identity_id(chat.HOME)}:
                raise runner.Stop("login mount mismatch")
            if model is None:
                send(peer, "probe")
                return None
            send(peer, "check login")
            if response(peer, deadline, cancel) != "chatgpt":
                raise runner.Stop("unverified login method")
            if not authorise():
                raise runner.Stop("approval withdrawn")
            if cancel():
                raise runner.Stop("cancelled")
            if time.monotonic() >= deadline:
                raise runner.Stop("timeout")
            send(peer, {"model": model, "deadline": deadline, "data": data.decode()})
            return response(peer, deadline, cancel)["result"]
        except (OSError, ValueError, KeyError) as exc:
            raise runner.Stop("client unavailable") from exc


if __name__ == "__main__":
    with socket.socket(fileno=0) as connection:
        serve(connection)
