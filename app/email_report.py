"""One row per attempted mailbox and run. Never accept free text in counters."""

from collections import Counter
from datetime import timedelta

from psycopg.types.json import Jsonb

from . import correspondence as mail
from . import review

PERIODS = ("latest", "today", "24h", "7d", "30d")
LABELS = (
    "urgent",
    "important",
    "informational",
    "background",
    "withheld",
    "unsafe",
    "uncertain",
    "muted",
    "sender exclusion",
    "domain exclusion",
    "category exclusion",
)


def update(c, account, run, now, stage, counts):
    c.execute(
        """INSERT INTO email_runs(user_id,mailbox,run_id,stamp,stage,counters)
    VALUES(aurora_uid(),%s,%s,%s,%s,%s) ON CONFLICT(user_id,mailbox,run_id)
    DO UPDATE SET stage=excluded.stage,counters=excluded.counters""",
        (mail.key(account), run, now, stage, Jsonb(dict(counts))),
    )


def overview(c, cfg, now):
    boxes = mail.mailboxes(cfg)
    rows = c.execute(
        """SELECT p.*,r.stamp,r.stage FROM unnest(%s::text[]) b(id)
    LEFT JOIN email_progress p ON mailbox=b.id
    LEFT JOIN LATERAL (SELECT stamp,stage FROM email_runs WHERE mailbox=b.id ORDER BY stamp DESC,recorded_at DESC LIMIT 1) r ON true""",
        (boxes,),
    ).fetchall()

    def latest(k):
        return max((r[k] for r in rows if r[k]), default=None)

    def stamp(t):
        return t.astimezone(cfg.zone).strftime("%d %b %H:%M") if t else "Unknown"

    failed = sum(r["failures"] or 0 for r in rows)
    partial = sum(bool(r["page_offset"]) for r in rows)
    next_time = min(
        (r["next_attempt"] for r in rows if r["next_attempt"]), default=None
    )
    stage = (
        "Disabled"
        if not cfg.mailopoly_enabled
        else "Awaiting configuration"
        if not rows
        else "Degraded"
        if failed
        or partial
        or any(r["stage"] and r["stage"] != "indexed" for r in rows)
        else "Unknown"
        if any(not r["checkpoint"] for r in rows)
        else "Stale"
        if any(
            now - r["checkpoint"]
            > timedelta(minutes=max(90, 2 * cfg.mailopoly_sync_interval_minutes))
            for r in rows
        )
        else "Healthy"
    )
    data = {
        "health": stage,
        "boxes": len(rows),
        "scheduled": cfg.mailopoly_scheduled,
        "enabled": cfg.mailopoly_enabled,
        "verified": cfg.mailopoly_search_verified,
        "interval": cfg.mailopoly_sync_interval_minutes,
        "failures": failed,
        "partial": partial,
        "alerts": cfg.email_alerts_enabled,
        "baseline": sum(bool(r["alert_after"]) for r in rows),
        "attempt": stamp(latest("stamp")),
        "checkpoint": stamp(latest("checkpoint")),
        "next": stamp(next_time) if cfg.mailopoly_scheduled else "Manual",
    }
    data["outcomes"] = [r["stage"] or "unknown" for r in rows]
    data["last_success"] = stamp(
        c.execute(
            "SELECT max(stamp) t FROM email_runs WHERE mailbox=ANY(%s) AND stage='indexed'",
            (boxes,),
        ).fetchone()["t"]
    )
    return data


