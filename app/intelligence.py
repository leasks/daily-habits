"""Owner-only routing diagnostics. Do not store user content in metrics."""

from datetime import timedelta

from . import ai, memory


def mode(c, cfg):
    return memory.pref(c, "ai", cfg.ai_processing_mode)


def settings(c, cfg, day):
    from . import acknowledgements

    active = mode(c, cfg)
    enabled = bool(cfg.openai_api_key and cfg.daily_budget)
    return (
        f"{acknowledgements.status(c, cfg)}\nProductivity context · {cfg.productivity_context}\n"
        f"AI · {active.upper()} · responses {memory.mode(c, cfg, day).upper()}\n"
        f"Dispatcher · {cfg.cos_dispatch_mode} (AI First)\n"
        f"Chat {ai.model_for(cfg, 'chat')} · reasoning {ai.model_for(cfg, 'ask')}\n"
        f"Planning {cfg.planning_ai_enabled} ({cfg.planning_context_mode}) · independent council {cfg.council_ai_enabled}\n"
        f"Adviser AI {'permitted' if cfg.adviser_ai_enabled else 'off'} · board AI {'permitted' if cfg.board_ai_enabled else 'off'}\n"
        f"Question sharing · {cfg.adviser_question_context} · /pending\nContext · adviser {cfg.adviser_context_mode} · board {cfg.board_context_mode} · /profile review\n"
        f"Key and daily budget {'set' if enabled else 'missing'} · external voice {'enabled' if cfg.voice_enabled and enabled else 'off'}\n"
        f"Work aggregates {'permitted' if cfg.workday_ai_enabled else 'off'} · briefing AI {'permitted' if cfg.briefing_ai_enabled else 'off'} · opportunity {cfg.opportunity_ai_enabled} · explicit mail counts {cfg.email_ai_enabled} · mail content excluded"
        + (
            "\nLegacy · existing classification and optional coaching only."
            if active == "legacy"
            else ""
        )
    )


