"""Local, high-level work observations. No transcript in the activity title."""

import re
from collections import Counter
from datetime import date, timedelta
from secrets import token_hex

from psycopg.types.json import Jsonb

from . import signals
from .durations import normalise
from .parsing import Activity, duration

AREAS = {
    "Strategic leadership": "strateg|long.term planning",
    "People leadership": "leadership|one.to.one|coaching|people",
    "Stakeholder management": "stakeholder",
    "Delivery and execution": "delivery|execution|implementation",
    "Operational management": "operational|operations|unexpected|issue|unplanned|interrupt|incident",
    "Governance and controls": "governance|controls",
    "Reporting": "report|weekly figures",
    "Administration": "admin|paperwork",
    "Learning and development": "learn|training|development",
    "Other": "(?!)",
}
FORMATS = {
    "Meeting": "meeting|calls?|stand.up",
    "Unplanned interruption": "unexpected|interrupt|unplanned",
    "Conversation": "chat|conversation",
    "Preparation": "prepar|pulling together",
    "Research": "research",
    "Administration": "admin",
    "Focused work": "focus|deep work",
}
PROMPT = (
    "How was your working day?\nSend a short voice note or text about time, achievements, friction or delegation. "
    "Keep it high-level. Omit names, clients, confidential projects, figures and incident details."
)
STEPS = {
    "prompt": (
        PROMPT,
        ["Voice or text", "Quick check-in", "Already logged", "Day off", "Skip today"],
    ),
    "meetings": (
        "Meeting time?",
        ["None", "Under 2 hours", "2–4 hours", "4–6 hours", "Over 6 hours", "Unknown"],
    ),
    "areas": (
        "Main work areas? Select any, then continue.",
        [*AREAS, "Continue", "Skip"],
    ),
    "energy": ("Energy?", ["High", "Normal", "Drained", "Skip"]),
    "improve": (
        "One improvement?",
        [
            "Eliminate",
            "Simplify",
            "Automate",
            "Delegate",
            "Nothing today",
            "Add a note",
            "Skip",
        ],
    ),
}


def labels(cfg):
    names = [x.strip() for x in cfg.workday_categories.split(",") if x.strip()]
    return (
        dict(zip(AREAS, names)) if len(names) == len(AREAS) else {x: x for x in AREAS}
    )


def classify(s):
    purpose = next((k for k, v in AREAS.items() if re.search(v, s)), "Other")
    form = next(
        (k for k, v in FORMATS.items() if re.search(r"\b(?:" + v + ")", s)), None
    )
    return purpose, form


def component(day, purpose, form, cfg, **kwargs):
    title = labels(cfg)[purpose]
    if form and title != form:
        title = form if purpose == "Other" else title + " · " + form
    return Activity(
        day=day,
        source_type="workday",
        status="OBSERVED",
        category=labels(cfg)[purpose],
        title=title,
        topic="reporting" if purpose == "Reporting" else "work " + title.lower(),
        work_format=form,
        **kwargs,
    )


