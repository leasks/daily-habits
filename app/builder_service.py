"""One systemd socket activation per attempt. The database client runs separately."""

import json
import os
import pwd
import select
import socket
import sys
from pathlib import Path

from . import builder_policy as policy
from . import builder_runner as runner

SOCKET = "/run/aurora-engineering.sock"
REASONS = {
    "complete",
    "partial",
    "no changes",
    "invalid result",
    "tests failed",
    "cancelled",
    "timeout",
    "low disk",
    "permission required",
    "clarification",
    "missing credentials",
    "unverified login method",
    "authentication expired",
    "subscription exhausted",
    "unsafe login storage",
    "source limit",
    "authentication disabled",
    "login busy",
    "missing CLI",
    "unsupported CLI",
    "authentication failed",
    "rate limited",
    "provider unavailable",
    "sandbox failed",
    "native namespace denied",
    "native isolation failed",
    "client isolation failed",
    "client unavailable",
    "validation sandbox failed",
    "missing resolver",
    "read-only login mount",
    "login mount mismatch",
    "missing TLS roots",
    "invalid TLS roots",
    "native proc mount denied",
    "validation proc mount denied",
    "base changed",
    "git failure",
    "CLI failed",
    "out of scope",
    "output limit",
    "unsafe content",
    "approval withdrawn",
    "invalid source",
    "runner failed",
}


def receive(peer, limit=131072):
    data = bytearray()
    while len(data) < limit:
        chunk = peer.recv(4096)
        if not chunk:
            raise ConnectionError
        data.extend(chunk)
        if data.endswith(b"\n"):
            return json.loads(data)
    raise ValueError


def send(peer, obj):
    peer.sendall(json.dumps(obj).encode() + b"\n")


def check(result, brief):
    if (
        not isinstance(result, dict)
        or not set(result) <= {"status", "tests", "tokens", "seconds", "files"}
        or result.get("status") not in REASONS
    ):
        raise ValueError
    files = result.get("files", [])
    if (
        not isinstance(files, list)
        or len(files) > 32
        or not set(files) <= set(brief["writable"])
    ):
        raise ValueError
    if "tokens" in result and not (
        type(result["tokens"]) is int and 0 <= result["tokens"] <= 2 * 10**9
    ):
        raise ValueError
    if "seconds" in result and not (
        type(result["seconds"]) in (int, float) and 0 <= result["seconds"] <= 3610
    ):
        raise ValueError
    if result.get("tests", "unknown") not in ("unknown", "passed", "failed", "not run"):
        raise ValueError
    if result["status"] == "complete" and (
        (brief["writable"] and not files)
        or result.get("tests")
        != ("passed" if brief["validation"] != "inspect" else "not run")
    ):
        raise ValueError
    return result


def validated(job):
    if set(job) != {"id", "revision", "brief", "policy"} or not all(
        type(job[k]) is int and 0 < job[k] < 2**63 for k in ("id", "revision")
    ):
        raise ValueError
    b = job["brief"]
    p = policy.registry()[b["project"]]
    if (
        p != job["policy"]
        or type(b["minutes"]) is not int
        or b["minutes"] < 1
        or b["auth_mode"] not in ("chatgpt", "api_key")
        or b
        != policy.build(
            p, b["type"], b["objective"], b["minutes"], b["auth_mode"], b["launch"]
        )
    ):
        raise ValueError
    return p


def credential():
    key = (
        (Path(os.environ["CREDENTIALS_DIRECTORY"]) / "builder-key").read_text().strip()
    )
    if not key.startswith("sk-") or len(key) < 16 or not key.isprintable():
        raise runner.Stop("missing credentials")
    return key


def selected_key(mode):
    if mode == "api_key":
        try:
            return credential()
        except (OSError, KeyError):
            raise runner.Stop("missing credentials") from None
    if mode != "chatgpt" or os.environ.get("CREDENTIALS_DIRECTORY"):
        raise runner.Stop("authentication disabled")
    return None


