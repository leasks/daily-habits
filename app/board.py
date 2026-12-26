"""One auditable set of proposals per local board week. No execution authority."""

import json
import re
from dataclasses import asdict
from datetime import date

from . import buttons, holidays, memory, reasoning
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


def start(cfg, day):
    return str(day - ((day.weekday() - cfg.board_day) % 7) * DAY)


def current(c, cfg, day):
    last = history(c, 1)
    return last[0] if last and last[0]["week"] >= start(cfg, day) else None


def objective(c, key):
    return memory.pref(c, "adviser:" + key)


def rank(reports, previous, goals):
    """Sort by evidence bands, then stable identifiers. Prior actions survive omission."""
    choices = []
    for r in reports:
        if not r.suggestion:
            continue
        key = r.specialist
        last = next(
            (p for m in previous for p in m["choices"] if p["key"] == key), None
        )
        stamp = reasoning.digest([r.references, r.metrics, goals.get(key)])
        score = r.priority
        reasons = [r.reason]
        if (
            last
            and last["status"] in ("rejected", "withdrawn", "completed")
            and last.get("basis") == stamp
        ):
            continue
        if last and last["status"] in ("accepted", "in progress"):
            # Progress is reviewed separately. Do not ask for a second acceptance.
            continue
        if last and last["status"] == "deferred":
            reasons.append("deferred previously")
            score = max(0, score - 1)
        if goals.get(key):
            reasons.append("your stated objective")
            score = max(score, 3)
        choices.append(
            {
                "key": key,
                "text": r.suggestion,
                "status": "proposed",
                "events": [],
                "reason": " · ".join(reasons),
                "band": score,
                "basis": stamp,
            }
        )
    return sorted(choices, key=lambda p: (-p["band"], p["key"]))


def synthesis(reports):
    active = {r.specialist for r in reports if r.suggestion}
    if {"fitness", "work"} <= active:
        return "Check whether a repeated work step could be simplified to protect exercise without displacing family time. The records cannot establish cause."
    if {"learning", "engineering"} <= active:
        return "Enjoyable learning has value in itself. Compare development effort with verified results before commissioning more work."
    if {"fitness", "family"} <= active:
        return "Check commitments before choosing an exercise window. Missing diary entries do not guarantee availability."
    if active:
        return min(
            (r for r in reports if r.suggestion),
            key=lambda r: (-r.priority, r.specialist),
        ).suggestion
    return "Too little evidence to recommend a change. Which outcome matters most this week?"


def create(c, cfg, day, preview=False):
    if not preview:
        c.execute("SELECT pg_advisory_xact_lock(817361)")
        if existing := current(c, cfg, day):
            return existing
    previous = [m for m in history(c, 52) if m["week"] < start(cfg, day)]
    reports = consult(c, cfg, day, sorted(REGISTRY))
    goals = {r.specialist: objective(c, r.specialist) for r in reports}
    ranked = rank(reports, previous, goals)
    m = {
        "day": str(day),
        "week": start(cfg, day),
        "reports": [asdict(r) for r in reports],
        "choices": ranked[: cfg.board_max_priorities],
        "alternatives": ranked[cfg.board_max_priorities :],
        "summary": synthesis(reports),
        "revision": 0,
    }
    if not preview:
        save(c, m)
    return m


def visible(c, cfg, day):
    away = holidays.active(c, day)["away"]
    return {k for k in REGISTRY if enabled(cfg, k) and not (away and k == "work")}


def decisions(m, allowed):
    return [
        f"{i}. {p['text']} · {p['status']}"
        + (" · " + p["reason"] if p.get("reason") else "")
        + (" · review " + p["review"] if p.get("review") else "")
        + (" (no progress evidence yet)" if p["status"] == "accepted" else "")
        for i, p in enumerate(m["choices"], 1)
        if p["key"] in allowed
    ]


def details(m, allowed):
    lines = ["Evidence and competing priorities · " + m["day"]]
    for r in m["reports"]:
        if r["specialist"] in allowed:
            lines.append(
                REGISTRY[r["specialist"]].name
                + " · "
                + r["period"]
                + "\n"
                + r["observation"]
            )
    lines.extend(
        "Also considered · " + p["text"] + " " + p["reason"]
        for p in m.get("alternatives", [])
        if p["key"] in allowed
    )
    return "\n".join(lines)