def parse_work(text, day, cfg):
    s = normalise(text.lower().replace("’", "'"))
    s = re.sub(r"ago,?\s+lasted ", "ago lasted ", s)
    s = re.sub(r"\b(including|of which)\b", r", \1", s)
    s = re.sub(r"\b(?:half a day|half day|half-day)\b", "partial day", s)
    s = re.sub(r"\b(?:nearly|roughly|circa|about)\b", "around", s)
    for n, word in enumerate(
        ("six", "seven", "eight", "nine", "ten", "eleven", "twelve"), 6
    ):
        s = re.sub(r"\b" + word + r"\b", str(n), s)
    s = re.sub(
        r"between (\w+) and (\w+) (hours?|minutes?)",
        lambda m: (
            str(duration(m[1] + " minutes"))
            + "-"
            + str(duration(m[2] + " minutes"))
            + " "
            + m[3]
        ),
        s,
    )
    s = re.sub(r"\s+(including|of which|within) ", r";\1 ", s)
    parts = re.split(
        r"[;,\n.!]+|\s+(?:then |and )(?=(?:about |around |another |roughly |spent |an? |one |two |three |four |five |half |\d))",
        s,
    )
    rows = []
    for part in parts:
        if not part.strip():
            continue
        purpose, form = classify(part)
        minutes = duration(part)
        if minutes is not None and minutes > 1440:
            minutes = None
        band = re.search(
            r"\b(?:(?:under|over|less than|more than) |\d+\s*(?:[-–]|to)\s*)\d+ (?:hours?|minutes?)\b",
            part,
        )
        if band:
            minutes = None
        if (
            rows
            and re.search("useful|worthwhile", part)
            and purpose == "Other"
            and not form
            and minutes is not None
        ):
            parent = rows[-1]
            if parent.minutes is not None and minutes <= parent.minutes:
                parent.useful_minutes = minutes
            continue
        flags = signals.extract(part)
        if "too much" in part and not signals.NEGATIVE.search(part):
            flags.setdefault("delegation", True)
        if re.search("frustrat|drain|too much", part) and not re.search(
            r"\b(no|not|nothing)\b", part
        ):
            flags["frustration"] = True
        if not re.search(r"\b(no|not|nothing)\b", part):
            if "drain" in part or "low energy" in part:
                flags["energy"] = "Drained"
            elif "high energy" in part or "energised" in part:
                flags["energy"] = "High"
            elif "normal energy" in part:
                flags["energy"] = "Normal"
        if "useful" in part:
            flags["perceived_value"] = "Limited" if "not useful" in part else "Useful"
        if re.search("achieved|finished|completed|delivered", part):
            flags["kind"] = "achievement"
        if (
            minutes is None
            and not band
            and not flags
            and not form
            and purpose == "Other"
        ):
            continue
        if rows and re.fullmatch(r"\s*(?:really |very )?frustrating\s*", part):
            rows[-1].frustration = True
            continue
        prior = next(
            (
                a
                for a in reversed(rows)
                if a.category == labels(cfg)[purpose]
                and (not form or form == a.work_format)
            ),
            None,
        )
        if (
            rows
            and purpose == "Other"
            and not form
            and not minutes
            and not band
            and signals.extract(part)
        ):
            prior = rows[-1]
        if prior and minutes is None and not band:
            for name, value in flags.items():
                if name not in signals.ACTIONS or getattr(prior, name) is not False:
                    setattr(prior, name, value)
            continue
        if (
            prior
            and prior.minutes is None
            and not prior.work_band
            and form == prior.work_format
        ):
            rows.remove(prior)
        subset = None
        if re.search(
            "part of|during|within|overlap|included in|including|of which|of those",
            part,
        ):
            subset = (
                "possible overlap"
                if re.search("maybe|possible|might", part)
                else "included elsewhere"
            )
            if purpose != "Other" and "meeting" in part:
                form = None
        rows.append(
            component(
                day,
                purpose,
                form,
                cfg,
                minutes=minutes,
                work_band=band[0] if band else None,
                confidence="estimated"
                if re.search("around|about|probably|roughly|approx|estimated", part)
                else "reported",
                work_subset=subset,
                **flags,
            )
        )
    if sum(a.minutes or 0 for a in rows if not a.work_subset) > 1440:
        for a in rows:
            a.work_subset = "possible overlap"
    return rows or [component(day, "Other", None, cfg)]


def entries(c, first, last):
    return [
        Activity.model_validate(r)
        for r in c.execute(
            """SELECT * FROM activities WHERE source_type='workday'
             AND NOT cancelled AND day BETWEEN %s AND %s ORDER BY day,id""",
            (first, last),
        )
    ]


def fmt(n):
    h, m = divmod(n, 60)
    return f"{h}h {m:02}m" if h and m else f"{h}h" if h else f"{m}m"


