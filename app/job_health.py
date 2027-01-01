"""Bounded owner-local scheduler receipts. Never store exception text or payloads."""

import hashlib
import json
import logging
import traceback
from datetime import datetime, timedelta
from pathlib import Path

from . import memory

log = logging.getLogger("aurora.jobs")
BRIEFS = ("morning", "evening", "weekly", "workday_prompt", "board")
PREFIX = "jobs.failure."


def write(c, key, value):
    from .activities import remember

    remember(c, ":" + key, json.dumps(value, separators=(",", ":")))


def read(c, key):
    return json.loads(memory.pref(c, key, "{}"))


def describe(stage, exc, essential=False):
    frames = [
        f
        for f in traceback.extract_tb(exc.__traceback__)
        if Path(f.filename).parent == Path(__file__).parent
    ]
    frame = frames[-1] if frames else None
    info = {
        "component": "scheduler",
        "stage": stage,
        "error": type(exc).__name__,
        "module": Path(frame.filename).stem if frame else "unknown",
        "function": frame.name if frame else "unknown",
        "line": frame.lineno if frame else 0,
    }
    if type(exc) is KeyError and exc.args in (("revision",), ("id",), ("stage",)):
        info["field"] = exc.args[0]
    info["fingerprint"] = hashlib.sha256(
        json.dumps(info, sort_keys=True).encode()
    ).hexdigest()[:16]
    info.update(
        essential="failed" if essential else "independent",
        optional="unknown" if essential else "degraded",
    )
    return info


def failure(c, now, stage, exc, essential=False):
    info = describe(stage, exc, essential)
    prev = read(c, PREFIX + stage)
    duplicate = prev.get("fingerprint") == info["fingerprint"]
    count = min(8, prev.get("count", 0) + 1) if duplicate else 1
    info.update(at=now.isoformat(), count=count)
    if not duplicate or now >= datetime.fromisoformat(prev["reported"]) + timedelta(
        hours=1
    ):
        log.warning("%s", json.dumps(info))
        info["reported"] = info["at"]
    else:
        info["reported"] = prev["reported"]
    write(c, PREFIX + stage, info)
    write(c, "jobs.last." + ("essential" if essential else "optional"), info)


def recovered(c, stage):
    c.execute("DELETE FROM user_preferences WHERE key=%s", (":" + PREFIX + stage,))


def attempt(c, now, stage, action, *, retry=False, default=None, essential=False):
    """A nested psycopg transaction is a savepoint under the caller's lock."""
    prior = read(c, PREFIX + stage)
    if (
        retry
        and prior
        and now
        < datetime.fromisoformat(prior["at"])
        + timedelta(minutes=min(15, 2 ** (prior["count"] - 1)))
    ):
        return default
    try:
        with c.transaction():
            value = action()
    except Exception as exc:
        failure(c, now, stage, exc, essential)
        return default
    if prior:
        recovered(c, stage)
    return value


def receipt(c, ref, status, now):
    parts = ref.split(":", 2)
    if len(parts) != 3 or parts[1] not in BRIEFS:
        return
    _, name, day = parts
    try:
        weekday = datetime.fromisoformat(day).weekday()
    except ValueError:
        return
    key = f"jobs.brief.{name}.{weekday}"
    item = read(c, key)
    events = item.get("events", []) if item.get("day") == day else []
    if not events or events[-1] != status:
        write(
            c,
            key,
            {"day": day, "events": [*events[-9:], status], "at": now.isoformat()},
        )


def stamps(c):
    return {
        r["name"]: r["updated_at"]
        for r in c.execute(
            "SELECT name,updated_at FROM integration_sync_state WHERE name IN ('jobs','jobs.proactive','jobs.email')"
        )
    }


def stale(c, now):
    stamp = stamps(c).get("jobs")
    return not stamp or now - stamp >= timedelta(minutes=10)


