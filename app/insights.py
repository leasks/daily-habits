import re
from collections import Counter
from datetime import datetime, timedelta

from . import memory
from .parsing import relative
from .review import daily, totals, window


def brief(c, rows, day, cfg, mode, promises):
    hidden = {
        r["topic"]
        for r in c.execute(
            "SELECT topic FROM automation_opportunities WHERE status IN ('DISMISSED','DEFERRED','IMPLEMENTED','VERIFIED')"
        )
    }
    body = daily(rows, day, cfg, mode, promises, hidden)
    if mode not in ("morning", "evening"):
        return body
    lines = [body]
    today = window(rows, day, day, cfg.zone)
    priorities = memory.facts(c, day, ["priority", "boundary"])
    if priorities:
        lines.append(
            "Keep in view · " + " / ".join(p["content"] for p in priorities[:3])
        )
    running = [a for a in rows if a.kind == "running"]
    if running:
        lines.append("Still open · " + running[-1].title[:100])
    if mode == "morning":
        cursor = datetime.combine(day, cfg.workday_start, cfg.zone)
        stop = datetime.combine(day, cfg.workday_end, cfg.zone)
        gaps = []
        for a in sorted(
            [a for a in today if a.start_at and a.end_at], key=lambda a: a.start_at
        ):
            start = a.start_at.astimezone(cfg.zone)
            end = a.end_at.astimezone(cfg.zone)
            if start >= stop or end <= datetime.combine(
                day, cfg.workday_start, cfg.zone
            ):
                continue
            if start < cursor and cursor > datetime.combine(
                day, cfg.workday_start, cfg.zone
            ):
                lines.append("Possible overlap · " + a.title[:60])
            if start - cursor >= timedelta(minutes=45):
                gaps.append((cursor, start))
            cursor = max(end, cursor)
        if stop - cursor >= timedelta(minutes=45):
            gaps.append((cursor, stop))
        if gaps and today:
            a, b = max(gaps, key=lambda pair: pair[1] - pair[0])
            lines.append(
                f"Possible focus window {a:%H:%M}–{b:%H:%M} based on recorded times only."
            )
        issues = Counter(
            a.topic for a in rows if a.frustration and 0 < (day - a.day).days <= 7
        )
        if issues and issues.most_common(1)[0][1] >= 2:
            lines.append(
                "Repeated friction last seven days · " + issues.most_common(1)[0][0]
            )
    else:
        protected = [
            a.title[:70]
            for a in today
            if a.status == "CONFIRMED" and (a.enjoyment or "Family" in a.category)
        ]
        if protected:
            lines.append("Worth protecting · " + protected[0])
        if priorities:
            lines.append(progress(today, priorities))
    return "\n".join(lines)


def progress(rows, facts):
    if not facts:
        return "No active priorities recorded. What matters most this week?"
    lines = []
    for f in facts[:3]:
        words = set(re.findall(r"\w{5,}", f["content"].lower())) - {
            "working",
            "getting",
            "spend",
            "doing",
        }
        hits = sum(
            bool(words.intersection(re.findall(r"\w+", a.title.lower())))
            for a in rows
            if a.status == "CONFIRMED"
        )
        lines.append(
            f"{f['content']} · {hits} possible match{'es' if hits != 1 else ''} in your logs. That alone can’t establish progress."
        )
    return "\n".join(lines)


