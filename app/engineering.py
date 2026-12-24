"""Approval and admission under the same owner transaction as Telegram actions."""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from psycopg.types.json import Jsonb

from . import builder_policy as policy
from . import holidays, memory

ZONE = ZoneInfo("Europe/London")
DAY = timedelta(days=1)
STALE = "This assignment changed or expired. Open /assignments and review again."


def enabled(cfg):
    return (
        cfg.builder_enabled
        and cfg.builder_execution_enabled
        and cfg.builder_auth_mode in ("api_key", "chatgpt")
        and not cfg.builder_allow_api_fallback
        and cfg.builder_max_concurrent == 1
    )


def launch(cfg):
    return "scheduled" if cfg.builder_scheduled_enabled else "supervised"


def paused(c, now):
    return (
        memory.pref(c, "builder_pause") == "yes"
        or holidays.active(c, now.astimezone(ZONE).date())["pause"]
    )


def window(cfg, now, when):
    """London wall dates with UTC expiry. Refuse non-existent or repeated endpoints."""
    if when == "once":
        return now, now + timedelta(minutes=15)
    a, b = cfg.builder_window_start, cfg.builder_window_end
    today = now.astimezone(ZONE).date()
    if a == b:
        raise ValueError
    day = today if when == "tonight" else datetime.strptime(when, "%d/%m/%Y").date()
    if when == "tonight" and datetime.combine(day, a, ZONE) <= now:
        day += DAY
    if not today <= day <= today + 14 * DAY:
        raise ValueError
    result = []
    for d, t in ((day, a), (day + DAY * (b < a), b)):
        stamp = datetime.combine(d, t, ZONE)
        if stamp.utcoffset() != stamp.replace(fold=1).utcoffset():
            raise ValueError
        result.append(stamp.astimezone(UTC))
    if result[1] <= now:
        raise ValueError
    return tuple(result)


def draft(c, cfg, now, project, kind, objective, topic=None, parent=None):
    p = policy.registry().get(project)
    if not p:
        raise ValueError
    brief = policy.build(
        p,
        kind,
        objective,
        cfg.builder_max_runtime_minutes,
        cfg.builder_auth_mode,
        launch(cfg),
    )
    if parent:
        if (
            parent["status"] == "running"
            or c.execute(
                "SELECT 1 FROM engineering_jobs WHERE previous=%s", (parent["id"],)
            ).fetchone()
        ):
            raise ValueError
        if parent["status"] in ("draft", "scheduled", "deferred"):
            c.execute(
                "UPDATE engineering_jobs SET status='superseded' WHERE id=%s",
                (parent["id"],),
            )
    return c.execute(
        """INSERT INTO engineering_jobs(user_id,revision,previous,topic,brief,policy,created_at)
    VALUES(aurora_uid(),%s,%s,%s,%s,%s,%s) RETURNING *""",
        (
            parent["revision"] + 1 if parent else 1,
            parent["id"] if parent else None,
            topic,
            Jsonb(brief),
            Jsonb(p),
            now,
        ),
    ).fetchone()


def token(row, cfg, due, expires):
    values = [row[k] for k in ("user_id", "id", "revision", "policy", "brief")]
    values += [
        cfg.telegram_user_id,
        cfg.builder_auth_mode,
        launch(cfg),
        cfg.builder_max_concurrent,
        policy.payload(row["brief"]),
        due.astimezone(UTC).isoformat(),
        expires.astimezone(UTC).isoformat(),
        cfg.builder_max_jobs_per_night,
        cfg.builder_monthly_jobs,
        str(cfg.builder_window_start),
        str(cfg.builder_window_end),
        cfg.builder_max_runtime_minutes,
    ]
    return hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()


def current(row, cfg):
    p = policy.registry().get(row["policy"].get("key"))
    b = row["brief"]
    try:
        return (
            p
            and row["policy"] == p
            and b
            == policy.build(
                p,
                b["type"],
                b["objective"],
                cfg.builder_max_runtime_minutes,
                cfg.builder_auth_mode,
                launch(cfg),
            )
        )
    except (KeyError, ValueError, TypeError):
        return False


def approve(c, cfg, now, row, offer):
    due, expires = map(datetime.fromisoformat, offer[:2])
    if (
        not enabled(cfg)
        or paused(c, now)
        or not cfg.builder_monthly_jobs
        or not cfg.builder_max_jobs_per_night
    ):
        return "Builder disabled or paused. No approval recorded."
    if (
        row["status"] not in ("draft", "deferred")
        or expires <= now
        or not current(row, cfg)
        or token(row, cfg, due, expires) != offer[2]
    ):
        return STALE
    changed = c.execute(
        """UPDATE engineering_jobs SET status='scheduled',approved_at=%s,approval=%s,
      due_at=%s,expires=%s WHERE id=%s AND status IN ('draft','deferred') AND approval IS NULL""",
        (now, offer[2], due, expires, row["id"]),
    ).rowcount
    if not changed:
        return STALE
    note = (
        ""
        if cfg.builder_scheduled_enabled
        else f" Start with make builder-run-approved JOB={row['id']} during the approved window."
    )
    return f"Approved once · #{row['id']} · {due.astimezone(ZONE):%d %b %H:%M %Z}. /builder cancel {row['id']}{note}"


def valid(row, cfg, now):
    return (
        enabled(cfg)
        and row["due_at"] <= now < row["expires"]
        and current(row, cfg)
        and row["approval"] == token(row, cfg, row["due_at"], row["expires"])
    )


