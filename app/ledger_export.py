"""Timer-side projection. This is never imported by the HTTP process."""

import json
import re
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from statistics import mean

from . import ai, capacity, db, holidays, measurement, polling, promises, review
from .config import Settings
from .ledger_metrics import DAY, rank
from .parsing import Activity
from .version import SCHEMA, VERSION

SNAPSHOT = Path("/run/aurora-ledger/report.json")
PRIVATE = re.compile(
    r"(?i)://|\b(?:password|bearer|api[_ -]?key|token|secret|confidential)\b|\bsk-|\d{6,}:|[\w-]{28,}|@|[\r\n]"
)


def label(text):
    return "Private item" if not text or PRIVATE.search(text) else text[:110]


def trials(c, day):
    result = []
    for row in c.execute(
        "SELECT id,proposal,started,review_on,status,measurement FROM experiments ORDER BY id DESC"
    ):
        m = row.pop("measurement")
        row["proposal"] = label(row["proposal"])
        if m:
            fresh = measurement.observations(c, row, m["ids"], day, lock=False)
            if not fresh or any(m[k] != v for k, v in fresh.items()):
                row["stale"] = True
            else:
                gross, cost = measurement.effort(m)
                row.update(
                    verified=m["verified"],
                    gross=gross,
                    cost=cost,
                    net=gross - cost,
                    ids=m["ids"],
                    before=mean(m["before"]),
                    after=mean(m["after"]),
                    runs=len(m["after"]),
                    setup=m["setup"],
                    maintenance=m["maintenance"],
                    review=m.get("review", 0),
                )
        result.append(row)
    return result


def mail_projection(c, cfg, now, day):
    from . import correspondence, email_report

    status = email_report.overview(c, cfg, now)
    allowed = {
        "indexed",
        "account unavailable",
        "invalid coverage",
        "search failed",
        "connecting",
        "searching",
        "partial",
        "capacity",
        "connection failed",
    }
    status["outcomes"] = [v if v in allowed else "unknown" for v in status["outcomes"]]
    keys = (
        *email_report.LABELS,
        "sensitive",
        "assessed",
        "rows",
        "valid",
        "repeat",
        "incomplete",
        "attempts",
        "queued",
        "delivered",
        "deferred",
        "suppressed",
        "retained",
        "updated",
        "duplicate",
    )
    for p in ("24h", "7d", "30d"):
        counts = email_report.totals(c, cfg, now, p)
        status[p] = {k: counts[k] for k in keys}
    status.update(
        c.execute(
            """SELECT count(*) FILTER(WHERE status='REQUEST_RECEIVED') requests,
        count(*) FILTER(WHERE status='WAITING_ON_SOMEONE') waiting,
        count(*) FILTER(WHERE status='POTENTIAL_COMMITMENT') possible,
        min(due) FILTER(WHERE due>=%s) next_date,
        count(*) FILTER(WHERE status='CONFIRMED' AND due BETWEEN %s AND %s) due_soon
        FROM follow_ups WHERE mailbox=ANY(%s) AND status<>ALL(%s) AND NOT withheld""",
            (
                day,
                day,
                day + 7 * DAY,
                correspondence.mailboxes(cfg),
                list(correspondence.CLOSED),
            ),
        ).fetchone()
    )
    return status