def summary(rows, weekly=False):
    if not rows:
        return ""
    from .review import evidence

    counted = list(evidence(rows))
    total = sum(a.minutes for a in counted)
    if total == 0 and any(a.minutes is None for a in rows):
        counted = []
    estimate = any(a.confidence == "estimated" for a in counted)
    days = len({a.day for a in rows})
    header = (
        f"Professional · {days} workday(s) reported"
        if weekly
        else f"Workday · {rows[0].day}"
    )
    lines = [
        header
        + " · "
        + (
            ("approximately " if estimate else "") + fmt(total)
            if counted
            else "total unknown"
        )
    ]
    if not weekly:
        for a in rows[:12]:
            length = a.work_band or (
                fmt(a.minutes) if a.minutes is not None else "unknown"
            )
            lines.append(
                f"#{a.id} {a.title} · "
                + ("≈" if a.confidence == "estimated" else "")
                + length
                + (" · " + a.work_subset if a.work_subset else "")
                + (
                    f" ({fmt(a.useful_minutes)} useful within this)"
                    if a.useful_minutes
                    else ""
                )
            )
    else:
        amounts = Counter()
        for a in counted:
            amounts[a.category] += a.minutes
        interruptions = sum(
            a.minutes for a in counted if a.work_format == "Unplanned interruption"
        )
        if interruptions:
            lines.append("Unplanned within total · " + fmt(interruptions))
        if estimate:
            lines.append(
                "Reported "
                + fmt(sum(a.minutes for a in counted if a.confidence != "estimated"))
                + " + estimated "
                + fmt(sum(a.minutes for a in counted if a.confidence == "estimated"))
            )
        if amounts:
            lines.append(
                "Purpose · " + ", ".join(f"{k} {fmt(v)}" for k, v in amounts.items())
            )
        meetings = [a for a in counted if a.work_format == "Meeting"]
        if meetings:
            lines.append(
                "Meetings within total · " + fmt(sum(a.minutes for a in meetings))
            )
        useful = sum(a.useful_minutes or 0 for a in meetings)
        if useful:
            lines.append("Reported useful within meetings · " + fmt(useful))
        ranges = [a.work_band for a in rows if a.work_band]
        if ranges:
            lines.append("Meeting/work ranges excluded · " + ", ".join(ranges[:7]))
        if any(a.minutes is None or a.work_subset for a in rows):
            lines.append("Unknown durations and overlaps excluded.")
        lines.append("Partial evidence only. Keep separate from other logs.")
        if days < 3:
            lines.append("Too few days for a trend.")

    def suggested(a, key):
        return (
            a.title
            if getattr(a, key)
            and signals.supported([r for r in rows if r.topic == a.topic], key)
            else None
        )

    for name, select in [
        ("Energy", lambda a: a.energy),
        ("Friction", lambda a: a.title if a.frustration else None),
        ("Win", lambda a: a.title if a.kind == "achievement" else None),
        ("Possible delegation", lambda a: suggested(a, "delegation")),
        ("Possible automation", lambda a: suggested(a, "automation")),
    ]:
        hits = Counter(x for a in rows if (x := select(a)))
        if hits:
            lines.append(
                name
                + " · "
                + ", ".join(f"{k} ×{v}" if v > 1 else k for k, v in hits.most_common(3))
            )
    return "\n".join(lines)


def save_step(c, day, step, answers=None):
    nonce = token_hex(8)
    c.execute(
        """INSERT INTO work_checkins(user_id,day,step,nonce,answers) VALUES(aurora_uid(),%s,%s,%s,%s)
      ON CONFLICT(user_id,day) DO UPDATE SET step=excluded.step, nonce=excluded.nonce,
      answers=excluded.answers,updated_at=now()""",
        (day, step, nonce, Jsonb(answers or {})),
    )
    return nonce


def buttons(c, day, step, state, cfg, answers=None):
    answers = answers or {}
    nonce = save_step(c, day, step, answers)
    prompt, choices = STEPS[step]
    options = []
    for i, label in enumerate(choices):
        caption = labels(cfg).get(label, label)
        if label in answers.get("areas", []):
            caption = "✓ " + caption
        options.append({"text": caption[:60], "callback_data": f"wd:{day}:{nonce}:{i}"})
    state.update(
        work_prompt=str(day),
        keyboard={
            "inline_keyboard": [options[i : i + 2] for i in range(0, len(options), 2)]
        },
    )
    return prompt


def store(c, day, rows, ref, state, answers=None):
    from .activities import insert

    if entries(c, day, day):
        return "Already logged. Use /workday to review or /correct ID 30 minutes."
    for i, a in enumerate(rows):
        a.source_ref = f"{ref}:{i}"
        insert(c, a)
    save_step(c, day, "complete", answers)
    state.update(work_day=str(day))
    return summary(rows)


