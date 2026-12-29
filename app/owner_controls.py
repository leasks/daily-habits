"""Exact recovery controls. The worker owns the transaction and advisory lock."""

import re
from datetime import UTC, datetime, timedelta

from . import buttons, parsing, reconcile, timing

ALIASES = {
    "what's running": "/timer",
    "what timer is running": "/timer",
    "do i have a timer running": "/timer",
    "stop my timer": "/stop",
    "finish my current activity": "/stop",
    "cancel my timer": "/canceltimer",
    "discard the running timer": "/canceltimer",
    "i started that by mistake": "/timer",
    "show me the goals i've achieved": "/achievements",
}


def alias(text):
    return ALIASES.get(text.casefold().replace("’", "'").strip(" .?!"))


def timers(c, cfg, now, state, action="", ident=None, arg=""):
    from . import activities, quantity

    rows = c.execute(
        "SELECT * FROM activities WHERE kind='running' AND NOT cancelled AND source_type IN ('text','voice') ORDER BY id FOR UPDATE"
    ).fetchall()
    if not rows:
        return "No active timer."
    if ident:
        rows = [r for r in rows if r["id"] == int(ident)]
        if not rows:
            return "Timer changed. Check /timer."
    if len(rows) != 1 or not action:
        lines = []
        for r in rows[:8]:
            start = r["start_at"]
            duration = int((now - start).total_seconds() // 60) if start else -1
            when = (
                start.astimezone(cfg.zone).strftime("%d %b %Y %H:%M %Z")
                if start
                else "missing start"
            )
            age = f"{duration} min" if duration >= 0 else "inconsistent"
            warning = (
                " · check duration"
                if duration > 720 or r["end_at"] or r["minutes"] is not None
                else ""
            )
            lines.append(f"#{r['id']} {r['title'][:120]} · {when} · {age}{warning}")
            buttons.watch(c, state, r["id"])
            buttons.add(
                state,
                (f"Finish and log #{r['id']}", f"timer finish {r['id']}"),
                (f"Correct duration #{r['id']}", f"timer correct {r['id']}"),
                (f"Cancel without logging #{r['id']}", f"timer confirm {r['id']}"),
            )
        buttons.add(state, ("Keep running", "timer keep 0"))
        return (
            "\n".join(lines)
            + ("\nChoose one timer." if len(rows) > 1 else "")
            + "\n/stop 35 minutes or /stop at 14:30"
        )
    r = rows[0]
    if action == "confirm":
        buttons.watch(c, state, r["id"])
        buttons.add(
            state,
            ("Confirm discard", f"timer discard {r['id']}"),
            ("Keep running", "timer keep 0"),
        )
        return f"Discard timer #{r['id']} without logging any time?"
    if action == "correct":
        return f"Use /stop #{r['id']} 35 minutes with the actual duration."
    if r["source_type"] not in ("text", "voice"):
        return "Imported running record. Review the source before changing it."
    a = parsing.Activity.model_validate(r)
    if (
        action == "discard"
        and c.execute(
            "SELECT 1 FROM activities WHERE related_id=%s AND NOT cancelled", (a.id,)
        ).fetchone()
    ):
        return "Review linked activities in /timeline first."
    if action == "discard":
        activities.change(c, a, "cancel timer", cancelled=True)
        return "Cancelled the timer without recording any time."
    start = a.start_at
    bad = "Timer unchanged. Check /timer or supply the actual duration with /stop 35 minutes."
    if not start or start > now or a.end_at or a.minutes is not None:
        return bad
    end = now
    if arg:
        if re.fullmatch(r"at (?:[01]\d|2[0-3]):[0-5]\d", arg):
            local = start.astimezone(cfg.zone)
            clock = datetime.strptime(arg[3:], "%H:%M").time()
            wall = datetime.combine(
                local.date() + timedelta(days=int(clock < local.time())),
                clock,
                cfg.zone,
            )
            end = wall.astimezone(UTC)
            if wall.utcoffset() != wall.replace(fold=1).utcoffset():
                return bad
        else:
            try:
                ago = arg.endswith(" ago")
                minutes = quantity.quantity(arg.removesuffix(" ago"))
                if not 1 <= minutes <= 720:
                    return bad
                end = (
                    now - timedelta(minutes=minutes)
                    if ago
                    else start + timedelta(minutes=minutes)
                )
            except (ValueError, OverflowError):
                return bad
    if end > now or not timedelta(minutes=1) <= end - start <= timedelta(hours=12):
        return bad
    span = timing.interval(start, end, cfg.zone, "relative")
    if not reconcile.compatible(c, a.model_copy(update=span), cfg.zone):
        return "Review linked times in /timeline first."
    activities.change(c, a, "finish", kind="activity", status="CONFIRMED", **span)
    state.update(ids=[a.id], logged=True)
    buttons.watch(c, state, a.id)
    return f"Finished · {span['minutes']} minutes logged."


def goal(c, day, ident, revision, action, state):
    from .activities import remember

    row = c.execute(
        """SELECT * FROM knowledge WHERE id=%s AND kind='goal' AND confidence='confirmed'
        AND (expires IS NULL OR expires>=%s) FOR UPDATE""",
        (ident, day),
    ).fetchone()
    if not row or (revision is not None and revision != row["revision"]):
        return "Goal unavailable or changed. Check /goals."
    reopen = action == "reopened"
    if row["active"] == reopen or (reopen and not row["goal_outcome"]):
        return f"Goal already {row['goal_outcome'] or 'active'}. Nothing changed."
    result = c.execute(
        """UPDATE knowledge SET active=%s,goal_outcome=%s,revision=revision+1,shareable=false
        WHERE id=%s AND revision=%s AND kind='goal' RETURNING revision,active,goal_outcome""",
        (reopen, None if reopen else action, ident, row["revision"]),
    ).fetchone()
    if not result or result["active"] != reopen:
        return "Goal changed. Check /goals."
    state["goal_targets"] = [[int(ident), result["revision"]]]
    remember(c, f":goal_event.{ident}.{result['revision']}", f"{day} {action}")
    return f"Goal {action} · " + row["content"]


def achievements(c, day, days=7):
    return c.execute(
        """SELECT k.id,k.content,left(p.value,10) achieved FROM user_preferences p JOIN knowledge k
    ON split_part(p.key,'.',2)=k.id::text WHERE p.key LIKE ':goal_event.%%' AND k.kind='goal'
    AND p.value LIKE '%% achieved' AND left(p.value,10) BETWEEN %s AND %s ORDER BY p.value DESC LIMIT 20""",
        (str(day - timedelta(days=days - 1)), str(day)),
    ).fetchall()


def command(c, cfg, now, text, state, old):
    day = now.astimezone(cfg.zone).date()
    s = alias(text) or text.strip().lower()
    if s == "/timerdiagnostics":
        imported = c.execute(
            """SELECT count(*) n FROM activities WHERE kind='running' AND NOT cancelled AND source_type NOT IN ('text','voice')"""
        ).fetchone()["n"]
        return (
            timers(c, cfg, now, state)
            + f"\nImported running rows excluded from owner timers · {imported}. Review at source."
        )
    if s in ("/timer", "/timers"):
        return timers(c, cfg, now, state)
    if m := re.fullmatch(r"/(stop|canceltimer)(?: #(\d{1,18}))?(?: (.+))?", s):
        if m[1] == "canceltimer" and m[3]:
            return "Use /canceltimer or /timer."
        return timers(
            c,
            cfg,
            now,
            state,
            "confirm" if m[1] == "canceltimer" else "finish",
            m[2],
            m[3] or "",
        )
    if s == "/achievements":
        return (
            "\n".join(
                f"{r['achieved']} · {r['id']} · {r['content']}"
                for r in achievements(c, day, 3650)
            )
            or "No dated goal achievements recorded."
        )
    if m := re.fullmatch(
        r"/(completegoal|complete goal|complete|reopengoal|pausegoal|retiregoal) ([1-9]\d{0,17})",
        s,
    ):
        ident = int(m[2])
        if (
            m[1] == "complete"
            and c.execute(
                "SELECT 1 FROM activities WHERE id=%s AND NOT cancelled", (ident,)
            ).fetchone()
        ):
            g = c.execute(
                "SELECT revision FROM knowledge WHERE id=%s AND kind='goal' AND active",
                (ident,),
            ).fetchone()
            if g:
                buttons.add(
                    state, ("Complete goal", f"completegoal {ident} {g['revision']}")
                )
            return "Which record? Use /completegoal ID for a goal or /done ID for a commitment."
        return goal(
            c,
            day,
            ident,
            None,
            {
                "reopengoal": "reopened",
                "pausegoal": "paused",
                "retiregoal": "abandoned",
            }.get(m[1], "achieved"),
            state,
        )
    if m := re.fullmatch(r"/frictionidea (\d{1,18})", s):
        from . import friction, portfolio

        item = next(
            (
                r
                for r in friction.rows(c, day - timedelta(days=6), day)
                if r["id"] == int(m[1])
            ),
            None,
        )
        if not item or item["protected"]:
            return "Choose a recent unprotected item in /friction."
        project = portfolio.registered(c, item["project"])
        return portfolio.capture(
            c,
            f"friction:{item['id']}",
            "friction",
            f"Investigate ways to improve {item['topic']} · {item['day']}",
            state,
            project["id"] if project else None,
            activity=item["id"],
        )
    if s == "/friction" or s.startswith("/friction report "):
        from . import friction

        query = s.removeprefix("/friction report ") if s != "/friction" else "all"
        kind, _, period = query.partition(" ")
        return friction.query(c, day, kind, period, s)