def mark(c, ref, now, route, reason, eligible=False):
    c.execute(
        """INSERT INTO reply_metrics(user_id,ref,stamp,route,reason,eligible)
    VALUES(aurora_uid(),%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
        (str(ref), now, route, reason, eligible),
    )


def explain(c):
    from .diagnostics import why

    r = c.execute("""SELECT * FROM reply_metrics WHERE route NOT IN ('control','review')
      AND ref NOT LIKE 'job:%%' ORDER BY stamp DESC,length(ref) DESC,ref DESC LIMIT 1""").fetchone()
    if not r:
        return "No eligible reply recorded yet."
    reason = {
        "unpriced": "Set verified input and output prices before adviser inference.",
        "insufficient": "The interpretation needs clarification."
        if r["route"] == "semantic"
        else "Insufficient information for this request.",
        "saved": "Existing meeting reopened without another charge.",
        "cache": "Validated result reused. No new call.",
        "permission": "Separate adviser or board permission is off.",
        "specialist": "Scoped local adviser review. No external processing.",
        "board": "Weekly decision review. No external processing.",
        "budget": "The spending limit blocked the request.",
        "local_mode": "Local processing is selected.",
        "work_private": "Workday text stays local. External analysis was not used.",
        "mail_private": "Correspondence stays local.",
        "private": "This input is restricted to local handling.",
        "simple": "A simple acknowledgement needed no reasoning.",
        "legacy": "Day 3 routing applies until you select /ai smart or /ai first.",
        "disabled": "Check the API key and daily budget.",
        "timeout": "The model timed out.",
        "invalid_output": "The answer failed validation.",
        "provider_error": "The model was unavailable.",
        "database_error": "A database operation failed. Check recent records before retrying.",
        "execution_error": "Processing failed after retries. Check the recent record or use /feedback.",
        "duplicate": "A previous attempt was already reserved.",
        "deterministic": "A local calculation, correction or confirmation was needed.",
        "generated": "The model supplied a validated reply.",
        "pending": "Awaiting processing.",
        "coaching": "Explicit coaching was requested.",
        "selection": "The model selected a local response.",
    }.get(r["reason"], "Local handling.")
    turn = c.execute(
        "SELECT subject FROM conversation_turns WHERE ref=%s", (r["ref"],)
    ).fetchone()
    subject = turn["subject"] if turn else {}
    detail = ""
    failure = subject.get("execution")
    recovery = {
        "authorisation required": "Permission was not verified. Confirm the intended action separately.",
        "missing capability": "Check enabled advisers in /ai or flag this with /feedback.",
        "validation failed": "The proposed operation failed verification. Choose a current item or use /log.",
        "privacy block": "Review sharing in /privacy or use local capture.",
    }.get(failure)
    if subject.get("idea_draft"):
        recovery = "Choose the missing project from the draft or confirm its destination. The idea is pending."
    if recovery:
        detail += "\n" + recovery
    if r["reason"] == "permission":
        detail += " Review /privacy and /profile."
    if r["reason"] == "invalid_output":
        detail += " Try one action at a time or use /feedback."
    recent = c.execute(
        "SELECT result FROM proactive_runs WHERE slot<0 ORDER BY stamp DESC LIMIT 1"
    ).fetchone()
    if recent and recent["result"] in ("unavailable", "budget", "withheld"):
        detail += (
            "\nLast optional check-in skipped · " + recent["result"] + ". Review /ai."
        )
    if subject.get("dispatcher"):
        detail += f"\nDispatcher · tools\nSelected · {', '.join(subject['selected_tools']) or 'none'}\nExecution · {subject['execution']}\nAuthority · {subject.get('authority', 'owner policy')}\nRepair · {subject['repair']}"
        detail += f"\nReference · {subject.get('resolution', 'local')} · receipt {subject.get('receipt', 'local')} · delivery {'sent' if r['delivered'] else 'pending'}"
    if subject.get("objective_event") or subject.get("analysed"):
        detail += f"\nObjectives · {subject.get('objective_type', 'local')} · {subject.get('objective_event', 'checked')} · activities {subject.get('analysed', 0)} · matches {subject.get('matches', 0)} · measured {subject.get('measured', 0)}"
    if note := why(c, r, subject):
        detail += "\n" + note
    if subject.get("brief"):
        detail += (
            f"\nApproved wording available · {bool(subject.get('personal_context'))}"
        )
        detail += f"\nDiary checked locally · synthesis {bool(subject.get('synthesis'))} · {r['route']}"
    if subject.get("day_offer"):
        detail += (
            "\nDaily plan · "
            + subject.get("resolved_day", "proposed")
            + " · "
            + subject["plan_day"]
        )
    if subject.get("calls"):
        for call in c.execute(
            "SELECT role,model,validated,failure FROM ai_usage WHERE split_part(ref,'/',1)=ANY(%s) ORDER BY created_at",
            (subject["calls"],),
        ):
            detail += f"\n{call['role']} · {call['model']} · {call['failure'] or ('validated' if call['validated'] else 'pending')}"
    if subject.get("contributors"):
        detail += "\nContributors · " + ", ".join(subject["contributors"])
    if subject.get("idea_review"):
        scope = subject.get("analysis_scope", {})
        stamp = scope.get("stamp", "")
        usage = c.execute(
            "SELECT count(*) n,sum(coalesce(estimated_usd,reserved_usd)) cost FROM ai_usage WHERE split_part(ref,'/',1)=ANY(%s)",
            (["adviser:" + stamp, "adviser:" + stamp + ":repair"],),
        ).fetchone()
        detail += (
            f"\nIdea · {subject['idea_review']} · adviser attempts {usage['n']} · USD {usage['cost'] or 0} estimated or held · "
            + (
                "screened idea, additions, project name and question"
                if stamp
                else "local only"
            )
        )
    if subject.get("analysis_scope"):
        detail += "\nQuestion shared · " + str(
            bool(subject["analysis_scope"].get("question"))
        )
    if subject.get("ack"):
        detail += "\nAcknowledgement · " + subject["ack"]
    if subject.get("signals"):
        detail += "\nRecorded signals · " + ", ".join(subject["signals"])
    if subject.get("semantic_intent"):
        usage = c.execute(
            "SELECT count(*) n,count(*) FILTER(WHERE validated) valid,sum(coalesce(estimated_usd,reserved_usd)) cost FROM ai_usage WHERE split_part(ref,'/',1)=%s",
            ("semantic:" + r["ref"],),
        ).fetchone()
        detail += f"\nAI First · {subject['semantic_intent']} · classification calls {usage['n']} · validated {usage['valid']} · USD {usage['cost'] or 0} estimated or held"
        if subject.get("unresolved"):
            detail += " · pending /pending"
        for row in c.execute(
            """SELECT id,category,domains,participation,minutes,confidence,mapping_source,opportunity,timing_precision FROM activities WHERE id=ANY(%s) AND NOT cancelled ORDER BY id""",
            (subject.get("ids", []),),
        ):
            detail += f"\n#{row['id']} · {row['category']} · {', '.join(row['domains']) or 'no additional domains'} · participation {row['participation'] or 'unspecified'} · {row['minutes'] or 'unknown'} min · {row['timing_precision']} · {row['confidence']} · source {row['mapping_source']} · opportunity {row['opportunity'] or 'unspecified'}"
    for op in subject.get("operations", []):
        detail += f"\n{op['kind']} · {op['outcome']} · {op['record'] or 'no record'}"
    if subject.get("calendar_refs"):
        detail += "\nDiary records · " + ", ".join(map(str, subject["calendar_refs"]))
    evidence = ", ".join(f"{n} {kind}" for kind, n in r["evidence"].items())
    return (
        f"{r['route']} · {r['reason']} · {reason}"
        + (f"\nEvidence used · {evidence}." if evidence else "")
        + ("\nLocal fallback." if r["fallback"] else "")
        + detail
        + (
            " Delivered. Message delivery only."
            if r["delivered"]
            else " Delivery unconfirmed."
        )
    )


def initiative(c, span):
    runs = c.execute(
        """SELECT count(*) checks,count(*) FILTER(WHERE delivered IS NOT NULL) sent,
        count(*) FILTER(WHERE result NOT IN ('idle','queued')) suppressed
        FROM proactive_runs WHERE stamp>=%s AND stamp<%s""",
        span,
    ).fetchone()
    rows = c.execute(
        """SELECT count(*) FILTER(WHERE created_at>=%s AND created_at<%s) created,
        count(*) FILTER(WHERE updated_at>=%s AND updated_at<%s AND feedback IS NOT NULL) feedback FROM attention""",
        span + span,
    ).fetchone()
    usage = c.execute(
        """SELECT count(*) calls,coalesce(sum(coalesce(estimated_usd,reserved_usd)),0) cost
        FROM ai_usage WHERE role='proactive' AND created_at>=%s AND created_at<%s""",
        span,
    ).fetchone()
    metrics = c.execute(
        """SELECT count(*) FILTER(WHERE reason IN ('work_private','private','mail_private')) restricted,
        count(*) FILTER(WHERE route='proactive' AND reply_metrics.fallback) fallback,
        coalesce(sum((subject->>'retrieved')::int),0) context_count FROM reply_metrics LEFT JOIN conversation_turns USING(user_id,ref)
        WHERE stamp>=%s AND stamp<%s""",
        span,
    ).fetchone()
    return (
        f"Proactive · {runs['checks']} checks · {rows['created']} items created · {runs['sent']} extra delivered · {runs['suppressed']} checks suppressed · {rows['feedback']} items with feedback\n"
        f"Proactive AI · {usage['calls']} calls · USD {usage['cost']} estimated or held · {metrics['fallback']} fallbacks\n"
        f"All routes · {metrics['restricted']} privacy exclusions · {metrics['context_count']} context entries in retained turns"
    )


def report(c, cfg, now, period="today"):
    day = now.astimezone(cfg.zone).date()
    first = {
        "today": day,
        "week": day - timedelta(days=day.weekday()),
        "month": day.replace(day=1),
    }.get(period)
    if not first:
        return "Try /intelligence today, week or month."
    from .review import bounds

    span = (bounds(first, cfg.zone), bounds(day + timedelta(days=1), cfg.zone))
    r = c.execute(
        """SELECT count(*) FILTER(WHERE ref NOT LIKE 'job:%%') received,
     count(*) FILTER(WHERE eligible AND route NOT IN ('review','proactive')) eligible,
     count(*) FILTER(WHERE generated) generated,
     count(*) FILTER(WHERE generated AND delivered IS NOT NULL) sent,
     count(*) FILTER(WHERE NOT generated AND delivered IS NOT NULL) local,
     count(*) FILTER(WHERE fallback AND delivered IS NOT NULL) fallbacks,
     count(*) FILTER(WHERE reason='budget') rejected,round(avg(latency_ms)) latency
     FROM reply_metrics WHERE stamp>=%s AND stamp<%s""",
        span,
    ).fetchone()
    u = c.execute(
        """SELECT count(*) attempts,count(*) FILTER(WHERE provider_completed) completed,
     count(*) FILTER(WHERE validated) validated,count(*) FILTER(WHERE failure IS NOT NULL) failures,
     coalesce(sum(input_tokens),0) incoming,coalesce(sum(output_tokens),0) outgoing,sum(cached_tokens) cached,
     coalesce(sum(reserved_usd) FILTER(WHERE estimated_usd IS NULL),0) reserved, sum(estimated_usd) estimate,
     count(*) FILTER(WHERE estimated_usd IS NULL) unknown
     FROM ai_usage WHERE created_at>=%s AND created_at<%s""",
        span,
    ).fetchone()
    roles = {
        a["role"]: a["n"]
        for a in c.execute(
            "SELECT role,count(*) n FROM ai_usage WHERE created_at>=%s AND created_at<%s GROUP BY role",
            span,
        )
    }
    reasons = {
        row["reason"]: row["n"]
        for row in c.execute(
            "SELECT reason,count(*) n FROM reply_metrics WHERE stamp>=%s AND stamp<%s GROUP BY reason",
            span,
        )
    }
    last = c.execute(
        "SELECT role,created_at FROM ai_usage WHERE provider_completed AND created_at<%s ORDER BY created_at DESC LIMIT 1",
        (span[1],),
    ).fetchone()
    waiting = c.execute("""SELECT (SELECT count(*) FROM interpretation_queue)+
         (SELECT count(*) FROM conversation_turns WHERE subject @> '{"coach":true}') n""").fetchone()[
        "n"
    ]
    unresolved = c.execute(
        "SELECT count(*) n FROM conversation_turns WHERE subject ? 'unresolved'"
    ).fetchone()["n"]
    semantic = c.execute(
        """SELECT count(*) FILTER(WHERE validated) valid,
        count(*) FILTER(WHERE failure='invalid_output') invalid
        FROM ai_usage WHERE role='semantic' AND created_at>=%s AND created_at<%s""",
        span,
    ).fetchone()
    turns = c.execute(
        """SELECT count(*) FILTER(WHERE subject ? 'semantic_intent') interpreted,
        count(*) FILTER(WHERE subject @> '{"restricted":true}') restricted,
        count(*) FILTER(WHERE message LIKE '/interpret %% retry') retries,
        count(*) FILTER(WHERE message LIKE '/interpret %% local' OR subject ? 'manual_local') manual
        FROM conversation_turns WHERE occurred>=%s AND occurred<%s""",
        span,
    ).fetchone()
    mapping = {
        row["mapping_source"]: row["n"]
        for row in c.execute(
            """SELECT mapping_source,count(*) n FROM activities WHERE day BETWEEN %s AND %s AND source_type IN ('text','voice') AND NOT cancelled GROUP BY mapping_source""",
            (first, day),
        )
    }
    total = sum(mapping.values())
    breakdown = " · ".join(
        f"{key} {mapping.get(key, 0)}/{total}"
        for key in ("ai", "owner", "local", "historical")
    )
    repairs = c.execute(
        "SELECT count(*) n FROM ai_usage WHERE ref LIKE 'adviser:%%:repair/%%' AND created_at>=%s AND created_at<%s",
        span,
    ).fetchone()["n"]
    costs = ai.spending(c, as_of=now)
    monthly = (
        max(0, cfg.monthly_budget - costs["month"])
        if cfg.monthly_budget
        else "uncapped"
    )
    return "\n".join(
        [
            settings(c, cfg, day),
            initiative(c, span),
            f"Local specialist reviews {reasons.get('specialist', 0)} · board {reasons.get('board', 0)} · USD 0",
            "Latest completed · "
            + (
                last["role"]
                + last["created_at"].astimezone(cfg.zone).strftime(" · %d %b %H:%M")
                if last
                else "unknown"
            ),
            "Routing · "
            + " · ".join(
                f"{k} {reasons[k]}"
                for k in (
                    "deterministic",
                    "simple",
                    "local_mode",
                    "legacy",
                    "private",
                    "mail_private",
                    "work_private",
                    "cache",
                )
                if k in reasons
            ),
            f"{period} · {r['received']} messages · {r['eligible']} eligible",
            f"Adviser repair attempts {repairs}",
            f"Classification requests {roles.get('semantic', 0)} · validated {semantic['valid']} · invalid {semantic['invalid']}",
            f"Retained AI First turns {turns['interpreted']} · private {turns['restricted']} · retry commands {turns['retries']} · local selections {turns['manual']}",
            f"Text/voice rows by activity day · {breakdown} · unresolved turns (all) {unresolved}",
            f"Invalid outputs {reasons.get('invalid_output', 0)} · API errors {reasons.get('provider_error', 0)} · timeouts {reasons.get('timeout', 0)}",
            f"Generated {r['generated']} · delivered AI {r['sent']} · local {r['local']} incl. {r['fallbacks']} fallbacks",
            f"Attempted {u['attempts']} · completed {u['completed']} · validated {u['validated']} · failures {u['failures']} · budget blocks {r['rejected']}",
            " · ".join(
                f"{k} {roles.get(k, 0)}"
                for k in (
                    "semantic",
                    "chair",
                    "planning",
                    "chat",
                    "ask",
                    "coach",
                    "review",
                    "work",
                    "voice",
                    "advice",
                    "adviser",
                    "board",
                    "opportunity",
                    "email",
                )
            ),
            f"Background classifications {roles.get('note', 0)} · pending {waiting} · mean reply {r['latency'] or 0} ms",
            f"Tokens in {u['incoming']} · out {u['outgoing']} · cached {u['cached'] if u['cached'] is not None else 'unknown'}",
            f"USD reserved {u['reserved']} · estimated {u['estimate'] if u['estimate'] is not None else 'unknown'} · {u['unknown']} unpriced",
            f"Remaining USD (UTC) · daily {max(0, cfg.daily_budget - costs['today'])} · month {monthly}",
        ]
    )


def command(c, cfg, now, s):
    from .activities import remember

    cmd, _, arg = s.partition(" ")
    if cmd == "/ai":
        if arg:
            value = {"first": "ai_first", "local": "local", "smart": "smart"}.get(arg)
            if not value:
                return "Use /ai local, /ai smart or /ai first."
            remember(c, ":ai", value)
            c.execute("UPDATE reply_metrics SET reusable=false WHERE reusable")
        return settings(c, cfg, now.astimezone(cfg.zone).date())
    if cmd == "/why":
        return explain(c)
    if cmd == "/intelligence":
        return report(c, cfg, now, arg or "today")


def budget_query(text):
    # Free local controls remain reachable even with no provider or allowance.
    return text.strip().casefold().rstrip("?.!") in {
        "/budget",
        "how much have i spent on ai today",
        "why are my ai requests being blocked",
        "how much of my budget is reserved",
        "which part of aurora is consuming the most ai budget",
        "ai budget",
        "show my ai budget",
        "how much has ai cost today",
    }