def callback(c, data, now, cfg, ref, state):
    day = now.astimezone(cfg.zone).date()
    _, stamp, nonce, index = data.split(":")
    stale = "That check-in has expired. Try /workday."
    if not cfg.workday_enabled or stamp != str(day):
        return stale
    row = c.execute(
        "SELECT * FROM work_checkins WHERE day=%s AND nonce=%s FOR UPDATE", (day, nonce)
    ).fetchone()
    if not row or row["step"] not in STEPS:
        return stale
    step, answers = row["step"], row["answers"]
    choices = STEPS[step][1]
    if int(index) >= len(choices):
        return stale
    pick = choices[int(index)]
    if step == "prompt":
        if pick == "Quick check-in":
            return buttons(c, day, "meetings", state, cfg)
        if pick == "Voice or text":
            save_step(c, day, "text")
            state.update(work_input=str(day))
            return PROMPT
        save_step(c, day, pick)
        return pick + " recorded for today."
    if step == "meetings":
        answers["band"] = pick
        return buttons(c, day, "areas", state, cfg, answers)
    if step == "areas":
        selected = answers.setdefault("areas", [])
        if pick in AREAS:
            if pick in selected:
                selected.remove(pick)
            else:
                selected.append(pick)
            return buttons(c, day, "areas", state, cfg, answers)
        if pick == "Skip":
            answers["areas"] = []
        return buttons(c, day, "energy", state, cfg, answers)
    if step == "energy":
        answers["energy"] = None if pick == "Skip" else pick
        return buttons(c, day, "improve", state, cfg, answers)
    answers["improve"] = pick
    band = answers["band"]
    rows = [
        component(
            day,
            "Other",
            "Meeting",
            cfg,
            work_band=band if band not in ("None", "Unknown") else None,
            minutes=0 if band == "None" else None,
        )
    ]
    rows.extend(component(day, p, None, cfg) for p in answers["areas"])
    if pick in ("Eliminate", "Simplify", "Automate", "Delegate"):
        rows.append(
            Activity(
                day=day,
                source_type="workday",
                status="OBSERVED",
                kind="idea",
                topic="work process",
                title=pick + " · area unspecified",
                automation=pick == "Automate",
                delegation=pick == "Delegate",
            )
        )
    if answers["energy"]:
        rows.append(
            Activity(
                day=day,
                source_type="workday",
                status="OBSERVED",
                title="Overall energy",
                topic="work energy",
                energy=answers["energy"],
            )
        )
    result = store(c, day, rows, ref, state, answers)
    if pick == "Add a note":
        state["work_note"] = str(day)
        result += "\nSend one high-level note. Leave out confidential details."
    return result


def correction(c, s, day, when, state, cfg):
    from .activities import change

    rows = entries(c, when, when)
    if not rows:
        return None
    if re.fullmatch(r"(?:actually[ ,]+)?that was (yesterday|today)[.!]?", s):
        dest = day - timedelta(days=int("yesterday" in s))
        if dest == when:
            return "That debrief is already on that date."
        if entries(c, dest, dest):
            return (
                "There is already a debrief for yesterday."
                if dest != day
                else "There is already a debrief for today."
            )
        for a in rows:
            change(c, a, "work date", day=dest)
        save_step(c, dest, "complete")
        c.execute("DELETE FROM work_checkins WHERE day=%s", (when,))
        when = dest
    elif "useful" in s and "meeting" in s and (n := duration(s)) is not None:
        meetings = [a for a in rows if a.work_format == "Meeting" and not a.work_subset]
        if (
            len(meetings) != 1
            or meetings[0].minutes is None
            or n > meetings[0].minutes
            or "not useful" in s
        ):
            return "Check the meeting total and specify useful minutes within it."
        change(c, meetings[0], "work usefulness", useful_minutes=n)
    elif "nothing particularly frustrating" in s:
        for a in rows:
            if a.frustration:
                change(c, a, "work friction", frustration=False)
    elif re.search(r"part of|during|overlap|only |actually|in the end", s) or (
        signals.extract(s) and not duration(s)
    ):
        purpose, form = classify(s)
        matches = [
            a
            for a in rows
            if (
                a.category == labels(cfg)[purpose]
                if purpose != "Other"
                else form and a.work_format == form
            )
        ]
        if not matches and not form and purpose == "Other":
            if (
                len(rows) == 1
                and signals.extract(s)
                and re.search(r"\b(this|it|that)\b", s)
            ):
                matches = rows
            else:
                return None
        if len(matches) != 1:
            return "Which work entry? Use /correct ID 30 minutes."
        a = matches[0]
        if re.search("part of|during|overlap", s):
            change(
                c,
                a,
                "work overlap",
                work_subset="possible overlap"
                if re.search("might|maybe|possible", s)
                else "included elsewhere",
            )
        elif (intent := signals.extract(s)) and not duration(s):
            change(c, a, "work preference", **intent)
        elif (n := duration(s)) is not None and n <= 1440:
            change(
                c,
                a,
                "work minutes",
                minutes=n,
                work_band=None,
                confidence="reported",
                useful_minutes=a.useful_minutes
                if (a.useful_minutes or 0) <= n
                else None,
            )
        else:
            return "Use /correct ID 30 minutes."
    else:
        return None
    state["work_day"] = str(when)
    return summary(entries(c, when, when))


