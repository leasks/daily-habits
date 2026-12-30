"""One auditable set of proposals per local board week. No execution authority."""

import json
import re
from dataclasses import asdict
from datetime import date, datetime, time

from . import adviser_ai, buttons, holidays, memory, reasoning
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
    row = c.execute(
        "SELECT content FROM knowledge WHERE kind='goal' AND adviser=%s AND active AND confidence='confirmed' AND (expires IS NULL OR expires>=current_date) ORDER BY verified_at DESC,id DESC LIMIT 1",
        (key,),
    ).fetchone()
    return row["content"] if row else memory.pref(c, "adviser:" + key)


def display(m, allowed):
    return [
        [i, reasoning.digest(p)]
        for i, p in enumerate(m["choices"], 1)
        if p["key"] in allowed
    ]


def actionable(p):
    return (
        bool(p["text"].strip())
        and "?" not in p["text"]
        and p["text"] != "Choose one goal to protect."
        and p.get("type", "action") == "action"
    )


def rank(reports, previous, goals):
    """Sort by evidence bands, then stable identifiers. Prior actions survive omission."""
    choices = []
    for r in reports:
        if not r.suggestion:
            continue
        key = r.specialist
        # A shifted comparison window is not new evidence.
        stamp = reasoning.digest(
            [r.references, r.metrics if not r.references else None, goals.get(key, "")]
        )
        # Match the proposed intervention, even across intervening meetings.
        action = reasoning.digest([key, r.suggestion, goals.get(key, "")])
        last = next(
            (
                p
                for m in previous
                for p in m["choices"]
                if p["key"] == key
                and p.get("basis") == stamp
                and p.get("action", action) == action
            ),
            None,
        )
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
        if goals.get(key, ""):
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
                "action": action,
            }
        )
    return sorted(choices, key=lambda p: (-p["band"], p["key"]))


def synthesis(reports, ranked=None):
    active = {r.specialist for r in reports if r.suggestion}
    if ranked and ranked[0]["band"] >= 4:
        return (
            "Check the diary first. "
            + ranked[0]["text"]
            + (
                " Protect time for exercise around those plans."
                if "fitness" in active
                else ""
            )
        )
    if {"fitness", "work"} <= active:
        return "Check whether a repeated work step could be simplified to protect exercise without displacing family time. The records cannot establish cause."
    if {"learning", "engineering"} <= active:
        enjoyed = any(
            r.specialist == "learning" and (r.metrics or {}).get("enjoyed")
            for r in reports
        )
        return (
            ("You marked learning time as enjoyable. " if enjoyed else "")
            + "Judge learning on what you learnt. Check verified results separately before counting any time recovered."
        )
    if {"fitness", "family"} <= active:
        return "Check commitments before choosing an exercise window. Missing diary entries do not guarantee availability."
    if ranked is not None:
        if not ranked:
            return "No clear case for a new priority. Which outcome matters most this week?"
        lead = ranked[0]
        return f"Start with {TOPICS[lead['key']].lower()} given {lead['reason']}."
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
    ranked = []
    for candidate in rank(reports, previous, goals):
        if not actionable(candidate):
            continue
        feedback = memory.pref(c, "advice." + candidate["action"])
        if candidate["band"] < 4:
            if feedback == "dismiss":
                continue
            if feedback in ("helpful", "obvious"):
                candidate["band"] = max(
                    0, min(3, candidate["band"] + (1 if feedback == "helpful" else -1))
                )
                candidate["reason"] += " · previous feedback " + feedback
        ranked.append(candidate)
    ranked.sort(key=lambda p: (-p["band"], p["key"]))
    m = {
        "day": str(day),
        "week": start(cfg, day),
        "reports": [asdict(r) for r in reports],
        "choices": ranked[: cfg.board_max_priorities],
        "alternatives": ranked[cfg.board_max_priorities :],
        "summary": synthesis(
            [r for r in reports if r.specialist in {p["key"] for p in ranked}], ranked
        ),
        "revision": 0,
    }
    if not preview:
        for key in ["strategy", "family", "fitness", "learning", "engineering", "work"]:
            if (
                key in visible(c, cfg, day)
                and not objective(c, key)
                and not memory.pref(c, "discovery:" + key)
                and not any(
                    f.get("adviser") == key for f in memory.facts(c, day, ["goal"])
                )
            ):
                m["discovery"] = key
                break
        save(c, m)
    return m


