"""Bounded read tools. No model strings enter the local command parser."""

from datetime import date, datetime, timedelta

from . import capabilities, diagnostics, holidays, review, specialists, version

# Parameter-free views inherit owner, feature and presentation checks from slash handlers.
VIEWS = {
    key: "/" + key
    for key in [
        "timeline",
        "unplaced",
        "overlaps",
        "goals",
        "memory",
        "priorities",
        "commitments",
        "waiting",
        "email",
        "followups",
        "emailstatus",
        "calendarstatus",
        "opportunities",
        "delegate",
        "assignments",
        "savings",
        "builder",
        "why",
        "status",
        "version",
        "decisions",
        "profile",
        "projects",
        "protected",
    ]
    if key in capabilities.REGISTRY
}
VIEWS.update(
    pending="/pending",
    usage_today="/intelligence today",
    usage_week="/intelligence week",
    usage_month="/intelligence month",
    board_review="/board review",
    board_resume="/board resume",
    board_previous="/board previous",
    board_history="/board history",
    overdue="what is overdue",
)
TOOLS = (*VIEWS, "productivity", "diagnostics", "domain_time")


def read(c, cfg, now, ref, reply, old, state, key):
    from . import activities, promises, semantic_dispatch

    state["tool"] = key
    if key == "board_resume":
        from . import board

        if not board.current(c, cfg, now.astimezone(cfg.zone).date()):
            return "There’s no current meeting to resume. Would you like a new board meeting?"
    if key == "pending":
        return semantic_dispatch.controls(
            c, cfg, "/pending", old, state, now.astimezone(cfg.zone).date()
        )
    if key == "overdue":
        return promises.respond(c, cfg, now, VIEWS[key], old, state)
    if key in capabilities.REGISTRY and not capabilities.REGISTRY[key].available(cfg):
        return "This feature is unavailable. Check its permissions in settings."
    return activities.respond(c, VIEWS[key], now, cfg, ref, "text", state, reply)


def dates(period, day):
    monday = day - timedelta(days=day.weekday())
    if period == "this week":
        return monday, day
    if period == "last week":
        return monday - timedelta(days=7), monday - timedelta(days=1)
    if period in ("rolling seven days", "last seven days"):
        return day - timedelta(days=6), day
    if period == "this month":
        return day.replace(day=1), day
    if period in ("today", "yesterday", ""):
        target = day - timedelta(days=int(period == "yesterday"))
    else:
        target = (
            datetime.strptime(period, "%d/%m/%Y").date()
            if "/" in period
            else date.fromisoformat(period)
        )
    if target > day:
        raise ValueError
    return target, target


def time_evidence(c, cfg, first, last, external, domain=None):
    from . import semantic
    from .parsing import Activity

    rows = []
    for r in c.execute(
        """SELECT * FROM activities WHERE NOT cancelled
        AND source_type IN ('text','voice') AND status='CONFIRMED'
        AND (day BETWEEN %s AND %s OR (coalesce(start_at,estimate_start)<%s
        AND coalesce(end_at,estimate_end)>%s)) AND (NOT %s OR NOT ai_excluded)
        ORDER BY id""",
        (
            first,
            last,
            review.bounds(last + timedelta(days=1), cfg.zone),
            review.bounds(first, cfg.zone),
            external,
        ),
    ):
        if domain and domain not in r["domains"]:
            continue
        if external and (
            semantic.restricted(r["title"])
            or semantic.restricted(r["category"])
            or r["category"] not in semantic.options(cfg)[0]
            or r["mapping_source"] == "local"
            or "work" in r["domains"]
            and not cfg.workday_ai_enabled
        ):
            continue
        rows.append(Activity.model_validate(r))
    a = review.account(rows, first, last, cfg.zone)
    return {
        "dates": [str(first), str(last)],
        "confirmed_clock": a["firm"],
        "additional_approx_clock": a["incremental"],
        "overlap": a["overlap"],
        "unplaced": a["unplaced_minutes"],
        "estimated_subset": a["estimates"],
        "effort_by_category": dict(a["effort_categories"]),
    }