def operational(c, cfg, day, now):
    from . import intelligence

    status = polling.status(c, cfg).split()[2]
    diagnostics = c.execute("""SELECT
        (SELECT max(received) FROM personal_logs WHERE processed) processed,
        (SELECT max(created_at) FROM scheduled_job_runs) scheduled,
        (SELECT max(updated_at) FROM activities WHERE source_type='calendar') calendar,
        (SELECT max(updated_at) FROM integration_sync_state WHERE name='jobs') tick,
        (SELECT max(updated_at) FROM integration_sync_state WHERE name LIKE 'calendar:%') calendar_sync,
        (SELECT count(*) FROM outbox WHERE sent_at IS NULL AND attempts>=5) failed""").fetchone()
    diagnostics.update(
        scheduler="Unknown"
        if not diagnostics["tick"]
        else "Stale"
        if now - diagnostics["tick"] > 5 * DAY / 1440
        else "Healthy",
        poll={
            "OK": "Healthy",
            "DISABLED": "Disabled",
            "DEGRADED": "Degraded",
            "STALE": "Stale",
        }.get(status, "Unknown"),
        calendar_mode="Configured"
        if cfg.calendar_include or cfg.ics_subscription_url
        else "No live feed",
        builder="Execution enabled"
        if cfg.builder_execution_enabled and cfg.builder_enabled
        else "Disabled",
        work="Enabled" if cfg.workday_enabled else "Disabled",
        version=VERSION,
        schema=SCHEMA,
        observed=c.execute("SELECT max(version) v FROM aurora_versions").fetchone()[
            "v"
        ],
        builder_allowed=cfg.builder_enabled,
        execution=cfg.builder_execution_enabled,
        scheduling=cfg.builder_scheduled_enabled,
        auth=cfg.builder_auth_mode,
        engineering=c.execute("""SELECT count(*) FILTER(WHERE status IN ('scheduled','running')) active,
        count(*) FILTER(WHERE status='draft') drafts,max(finished) finished FROM engineering_jobs""").fetchone(),
        ai_mode=intelligence.mode(c, cfg),
        briefing=cfg.briefing_ai_enabled,
        opportunity=cfg.opportunity_ai_enabled,
        email_ai=cfg.email_ai_enabled,
    )
    month, today, end = [
        review.bounds(d, cfg.zone) for d in (day.replace(day=1), day, day + DAY)
    ]
    usage = list(
        c.execute(
            """SELECT role,count(*) attempts,count(*) FILTER(WHERE provider_completed) calls,
        count(*) FILTER(WHERE provider_completed AND created_at>=%s) today,
        count(*) FILTER(WHERE failure IS NOT NULL) failed,sum(input_tokens) incoming,sum(output_tokens) outgoing,sum(estimated_usd) spend,
        count(*) FILTER(WHERE estimated_usd IS NULL) unknown
        FROM ai_usage WHERE created_at>=%s AND created_at<%s GROUP BY role ORDER BY role""",
            (today, month, end),
        )
    )
    for u in usage:
        if u["role"] not in {
            "semantic",
            "chair",
            "planning",
            "voice",
            "note",
            "chat",
            "ask",
            "review",
            "work",
            "advice",
            "coach",
            "proactive",
            "legacy",
            "email",
            "adviser",
            "board",
            "opportunity",
        }:
            u["role"] = "other"
    diagnostics.update(
        c.execute(
            """SELECT count(*) FILTER(WHERE generated) assisted,
       count(*) FILTER(WHERE reason='specialist') specialists,
       count(*) FILTER(WHERE reason='board') boards,
       count(*) FILTER(WHERE NOT generated) local FROM reply_metrics WHERE delivered IS NOT NULL AND stamp>=%s AND stamp<%s""",
            (month, end),
        ).fetchone()
    )
    diagnostics.update(
        usage=usage,
        budget=cfg.monthly_budget,
        daily=cfg.daily_budget,
        spent=ai.spending(c, as_of=now),
    )
    return diagnostics


def assignments(c, now):
    rows = list(
        c.execute("""SELECT id,revision,status,experiment,topic,brief->>'base' AS base,
            result->>'tests' AS tests,least(deadline,expires) AS until
            FROM engineering_jobs ORDER BY id DESC LIMIT 20""")
    )
    for row in rows:
        row["topic"] = label(row["topic"]) if row["topic"] else None
        row["base"] = (
            row["base"][:10]
            if re.fullmatch("[a-f0-9]{40}", row["base"] or "")
            else None
        )
        if row["tests"] not in ("passed", "failed"):
            row["tests"] = None
        until = row.pop("until")
        if until and row["status"] in ("scheduled", "running"):
            row["remaining"] = max(0, int((until - now).total_seconds() / 60))
    return rows


def proposals(c, rows, day, cfg):
    decisions = {}
    for r in c.execute("""SELECT topic,status,investigation->>'build' AS build,
         investigation->>'maintenance' AS maintenance,details->>'risk' AS risk
         FROM automation_opportunities ORDER BY updated_at DESC"""):
        for k in ("build", "maintenance"):
            r[k] = int(r[k]) if re.fullmatch(r"\d{1,6}", r[k] or "") else None
        r["risk"] = label(r["risk"]) if r["risk"] else None
        decisions[r["topic"]] = r
    hidden = {
        r["key"][9:]
        for r in c.execute(
            "SELECT key FROM user_preferences WHERE key LIKE ':pattern.%' AND value='dismiss'"
        )
    }
    eligible = [
        a
        for a in rows
        if a.day <= day
        and a.kind not in ("note", "reflection", "commitment", "energy")
        and (a.source_type != "workday" or a.topic == "reporting")
    ]
    ranked = rank(eligible, day, cfg, decisions, hidden)
    for p in ranked:
        p["topic"] = label(p["topic"])
        if p["frequency"]:
            p["frequency"] = label(p["frequency"])
    history = [
        {"topic": label(k), "status": v["status"]}
        for k, v in decisions.items()
        if v["status"] != "IDENTIFIED"
    ]
    return ranked, history