def respond(c, s, day, cfg, ref, old, state):
    if not cfg.workday_enabled:
        return "Workday capture is disabled." if s.startswith("/workday") else None
    if s.startswith(("/workday correct yesterday ", "/workday correct today ")):
        when = day - timedelta(days=int(s.startswith("/workday correct yesterday ")))
        return (
            correction(c, "actually " + s.split(" ", 3)[3], day, when, state, cfg)
            or "No matching work entry. Check the day and category."
        )
    if s == "/workday":
        rows = entries(c, day, day)
        if rows:
            state["work_day"] = str(day)
            return summary(rows)
        return buttons(c, day, "prompt", state, cfg)
    if s in (
        "/workday skip",
        "/workday off",
        "day off",
        "skip today",
        "already logged",
    ):
        save_step(c, day, s)
        return "No work prompt today."
    if s.startswith("/") and not s.startswith("/workday "):
        return None
    from .intelligence import mode

    # Do not turn an open strategic question into a debrief just because it mentions delegation.
    work_query = mode(c, cfg) in ("legacy", "local") or re.search(
        r"work ?day|at work|this week|last week|yesterday|today|how (?:many|much|long)|my meetings|my reporting|unplanned time",
        s,
    )
    if (
        work_query
        and re.match(r"^(how|what|am i|is my|which)\b", s)
        and re.search(
            "meeting|strateg|reporting|delegat|drain|unplanned|compare|three hours", s
        )
    ):
        start = day - timedelta(days=day.weekday())
        current = entries(c, start, day)
        msg = summary(current, True) or "No workdays reported this week."
        if "compare" in s:
            msg += "\nLast week, same weekdays\n" + (
                summary(
                    entries(c, start - timedelta(days=7), day - timedelta(days=7)), True
                )
                or "No reports."
            )
        if "delegat" in s:
            candidates = [
                a
                for a in current
                if a.delegation
                and signals.supported(
                    [r for r in current if r.topic == a.topic], "delegation"
                )
            ]
            if candidates:
                msg += f"\nTrial a handover for #{candidates[0].id}. Agree the outcome and review one run."
            else:
                msg += "\nNo explicit handover candidate in these observations."
        if "reporting" in s:
            n = len({a.day for a in current if a.topic == "reporting"})
            if n >= 2:
                msg += f"\nReporting on {n} days. Test one shared template and compare preparation time."
            else:
                msg += "\nToo little repeated reporting to judge the burden."
        if "three hours" in s or "stopping" in s:
            msg += "\nNo proven saving or cause. Trial one change and measure it."
        return msg
    if old.get("work_question") and re.match(
        r"^(gather|collect|produc|writ|compil)", s
    ):
        stage = "gathering" if s.startswith(("gather", "collect")) else "writing"
        c.execute(
            """UPDATE work_checkins SET answers=answers||%s WHERE day=%s""",
            (Jsonb({"reporting": stage}), date.fromisoformat(old["work_day"])),
        )
        state["work_day"] = old["work_day"]
        return (
            "Reporting · "
            + stage
            + " recorded. "
            + (
                "Try a shared input template."
                if stage == "gathering"
                else "Try a reusable report outline."
            )
        )
    if old.get("work_day") and not s.startswith("/"):
        msg = correction(c, s, day, date.fromisoformat(old["work_day"]), state, cfg)
        if msg:
            return msg
    if old.get("work_note") == str(day):
        rows = parse_work(s, day, cfg)
        for i, a in enumerate(rows):
            from .activities import insert

            a.source_ref = f"{ref}:{i}"
            a.work_subset = "supplementary note"
            insert(c, a)
        state["work_day"] = str(day)
        return "Added a high-level note without adding time."
    if not (
        old.get("work_input") == str(day)
        or re.search(
            r"^(/workday |workday\b|work day\b|work debrief\b|my working day|pretty meeting.heavy|today at work|at work today)|hours? of meetings.*report",
            s,
        )
        or (
            old.get("work_prompt") == str(day)
            and re.search("meeting|report|strateg|today at work|working day", s)
        )
    ):
        return None
    when = day - timedelta(days=int("yesterday" in s))
    rows = parse_work(s.removeprefix("/workday "), when, cfg)
    result = store(c, when, rows, ref, state)
    if state.get("work_day") and any(
        a.topic == "reporting" and a.delegation and not signals.protected(a)
        for a in rows
    ):
        state["work_question"] = True
        result += "\nIs the main difficulty gathering information or producing the final report?"
    return result
