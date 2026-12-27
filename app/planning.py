"""Owner decisions bind to a dated, versioned proposal. Calendar access is read-only."""

import re
from datetime import date

from psycopg.types.json import Jsonb

from . import buttons, capacity, memory, promises
from .capacity import DAY


def get(c, day):
    return c.execute("SELECT * FROM daily_plans WHERE day=%s", (day,)).fetchone()


def outcome(title, **links):
    return {"title": title[:180], "status": "open", **links}


def proposed(c, day):
    existing = get(c, day)
    if existing:
        # Accepted outcomes are historical owner choices. Revalidate draft links.
        values = existing["outcomes"]
        if not existing["accepted"]:
            current = {
                r["id"]: r
                for r in promises.opened(c)
                if not r["waiting"] and not r["muted"]
            }
            facts = {
                r["id"]: r["content"][:180]
                for r in memory.facts(c, day, ["priority", "goal"])
            }
            values = [
                v
                for v in values
                if ("fact" not in v or facts.get(v["fact"]) == v["title"])
                and (
                    "promise" not in v
                    or (
                        (r := current.get(v["promise"]))
                        and v["due"] == str(r["due"])
                        and v["exact"] == str(r["due_at"])
                    )
                )
            ]
        return (
            values,
            existing["constraint_note"],
            existing["accepted"],
            existing["revision"],
        )
    values = [
        outcome(
            promises.title(r),
            promise=r["id"],
            due=str(r["due"]),
            exact=str(r["due_at"]),
        )
        for r in promises.opened(c)
        if r["due"]
        and (r["due"] <= day or (r["window_start"] and r["window_start"] <= day))
        and not r["waiting"]
        and not r["muted"]
    ]
    values.extend(
        outcome(f["content"], fact=f["id"])
        for f in memory.facts(c, day, ["priority", "goal"])
        if f["confidence"] == "confirmed"
    )
    prior = get(c, day - DAY)
    if prior and prior["accepted"]:
        values.extend(
            {**v, "status": "open"}
            for v in prior["outcomes"]
            if v["status"] in ("open", "partial") and not v.get("promise")
        )
    unique = {}
    for v in values:
        unique.setdefault(v["title"].casefold(), v)
    return list(unique.values())[:3], "", False, 0


def save(c, day, values, note, accepted):
    c.execute(
        """INSERT INTO daily_plans(user_id,day,outcomes,constraint_note,accepted)
    VALUES(aurora_uid(),%s,%s,%s,%s) ON CONFLICT(user_id,day) DO UPDATE SET outcomes=excluded.outcomes,
    constraint_note=excluded.constraint_note,accepted=excluded.accepted,revision=daily_plans.revision+1,updated_at=now()""",
        (day, Jsonb(values), note, accepted),
    )


def check(c, old, today):
    day = date.fromisoformat(old["plan_day"])
    if not today <= day <= today + DAY:
        return False
    values, _note, _accepted, rev = proposed(c, day)
    return old["plan_revision"] == rev and old["plan_values"] == values


def show(c, cfg, now, day, state, short=False):
    values, note, accepted, rev = proposed(c, day)
    state.update(plan_day=str(day), plan_revision=rev, plan_values=values)
    lines = [
        ("Accepted" if accepted else "Suggested")
        + " outcomes · "
        + day.strftime("%a %d %b")
    ]
    if not values:
        lines.append("What matters most? Try “My main priority today is …”")
    else:
        lines.extend(
            f"{i}. {v['title'][:80]}"
            + (f" · {v['status']}" if v["status"] != "open" else "")
            for i, v in enumerate(values, 1)
        )
        if not accepted:
            buttons.add(
                state,
                (
                    "Accept tomorrow's plan"
                    if day > now.astimezone(cfg.zone).date()
                    else "Accept plan",
                    "plan accept",
                ),
            )
        elif day == now.astimezone(cfg.zone).date():
            for i, v in enumerate(values, 1):
                if v["status"] in ("open", "partial"):
                    buttons.add(
                        state,
                        (f"Completed {i}", f"plan done {i}"),
                        (f"Carry forward {i}", f"plan move {i}"),
                    )
    if note:
        lines.append(note)
    if not short:
        from .chief import coverage

        lines.append(coverage(c, cfg, now, day, day))
        meetings = capacity.events(c, cfg, day)
        lines.extend(
            f"Scheduled · {'All day' if a.all_day else a.start_at.astimezone(cfg.zone).strftime('%H:%M')} {a.title[:60]}"
            for a in meetings[:3]
            if a.status == "PLANNED"
        )
        lines.extend(
            promises.label(r, cfg, now) for r in promises.opened(c) if r["due"] == day
        )
        if values and "Low energy" not in note:
            lines.append(
                capacity.suggestion(c, cfg, day, now, tonight="tonight" in note)
            )
        lines.append("Employer calendar unknown. Suggestions stay in Aurora.")
    buttons.add(
        state,
        ("Adjust priorities", "plan adjust"),
        ("Needs attention", "run attention"),
        ("Timeline", "run timeline"),
        (
            "More detail" if short else "Less detail",
            "plan full" if short else "plan short",
        ),
    )
    return "\n".join(lines)