def finish(c, ident, now, result):
    ok = result["status"] == "complete"
    changed = c.execute(
        """UPDATE engineering_jobs SET status=%s,result=%s,finished=%s WHERE id=%s AND status='running'""",
        ("review" if ok else "failed", Jsonb(result), now, ident),
    )

    if changed.rowcount and result["status"] in {
        "authentication expired",
        "subscription exhausted",
        "unverified login method",
        "missing credentials",
        "unsafe login storage",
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
    }:
        from .activities import remember

        remember(c, ":builder_pause", "yes")


def invalidate(c, cfg):
    c.execute(
        """UPDATE engineering_jobs SET status='expired',result='{"status":"approval changed"}'
        WHERE status='scheduled' AND (brief->>'auth_mode' IS DISTINCT FROM %s OR brief->>'launch' IS DISTINCT FROM %s)""",
        (cfg.builder_auth_mode, launch(cfg)),
    )


def claim(c, cfg, now, job_id=None):
    c.execute("SELECT pg_advisory_xact_lock(817361)")
    invalidate(c, cfg)
    c.execute(
        "UPDATE engineering_jobs SET status='expired' WHERE status='scheduled' AND expires<=%s",
        (now,),
    )
    # An abandoned paid attempt is terminal. No automatic re-dispatch.
    running = c.execute(
        "SELECT * FROM engineering_jobs WHERE status='running' FOR UPDATE"
    ).fetchone()
    if running:
        if now >= running["deadline"]:
            finish(c, running["id"], now, {"status": "lease expired"})
        return
    if not enabled(cfg) or paused(c, now):
        return
    if (job_id is None) != cfg.builder_scheduled_enabled:
        return
    local = now.astimezone(ZONE)
    a, b = cfg.builder_window_start, cfg.builder_window_end
    day = local.date() - DAY * int(a > b and local.time() < b)
    boundary = b if a > b else datetime.min.time()
    start = datetime.combine(day, boundary, ZONE)
    counts = c.execute(
        """SELECT count(*) FILTER(WHERE started>=%s) night,
       count(*) FILTER(WHERE started>=%s) AS monthly FROM engineering_jobs WHERE started IS NOT NULL""",
        (
            start,
            datetime.combine(local.date().replace(day=1), datetime.min.time(), ZONE),
        ),
    ).fetchone()
    if (
        counts["night"] >= cfg.builder_max_jobs_per_night
        or counts["monthly"] >= cfg.builder_monthly_jobs
    ):
        return
    row = c.execute(
        """SELECT * FROM engineering_jobs WHERE status='scheduled' AND due_at<=%s AND (%s::bigint IS NULL OR id=%s) ORDER BY due_at,id LIMIT 1 FOR UPDATE""",
        (now, job_id, job_id),
    ).fetchone()
    if not row:
        return
    if not valid(row, cfg, now):
        c.execute(
            "UPDATE engineering_jobs SET status='expired',result='{\"status\":\"approval changed\"}' WHERE id=%s",
            (row["id"],),
        )
        return
    return c.execute(
        """UPDATE engineering_jobs SET status='running',started=%s,deadline=%s WHERE id=%s RETURNING *""",
        (now, now + timedelta(minutes=row["brief"]["minutes"]), row["id"]),
    ).fetchone()


def overnight(c, now):
    local = now.astimezone(ZONE)
    start = datetime.combine(local.date() - DAY, datetime.min.time(), ZONE) + timedelta(
        hours=18
    )
    rows = c.execute(
        """SELECT id,brief,status,result FROM engineering_jobs WHERE finished BETWEEN %s AND %s ORDER BY finished DESC LIMIT 5""",
        (start, now),
    ).fetchall()
    return "\n".join(
        f"#{r['id']} {r['brief']['project']} · {r['status']} · {r['result']['status']} · tests {r['result'].get('tests', 'unknown')}"
        for r in rows
    )


def usage(c, now):
    start = datetime.combine(
        now.astimezone(ZONE).date().replace(day=1), datetime.min.time(), ZONE
    )
    rows = c.execute(
        """SELECT status,coalesce(brief->>'auth_mode','api_key') AS mode,brief->>'model' AS model,
        result->>'status' AS outcome,count(*) n,sum(extract(epoch FROM least(coalesce(finished,%s),deadline)-started)) seconds,
       sum((result->>'tokens')::bigint) tokens FROM engineering_jobs WHERE started>=%s GROUP BY 1,2,3,4 ORDER BY 2,3,1,4""",
        (now, start),
    ).fetchall()
    return (
        "Month · "
        + (
            ", ".join(
                f"{r['mode']} {r['model']} · {r['status']} {r['n']} ({r['outcome'] or 'running'}, {int(r['seconds'])}s, {r['tokens'] if r['tokens'] is not None else 'unknown'} reported tokens)"
                for r in rows
            )
            or "no attempts"
        )
        + ". Shared allowance and paid credits unknown. Check account usage. API cost unknown for api_key runs."
    )


def adopt(c, row, now):
    if row["status"] != "accepted":
        return STALE
    day = now.astimezone(ZONE).date()
    exp = c.execute(
        """INSERT INTO experiments(user_id,proposal,reason,baseline,expected,started,review_on)
      VALUES(aurora_uid(),%s,%s,'Compare three earlier observations','Check effort, quality and frustration',%s,%s) RETURNING id""",
        (
            f"Adopted assignment #{row['id']}",
            row["topic"] or row["brief"]["project"],
            day,
            day + 14 * DAY,
        ),
    ).fetchone()["id"]
    c.execute(
        "UPDATE engineering_jobs SET status='adopted',experiment=%s WHERE id=%s",
        (exp, row["id"]),
    )
    c.execute(
        "UPDATE automation_opportunities SET status='MEASURING' WHERE topic=%s",
        (row["topic"],),
    )
    return f"Experiment {exp} · review {day + 14 * DAY}. No saving assumed. /experiments measure {exp} IDs setupMinutes maintenanceMinutes reviewMinutes"