def visible(c, cfg, day):
    away = holidays.active(c, day)["away"]
    return {k for k in REGISTRY if enabled(cfg, k) and not (away and k == "work")}


def decisions(m, allowed):
    return [
        f"{i}. {p['text']} · {p['status']}"
        + (" · " + p["reason"] if p.get("reason") else "")
        + (f" · linked #{p['link']}" if p.get("link") else "")
        + (" · review " + p["review"] if p.get("review") else "")
        + (
            " (owner reported, outcome unverified)"
            if p["status"] == "completed"
            else ""
        )
        + (" (no progress evidence yet)" if p["status"] == "accepted" else "")
        for i, p in enumerate(m["choices"], 1)
        if p["key"] in allowed
    ]


def details(m, allowed):
    lines = ["Evidence and competing priorities · " + m["day"]]
    for p in m["choices"]:
        if p["key"] in allowed and p.get("success"):
            lines.append(p["text"] + " · success looks like " + p["success"])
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


def render(c, cfg, day, m, state=None, *, review=False):
    allowed = visible(c, cfg, day)
    reports = [r for r in m["reports"] if r["specialist"] in allowed]
    lines = ["Weekly board meeting · " + m["day"] + " · local"]
    if m.get("council"):
        lines[0] = "Weekly board meeting · " + m["day"]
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
    from . import friction, owner_controls
    from .chief import review as monitor

    lines.extend(monitor(c, cfg, day))
    from . import objectives

    if state is not None and not review:
        summary = objectives.review(c, cfg, day, allowed, 3)
        if not summary.startswith("No eligible"):
            lines.append("Local progress\n" + summary)
        if (
            not m.get("question")
            and not state.get("objective_pending")
            and (
                question := objectives.ask_measure(c, cfg, day, state, allowed=allowed)
                or objectives.weekly_suggestion(c, cfg, day, state, allowed)
            )
        ):
            lines.append(question.strip())
    if achieved := owner_controls.achievements(c, day):
        lines.append(
            f"Goal achievements · {len(achieved)} recently recorded · /achievements"
        )
    if friction.rows(c, day - 6 * DAY, day):
        lines.append("Review recent friction before choosing more work · /friction")
    if cfg.portfolio_attention:
        summary = c.execute(
            """SELECT (SELECT count(*) FROM projects WHERE state='active' AND (blocker IS NOT NULL OR review_on<=%s)) reviews,
        (SELECT count(*) FROM ideas WHERE stage='captured') ideas,
        (SELECT count(*) FROM incidents WHERE status='open') issues""",
            (day,),
        ).fetchone()
        if any(summary.values()):
            lines.append(
                f"Portfolio review · {summary['reviews']} project decisions · {summary['ideas']} ideas awaiting assessment · {summary['issues']} open incidents. /portfolio"
            )
            lines.extend(portfolio_questions(c, day, allowed))
    items = decisions(m, allowed)
    if items and m.get("council"):
        lines += items
    elif items:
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
    if not review and previous and (prior := decisions(previous, allowed)):
        lines += ["Previous decisions · owner reports", *prior]
    if not review and m.get("discovery") in allowed and not m.get("resolved"):
        key = m["discovery"]
        if state is not None:
            state["discovery"] = key
        lines.append(
            m.get("question")
            or f"What would you like to achieve in {key} this week? Reply, dismiss or ask later."
        )
    if state is not None:
        state["display"] = display(m, allowed)
        state["meeting"] = [m["week"], m["revision"]]
        state["advisers"] = [p["key"] for p in m["choices"] if p["key"] in allowed]
        if review:
            state["review_week"] = m["week"]
        for i, p in enumerate(m["choices"], 1):
            if p["key"] not in allowed or (
                review and p["status"] not in ("accepted", "in progress")
            ):
                continue
            options = {
                "proposed": ["accept", "defer", "reject", "modify"],
                "accepted": ["start", "complete", "withdraw", "modify"],
                "in progress": ["complete", "withdraw"],
                "deferred": ["accept", "reject"],
            }.get(p["status"], [])
            if p.get("review") and p["status"] in ("accepted", "in progress"):
                options.append("cancel" if p.get("notify") else "remind")
            if review:
                options = [x for x in options if x != "modify"]
            buttons.add(
                state, *[(f"{x.title()} {i}", f"board {x} {i}") for x in options]
            )
        buttons.add(
            state,
            ("Review progress", "board review")
            if review
            else ("Evidence and alternatives", "board details"),
            ("Previous meeting", "board previous"),
            ("Fresh preview", "board preview"),
        )
    if any(
        p["status"] in ("accepted", "in progress")
        and p.get("review")
        and p["key"] in allowed
        for p in m["choices"]
    ):
        lines.append(
            "Review reminders · use Remind to opt in or Cancel to stop. No automatic commitments."
        )
    return "\n".join(lines)