def board_projection(c, cfg, day):
    from . import board

    allowed = board.visible(c, cfg, day)
    names = {k: v.name for k, v in board.REGISTRY.items() if k in allowed}
    return [
        {
            "day": datetime.strptime(m["day"], "%Y-%m-%d").date(),
            "assisted": m.get("assisted") is True,
            "review_dates": {
                names[p["key"]]: datetime.strptime(p["review"], "%Y-%m-%d").date()
                for p in m["choices"]
                if p["key"] in names and p.get("review")
            },
            "priorities": [
                (names[p["key"]], p["status"], board.TOPICS[p["key"]])
                for p in m["choices"]
                if p["key"] in names
                and p["status"] in ("proposed", *board.ACTIONS.values())
            ],
            "reviews": [
                (
                    names[r["specialist"]],
                    "Unavailable"
                    if r["completeness"] == "unavailable"
                    else "Partial records"
                    if r["references"] or r["suggestion"]
                    else "Limited evidence",
                )
                for r in m["reports"]
                if r["specialist"] in names
            ],
        }
        for m in board.history(c)
    ]


def collect(conn, cfg, now):
    day = now.astimezone(cfg.zone).date()
    first = day - 55 * DAY
    with db.transaction(conn, cfg, readonly=True) as c:
        away = holidays.active(c, day)["away"]
        rows = [
            Activity.model_validate(r)
            for r in c.execute(
                """SELECT id,day,title,category,source_type,
          status,kind,topic,start_at,end_at,minutes,timing_precision,time_window,estimate_start,estimate_end,relation,related_id,
          work_band,work_subset,work_format,useful_minutes,confidence,all_day,enjoyment,perceived_value,delegation,automation,
          frequency,frustration,opportunity,taxonomy,mapping_source,domains FROM activities WHERE NOT cancelled AND topic!='coaching'
          AND source_type IN ('text','voice','calendar','workday') AND (source_type!='workday' OR %s)
          AND (day BETWEEN %s AND %s OR (coalesce(end_at,estimate_end)>%s AND coalesce(start_at,estimate_start)<%s)) ORDER BY day,id""",
                (
                    cfg.workday_enabled,
                    first,
                    day + 7 * DAY,
                    review.bounds(first, cfg.zone),
                    review.bounds(day + 8 * DAY, cfg.zone),
                ),
            )
        ]
        ranked, history = proposals(c, rows, day, cfg)
        projected = []
        for a in rows:
            if a.source_type == "workday":
                a.title = "Professional activity"
                a.category = "Professional"
                a.work_subset = "included" if a.work_subset else None
                a.work_format = "Meeting" if a.work_format == "Meeting" else None
                a.work_band = label(a.work_band) if a.work_band else None
            elif a.kind in (
                "note",
                "preference",
                "reflection",
                "idea",
                "energy",
                "commitment",
            ) and not (a.minutes or a.start_at):
                continue
            a.confidence = "estimated" if a.confidence == "estimated" else None
            a.time_window = label(a.time_window) if a.time_window else None
            a.title = label(a.title)
            a.category = label(a.category)
            # Only fixed domain identifiers for private manual time analysis.
            from .specialists import REGISTRY

            a.domains = (
                sorted(set(a.domains) & REGISTRY.keys())
                if a.source_type in ("text", "voice")
                else []
            )
            projected.append(
                a.model_dump(
                    mode="json",
                    exclude_none=True,
                    include={
                        "id",
                        "title",
                        "day",
                        "category",
                        "source_type",
                        "status",
                        "kind",
                        "start_at",
                        "end_at",
                        "minutes",
                        "timing_precision",
                        "time_window",
                        "estimate_start",
                        "estimate_end",
                        "relation",
                        "related_id",
                        "domains",
                        "work_band",
                        "work_subset",
                        "work_format",
                        "useful_minutes",
                        "confidence",
                        "all_day",
                    },
                )
            )
        todo = []
        for p in promises.opened(c):
            if p["muted"]:
                continue
            due = p["due"]
            exact = p["due_at"]
            todo.append(
                {
                    "id": p["id"],
                    "title": label(promises.title(p)),
                    "waiting": p["waiting"],
                    "due": due,
                    "time": exact.astimezone(cfg.zone).strftime("%H:%M")
                    if exact
                    else None,
                    "late": exact < now if exact else bool(due and due < day),
                }
            )
        from . import board, followthrough, planning

        days = []
        for d in (day, day + DAY):
            plan = planning.get(c, d)
            draft = planning.active_offer(c, d)
            if plan:
                days.append(
                    [
                        str(d),
                        "Agreed" if plan["accepted"] else "Proposed",
                        len(plan["outcomes"]),
                        sum(v["status"] == "done" for v in plan["outcomes"]),
                    ]
                )
            if (
                draft
                and not draft.get("resolved_day")
                and now - datetime.fromisoformat(draft["brief"][4])
                <= timedelta(hours=2)
            ):
                days.append(
                    [
                        str(d),
                        "Proposed · recheck in Telegram",
                        len(draft["plan_values"]),
                        0,
                    ]
                )
        return {
            "daily_outcomes": days,
            "progress_links": len(followthrough.evidence(c, cfg, day)),
            "stamp": now,
            "board": board_projection(c, cfg, day),
            "responsibilities": c.execute(
                """SELECT adviser,count(*) AS total,min(review_on) AS next_review FROM knowledge
            WHERE kind='goal' AND active AND confidence='confirmed' AND (expires IS NULL OR expires>=%s) AND adviser=ANY(%s) GROUP BY adviser ORDER BY adviser""",
                (day, list(board.visible(c, cfg, day))),
            ).fetchall(),
            "objectives": c.execute(
                """SELECT count(*) AS confirmed,
                count(*) FILTER(WHERE review_on BETWEEN %s AND %s) AS reviews
                FROM knowledge WHERE kind='goal' AND active AND confidence='confirmed'
                AND (expires IS NULL OR expires>=%s)""",
                (day, day + 6 * DAY, day),
            ).fetchone(),
            "zone": cfg.timezone,
            "name": label(cfg.preferred_name),
            "away": away,
            "working": capacity.working(c, cfg, day),
            "rows": projected,
            "todo": todo,
            "options": ranked,
            "history": history,
            "trials": trials(c, day),
            "jobs": assignments(c, now),
            "inbox": mail_projection(c, cfg, now, day),
            "portfolio": portfolio_snapshot(c, cfg, day),
            "system": operational(c, cfg, day, now),
        }