def finish(c, now, successful):
    # This receipt commits atomically with the essential work.
    failed = any(
        json.loads(r["value"])["optional"] == "degraded"
        for r in c.execute(
            "SELECT value FROM user_preferences WHERE key LIKE ':jobs.failure.%'"
        )
    )
    result = {
        "essential": "succeeded" if successful else "failed",
        "optional": "degraded" if failed else "healthy",
    }
    if result != read(c, "jobs.outcome"):
        write(c, "jobs.outcome", result)
        if failed or not successful:
            log.warning("Scheduler outcome %s", json.dumps(result))
    last = read(c, "jobs.last.optional")
    if last.get("at") == now.isoformat():
        write(c, "jobs.last.optional", last | result)


def report(c, cfg, now):
    times = stamps(c)
    stamp = times.get("jobs")
    failures = [
        json.loads(r["value"])
        for r in c.execute(
            "SELECT value FROM user_preferences WHERE key LIKE ':jobs.failure.%' ORDER BY key"
        )
    ]
    state = (
        "failed"
        if stale(c, now) or any(f["essential"] == "failed" for f in failures)
        else "degraded"
        if failures
        else "healthy"
    )
    lines = [
        f"Scheduler {state} · last essential success {stamp or 'unknown'} · age {now - stamp if stamp else 'unknown'}",
        "Last tick · " + json.dumps(read(c, "jobs.outcome")),
        f"Last proactive evaluation {times.get('jobs.proactive', 'unknown')}",
        "Outstanding failures · " + (", ".join(f["stage"] for f in failures) or "none"),
    ]
    if cfg.mailopoly_enabled and cfg.mailopoly_scheduled:
        lines.append(f"Scheduled email success {times.get('jobs.email', 'unknown')}")
    for kind in ("optional", "essential"):
        lines.append(
            f"Last {kind} failure · " + json.dumps(read(c, "jobs.last." + kind))
        )
    for r in c.execute(
        "SELECT key,value FROM user_preferences WHERE key LIKE ':jobs.brief.%' ORDER BY value DESC"
    ):
        event = json.loads(r["value"])
        lines.append(
            f"{event['day']} {r['key'].split('.')[2]} · "
            + " → ".join(event["events"])
            + " · "
            + event["at"]
        )
    return "\n".join(lines)


def watchdog(c, cfg, now):
    """Independent worker check. A single local warning per outage, even across restarts."""
    stamp = stamps(c).get("jobs")
    if not stamp or not stale(c, now):
        return
    from . import db, proactive
    from .activities import remember

    c.execute("SELECT pg_advisory_xact_lock(817361)")
    if stamps(c).get("jobs") != stamp:
        return
    if memory.pref(c, "jobs.warned") != str(stamp):
        log.warning(
            "Scheduled processing stale ≥10 minutes. Check aurora-jobs.service and make jobs-report"
        )
        remember(c, ":jobs.warned", str(stamp))
    if memory.pref(c, "jobs.notified") == str(stamp) or proactive.block(c, cfg, now):
        return
    day = now.astimezone(cfg.zone).date()
    ref = f"job:health:{int(stamp.timestamp())}"
    if not c.execute(
        "INSERT INTO scheduled_job_runs(user_id,job,day) VALUES(aurora_uid(),'job:attention:health',%s) ON CONFLICT DO NOTHING",
        (day,),
    ).rowcount:
        return
    # Reserve the same discretionary limit and cooldown as a proactive message.
    c.execute(
        "INSERT INTO proactive_runs(user_id,slot,stamp,result,ref) VALUES(aurora_uid(),%s,%s,'queued',%s)",
        (-int(now.timestamp()), now, ref),
    )
    remember(c, ":jobs.notified", str(stamp))
    db.queue(
        c,
        "Scheduled processing has fallen behind. Briefings and reminders may be affected. Check make jobs-report.",
        now + timedelta(minutes=15),
        ref,
    )