def open_commitment(c, aid):
    return c.execute(
        """SELECT 1 FROM commitments k JOIN activities a ON a.id=k.activity_id
        WHERE a.id=%s AND a.source_type IN ('text','voice') AND NOT k.done AND NOT k.muted AND NOT a.cancelled FOR UPDATE""",
        (aid,),
    ).fetchone()


def callback(c, cfg, day, old, state, value):
    if value == "goal":
        from .activities import remember

        key, prior, value = old["goal_draft"]
        if not enabled(cfg, key) or objective(c, key) != prior:
            return "Preference changed. Please review it again."
        if value:
            gid = memory.store(c, "goal", value, day)
            if not c.execute(
                "UPDATE knowledge SET adviser=%s,review_on=%s,confidence='confirmed' WHERE id=%s AND active AND NOT shareable RETURNING id",
                (key, day + 7 * DAY, gid),
            ).fetchone():
                raise ValueError
            state["goal_targets"] = [
                [
                    gid,
                    c.execute(
                        "SELECT revision FROM knowledge WHERE id=%s", (gid,)
                    ).fetchone()["revision"],
                ]
            ]
        elif prior:
            c.execute(
                "UPDATE knowledge SET active=false,shareable=false,goal_outcome='paused',revision=revision+1 WHERE kind='goal' AND adviser=%s AND content=%s",
                (key, prior),
            )
        if not value:
            remember(c, ":adviser:" + key, "")
        if value:
            state["operations"] = [
                {"kind": "goal", "record": gid, "outcome": "completed"}
            ]
            return "Saved locally. Check /goals."
        return "Objective removed."
    if value in ("previous", "preview", "details", "review"):
        return respond(c, cfg, day, "/board " + value, state)
    meetings = history(c)
    if not meetings:
        return "Open /board again."
    review = old.get("review_week")
    m = (
        next((x for x in history(c, 52) if x["week"] == review), None)
        if review
        else meetings[0]
    )
    if not m or (
        old.get("meeting") != [m["week"], m["revision"]]
        or (not review and day > date.fromisoformat(m["week"]) + DAY * 6)
    ):
        return "Meeting changed or expired. Open /board."
    action, i = value.split()
    p = m["choices"][int(i) - 1]
    if action == "accept" and (
        not actionable(p)
        or p["status"] not in ("proposed", "deferred")
        or old.get("display") != display(m, visible(c, cfg, day))
    ):
        return "Please reopen /board and select a current action."
    if review and (
        action not in ("start", "complete", "withdraw", "remind", "cancel")
        or p["status"] not in ("accepted", "in progress")
    ):
        return "Only progress can be recorded for earlier meetings."
    if p["key"] not in visible(c, cfg, day):
        return "Review unavailable."
    if action in ("revise", "modify"):
        p.pop("link", None)
        p.pop("review", None)
        p.pop("notify", None)
        for field in ("goal", "success", "reason", "related_commitment", "evidence"):
            p.pop(field, None)
    if action == "link":
        aid = old["link_id"]
        if (
            p["status"] != "accepted"
            or not buttons.current(c, old)
            or not open_commitment(c, aid)
            or any(q.get("link") == aid for q in m["choices"])
        ):
            return "Link unavailable or already recorded."
        p["link"] = aid
    elif action in ("remind", "cancel"):
        if not p.get("review") or p["status"] not in ("accepted", "in progress"):
            return "Choose an outstanding dated review."
        p["notify"] = action == "remind"
    elif action == "revise":
        p["text"], p["review"] = old["revision_draft"]
        p["status"] = "proposed"
        p.setdefault("changes", []).append([str(day), p["text"], p["review"]])
    elif action == "modify":
        if m.get("council"):
            return "Use /board revise with the number and revised outcome."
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
    return render(c, cfg, day, m, state, review=bool(review))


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
        f"{REGISTRY[key].name} · save this goal · {value}?"
        if value.lower() != "remove"
        else "Remove this local objective?"
    )