def domain_time(c, cfg, day, pick):
    if len(pick.advisers) != 1 or not specialists.enabled(cfg, pick.advisers[0]):
        return "Which available activity domain should I total?"
    try:
        first, last = dates(pick.period, day)
    except (ValueError, OverflowError):
        return "Which past date or week should I total?"
    key = pick.advisers[0]
    a = time_evidence(c, cfg, first, last, False, key)
    return (
        f"{key.title()} · {first:%d %b}–{last:%d %b} · manual logs\n"
        f"{a['confirmed_clock']} minutes on the clock, {a['additional_approx_clock']} additional approximate minutes. "
        f"{a['unplaced']} minutes without confirmed times, kept separate. "
        f"Estimated effort includes {a['estimated_subset']} minutes."
    )


def diagnostic_summary(c, end, hours):
    # Never project refs, journal data or arbitrary JSON fields.
    start = end - timedelta(hours=hours)
    rows = c.execute(
        """SELECT role,model,diagnostic->>'reason' reason,
        diagnostic->>'repair' repair,count(*) requests,count(*) FILTER(WHERE validated) valid,
        count(*) FILTER(WHERE failure='invalid_output') invalid,
        sum(input_tokens) inputs,sum(output_tokens) outputs,round(avg(latency_ms)) latency,
        sum(estimated_usd) cost,count(*) FILTER(WHERE estimated_usd IS NULL) unknown_cost
        FROM ai_usage WHERE created_at>=%s AND created_at<%s AND completed
        GROUP BY 1,2,3,4 ORDER BY requests DESC,1,2,3,4 LIMIT 41""",
        (start, end),
    ).fetchall()
    result = []
    for row in rows[:40]:
        row["role"] = row["role"] if row["role"] in diagnostics.ROLES else "other"
        row["model"] = diagnostics.model(row["model"] or "")
        row["reason"] = row["reason"] if row["reason"] in diagnostics.CODES else None
        row["repair"] = {"true": True, "false": False}.get(row["repair"])
        row["cost"] = str(row["cost"]) if row["cost"] is not None else None
        row["latency"] = int(row["latency"]) if row["latency"] is not None else None
        result.append(row)
    repairs = [r for r in result if r["repair"]]
    n = sum(r["requests"] for r in repairs)
    return {
        "version": version.VERSION,
        "hours": hours,
        "until": end.isoformat(),
        "units": "model requests, not interactions; mean latency ms, estimated USD",
        "truncated": len(rows) > 40,
        "groups": result,
        "repairs": n,
        "repair_valid_percent": round(100 * sum(r["valid"] for r in repairs) / n, 1)
        if n
        else None,
    }


def evidence(c, cfg, scope, roles):
    if (
        scope.get("tool") == "diagnostics"
        and roles == ["engineering"]
        and cfg.professional_questions
        and cfg.engineering_diagnostics
        and cfg.ai_diagnostics_enabled
    ):
        return diagnostic_summary(
            c, datetime.fromisoformat(scope["until"]), scope["hours"]
        )
    if (
        scope.get("tool") == "productivity"
        and roles == ["strategy"]
        and cfg.productivity_context
    ):
        first, last = map(date.fromisoformat, scope["dates"])
        periods = c.execute(
            """SELECT count(*) days_with_agreement,
            coalesce(sum(jsonb_array_length(outcomes)),0) agreed_outcomes
            FROM daily_plans WHERE accepted AND day BETWEEN %s AND %s""",
            (first, last),
        ).fetchone()
        open_count = c.execute(
            """SELECT count(*) n FROM commitments k JOIN activities a ON k.activity_id=a.id
            WHERE NOT k.done AND NOT k.muted AND NOT a.cancelled AND NOT a.ai_excluded
            AND a.source_type IN ('text','voice') AND k.due BETWEEN %s AND %s""",
            (first, last),
        ).fetchone()["n"]
        return (
            time_evidence(c, cfg, first, last, True)
            | periods
            | {
                "open_due": open_count,
                "away": holidays.active(c, last)["away"],
                "scope": "Eligible manual logs in minutes. Agreements and due items do not establish completion.",
            }
        )
    return None
