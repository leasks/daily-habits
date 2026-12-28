"""Temporary, local-only inspection of rejected synthetic adviser answers."""

import fcntl
import json
import os
import re
import stat
import sys
import time
from contextlib import contextmanager, suppress
from pathlib import Path

ROOT = Path("/run/aurora-diagnostics")
PROBES = {
    "fitness": "Ask the fitness coach for a sample beginner programme using dumbbells and bands.",
    "strategy": "Ask the strategy adviser how to review a busy week and decide what to drop.",
    "learning": "Ask the learning adviser for a short programme to learn Italian.",
}
MAX_BYTES = 8192
MAX_RECORDS = 8
ID = re.compile(r"D[0-9A-F]{12}")


@contextmanager
def vault():
    # systemd creates a private directory under root-owned /run. Never create a fallback.
    with directory() as fd:
        meta = os.fstat(fd)
        if meta.st_uid != os.geteuid() or stat.S_IMODE(meta.st_mode) != 0o700:
            raise PermissionError
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        session = ROOT / "until"
        records = [p for p in ROOT.iterdir() if ID.fullmatch(p.name)]
        until = (
            int(session.read_text())
            if session.exists() and not session.is_symlink()
            else 0
        )
        if until <= time.time() or until > time.time() + 3601:
            session.unlink(missing_ok=True)
            for p in records:
                p.unlink()
            records = []
            until = 0
        yield session, until, records


@contextmanager
def directory():
    fd = os.open(ROOT, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        yield fd
    finally:
        os.close(fd)


def cleanup():
    with suppress(OSError, ValueError), vault():
        pass


def save(ref, packet, answer):
    from . import semantic

    # Only an already schema-decoded Opinion for an exact synthetic question.
    keys = packet.get("roles", [])
    if len(keys) != 1 or keys[0] not in PROBES:
        return
    key = keys[0]
    if (
        packet.get("question") != PROBES[key]
        or packet.get("preferences")
        or packet.get("record_options")
        or set(packet)
        - {
            "roles",
            "record_options",
            "question",
            "preferences",
            "period",
            "contract",
            "intent",
            "evidence",
        }
    ):
        return
    if packet.get("evidence") != {
        key: {"allowed": [], "context": "general knowledge only"}
    }:
        return
    if (
        not ID.fullmatch(ref)
        or not isinstance(answer, dict)
        or set(answer) != {"order", "approach", "reasoning", "question"}
    ):
        return
    text = json.dumps(answer, ensure_ascii=False)
    if (
        len(text.encode()) > MAX_BYTES
        or semantic.restricted(text)
        or any(q.casefold() in text.casefold() for q in PROBES.values())
        or re.search(
            r"(?i)prompt|password|credential|secret|bearer|token|api.key|diagnos|medica|patient|employer|family|[a-z0-9_-]{30,}",
            text,
        )
    ):
        return
    with vault() as (_, until, records):
        if until and len(records) < MAX_RECORDS:
            fd = os.open(
                ROOT / ref, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600
            )
            with os.fdopen(fd, "w", encoding="utf8") as out:
                out.write(text)


def command(action, ref=""):
    if action == "start" and (
        not sys.stdin.isatty()
        or not sys.stdout.isatty()
        or input("One hour, synthetic adviser questions only. Type CAPTURE: ")
        != "CAPTURE"
    ):
        return "Not enabled."
    with vault() as (session, until, records):
        if action in ("stop", "purge"):
            session.unlink(missing_ok=True)
            for p in records:
                p.unlink()
            return "Stopped and purged."
        if action == "start":
            if until:
                return "Session already active. Stop before restarting."
            session.write_text(str(int(time.time()) + 3600))
            return (
                "Enabled for one hour. Use one of these exact questions. Normal AI charges apply.\n"
                + "\n".join(PROBES.values())
            )
        if action == "show":
            if (
                not sys.stdin.isatty()
                or not sys.stdout.isatty()
                or not ID.fullmatch(ref)
            ):
                return "Private interactive terminal and diagnostic ID required."
            p = ROOT / ref
            if (
                p not in records
                or p.is_symlink()
                or p.stat().st_mode & 0o077
                or p.stat().st_size > MAX_BYTES
            ):
                return "No eligible capture."
            return json.dumps(json.loads(p.read_text()), ensure_ascii=True, indent=2)
        return f"Adviser probes only · {max(0, int(until - time.time()))} seconds remaining · {len(records)} records"


if __name__ == "__main__":
    try:
        print(command(sys.argv[1], os.getenv("ID", "").upper()))
    except Exception:
        raise SystemExit(
            "Private runtime directory unavailable. Check worker status."
        ) from None