def respond(c, cfg, day, text, state, old=None):
    s = text.lower().strip()
    old = old or {}
    if s == "/board reconsider":
        from . import authorisation, council

        current_plan = current(c, cfg, day)
        if not current_plan:
            return "Open /board first."
        if not council.stage(
            c,
            cfg,
            authorisation.now(),
            state,
            day,
            day + 6 * DAY,
            "Reconsider the open proposals in light of changed circumstances. Explain what changes. Keep agreed actions unchanged.",
            True,
        ):
            return "AI reconsideration unavailable. Current decisions unchanged."
        state["brief"].append([current_plan["week"], current_plan["revision"]])
        return "Existing priorities unchanged. Reopen /board."
    if s in ("is the builder running", "is the builder running?"):
        n = c.execute(
            "SELECT count(*) n FROM engineering_jobs WHERE status='running'"
        ).fetchone()["n"]
        state["_reason"] = "private"
        return (
            f"{n} running engineering jobs in Aurora. Host process state is unverified."
        )
    if s.startswith(("/board link ", "/board revise ")) or (
        old.get("meeting") and s.startswith("make that ")
    ):
        m = current(c, cfg, day)
        if (
            not m
            or old.get("review_week")
            or old.get("meeting") != [m["week"], m["revision"]]
        ):
            return "Open /board first to select the current proposals."
        revision = re.fullmatch(
            r"/board revise ([1-3]) (.{1,140})", text, re.IGNORECASE
        )
        link = re.fullmatch(r"/board link ([1-3]) #?([1-9]\d{0,16})", s)
        runs = re.fullmatch(
            r"make that (two|three|four|[1-7]) runs?(?: rather than \w+)?(?:,? and review it in a fortnight)?[.]?",
            s,
        )
        if revision or link:
            i = int((revision or link)[1])
        elif runs:
            i = next(
                (i for i, p in enumerate(m["choices"], 1) if p["key"] == "fitness"), 0
            )
        else:
            return "Use /board revise 1 followed by the new proposal, or /board link 1 #42."
        if not 1 <= i <= len(m["choices"]):
            return "Which current priority?"
        p = m["choices"][i - 1]
        if p["key"] not in visible(c, cfg, day) or p["status"] not in (
            "accepted",
            "in progress",
            "deferred",
            "proposed",
        ):
            return "Review a current, available priority."
        state["meeting"] = old["meeting"]
        state["_reason"] = "private"
        if link:
            if p["status"] != "accepted" or not open_commitment(c, int(link[2])):
                return "Choose an accepted priority and an open personal commitment."
            state["link_id"] = int(link[2])
            buttons.watch(c, state, state["link_id"])
            buttons.add(state, ("Confirm link", f"board link {i}"))
            return f"Link priority {i} to existing commitment #{link[2]}?"
        value = revision[2] if revision else f"Plan {runs[1]} runs."
        review = str(day + 14 * DAY) if runs and "fortnight" in s else None
        state["revision_draft"] = [value, review]
        buttons.add(state, ("Confirm revision", f"board revise {i}"))
        return (
            f"Revise {i} to ‘{value}’"
            + (f" and review on {review}" if review else "")
            + "? You will need to accept it again."
        )
    if s.startswith("/board feedback"):
        from .activities import remember

        state["_reason"] = "private"
        if s == "/board feedback":
            ratings = {
                r["key"]: r["value"]
                for r in c.execute(
                    "SELECT key,value FROM user_preferences WHERE key LIKE ':advice.%' AND value<>''"
                )
            }
            available = visible(c, cfg, day)
            lines = [
                "For the current meeting use /board feedback 1 helpful, obvious, dismiss or reset. /board feedback reset clears all rankings."
            ]
            for meeting in history(c, 52):
                for item in meeting["choices"]:
                    if item.get("action") and item["key"] in available:
                        preference = ratings.get(":advice." + item["action"])
                        if preference:
                            line = TOPICS[item["key"]] + " · " + preference
                            if line not in lines:
                                lines.append(line)
            return "\n".join(lines)
        if s == "/board feedback reset":
            c.execute("DELETE FROM user_preferences WHERE key LIKE ':advice.%'")
            return "Board rankings reset."
        feedback = re.fullmatch(
            r"/board feedback ([1-3]) (helpful|obvious|dismiss|reset)", s
        )
        m = current(c, cfg, day)
        if (
            not feedback
            or not m
            or old.get("meeting") != [m["week"], m["revision"]]
            or int(feedback[1]) > len(m["choices"])
        ):
            return "Reopen /board and choose a current number. See /board feedback."
        item = m["choices"][int(feedback[1]) - 1]
        if not item.get("action") or item["key"] not in visible(c, cfg, day):
            return "Feedback unavailable for that proposal."
        remember(
            c,
            ":advice." + item["action"],
            feedback[2] if feedback[2] != "reset" else "",
        )
        return "Future ranking updated locally for this proposal type and objective. Urgent deadlines and clashes take precedence. Decision unchanged."
    if s == "/board details":
        last = history(c, 1)
        if last:
            state["advisers"] = [
                p["key"] for p in last[0]["choices"] if enabled(cfg, p["key"])
            ]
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
    if s in ("/agents", "/advisers"):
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
        if match := re.fullmatch(r"/board review(?: ([1-9]\d?))?", s):
            allowed = visible(c, cfg, day)
            pending = [
                m
                for m in history(c, 52)
                if any(
                    p["key"] in allowed and p["status"] in ("accepted", "in progress")
                    for p in m["choices"]
                )
            ]
            page = int(match[1] or 1)
            if not pending:
                return "No outstanding accepted priorities."
            if page > len(pending):
                return "Page unavailable. Try /board review."
            body = render(c, cfg, day, pending[page - 1], state, review=True)
            return (
                body
                + f"\nOutstanding meetings · {page}/{len(pending)}"
                + (f" · /board review {page + 1}" if page < len(pending) else "")
            )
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
            prior = next((m for m in meetings if m["week"] < start(cfg, day)), None)
            return (
                render(c, cfg, day, prior, state, review=True)
                if prior
                else "No earlier meeting."
            )
        if s == "/board resume":
            s = "/board"
        if s not in ("/board", "/board preview"):
            return "Use /board, /board preview, /board previous or /board history."
        preview = s.endswith("preview")
        existing = current(c, cfg, day)
        from . import authorisation, council

        if (
            not preview
            and not existing
            and council.stage(
                c,
                cfg,
                authorisation.now(),
                state,
                day,
                day + 6 * DAY,
                "Weekly review and proposals",
                True,
            )
        ):
            return "No meeting saved. Use /board preview for a local review."
        m = create(c, cfg, day, preview)
        body = render(c, cfg, day, m, None if preview else state)
        if preview:
            state["advisers"] = [p["key"] for p in m["choices"]]
        if not preview and not existing:
            adviser_ai.stage(c, cfg, day, state, "board", "prioritise")
        if existing and not preview:
            state["_reason"] = "saved"
            saved = m.get("perspective")
            if (
                saved
                and saved["revision"] == m["revision"]
                and saved["scope"]["day"] == str(day)
                and adviser_ai.valid(c, cfg, saved["scope"])
            ):
                state.update(analysis_scope=saved["scope"], adviser_checked=True)
                body += "\n" + saved["note"]
            elif m.get("assisted"):
                body += "\nAI was consulted at opening. Showing saved local decisions."
        return body
    follow = {
        "why": "explain",
        "tell me more": "explain",
        "challenge that": "challenge",
        "can you explain what led you to that conclusion": "explain",
        "i don't agree with that": "challenge",
        "that wouldn't work for me": "simplify",
        "what else could i do": "simplify",
        "make it more realistic": "simplify",
        "how much time would that actually save": "saving",
        "let's try that for two weeks": "trial",
        "remind me about that next monday": "reminder",
        "challenge that recommendation": "challenge",
        "why did you choose that": "explain",
        "what would happen if i did nothing": "inaction",
        "is there a simpler option": "simplify",
        "what about the impact on my family": "family",
    }
    phrase = s.rstrip("?.!").replace("’", "'")
    intent = follow.get(phrase)
    number = re.fullmatch(
        r"(?:what about|why|explain|challenge) (?:the |number )?(first|second|third|[123])(?: one)?",
        phrase,
    )
    if number:
        intent = "challenge" if phrase.startswith("challenge") else "explain"
    if (
        intent
        and (old.get("reasoned") or old.get("ids"))
        and not number
        and not old.get("advisers")
    ):
        return None
    selected = None
    keys = route(text)
    if phrase in (
        "am i becoming more consistent",
        "how am i doing against my target",
        "how does this month compare with last month",
        "which days have i been most successful at exercising",
    ) and (old.get("advisers") == ["fitness"] or "exercising" in phrase):
        keys = ("fitness",)
    if intent:
        prev = old.get("advisers", [])
        if old.get("analysis_scope") and (
            old["analysis_scope"]["day"] != str(day)
            or not adviser_ai.valid(c, cfg, old["analysis_scope"])
        ):
            return "Evidence or permissions changed. Please ask again."
        if old.get("meeting"):
            week, revision = old["meeting"]
            meeting = next(
                (
                    m
                    for m in history(c, 52)
                    if m["week"] == week and m["revision"] == revision
                ),
                None,
            )
            if not meeting:
                return "Meeting changed. Reopen /board."
            candidates = meeting["choices"]
            if number:
                n = {"first": 1, "second": 2, "third": 3}.get(number[1]) or int(
                    number[1]
                )
                if n > len(candidates):
                    return "Which numbered priority? Check /board."
                selected = n
            elif old.get("selected"):
                selected = old["selected"]
            elif len(candidates) == 1:
                selected = 1
            if selected:
                p = candidates[selected - 1]
                if p["key"] not in visible(c, cfg, day):
                    return "Review unavailable."
                state.update(selected=selected, meeting=old["meeting"])
                prev = [p["key"]]
            else:
                state.update(meeting=old["meeting"], advisers=prev)
                return "Which priority? Try ‘Explain the second one’."
        elif number or len(prev) > 1:
            return "Which recommendation? Open /board for numbered priorities or ask one adviser."
        if intent in ("trial", "reminder"):
            return "Please specify the subject. Use /experiments for a trial or /remind with a commitment number. Nothing scheduled."
        if old.get("assessment_ids") and not prev:
            from . import assessment

            now = datetime.combine(day, time(12), cfg.zone)
            result = assessment.evidence(c, cfg, now, "opportunity")
            if not result or result[2] != old.get("assessment_basis"):
                return "The leading opportunity or evidence changed. Use /assess again."
            body, packet, stamp, identity = result
            state.update(
                assessment_ids=identity[2][:50],
                assessment_basis=stamp,
                _reason="private",
            )
            if "protect" in packet["allowed"] or not packet["allowed"]:
                return body + " No further intervention suggested."
            return (
                body
                + "\n"
                + assessment.TRIALS["purpose" if intent == "challenge" else "simplify"]
            )
        if not prev:
            return "Which recommendation do you mean? Open /board or ask an adviser."
        keys = tuple(
            dict.fromkeys([*prev, *(["family"] if intent == "family" else [])])
        )
    if keys:
        state["_reason"] = "specialist"
        reports = consult(c, cfg, day, keys, explicit=keys == ("work",) and not intent)
        state["advisers"] = [r.specialist for r in reports]
        if not reports:
            return "This review is disabled or paused during leave."
        windows = []
        state["basis"] = {
            r.specialist: reasoning.digest(
                [r.references, r.metrics, r.suggestion, objective(c, r.specialist)]
            )
            for r in reports
        }
        if keys == ("fitness",) and "last month" in phrase:
            from .specialists import samples

            first = day.replace(day=1)
            prior = (first - DAY).replace(day=1)
            rows = samples(c, "exercise", day)
            if prior < day - 55 * DAY:
                rows += samples(c, "exercise", day - 56 * DAY)
            return f"Recorded exercise · {sum(r.day >= first for r in rows)} sessions this month to date vs {sum(prior <= r.day < first for r in rows)} in the whole previous month. Different coverage, no trend assumed."
        if "fitness" in keys and "football" in s and "count" in s:
            return "Playing football counts towards general exercise, but not a running target. Watching or organising does not count."
        if intent:
            focus = reports[0]
            if (
                old.get("basis")
                and old["basis"].get(focus.specialist)
                != state["basis"][focus.specialist]
            ):
                return "The evidence changed. Ask the adviser for a fresh review."
            if selected:
                windows.append(
                    f"Priority {selected} · {p['text']} · {p.get('reason', 'review')}"
                )
            elif focus.suggestion:
                windows.append("Proposal · " + focus.suggestion)
            if old.get("approach"):
                windows.append(
                    "Earlier approach · "
                    + (old.get("prior_action") or adviser_ai.ACTIONS[old["approach"]])
                )
            if intent == "saving":
                return "\n".join(
                    windows
                    + [
                        "No verified saving for this proposal. Compare effort before and after, including setup, checks and maintenance."
                    ]
                )
        if "fitness" in keys and re.search(
            r"\b(?:miles?|distance|kilometres?|km|pace)\b", s
        ):
            return "Distance and pace are unavailable. I can report recorded sessions and duration, but cannot infer miles from minutes."
        for r in reports:
            if r.specialist == "strategy" and r.references:
                for item in memory.facts(c, day, ["priority", "goal"])[:3]:
                    if item["id"] in r.references:
                        windows.append(
                            f"Local {item['kind']} #{item['id']} · {item['content']}"
                        )
            if value := objective(c, r.specialist):
                windows.append(
                    REGISTRY[r.specialist].name + " · local objective · " + value
                )
                if (
                    r.specialist == "fitness"
                    and r.metrics
                    and (
                        target := re.search(
                            r"\brun (\d+|one|two|three|four|five|six|seven) times? (?:a|per) week",
                            value.lower(),
                        )
                    )
                ):
                    windows.append(
                        f"Calendar week · recorded runs {r.metrics['runs']} · target {target[1]}."
                    )
        if (
            s.startswith("am i making progress")
            and "strategy" in keys
            and (recent := history(c, 1))
        ):
            windows.extend(
                [
                    "Latest decisions · owner reports",
                    *decisions(recent[0], visible(c, cfg, day)),
                ]
            )
        if intent:
            focus = next((r for r in reports if r.suggestion), None)
            if focus:
                windows.append(
                    {
                        "challenge": "Challenge · What would you give up to make room for this? Compare that cost with the alternative. "
                        + ALTERNATIVE[focus.specialist],
                        "explain": "Reason · " + focus.reason,
                        "inaction": "Leaving it unchanged avoids extra work. Review the same evidence next week before drawing a conclusion.",
                        "simplify": ALTERNATIVE[focus.specialist],
                        "family": "Check upcoming commitments first. Do not assume free time.",
                    }[intent]
                )
        factual = (
            s.startswith(
                (
                    "/",
                    "how many ",
                    "how much ",
                    "which days ",
                    "when ",
                    "how long ",
                    "show ",
                )
            )
            or "opportunities to exercise" in s
            or (intent and selected and not cfg.adviser_ai_enabled)
        )
        if not factual and "recover" in s:
            windows.append(
                "I cannot promise a saving. Measure a repeated step before and after a small change, including maintenance time."
            )
        if not factual and (
            reasoning.PRIVATE.search(text)
            or ("work" in keys and holidays.active(c, day)["away"] and len(keys) == 1)
        ):
            state["_reason"] = "private"
        elif not factual:
            request = intent or (
                "delegate"
                if "delegat" in s
                else "evaluate learning investment"
                if "aurora" in s
                else "what to stop"
                if "stop doing" in s
                else "strategic choice"
                if "in my position" in s
                else "time recovery"
                if "recover" in s
                else "exercise barriers"
                if "stop me" in s or "make time" in s
                else "balance"
                if len(keys) > 1
                else "review"
            )
            if intent and old.get("approach"):
                state["previous_approach"] = old["approach"]
            adviser_ai.stage(
                c, cfg, day, state, "adviser", request, question=text, old=old
            )
        if (
            "fitness" in keys
            and enabled(cfg, "fitness")
            and (
                "opportunities" in s
                or "schedule" in s
                or "make time" in s
                or "fit in" in s
            )
        ):
            from . import capacity

            next_week = day + (7 - day.weekday()) * DAY
            initial = len(windows)
            for offset in range(7):
                target = next_week + offset * DAY
                option = capacity.suggestion(c, cfg, target, minutes=30)
                if option.startswith("Possible"):
                    windows.append(f"{target:%a %d %b} · {option}")
                if len(windows) == initial + 3:
                    break
            if len(windows) == initial:
                windows.append("No clear window in the recorded schedule.")
        if intent and windows:
            return "\n".join(windows + [reports[0].summary])
        if keys == ("fitness",) and s.startswith("how many") and "month" in s:
            return (
                next(
                    line
                    for line in reports[0].observation.splitlines()
                    if line.startswith("Month to date")
                )
                if reports[0].metrics
                else reports[0].observation
            )
        if memory.pref(c, "advice_depth") == "concise" and not factual:
            return "\n".join(windows + [synthesis(reports)])
        return "\n".join(
            [
                *windows,
                *(REGISTRY[r.specialist].name + " · " + r.observation for r in reports),
                *([] if factual else ["Aurora · " + synthesis(reports)]),
            ]
        )