def render(c, cfg, day, m, state=None):
    allowed = visible(c, cfg, day)
    reports = [r for r in m["reports"] if r["specialist"] in allowed]
    lines = ["Weekly board meeting · " + m["day"] + " · local"]
    if len(reports) == len(m["reports"]):
        lines.append("Chair · " + m["summary"])
    for r in reports:
        if (
            r["references"]
            or r["suggestion"]
            or (r.get("metrics") or {}).get("verified") is not None
        ):
            lines.append(
                REGISTRY[r["specialist"]].name
                + " · "
                + (r.get("summary") or r["observation"])
            )
        elif r["completeness"] == "unavailable":
            lines.append(REGISTRY[r["specialist"]].name + " · evidence unavailable")
    items = decisions(m, allowed)
    if items:
        lines += ["Priorities · acceptance records intent only", *items]
        if any(r["specialist"] == "learning" and r["suggestion"] for r in reports):
            lines.append(
                "Challenge · How much learning time would you keep even if it recovered no time elsewhere?"
            )
        else:
            lines.append("Challenge · What could you leave out to make room?")
    else:
        lines.append("No new priorities justified.")
    previous = next((x for x in history(c) if x["week"] < m["week"]), None)
    if previous and (prior := decisions(previous, allowed)):
        lines += ["Previous decisions · owner reports", *prior]
    if state is not None:
        state["meeting"] = [m["week"], m["revision"]]
        state["advisers"] = [p["key"] for p in m["choices"] if p["key"] in allowed]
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
            ("Evidence and alternatives", "board details"),
            ("Previous meeting", "board previous"),
            ("Fresh preview", "board preview"),
        )
    return "\n".join(lines)


def callback(c, cfg, day, old, state, value):
    if value == "goal":
        from .activities import remember

        key, prior, value = old["goal_draft"]
        if not enabled(cfg, key) or objective(c, key) != prior:
            return "Preference changed. Please review it again."
        remember(c, ":adviser:" + key, value)
        return "Saved locally." if value else "Objective removed."
    if value in ("previous", "preview", "details"):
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
    if action == "revise":
        p["text"], p["review"] = old["revision_draft"]
        p["status"] = "proposed"
        p.setdefault("changes", []).append([str(day), p["text"], p["review"]])
    elif action == "modify":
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


def proposal(c, key, value, state):
    if len(value) > 160:
        return "Please shorten the objective to 160 characters."
    state["goal_draft"] = [
        key,
        objective(c, key),
        "" if value.lower() == "remove" else value,
    ]
    state["_reason"] = "private"
    buttons.add(state, ("Confirm", "board goal"), ("Cancel", "page home"))
    return (
        f"{REGISTRY[key].name} · replace the local objective with {value}?"
        if value.lower() != "remove"
        else "Remove this local objective?"
    )


def respond(c, cfg, day, text, state, old=None):
    s = text.lower().strip()
    old = old or {}
    if s in ("is the builder running", "is the builder running?"):
        n = c.execute(
            "SELECT count(*) n FROM engineering_jobs WHERE status='running'"
        ).fetchone()["n"]
        state["_reason"] = "private"
        return (
            f"{n} running engineering jobs in Aurora. Host process state is unverified."
        )
    if s == "/board details":
        last = history(c, 1)
        state["_reason"] = "board"
        return details(last[0], visible(c, cfg, day)) if last else "No saved meeting."
    if match := re.fullmatch(r"/(\w+) goal(?: (.+))?", text.strip(), re.IGNORECASE):
        key = match[1].lower()
        if key in REGISTRY:
            if not enabled(cfg, key):
                return "Adviser disabled."
            if not match[2]:
                return (
                    objective(c, key)
                    or "No local objective. Add one after the command."
                )
            return proposal(c, key, match[2], state)
    if re.fullmatch(
        r"i (?:would like|want) to run (?:one|two|three|four|five|six|seven|[1-7]) times? (?:a|per) week[.]?",
        s,
    ):
        return (
            proposal(c, "fitness", text, state)
            if enabled(cfg, "fitness")
            else "Fitness is disabled."
        )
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
            lines + ["Try /fitness goal or /board details. Use /menu to return."]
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
