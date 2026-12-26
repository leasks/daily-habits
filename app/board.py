"""One immutable set of proposals per local board week. No execution authority."""

import json
from dataclasses import asdict
from datetime import date

from . import buttons, holidays
from .specialists import DAY, REGISTRY, consult, enabled, route

TOPICS = {
    "fitness": "Exercise time",
    "family": "Upcoming arrangements",
    "learning": "Learning time",
    "engineering": "Simpler processes",
    "strategy": "Weekly objective",
    "work": "Administrative effort",
}
ALTERNATIVE = {
    "fitness": "Check one possible training window.",
    "family": "Review the week’s plans together.",
    "learning": "Review what you learnt after one session.",
    "engineering": "Measure the cost of maintaining a change.",
    "strategy": "Identify one competing priority.",
    "work": "Check which report steps are still needed.",
}
PREFIX = ":board:"
ACTIONS = {
    "accept": "accepted",
    "defer": "deferred",
    "reject": "rejected",
    "start": "in progress",
    "complete": "completed",
    "withdraw": "withdrawn",
}


def history(c, limit=2):
    return [
        json.loads(r["value"])
        for r in c.execute(
            "SELECT value FROM user_preferences WHERE key LIKE ':board:%%' ORDER BY key DESC LIMIT %s",
            (limit,),
        )
    ]


def save(c, m):
    from .activities import remember

    remember(c, PREFIX + m["week"], json.dumps(m))
    c.execute("""DELETE FROM user_preferences WHERE key IN
    (SELECT key FROM user_preferences WHERE key LIKE ':board:%' ORDER BY key DESC OFFSET 52)""")


def synthesis(reports):
    active = {r.specialist for r in reports if r.suggestion}
    if {"fitness", "work"} <= active:
        return "Try simplifying repeated administration to protect exercise without displacing family time. The records cannot establish cause."
    if {"learning", "engineering"} <= active:
        return "Separate the value of learning from any time saved. Test a simpler alternative before committing more development time."
    if active:
        return next(r.suggestion for r in reports if r.suggestion)
    return "Too little evidence to recommend a change."


def create(c, cfg, day, preview=False):
    week = str(day - ((day.weekday() - cfg.board_day) % 7) * DAY)
    previous = history(c)
    if previous and previous[0]["week"] == week and not preview:
        return previous[0]
    reports = consult(c, cfg, day, REGISTRY)
    choices = [
        {"key": r.specialist, "text": r.suggestion, "status": "proposed", "events": []}
        for r in reports
        if r.suggestion
    ][: cfg.board_max_priorities]
    m = {
        "day": str(day),
        "week": week,
        "reports": [asdict(r) for r in reports],
        "choices": choices,
        "summary": synthesis(reports),
        "revision": 0,
    }
    if not preview:
        if previous and week < previous[0]["week"]:
            return previous[0]
        save(c, m)
    return m


def visible(c, cfg, day):
    away = holidays.active(c, day)["away"]
    return {k for k in REGISTRY if enabled(cfg, k) and not (away and k == "work")}


def decisions(m, allowed):
    return [
        f"{i}. {p['text']} · {p['status']}"
        + (" (no progress evidence yet)" if p["status"] == "accepted" else "")
        for i, p in enumerate(m["choices"], 1)
        if p["key"] in allowed
    ]


def render(c, cfg, day, m, state=None):
    allowed = visible(c, cfg, day)
    lines = ["Weekly board meeting · " + m["day"] + " · local"]
    if all(r["specialist"] in allowed for r in m["reports"]):
        lines.append(m["summary"])
    lines.extend(
        REGISTRY[r["specialist"]].name + " · " + r["observation"]
        for r in m["reports"]
        if r["specialist"] in allowed
    )
    lines += ["Priorities · acceptance records intent only", *decisions(m, allowed)]
    previous = next((x for x in history(c) if x["week"] < m["week"]), None)
    if previous and (prior := decisions(previous, allowed)):
        lines += ["Previous decisions", *prior]
    if state is not None:
        state["meeting"] = [m["week"], m["revision"]]
        for i, p in enumerate(m["choices"], 1):
            if p["key"] not in allowed:
                continue
            options = {
                "proposed": ["accept", "defer", "reject", "modify"],
                "accepted": ["start", "complete", "withdraw", "modify"],
                "in progress": ["complete", "withdraw"],
                "deferred": ["accept", "reject"],
            }.get(p["status"], [])
            buttons.add(
                state, *[(f"{x.title()} {i}", f"board {x} {i}") for x in options]
            )
        buttons.add(
            state,
            ("Previous meeting", "board previous"),
            ("Fresh preview", "board preview"),
        )
    return "\n".join(lines)


