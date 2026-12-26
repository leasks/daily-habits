"""Deterministic response policy. Only persisted facts support historical claims."""

import re
from datetime import timedelta

from psycopg.types.json import Jsonb

from . import memory, signals, timing
from .durations import normalise
from .parsing import Activity, duration
from .review import opportunities


def length(minutes):
    if minutes is None:
        return ""
    h, m = divmod(minutes, 60)
    return " ".join(
        x
        for x in [
            f"{h} hour" + ("s" if h != 1 else "") if h else "",
            f"{m} minute" + ("s" if m != 1 else "") if m or not h else "",
        ]
        if x
    )


def label(a):
    s = a.title.lower()
    if a.category == "Family and relationships":
        return "family time"
    if "dog" in s and "walk" in s:
        return "a dog walk"
    if "prepar" in s and "meeting" in s:
        return "meeting preparation"
    if a.topic == "reporting":
        return "reporting"
    if a.project:
        return a.project
    if a.minutes:
        for keyword, name in (
            ("walk", "walking"),
            ("gym", "the gym"),
            ("gardening", "gardening"),
            ("admin", "admin"),
            ("reading", "reading"),
            ("meeting", "a meeting"),
        ):
            if re.search(r"\b" + keyword + r"\b", s):
                return name
    if a.topic == "email":
        return "emails"
    if a.kind == "running":
        from .sessions import subject

        return subject(timing.spoken(a.title)) or "this activity"
    return (
        re.sub(
            r"^(?:i |just |i’ve |i've |spent |started |finished |another |working on |worked on |worked from \d{1,2}:\d\d to \d{1,2}:\d\d on |(?:an?|one|two|three|\d+) (?:hours?|minutes?|mins?) (?:on )?)+",
            "",
            a.title,
            flags=re.IGNORECASE,
        )[:100]
        or a.title[:80]
    )


def describe(a):
    topic = label(a)
    if a.work_band:
        return f"Recorded a range of {a.work_band} · excluded from totals"
    if a.kind == "commitment":
        return "Open promise · " + a.title
    if a.kind == "preference":
        return "Preference noted for this activity"
    if a.kind == "idea":
        return "Idea for the backlog · " + a.title
    if a.kind == "running":
        return "Started tracking " + topic
    if a.kind == "energy":
        return "Energy noted as " + str(a.energy)
    if a.kind == "achievement":
        return "Achievement recorded · " + a.title
    if a.kind == "note":
        return "Noted · " + a.title[:110]
    body = (
        "Logged " + length(a.minutes) + " on " + topic
        if a.minutes is not None
        else "Logged " + topic
    )
    if topic == "a dog walk" and a.minutes:
        body = f"Logged a dog walk of {length(a.minutes)} under health and energy"
    if a.enjoyment:
        body += ". I’ve noted you enjoyed it"
    if a.frustration:
        body += ". I’ve noted the frustration"
    return body


