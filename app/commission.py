"""Private commissioning. Only a consumed, delivered button can call approve."""

import re

from . import builder_policy as policy
from . import buttons
from . import engineering as jobs

HELP = "Send /commission project TYPE objective. Example · /commission planner INVESTIGATION Compare ways to collect availability. Only include information approved for Codex. /builder projects"
FILTERS = {
    "waiting": ["draft", "deferred"],
    "scheduled": ["scheduled"],
    "running": ["running"],
    "completed": ["review", "accepted", "adopted", "rejected"],
    "failed": ["failed", "expired", "cancelled"],
}
QUESTIONS = {
    "what's waiting for my approval": "waiting",
    "show me what is waiting for approval": "waiting",
    "which assignments failed": "failed",
    "what's running now": "running",
    "show me the results": "completed",
    "what did codex do last night": "overnight",
    "what did codex complete last night": "overnight",
    "how much engineering time have i commissioned this month": "usage",
    "pause overnight development": "pause",
    "resume overnight development": "resume",
    "schedule that for tonight": "tonight",
    "have codex work on this overnight": "tonight",
    "show me what information codex will receive": "view",
    "cancel that assignment": "cancel",
    "ask codex to revise the previous implementation": "revise",
}
DRAFTS = {
    "get codex to investigate this": "INVESTIGATION",
    "let's get codex to investigate this": "INVESTIGATION",
    "build me a prototype": "PROTOTYPE",
    "can you prepare an engineering assignment": "FEATURE",
    "prepare an implementation proposal": "TECHNICAL_DESIGN",
    "investigate that idea": "INVESTIGATION",
}


def show(c, cfg, now, state, row, when=None):
    if not row:
        return "Select an assignment in /assignments."
    i = row["id"]
    state["job"] = i
    b = row["brief"]
    status = row["status"]
    lines = [f"#{i} v{row['revision']} · {status} · {b['project']}"]
    if row["topic"]:
        lines.append("Linked opportunity · " + row["topic"])
    if row["due_at"]:
        lines.append(f"Start from {row['due_at'].astimezone(jobs.ZONE):%d %b %H:%M %Z}")
    if row["result"]:
        r = row["result"]
        lines.append(
            f"{r['status']} · tests {r.get('tests', 'unknown')} · {len(r.get('files', []))} changed. Review private report on server."
        )
        if r.get("files"):
            buttons.add(
                state, ("Changed files", "eng files"), ("Test results", "eng tests")
            )
    if status in ("draft", "deferred"):
        lines.extend(
            [
                "Approved brief",
                policy.payload(b),
                "Only listed source files, including their contents, may be shared. Review sensitive changes separately.",
                policy.BILLING.get(
                    b.get("auth_mode"), "Legacy approval invalid. Revise first."
                ),
                "Launch · " + b.get("launch", "unavailable"),
            ]
        )
        if when:
            due, end = jobs.window(cfg, now, when)
            state["offer"] = [
                due.isoformat(),
                end.isoformat(),
                jobs.token(row, cfg, due, end),
            ]
            lines.append(
                f"Start once between {due.astimezone(jobs.ZONE):%d %b %H:%M %Z} and {end.astimezone(jobs.ZONE):%d %b %H:%M %Z}. Up to {b['minutes']} min. No publication."
            )
            buttons.add(state, ("Approve once", "eng approve"))
        else:
            buttons.add(
                state,
                ("Run once", "eng once"),
                ("Schedule tonight", "eng tonight"),
                ("Choose date", "eng date"),
            )
        buttons.add(state, ("Edit brief", "eng revise"), ("Defer", "eng defer"))
    elif status == "review":
        buttons.add(
            state, ("Accept result", "eng accept"), ("Reject result", "eng reject")
        )
    elif status == "accepted":
        buttons.add(
            state,
            ("Adopt & measure", "eng adopt"),
            ("Prepare publication", "eng publish"),
        )
    if status in ("draft", "deferred", "scheduled", "running"):
        buttons.add(state, ("Cancel assignment", "eng cancel"))
    if status not in ("running", "draft", "deferred", "superseded"):
        buttons.add(state, ("Request revision", "eng revise"))
    return "\n".join(lines)