def totals(c, cfg, now, period):
    boxes = mail.mailboxes(cfg)
    day = now.astimezone(cfg.zone).date()
    first = (
        review.bounds(day, cfg.zone)
        if period == "today"
        else now - timedelta(days={"24h": 1, "7d": 7, "30d": 30}.get(period, 30))
    )
    latest_run = None
    if period == "latest":
        latest_run = c.execute(
            """SELECT stamp,run_id FROM email_runs WHERE mailbox=ANY(%s) AND stamp<=%s
            ORDER BY stamp DESC,recorded_at DESC LIMIT 1""",
            (boxes, now),
        ).fetchone()
        first = latest_run["stamp"] if latest_run else now
    params = (boxes, first, now, latest_run and latest_run["run_id"])
    n = Counter()
    for row in c.execute(
        """SELECT stage,counters FROM email_runs WHERE mailbox=ANY(%s) AND stamp BETWEEN %s AND %s AND run_id=coalesce(%s,run_id)""",
        params,
    ):
        n.update(row["counters"])
        n["attempts"] += 1
        n["incomplete"] += row["stage"] != "indexed"
        n[row["stage"]] += 1
    n.update(
        c.execute(
            """SELECT count(distinct ref) FILTER(WHERE queued BETWEEN %s AND %s) queued,
       count(distinct ref) FILTER(WHERE delivered BETWEEN %s AND %s) delivered,
       count(*) FILTER(WHERE observed BETWEEN %s AND %s AND alert='suppressed') suppressed,
       count(*) FILTER(WHERE observed BETWEEN %s AND %s AND alert='deferred') deferred,
       count(*) FILTER(WHERE observed BETWEEN %s AND %s AND detail='expired') expired_alerts,
       count(*) FILTER(WHERE observed BETWEEN %s AND %s AND detail='delivery failed') failed_alerts,
       count(*) FILTER(WHERE observed BETWEEN %s AND %s AND detail IN ('cap','urgent cap')) capacity_blocks,
       count(*) FILTER(WHERE observed BETWEEN %s AND %s AND detail='quiet') quiet_blocks,
       count(*) FILTER(WHERE observed BETWEEN %s AND %s AND detail IN ('occupied','protected')) busy_blocks
       FROM email_seen WHERE mailbox=ANY(%s) AND (observed>=%s OR queued>=%s OR delivered>=%s)""",
            (first, now) * 9 + (boxes, first, first, first),
        ).fetchone()
    )
    return n


def summary(c, cfg, now):
    data = overview(c, cfg, now)
    return (
        f"{data['boxes']} selected · {data['health']} · indexed coverage only\n"
        f"Last success {data['last_success']} · checkpoint {data['checkpoint']} · next {data['next']}\n"
        f"Latest attempt {data['attempt']} · {', '.join(data['outcomes'][:5])} · failures {data['failures']}\n"
        f"Alerts {'on' if data['alerts'] else 'off'} · baseline {data['baseline']}/{data['boxes']}"
    )


def headline(n):
    return (
        f"{n['assessed']} newly assessed · {n['repeat']} repeat scans\n"
        f"{n['urgent']} urgent · {n['important']} important · {n['informational']} informational · {n['background']} bulk · {n['sensitive']} private"
    )


def report(c, cfg, now, period=None):
    lines = [
        summary(c, cfg, now),
        "Indexed search · retained checks only. Private items can also be important.",
    ]
    for p in [period] if period else PERIODS:
        n = totals(c, cfg, now, p)
        lines += [
            f"\n{p} · {n['attempts']} mailbox attempts · {n['incomplete']} incomplete",
            f"{n['account validated']} account validations · {n['indexed']} indexed · {n['partial']} partial · {n['invalid coverage']} invalid · {n['search failed'] + n['connection failed']} failures",
            f"{n['rows']} returned · {n['valid']} validated · {n['expired']} outside retention",
            headline(n),
            " · ".join(f"{n[k]} {k}" for k in LABELS[4:]),
            f"{n['REQUEST_RECEIVED']} requests · {n['POTENTIAL_COMMITMENT']} possible promises · {n['WAITING_ON_SOMEONE']} waiting",
            f"{n['retained']} retained · {n['updated']} updated · {n['duplicate']} collapsed",
            f"Alert reasons · {n['capacity_blocks']} capacity · {n['quiet_blocks']} quiet · {n['busy_blocks']} busy · {n['expired_alerts']} expired · {n['failed_alerts']} delivery failed",
            f"Digests {n['queued']} queued · {n['delivered']} delivered · items {n['suppressed']} suppressed · {n['deferred']} deferred",
        ]
    return "\n".join(lines)