def callback(c, cfg, day, old, state, value):
    if value in ("previous", "preview"):
        return respond(c, cfg, day, "/board " + value, state)
    meetings = history(c)
    if not meetings:
        return "Open /board again."
    m = meetings[0]
    if (
        old.get("meeting") != [m["week"], m["revision"]]
        or day > date.fromisoformat(m["week"]) + DAY * 6
    ):
        return "Meeting changed or expired. Open /board."
    action, i = value.split()
    p = m["choices"][int(i) - 1]
    if p["key"] not in visible(c, cfg, day):
        return "Review unavailable."
    if action == "modify":
        original = next(
            r["suggestion"] for r in m["reports"] if r["specialist"] == p["key"]
        )
        p["text"] = ALTERNATIVE[p["key"]] if p["text"] == original else original
        p["status"] = "proposed"
    else:
        p["status"] = ACTIONS[action]
    p["events"].append([str(day), action])
    m["revision"] += 1
    save(c, m)
    return render(c, cfg, day, m, state)


def respond(c, cfg, day, text, state):
    s = text.lower().strip()
    if s == "/agents":
        last = history(c, 1)
        lines = [
            "Aurora · local advisers · Strava offline",
            "Last board · " + (last[0]["day"] if last else "none"),
        ]
        available = visible(c, cfg, day)
        for key, spec in REGISTRY.items():
            on = key in available
            lines.append(
                f"/{key} · {spec.name} · " + (", ".join(spec.sources) if on else "off")
            )
            if on:
                buttons.add(state, (spec.name, "run " + key))
        buttons.add(state, ("Weekly board", "run board"), ("Aurora", "page home"))
        return "\n".join(
            lines
            + ["One review per question. Configure SPECIALISTS_DISABLED on the server."]
        )
    if s.split(" ", 1)[0] == "/board":
        state["_reason"] = "board"
        if s in ("/board previous", "/board history"):
            meetings = history(c, 8)
            if s.endswith("history"):
                return (
                    "\n".join(
                        m["day"] + "\n" + "\n".join(decisions(m, visible(c, cfg, day)))
                        for m in meetings
                    )
                    or "No meetings yet."
                )
            return (
                render(c, cfg, day, meetings[1])
                if len(meetings) > 1
                else "No earlier meeting."
            )
        if s not in ("/board", "/board preview"):
            return "Use /board, /board preview, /board previous or /board history."
        preview = s.endswith("preview")
        return render(
            c, cfg, day, create(c, cfg, day, preview), None if preview else state
        )
    if keys := route(text):
        state["_reason"] = "specialist"
        reports = consult(c, cfg, day, keys)
        if not reports:
            return "This review is disabled or paused during leave."
        windows = []
        if (
            "fitness" in keys
            and enabled(cfg, "fitness")
            and ("opportunities" in s or "schedule" in s)
        ):
            from . import capacity

            start = day + (7 - day.weekday()) * DAY
            for offset in range(7):
                target = start + offset * DAY
                option = capacity.suggestion(c, cfg, target, minutes=30)
                if option.startswith("Possible"):
                    windows.append(f"{target:%a %d %b} · {option}")
                if len(windows) == 3:
                    break
            if not windows:
                windows.append("No clear window in the recorded schedule.")
        return "\n".join(
            [
                *windows,
                *(REGISTRY[r.specialist].name + " · " + r.observation for r in reports),
                "Aurora · " + synthesis(reports),
            ]
        )