def listing(c, state, key):
    statuses = FILTERS.get(key)
    rows = c.execute(
        """SELECT id,revision,status,brief FROM engineering_jobs WHERE (%s::text[] IS NULL OR status=ANY(%s)) ORDER BY id DESC LIMIT 12""",
        (statuses, statuses),
    ).fetchall()
    for r in rows:
        buttons.add(state, (f"View #{r['id']}", f"eng view {r['id']}"))
    return (
        "\n".join(
            f"#{r['id']} v{r['revision']} {r['brief']['project']} · {r['status']} · {r['brief']['objective'][:60]}"
            for r in rows
        )
        or "No matching assignments."
    )


def business_case(c, state, topic, inputs=""):
    """Local assumptions stay separate from the execution packet."""
    from psycopg.types.json import Jsonb

    row = c.execute(
        "SELECT * FROM automation_opportunities WHERE topic=%s FOR UPDATE", (topic,)
    ).fetchone()
    if not row or row["details"].get("action") == "PROTECT":
        return "Choose a current opportunity."
    d = row["details"]
    state["opportunity"] = topic
    facts = row["investigation"]
    if inputs:
        parts = [v.strip() for v in inputs.split("|")]
        if (
            len(parts) != 5
            or not all(0 < len(x) <= 200 for x in parts)
            or not all(re.fullmatch(r"\d{1,6}", v) for v in parts[:2])
        ):
            return "Use /builder case topic | buildMinutes | upkeepMinutesPerWeek | current process | alternative | expected benefit"
        facts.update(
            zip(
                ("build", "maintenance", "process", "alternative", "benefit"),
                parts,
                strict=True,
            )
        )
        c.execute(
            "UPDATE automation_opportunities SET investigation=%s,updated_at=now() WHERE topic=%s",
            (Jsonb(facts), topic),
        )
    job = c.execute(
        "SELECT id,status,brief FROM engineering_jobs WHERE topic=%s ORDER BY id DESC LIMIT 1",
        (topic,),
    ).fetchone()
    lines = [
        f"{d.get('action', 'Review')} · {topic} · {row['status']}",
        f"Process · {facts.get('process', 'unconfirmed')}",
        f"Proposal · {d.get('next', 'investigate')}",
        f"Alternative · {facts.get('alternative', 'retain current process')}",
        f"Expected benefit · {facts.get('benefit', 'unconfirmed')}",
        f"Risk · {d.get('risk', 'check permissions')} · confidence {d.get('confidence', 'unknown')}",
    ]
    if job:
        lines.append(
            f"Assignment #{job['id']} · {job['brief']['project']} · {job['status']}"
        )
    if "build" in facts and d.get("weekly"):
        net = d["weekly"] - int(facts["maintenance"])
        weeks = (
            f"{int(facts['build']) / net:.1f} weeks"
            if net > 0
            else "no positive return"
        )
        lines.append(
            f"Estimated {d['weekly']} min/week less {facts['maintenance']} upkeep. Build {facts['build']} min. Time payback · {weeks}. Financial cost unknown."
        )
    else:
        lines.append("Effort, financial cost and payback unknown.")
    lines.append(
        f"/builder case {topic} | buildMinutes | upkeepMinutesPerWeek | current process | alternative | expected benefit"
    )
    buttons.add(
        state,
        ("Investigate", "eng propose " + topic),
        ("Prepare brief", "eng design " + topic),
    )
    return "\n".join(lines)


def opportunities(c, state):
    lines = []
    for r in c.execute("""SELECT topic,details,status,investigation FROM automation_opportunities
      WHERE status NOT IN ('DISMISSED','DEFERRED','VERIFIED')
      ORDER BY (details->>'weekly')::numeric DESC NULLS LAST,topic LIMIT 6"""):
        d = r["details"]
        if d.get("action") == "PROTECT":
            continue
        key = r["topic"]
        lines.append(
            f"{d.get('action', 'Investigate')} · {key} · {r['status']} · {d.get('minutes') or 'unknown'} min recorded · estimated {d.get('weekly') or 'unknown'} min/week · {d.get('next', 'Investigate')} · evidence {d.get('evidence', [])[:6]}"
        )
        buttons.add(
            state,
            ("Prepare · " + key, "eng propose " + key),
            ("Review · " + key, "eng case " + key),
        )
    return (
        ("\n".join(lines) or "No current opportunity. Try /automate.")
        + "\n25% trial scenario where measured. Effort, cost and payback unknown until supplied."
    )