def serve(peer):
    if pwd.getpwuid(os.geteuid()).pw_name != "aurora-builder":
        raise PermissionError
    os.umask(0o077)
    peer.settimeout(10)
    try:
        job = receive(peer)
        project = validated(job)

        def authorise():
            send(peer, "ready")
            return receive(peer) == "go" and validated(job) == project

        def cancelled():
            return bool(select.select([peer], [], [], 0)[0])

        result = runner.execute(
            job,
            runner.SOURCES / (project["key"] + ".git"),
            policy.ROOT / "results",
            runner.CLI,
            selected_key(job["brief"]["auth_mode"]),
            cancelled,
            authorise,
        )
    except runner.Stop as err:
        result = {"status": str(err) if str(err) in REASONS else "runner failed"}
    except Exception:
        result = {"status": "runner failed"}
    send(peer, result)


def dispatch(conn, cfg, row, peer):
    from datetime import UTC, datetime

    from . import db, engineering

    def live(before=False):
        now = datetime.now(UTC)
        with db.transaction(conn, cfg) as c:
            r = c.execute(
                "SELECT * FROM engineering_jobs WHERE id=%s FOR UPDATE", (row["id"],)
            ).fetchone()
            return (
                r
                and r["status"] == "running"
                and r["deadline"] > now
                and r["approval"] == row["approval"]
                and r["brief"] == row["brief"]
                and (
                    not before
                    or (
                        engineering.valid(r, cfg, now)
                        and not engineering.paused(c, now)
                    )
                )
            )

    peer.settimeout(5)
    send(peer, {k: row[k] for k in ("id", "revision", "policy", "brief")})
    authorised = False
    while live():
        if select.select([peer], [], [], 1)[0]:
            result = receive(peer)
            if result == "ready" and not authorised and live(True):
                send(peer, "go")
                authorised = True
                continue
            if not authorised and result.get("status") == "complete":
                raise ValueError
            return check(result, row["brief"])
    return {"status": "timeout"}


def tick(job_id=None):
    from datetime import UTC, datetime

    from . import db, engineering
    from .config import Settings

    cfg = Settings.load()
    with db.connect() as conn:
        with db.transaction(conn, cfg) as c:
            row = engineering.claim(c, cfg, datetime.now(UTC), job_id)
        if not row and job_id is not None:
            print(
                "No eligible supervised approval. Check window, mode, pause and caps."
            )
            sys.exit(1)
        if row:
            try:
                with socket.socket(socket.AF_UNIX) as peer:
                    peer.settimeout(3)
                    peer.connect(SOCKET)
                    result = dispatch(conn, cfg, row, peer)
            except Exception:
                result = {"status": "runner failed"}
            with db.transaction(conn, cfg) as c:
                engineering.finish(c, row["id"], datetime.now(UTC), result)
            print("Builder attempt", row["id"], result["status"])
            if job_id is not None and result["status"] != "complete":
                sys.exit(1)


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["serve"]:
            with socket.socket(fileno=0) as connection:
                serve(connection)
        elif sys.argv[1:] == ["status"]:
            from . import db
            from .config import Settings

            config = Settings.load()
            from datetime import UTC, datetime

            from . import engineering

            with db.connect() as connection, db.transaction(connection, config) as c:
                print(
                    "Configured",
                    policy.BILLING[config.builder_auth_mode],
                    "Launch",
                    engineering.launch(config),
                )
                print(
                    "Execution",
                    engineering.enabled(config),
                    "Paused",
                    engineering.paused(c, datetime.now(UTC)),
                    "Automatic API fallback disabled",
                )
                print(
                    "Scheduled",
                    c.execute(
                        "SELECT count(*) AS n FROM engineering_jobs WHERE status='scheduled'"
                    ).fetchone()["n"],
                )
                print(engineering.usage(c, datetime.now(UTC)))
                for r in c.execute(
                    "SELECT status,count(*) AS n FROM engineering_jobs GROUP BY status ORDER BY status"
                ):
                    print(r["status"], r["n"])
        elif (
            len(sys.argv) == 3
            and sys.argv[1] == "run-approved"
            and 0 < int(sys.argv[2]) < 2**63
        ):
            tick(int(sys.argv[2]))
        elif sys.argv[1:] == ["tick"]:
            tick()
        else:
            raise ValueError
    except Exception as error:
        print("Engineering service failed", type(error).__name__, file=sys.stderr)
        sys.exit(1)