def review_due(c, cfg, day):
    if memory.mode(c, cfg, day) == "quiet" or holidays.active(c, day)["away"]:
        return
    allowed = visible(c, cfg, day)
    for m in history(c, 52):
        for i, p in enumerate(m["choices"], 1):
            if (
                p.get("notify")
                and p["key"] in allowed
                and p["status"] in ("accepted", "in progress")
                and p["review"] <= str(day)
            ):
                yield f"{m['week']}:{i}:{p['review']}"


def portfolio_questions(c, day, allowed):
    """One local discussion prompt outside the accepted priority list."""
    from . import portfolio

    if "engineering" in allowed:
        issue = c.execute(
            "SELECT id,job_id FROM incidents WHERE status='open' ORDER BY last_seen DESC LIMIT 1"
        ).fetchone()
        if issue:
            action = (
                "review the linked draft"
                if issue["job_id"]
                else "preview an investigation"
            )
            return [
                f"R{issue['id']} · Should we {action} before taking on more development? /incidents"
            ]
    for p in portfolio.projects(c, day):
        if p["state"] != "active" or (p["adviser"] and p["adviser"] not in allowed):
            continue
        if p["blocker"] or (p["review_on"] and p["review_on"] <= day):
            evidence = (
                f"{p['minutes']} recorded minutes this month (may overlap)"
                if p["minutes"] is not None
                else "investment unknown"
            )
            action = (
                "clear the blocker or pause"
                if p["blocker"]
                else "review the next milestone"
            )
            return [f"P{p['id']} · {evidence}. Should we {action}?"]
    idea = c.execute(
        """SELECT i.id FROM ideas i LEFT JOIN projects p ON p.id=i.project_id
        WHERE i.stage='captured' AND (p.state='active' OR i.project_id IS NULL)
        AND (i.adviser IS NULL OR i.adviser=ANY(%s)) AND (p.adviser IS NULL OR p.adviser=ANY(%s))
        ORDER BY p.priority DESC NULLS LAST,i.updated_at DESC,i.id LIMIT 1""",
        (list(allowed), list(allowed)),
    ).fetchone()
    return (
        [
            f"I{idea['id']} · Worth assessing before accepting more work? /idea {idea['id']}"
        ]
        if idea
        else []
    )