def compose(c, state, kind, topic=None):
    state.update(commission_type=kind, commission_topic=topic)
    if topic:
        c.execute(
            "UPDATE automation_opportunities SET status='INVESTIGATING' WHERE topic=%s AND status='IDENTIFIED'",
            (topic,),
        )
    return f"{kind} only. Send the project key, then the objective and constraints. No observations will be copied. Say stop to cancel."


def action(c, cfg, now, old, state, value, *, button=False):
    from .activities import remember

    op, _, arg = value.partition(" ")
    if op == "case":
        topic, _, inputs = arg.partition("|")
        return business_case(c, state, topic.strip(), inputs)
    if op == "design" and button:
        return compose(c, state, "TECHNICAL_DESIGN", arg)
    if op == "projects":
        return (
            "\n".join(
                f"{k} · {p['name']} · {p['repo']}@{p['base'][:10]} · {', '.join(p['types'])}"
                for k, p in policy.registry().items()
                if k == p["key"]
            )
            or "No enabled project. Registration is local to the server."
        )
    if op == "opportunities":
        return opportunities(c, state)
    if op == "propose" and button:
        return compose(c, state, "INVESTIGATION", arg)
    if op == "overnight":
        return jobs.overnight(c, now) or "No overnight results recorded."
    if op == "usage":
        return jobs.usage(c, now)
    if op == "new":
        return HELP
    if op in FILTERS or op == "list":
        return listing(c, state, op)
    if op in ("pause", "resume", "stop"):
        remember(c, ":builder_pause", "no" if op == "resume" else "yes")
        if op == "stop":
            c.execute(
                """UPDATE engineering_jobs SET status='cancelled',finished=%s,result='{"status":"emergency stop"}' WHERE status IN ('running','scheduled')""",
                (now,),
            )
        return {
            "pause": "New starts paused.",
            "resume": "Pause lifted. Server and holiday restrictions still apply.",
            "stop": "Paused. Scheduled approvals revoked and running cancellation requested.",
        }[op]
    if not op or op in ("health", "settings"):
        buttons.add(
            state,
            *[
                (k.title(), "eng " + k)
                for k in (
                    "new",
                    "projects",
                    "opportunities",
                    *FILTERS,
                    "usage",
                    "pause",
                    "resume",
                )
            ],
        )
        pending = c.execute(
            "SELECT count(*) AS n FROM engineering_jobs WHERE status='scheduled'"
        ).fetchone()["n"]
        last = c.execute(
            "SELECT brief->>'auth_mode' AS mode,result->>'status' AS outcome FROM engineering_jobs WHERE finished IS NOT NULL AND started IS NOT NULL ORDER BY finished DESC LIMIT 1"
        ).fetchone()
        outcome = (
            f"Last attempt · {last['mode'] or 'legacy API'} · {last['outcome']}."
            if last
            else "No finished attempts."
        )
        return f"{outcome} Configured · {policy.BILLING[cfg.builder_auth_mode]} {jobs.launch(cfg)} · {pending} pending · login and live access unverified here. Engineering · execution {'enabled' if jobs.enabled(cfg) else 'disabled'} · {'paused' if jobs.paused(c, now) else 'no pause'} · {cfg.builder_window_start:%H:%M}–{cfg.builder_window_end:%H:%M} London · {cfg.builder_max_jobs_per_night}/night · {cfg.builder_monthly_jobs}/month. Use builder-doctor on Ubuntu. /builder stop revokes all pending runs."
    if op == "schedule":
        arg, _, when = arg.partition(" ")
    else:
        when = op
    ident = (
        int(arg)
        if re.fullmatch(r"\d{1,18}", arg)
        else old.get("job")
        if not arg
        else None
    )
    row = c.execute(
        "SELECT * FROM engineering_jobs WHERE id=%s FOR UPDATE", (ident,)
    ).fetchone()
    if not row:
        return "Choose a job from /assignments."
    state["job"] = ident
    status = row["status"]
    if op == "approve" and button and "offer" in old:
        return jobs.approve(c, cfg, now, row, old["offer"])
    if op == "date":
        return f"Send /builder schedule {ident} DD/MM/YYYY for the London window starting on that date."
    if op in ("view", "once", "tonight", "schedule"):
        return show(c, cfg, now, state, row, None if op == "view" else when)
    if op == "cancel" and status in ("draft", "deferred", "scheduled", "running"):
        c.execute(
            """UPDATE engineering_jobs SET status='cancelled',finished=%s,result='{"status":"cancelled"}' WHERE id=%s""",
            (now, ident),
        )
        return "Cancelled. A running process may take a few seconds to stop."
    if op == "defer" and status in ("draft", "deferred"):
        c.execute("UPDATE engineering_jobs SET status='deferred' WHERE id=%s", (ident,))
        c.execute(
            "UPDATE conversation_turns SET subject=subject-'ui'-'offer' WHERE subject->>'job'=%s AND subject ? 'offer'",
            (str(ident),),
        )
        return "Deferred."
    if op == "revise" and status != "running":
        state["editing"] = ident
        return "Send the full replacement objective and constraints. A fresh checkout and new approval are required. Send stop to cancel."
    if op == "adopt" and button:
        return jobs.adopt(c, row, now)
    if op == "publish" and status == "accepted":
        return "Inspect the local patch and follow docs/BUILDER_OPERATIONS.md. Publication requires separate manual approval. Nothing pushed."
    if op in ("files", "tests") and row["result"]:
        return str(row["result"].get(op, "unknown"))[:1500]
    if op in ("accept", "reject") and status == "review" and button:
        c.execute(
            "UPDATE engineering_jobs SET status=%s WHERE id=%s", (op + "ed", ident)
        )
        return show(c, cfg, now, state, {**row, "status": op + "ed"})
    return jobs.STALE