def encode(report):
    return json.dumps(report, default=str, allow_nan=False)


def publish(report, path=SNAPSHOT):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(encode(report))
            f.flush()
            tmp.chmod(0o640)
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)


def portfolio_snapshot(c, cfg, day):
    from . import correspondence, friction, portfolio

    return {
        "friction": [
            [f"#{r['id']}", str(r["day"]), r["signals"] or "Review observation"]
            for r in friction.rows(c, day - timedelta(days=6), day)[:8]
        ],
        "projects": [
            [
                f"P{p['id']} · " + label(p["name"]),
                p["state"],
                f"{p['minutes'] if p['minutes'] is not None else 'Unknown'} min · {p['pending']} open ideas · review {p['review_on'] or 'unset'}"
                + (" · blocked" if p["blocker"] else ""),
            ]
            for p in portfolio.projects(c, day)
        ],
        "backlog": [
            [
                f"I{i['id']} · " + (label(i["name"]) if i["name"] else "Incubator"),
                i["stage"],
                i["assessment"]["reason"] if i["assessment"] else "No estimate",
            ]
            for i in portfolio.ideas(c)
        ],
        "watch": [
            [
                f"E{r['id']} · {r['kind']}",
                str(r["due"] or "Unknown"),
                "Multiple notices" if r["versions"] > 1 else "Unverified",
            ]
            for r in correspondence.watch_rows(c, cfg, day)
        ],
        "issues": [
            [
                f"R{r['id']} · {r['symptom']}",
                r["status"],
                f"{r['occurrences']} failures in {r['sample']} attempts"
                + (" · assignment linked" if r["job_id"] else ""),
            ]
            for r in c.execute(
                "SELECT * FROM incidents ORDER BY last_seen DESC LIMIT 10"
            )
        ],
        "attention": [
            [f"A{r['id']}", r["status"], r["feedback"] or r["band"]]
            for r in c.execute(
                "SELECT id,status,feedback,band FROM attention WHERE status IN ('READY','SURFACED','SNOOZED') ORDER BY updated_at DESC LIMIT 10"
            )
        ],
    }


if __name__ == "__main__":
    try:
        cfg = Settings.load()
        with db.connect() as conn:
            publish(collect(conn, cfg, datetime.now(UTC)))
    except Exception:
        SNAPSHOT.unlink(missing_ok=True)
        raise SystemExit(
            "Ledger refresh failed. Check configuration, owner and database."
        ) from None