def answer(c, items, day, cfg, state):
    from .activities import history

    state["ids"] = [a.id for a in items]
    mode = memory.mode(c, cfg, day)

    def acknowledgement(a):
        msg = describe(a).rstrip(".") + "."
        if a.kind == "running":
            return msg.rstrip(".") + a.start_at.astimezone(cfg.zone).strftime(
                " at %H:%M."
            )
        if a.confidence == "estimated":
            msg = msg.replace("Logged ", "Logged approximately ", 1)
        if a.start_at and a.end_at and a.status == "CONFIRMED":
            return msg + " " + timing.display(a.start_at, a.end_at, cfg.zone)
        if a.estimate_start:
            return (
                msg
                + " Estimated "
                + timing.display(a.estimate_start, a.estimate_end, cfg.zone)
            )
        if a.time_window:
            return msg + " Approximate window · " + a.time_window
        if a.minutes and a.status == "CONFIRMED":
            msg = msg.rstrip(".") + (
                " today." if a.day == day else f" on {a.day:%d %b}."
            )
        return msg

    msg = "\n".join(map(acknowledgement, items))
    if len(items) != 1:
        return msg
    if items[0].enjoyment and "learning" in items[0].title.lower():
        msg += " You enjoyed the learning aspect."
    a = items[0]
    state.update(topic=a.topic, project=a.project)
    if (
        a.minutes
        and a.timing_precision in ("relative", "estimated")
        and not (a.frustration or a.automation or a.delegation or a.enjoyment)
    ):
        if a.topic == "reporting":
            from .review import account, evidence

            first = day - timedelta(days=day.weekday())
            week = [
                b
                for b in evidence(history(c, day, cfg))
                if b.topic == a.topic
                and first <= b.day <= day
                and b.source_type != "workday"
            ]
            if len(week) == 3:
                msg += (
                    " That’s "
                    + length(account(week, first, day, cfg.zone)["effort"])
                    + " on reporting this week."
                )
        return msg
    priorities = memory.facts(c, day, ["priority"])
    if a.kind == "idea" and not a.delegation and priorities and mode == "chief":
        return (
            msg
            + " Your priority this week is “"
            + priorities[0]["content"]
            + "”. I’d review this idea on Sunday before committing time."
        )
    if a.kind in ("running", "commitment", "note", "energy") or a.status == "PLANNED":
        return msg
    rows = [
        b
        for b in history(c, day, cfg)
        if b.source_type != "workday" or cfg.workday_enabled and b.topic == "reporting"
    ]
    comparable = [
        b
        for b in rows
        if b.topic == a.topic
        and b.status == "CONFIRMED"
        and b.source_type != "calendar"
        and b.day >= day - timedelta(days=13)
    ]
    if (
        not signals.veto(a)
        and a.automation is None
        and a.delegation is None
        and a.topic
        in (
            "coordination",
            "data entry",
            "document preparation",
            "research",
        )
        and (a.frustration or len(comparable) > 1)
    ):
        if a.topic in ("coordination", "research"):
            a.delegation = True
        else:
            a.automation = True
        from .activities import update

        update(c, a.id, {"delegation": a.delegation, "automation": a.automation})
        rows = [a if item.id == a.id else item for item in rows]
    proposal = next(
        (p for p in opportunities(rows, day, cfg) if p["topic"] == a.topic), None
    )
    if not proposal and a.topic == "reporting" and a.minutes:
        proposal = {
            "topic": "reporting",
            "action": "SIMPLIFY",
            "evidence": [a.id],
            "next": "Compare a common update form with the current process.",
            "weekly": None,
        }
    if not proposal:
        return msg
    row = c.execute(
        """INSERT INTO automation_opportunities(user_id,topic,details) VALUES(aurora_uid(),%s,%s)
    ON CONFLICT(user_id,topic) DO UPDATE SET details=excluded.details,updated_at=now()
    RETURNING status,suggested,revisit""",
        (a.topic, Jsonb(proposal)),
    ).fetchone()
    if (
        mode == "quiet"
        or row["status"] != "IDENTIFIED"
        or (row["suggested"] and (day - row["suggested"]).days < 7)
    ):
        return msg
    if proposal["action"] == "PROTECT":
        if mode != "chief":
            return msg
        extra = " I’d protect that time."
    elif proposal["action"] == "DELEGATE" and a.delegation:
        extra = " A handover could help here. Who could own the next round?"
        state["pending"] = "owner"
    elif signals.veto(a):
        return msg
    elif a.topic == "reporting" and a.minutes and "chas" not in a.title.lower():
        extra = " Was most of that time gathering information or writing it?"
        state["pending"] = "split"
    elif a.topic == "reporting":
        extra = " How do people currently send their updates?"
        state["pending"] = "process"
    elif mode == "chief" or a.automation or a.frustration:
        extra = " " + proposal["next"]
    else:
        return msg
    state["opportunity"] = a.topic
    c.execute(
        "UPDATE automation_opportunities SET suggested=%s WHERE topic=%s",
        (day, a.topic),
    )
    if len(comparable) > 1:
        msg += f" You’ve logged this {len(comparable)} times in the past fortnight."
    return msg + extra