def respond(c, cfg, now, text, s, old, state):
    try:
        cmd, _, arg = text.partition(" ")
        if cmd.lower() in ("/builder", "/assignments"):
            return action(
                c,
                cfg,
                now,
                old,
                state,
                arg.lower() or ("list" if cmd.lower() == "/assignments" else ""),
            )
        if s in (
            "what would it cost to build",
            "how long would it take to pay back",
        ) and old.get("opportunity"):
            return business_case(c, state, old["opportunity"])
        if s in QUESTIONS:
            return action(c, cfg, now, old, state, QUESTIONS[s])
        if s in (
            "which opportunity would save me the most time",
            "what would it cost to build",
            "how long would it take to pay back",
        ):
            return opportunities(c, state)
        if s == "i waste too much time coordinating football availability":
            state["planner_offer"] = True
            return "Would you like an investigation brief for football availability? Nothing will run."
        if old.get("planner_offer") and s == "yes":
            options = [
                p
                for key, p in policy.registry().items()
                if key == p["key"]
                and p["name"].lower() == "football team planner"
                and "INVESTIGATION" in p["types"]
            ]
            if len(options) == 1:
                state["planner"] = options[0]["key"]
                return "Compare collection, outstanding replies and a squad summary. Should reminders be drafts only?"
            return compose(c, state, "INVESTIGATION")
        if old.get("planner") and s in (
            "yes",
            "just prepare reminders for my approval",
        ):
            return show(
                c,
                cfg,
                now,
                state,
                jobs.draft(
                    c,
                    cfg,
                    now,
                    old["planner"],
                    "INVESTIGATION",
                    "Investigate availability collection, outstanding replies and a squad summary. Draft reminders for owner approval only. Do not send anything.",
                ),
            )
        if s in DRAFTS:
            return compose(c, state, DRAFTS[s], old.get("opportunity"))
        if s.startswith(("ask codex to improve ", "investigate why aurora ")):
            return compose(c, state, "INVESTIGATION")
        if cmd.lower() == "/commission":
            if not arg:
                return HELP
            project, kind, objective = arg.split(" ", 2)
            row = jobs.draft(
                c,
                cfg,
                now,
                project.lower(),
                kind.upper(),
                objective,
                old.get("commission_topic"),
            )
        elif text.startswith("/") or not (
            old.get("editing") or old.get("commission_type")
        ):
            return
        elif s in ("stop", "cancel"):
            return "Draft cancelled."
        elif old.get("editing"):
            parent = c.execute(
                "SELECT * FROM engineering_jobs WHERE id=%s FOR UPDATE",
                (old["editing"],),
            ).fetchone()
            b = parent["brief"]
            row = jobs.draft(
                c, cfg, now, b["project"], b["type"], text, parent["topic"], parent
            )
        else:
            project, objective = text.split(" ", 1)
            row = jobs.draft(
                c,
                cfg,
                now,
                project.lower(),
                old["commission_type"],
                objective,
                old.get("commission_topic"),
            )
        return show(c, cfg, now, state, row)
    except (ValueError, OverflowError):
        return (
            "Check project, type, private information and date (within 14 days). "
            + HELP
        )