def respond(c, cfg, now, text, s, old, state):
    today = now.astimezone(cfg.zone).date()
    tomorrow = today + DAY
    if s in (
        "/plan next week",
        "/plan weekend",
        "/plan this week",
        "/plan coming week",
    ):
        from . import chief

        return chief.agenda(c, cfg, now, *chief.window(s[6:], today), state)
    if s in ("/plan", "/plan today", "/plan tomorrow"):
        return show(c, cfg, now, tomorrow if "tomorrow" in s else today, state)
    priority = re.fullmatch(
        r"(?:my main priority|add (?:a )?priority)(?: (today|tomorrow))? (?:is )?(.{1,180})",
        s,
    )
    if s.startswith("my main priority this week"):
        return
    action = {
        "accept plan": "accept",
        "accept the plan": "accept",
        "accept tomorrow's priorities": "accept",
        "move that to tomorrow": "move 1",
        "carry forward": "move 1",
        "drop the second priority": "drop 2",
        "i finished the first one": "done 1",
        "i don't have the energy for that tonight": "low",
        "i only have an hour available tonight": "hour",
        "i've got a busy day and very little energy": "low",
    }.get(s, s.removeprefix("/plan ") if s.startswith("/plan ") else "")
    replace = re.fullmatch(r"replace (that|(?:priority )?[123]) with (.{1,180})", s)
    if replace:
        action = "replace " + ("1" if replace[1] == "that" else replace[1][-1])
    if not priority and not action:
        return
    if not priority and action not in ("hour", "low") and not old.get("plan_day"):
        return "Open /plan or /plan tomorrow first."
    if old.get("plan_day") and not priority and not check(c, old, today):
        return "The plan has changed. Reopen /plan."
    day = (
        (tomorrow if priority[1] == "tomorrow" else today)
        if priority
        else date.fromisoformat(old.get("plan_day", str(today)))
    )
    if s == "accept tomorrow's priorities" and day != tomorrow:
        return "Open /plan tomorrow first."
    values, note, accepted, _ = proposed(c, day)
    if priority:
        title = text.rstrip(" .!")[-len(priority[2]) :]
        new = outcome(title)
        if s.startswith("add"):
            if len(values) >= 3:
                return "Three outcomes already. Try “Replace priority 2 with …”."
            values.append(new)
        else:
            values = [new] + [v for v in values if v["title"].lower() != title.lower()][
                :2
            ]
        accepted = False
    elif action == "adjust":
        state.update({k: v for k, v in old.items() if k.startswith("plan_")})
        return "Say “Replace priority 1 with …”, “Drop the second priority” or “Move that to tomorrow”."
    elif action in ("short", "full"):
        return show(c, cfg, now, day, state, action == "short")
    elif action == "accept" and values:
        accepted = True
    elif action in ("hour", "low"):
        note = (
            "Low energy · leave room for rest tonight."
            if action == "low"
            else "One hour available tonight."
        )
    elif m := re.fullmatch(r"(done|partial|drop|move|replace) ([123])", action):
        i = int(m[2]) - 1
        if i >= len(values):
            return "Which outcome? Check /plan."
        if m[1] == "drop":
            values.pop(i)
        elif m[1] == "replace" and replace:
            values[i] = outcome(text.rstrip(" .!")[-len(replace[2]) :])
            accepted = False
        elif m[1] == "move":
            if day != today or values[i]["status"] not in ("open", "partial"):
                return "Choose an open outcome from today's plan."
            target = get(c, tomorrow)
            dest = target["outcomes"] if target else []
            if len(dest) >= 3:
                return (
                    "Tomorrow already has three outcomes. Adjust /plan tomorrow first."
                )
            if not any(v["title"] == values[i]["title"] for v in dest):
                dest.append(outcome(values[i]["title"]))
                save(
                    c,
                    tomorrow,
                    dest,
                    target["constraint_note"] if target else "",
                    False,
                )
            values[i]["status"] = "deferred"
        elif m[1] in ("done", "partial"):
            values[i]["status"] = m[1]
        else:
            return "Try “Replace priority 1 with …”."
    else:
        return "Use /plan, /plan tomorrow or /plan partial 1."
    save(c, day, values, note, accepted)
    return show(c, cfg, now, day, state)


def compare(c, day):
    plan = get(c, day)
    if not plan or not plan["accepted"]:
        return ""
    lines = ["Accepted plan · open means unconfirmed"]
    records = c.execute(
        "SELECT id,title FROM activities WHERE day=%s AND NOT cancelled AND status='CONFIRMED' AND source_type IN ('text','voice')",
        (day,),
    ).fetchall()
    for v in plan["outcomes"]:
        words = set(re.findall(r"\b\w{5,}\b", v["title"].lower())) - {
            "today",
            "finish",
            "spent",
            "tomorrow",
            "minutes",
            "hours",
            "working",
        }
        matches = [
            str(r["id"])
            for r in records
            if words.intersection(r["title"].lower().split())
        ]
        lines.append(
            f"{v['title'][:60]} · {v['status']}"
            + (" · possible link #" + ", #".join(matches[:2]) if matches else "")
        )
    return "\n".join(lines)