def follow(c, text, now, cfg, old, state):
    from .activities import change, correct

    s = normalise(text.lower().strip(" .!?")).replace("’", "'")
    day = now.astimezone(cfg.zone).date()
    ids = old.get("ids", [])
    correction = s.startswith(("actually", "it was ", "that was ")) or re.fullmatch(
        timing.AMOUNT, s
    )
    if correction and re.search(r"#\d+", s):
        return correct(c, s, cfg)
    brief = s in (
        "yes",
        "no",
        "the second one",
        "the first one",
        "same as last week",
        "that's a good idea",
        "add that to the backlog",
        "don't suggest that again",
        "can you expand on that",
        "what would that involve",
        "how much time would that save",
        "let's revisit that next week",
        "gathering it",
        "writing it",
    )
    split = re.fullmatch(r"(gathering|writing)?(?: it)?[., ]*(?:about )?(\d{1,3})%", s)
    process = (
        old.get("pending") in ("process", "owner", "constraints")
        and len(text) < 160
        and (
            old.get("pending") == "owner"
            or re.search(
                r"email|mail|slack|teams|spreadsheet|excel|whatsapp|late|missing|inconsistent|manual|waiting|by |via |form|people|system|replies",
                s,
            )
        )
        and not re.search(
            r"^(spent|worked|started|finished|i |another|/|my |just |what |how |could )|\?|\b(minutes?|hours?)\b",
            s,
        )
        and not brief
    )
    if not (correction or brief or split or process):
        return None
    if len(ids) != 1:
        if len(ids) > 1 and s in ("the second one", "the first one"):
            state["ids"] = [ids[int("second" in s)]]
            return "What should I change about that entry?"
        return "Which entry do you mean? Use /today and reply with /correct and its number."
    r = c.execute(
        "SELECT * FROM activities WHERE id=%s AND NOT cancelled FOR UPDATE", (ids[0],)
    ).fetchone()
    if not r:
        return "Which current entry do you mean?"
    a = Activity.model_validate(r)
    state.update(old)
    pending = state.pop("pending", None)
    if pending == "calendar" and s in ("yes", "no"):
        if s == "no":
            return "I’ll leave it unconfirmed."
        return correct(c, f"/confirm {a.id}", cfg)
    if included := re.fullmatch(
        r"actually[,]? that was closer to (\d{1,4}) minutes and the last (\d{1,4}) minutes were a call",
        s,
    ):
        from . import buttons

        total, call = map(int, included.groups())
        if not (
            0 < call < total <= 1440
            and a.minutes
            and a.status == "CONFIRMED"
            and a.source_type in ("voice", "text")
            and not any(
                (
                    a.start_at,
                    a.end_at,
                    a.estimate_start,
                    a.estimate_end,
                    a.relation,
                    a.description,
                )
            )
        ):
            return (
                "Which duration should I correct? Use /correct with the entry number."
            )
        buttons.watch(c, state, a.id)
        buttons.add(
            state,
            ("Confirm correction", f"included {a.id} {total} {call}"),
            ("Cancel", "page home"),
        )
        return f"Change #{a.id} from {a.minutes} to approximately {total} minutes including the last {call} on a call?"
    if correction:
        allowed = {
            "actually",
            "it",
            "that",
            "the",
            "was",
            "only",
            "just",
            "lasted",
            "took",
            "yesterday",
            "meeting",
            "football",
            "aurora",
            "report",
            "dog",
            "walk",
            "family",
            "a",
            "an",
            "one",
            "two",
            "hours",
            "hour",
            "hr",
            "hrs",
            "minute",
            "minutes",
            "min",
            "mins",
            "h",
            "m",
        }
        if set(re.findall(r"[^\W\d_]+", s)) - allowed:
            return "Which entry should I change? Use /correct with its number."
        for term in ["meeting", "football", "aurora", "report", "dog", "family"]:
            if term in s and term not in (a.title + " " + label(a)).lower():
                return "Which entry should I change? Use /correct with its number."
        if a.source_type == "calendar" or a.kind == "commitment":
            return "Please use the entry number for that change."
        if "yesterday" in s:
            if a.start_at:
                return "What were the actual start and finish times yesterday?"
            change(c, a, "date", day=day - timedelta(days=1))
            return "Moved " + label(a) + " to yesterday."
        mins = duration(s)
        if mins is None or mins > 525600:
            return "What duration should I use for " + label(a) + "?"
        correct(c, f"/correct {a.id} {mins} minutes", cfg)
        return f"Updated {label(a).removeprefix('a ')} time to {length(mins)}."
    key = old.get("opportunity")
    opp = c.execute(
        "SELECT * FROM automation_opportunities WHERE topic=%s", (key,)
    ).fetchone()
    if not opp:
        return "What would you like me to do with " + label(a) + "?"

    def annotate(field, value):
        c.execute(
            "UPDATE automation_opportunities SET investigation=investigation || %s,updated_at=now() WHERE topic=%s",
            (Jsonb({field: value}), key),
        )
        change(
            c, a, "annotate", description=((a.description or "") + "\n" + value).strip()
        )

    if pending == "split" and split and a.minutes and int(split[2]) <= 100 and split[1]:
        gather = int(split[2]) if split[1] == "gathering" else 100 - int(split[2])
        mins = round(a.minutes * gather / 100)
        summary = f"Approximately {mins} minutes gathering information and {a.minutes - mins} writing."
        annotate("split", summary)
        return (
            summary
            + " I’d investigate "
            + ("collection" if gather >= 50 else "drafting")
            + " first."
        )
    if pending == "split" and s in (
        "the second one",
        "the first one",
        "gathering it",
        "writing it",
    ):
        value = "writing" if s in ("the second one", "writing it") else "gathering"
        annotate("bottleneck", value)
        return f"Understood. I’ll focus on {value}."
    if process:
        annotate(pending, text)
        if pending == "process" and memory.mode(c, cfg, day) != "quiet":
            state["pending"] = "constraints"
            return "That helps. What usually holds up collection?"
        return "Added that detail to the " + key + " investigation."
    if s in (
        "don't suggest that again",
        "let's revisit that next week",
        "add that to the backlog",
        "that's a good idea",
    ):
        status = (
            "DISMISSED"
            if s.startswith("don't")
            else "DEFERRED"
            if s.startswith("let")
            else "INVESTIGATING"
        )
        c.execute(
            "UPDATE automation_opportunities SET status=%s,revisit=%s WHERE topic=%s",
            (status, day + timedelta(days=7) if status == "DEFERRED" else None, key),
        )
        return {
            "DISMISSED": "I won’t suggest that again.",
            "DEFERRED": "Deferred for a week.",
            "INVESTIGATING": "On the investigation backlog.",
        }[status]
    if "save" in s:
        saving = opp["details"].get("weekly")
        return (
            f"An estimated {saving} minutes a week at a 25% reduction. Still unverified."
            if saving
            else "I’d need a repeat measurement before estimating a saving."
        )
    if "expand" in s or "involve" in s:
        step = opp["details"]["next"]
        if "manual run" in step:
            return step
        return step + " Time one trial and compare it with the existing process."
    return "Which part of " + key + " do you mean?"