def query(c, s, day, cfg, state):
    from .activities import history, promises, report

    if s.startswith(("/", "could we ", "what if ")):
        return None
    if not (
        s.endswith("?")
        or re.match(
            r"^(what|how|where|when|have i|did i|can you|why|which|should i)\b", s
        )
    ):
        return None
    if "committed" in s or "promised" in s:
        return "\n".join(a.title for a in promises(c)) or "No open promises."
    if "focus" in s and "tomorrow" in s:
        return report(c, day + timedelta(days=1), cfg, "morning")
    if "did i do" in s or "done today" in s:
        try:
            target = relative(s, day)
        except ValueError:
            return "Which date did you mean?"
        return report(c, target, cfg, target.strftime("%a %d %b"))
    start = day - timedelta(days=day.weekday())
    rows = history(c, day, cfg)
    if "compare" in s and "last week" in s:

        def measured(lo, hi):
            return sum(totals(rows, lo, hi, cfg.zone)[0].values())

        return f"Timed work and personal activities · {measured(start, day)} minutes this week versus {measured(start - timedelta(days=7), day - timedelta(days=7))} over the same weekdays last week. Only confirmed intervals included."
    if "how much time" in s or "how many hours" in s:
        first = (
            start
            if "this week" in s
            else day
            if "today" in s
            else day - timedelta(days=6)
        )
        project = next(
            (
                p.strip()
                for p in cfg.projects.split(",")
                + [r["content"] for r in memory.facts(c, day, ["project"])]
                if p.strip() and p.strip().lower() in s
            ),
            None,
        )
        if project:
            rows = [a for a in rows if a.project == project]
        elif "meeting" in s:
            rows = [
                a
                for a in rows
                if "meeting" in a.title.lower() and "prepar" not in a.title.lower()
            ]
        elif "admin" in s:
            state["admin"] = True
            rows = [a for a in rows if a.category == "Administration"]
        elif " on " in s:
            return "Which tracked project do you mean?"
        timed, loose = totals(rows, first, day, cfg.zone)
        planned = sum(a.status == "PLANNED" for a in window(rows, first, day, cfg.zone))
        return f"Since {first:%d %b} · {sum(timed.values())} timed minutes, {sum(loose.values())} minutes without confirmed timing (may overlap). {planned} plans excluded."
    if (
        "enjoy" in s
        or "frustrat" in s
        or "complain" in s
        or "repeating" in s
        or "wasting" in s
    ):
        group = Counter(
            a.topic
            for a in rows
            if a.day >= day - timedelta(days=13)
            and a.status != "PLANNED"
            and (
                a.enjoyment
                if "enjoy" in s
                else True
                if "repeating" in s
                else a.frustration
            )
        )
        items = [
            f"{key} ({n})"
            for key, n in group.most_common(5)
            if n > 1 or "repeating" not in s
        ]
        return ("Friction isn’t necessarily waste. " if "wasting" in s else "") + (
            "Past fortnight · " + ", ".join(items)
            if items
            else "Too little evidence for a pattern yet."
        )
    if "neglect" in s or "priorit" in s:
        return progress(
            window(rows, start, day, cfg.zone),
            memory.facts(c, day, ["priority", "goal", "boundary"]),
        )
    if "delegat" in s:
        return listed(c, day, "DELEGATE")
    if "automat" in s:
        return report(c, day, cfg, "week", True) + "\nThere’s no verified saving yet."
    if (
        cfg.coaching
        and cfg.openai_api_key
        and cfg.daily_budget
        and s.startswith(
            (
                "how should",
                "how could",
                "should i",
                "what would you recommend",
                "how can i",
            )
        )
    ):
        state["advice"] = True
        return "Advice pending."
    return "I can’t establish that from your logs. Try /today, /priorities or /coach leadership followed by your question."


def listed(c, day, action=None):
    c.execute(
        "UPDATE automation_opportunities SET status='IDENTIFIED',revisit=NULL WHERE status='DEFERRED' AND revisit<=%s",
        (day,),
    )
    rows = c.execute("""SELECT * FROM automation_opportunities WHERE status IN ('IDENTIFIED','APPROVED','INVESTIGATING')
     ORDER BY updated_at DESC LIMIT 40""").fetchall()
    return (
        "\n".join(
            f"{r['topic']} · {r['status'].lower()} · {r['details']['next']}"
            for r in rows
            if not action or r["details"]["action"] == action
        )
        or "No matching opportunity yet."
    )
