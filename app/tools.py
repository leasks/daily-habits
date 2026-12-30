"""Bounded read tools. No model strings enter the local command parser."""

from datetime import UTC, date, datetime, timedelta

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
    timer="/timer",
    achievements="/achievements",
    friction="/friction",
    budget="/budget",
    portfolio="/portfolio",
    select_idea="/idea",
    select_project="/portfolio",
    idea_brief="/assessment",
    backlog="/backlog",
    incubator="/incubator",
    incidents="/incidents",
    incident_brief="/incidentbrief",
    watchlist="/watchlist",
    priorities_review="/compareideas",
    assess_idea="/assessment",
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
    contributions = review.participation(rows, first, last, cfg.zone)
    if domain:
        return contributions.get(domain)
    a = review.account(rows, first, last, cfg.zone)
    return {
        "dates": [str(first), str(last)],
        "confirmed_clock": a["firm"],
        "additional_approx_clock": a["incremental"],
        "overlap": a["overlap"],
        "unplaced": a["unplaced_minutes"],
        "estimated_subset": a["estimates"],
        "recorded_effort": a["effort"],
        "domain_participation": {
            k: v for k, v in contributions.items() if specialists.enabled(cfg, k)
        },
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
    if not a:
        return f"No eligible {key} participation was logged for that period."
    lines = [
        f"{key.title()} · {first:%d %b}–{last:%d %b} · {a['effort']} minutes of recorded participation.",
        f"{a['firm']}m on the clock, {a['incremental']}m additional approximate coverage, {a['unplaced']}m unplaced.",
    ]
    if a["estimated_subset"] or a["unknown_entries"]:
        lines.append(
            f"Includes {a['estimated_subset']}m estimated effort. {a['unknown_entries']} entries lack durations."
        )
    if a["linked_effort"]:
        lines.append(f"{a['linked_effort']}m in included or overlapping activities.")
    if a["shared_effort"]:
        lines.append(f"{a['shared_effort']}m also count towards another domain.")
    if a["internal_overlap"] or a["other_overlap"]:
        lines.append(
            f"Clock overlap · {a['internal_overlap']}m within {key}, {a['other_overlap']}m with other activities."
        )
    if a["unverified_links"]:
        lines.append(
            f"{a['unverified_links']} links cannot be verified in this period."
        )
    lines.append("Participation can overlap. Never add it to elapsed time.")
    return "\n".join(lines)


def diagnostic_summary(c, end, hours):
    """Aggregate every attempt. Keep the model-facing breakdown bounded."""
    from collections import Counter, defaultdict
    from decimal import Decimal

    end = end.astimezone(UTC)
    start = end - timedelta(hours=hours)
    totals, reasons, attempts = Counter(), Counter(), Counter()
    roles = defaultdict(Counter)
    groups = []
    cost = Decimal(0)
    rows = c.execute(
        """SELECT role, model, diagnostic->>'reason' reason, diagnostic->>'repair' repair,
        count(*) requests,
        count(*) FILTER(WHERE provider_completed OR completed OR failure='invalid_output') completed,
        count(*) FILTER(WHERE validated) valid,
        count(*) FILTER(WHERE failure='invalid_output') invalid,
        count(*) FILTER(WHERE failure='timeout') timeout,
        count(*) FILTER(WHERE failure='provider_error') provider_error,
        count(*) FILTER(WHERE failure IS NOT NULL) failed,
        count(*) FILTER(WHERE NOT provider_completed AND NOT completed AND failure IS NULL) pending,
        sum(input_tokens) inputs,sum(output_tokens) outputs,round(avg(latency_ms)) latency,
        sum(estimated_usd) cost,count(*) FILTER(WHERE estimated_usd IS NULL) unknown_cost
        FROM ai_usage WHERE created_at>=%s AND created_at<%s
        GROUP BY 1,2,3,4 ORDER BY requests DESC,1,2,3,4""",
        (start, end),
    )
    for row in rows:
        role = row["role"] if row["role"] in diagnostics.ROLES else "other"
        reason = row["reason"] if row["reason"] in diagnostics.REASONS else "other"
        attempt = {"true": "repair", "false": "initial"}.get(row["repair"], "unknown")
        attempts[attempt] += row["requests"]
        if row["failed"]:
            reasons[reason] += row["failed"]
        for key in (
            "requests",
            "completed",
            "valid",
            "invalid",
            "timeout",
            "provider_error",
            "failed",
            "unknown_cost",
            "pending",
            "inputs",
            "outputs",
        ):
            totals[key] += int(row[key] or 0)
        if attempt == "repair":
            totals["successful_repairs"] += row["valid"]
            totals["failed_repairs"] += row["failed"]
        for key in ("requests", "completed", "valid", "invalid"):
            roles[role][key] += row[key]
        cost += row["cost"] or 0
        if len(groups) < 10:
            groups.append(
                {
                    "role": role,
                    "model": diagnostics.model(row["model"] or ""),
                    "reason": reason if row["failed"] else None,
                    "repair": {"true": True, "false": False}.get(row["repair"]),
                    "requests": row["requests"],
                    "valid": row["valid"],
                    "invalid": row["invalid"],
                    "latency": int(row["latency"])
                    if row["latency"] is not None
                    else None,
                    "cost": str(row["cost"]) if row["cost"] is not None else None,
                }
            )
    for counts in roles.values():
        counts["validated_percent_of_completed"] = (
            round(100 * counts["valid"] / counts["completed"], 1)
            if counts["completed"]
            else None
        )
    n = totals["successful_repairs"] + totals["failed_repairs"]
    return {
        "version": version.VERSION,
        "hours": hours,
        "from": start.isoformat(),
        "until": end.isoformat(),
        "units": "model requests, not interactions. Group mean latency ms. USD excludes unknown costs.",
        "truncated": totals["requests"] > sum(r["requests"] for r in groups),
        "groups": groups,
        "roles": dict(roles),
        "failure_reasons": dict(reasons.most_common(8)),
        "totals": {
            k: totals[k]
            for k in (
                "requests",
                "completed",
                "valid",
                "invalid",
                "timeout",
                "provider_error",
                "failed",
                "unknown_cost",
                "pending",
                "inputs",
                "outputs",
                "successful_repairs",
                "failed_repairs",
            )
        },
        "estimated_usd": str(cost),
        "initial": attempts["initial"],
        "unknown_attempt": attempts["unknown"],
        "repairs": attempts["repair"],
        "repair_valid_percent": round(100 * totals["successful_repairs"] / n, 1)
        if n
        else None,
    }


def render_diagnostics(report):
    t = report["totals"]
    rate = report["repair_valid_percent"]
    other = t["failed"] - t["invalid"] - t["timeout"] - t["provider_error"]
    lines = [
        f"Aurora {report['version']} · {report['hours']} hours ending {report['until'][:16].replace('T', ' ')} UTC",
        f"{t['requests']} model attempts (including {t['pending']} unresolved). These counts cannot establish user interaction success.",
        f"{t['completed']} responses · {t['valid']} validated · {t['invalid']} invalid · {t['timeout']} timeouts · {t['provider_error']} provider errors · {other} other failures.",
        f"{report['initial']} initial · {report['repairs']} repairs · {report['unknown_attempt']} unlabelled.",
        f"Repairs · {t['successful_repairs']} validated · {t['failed_repairs']} failed"
        + (
            f" · {rate}% validated among resolved repairs." if rate is not None else "."
        ),
        f"Estimated USD {report['estimated_usd']} · {t['unknown_cost']} attempts without estimates.",
    ]
    if report["roles"]:
        lines.append(
            "Validated / responses · "
            + ", ".join(
                f"{key} {counts['valid']}/{counts['completed']}"
                + (
                    f" ({counts['validated_percent_of_completed']}%)"
                    if counts["completed"]
                    else ""
                )
                for key, counts in sorted(report["roles"].items())
            )
        )
    if report["failure_reasons"]:
        lines.append(
            "Leading failure reasons · "
            + ", ".join(
                f"{key.replace('_', ' ')} {count}"
                for key, count in report["failure_reasons"].items()
            )
        )
    return "\n".join(lines)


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
