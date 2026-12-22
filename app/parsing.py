"""Deterministic capture. No invented start times, durations or sentiment."""

import re
from calendar import day_name
from datetime import UTC, date, datetime, time, timedelta
from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field

CATEGORIES = {
    "Career and leadership": "meeting|leadership|team|client",
    "Strategic work": "strateg|planning",
    "Wealth and ownership": "invest|wealth|financ",
    "Family and relationships": "family|children|partner",
    "Health and energy": "exercise|gym|running|walk|workout",
    "Football and coaching": "football|coaching",
    "Learning and creativity": "learn|read|study",
    "Software development": "aurora|coding|software|programming",
    "Administration": "admin|reports?|weekly figures|status numbers|inbox|email|paperwork",
    "Rest and leisure": "resting|relax|leisure|holiday",
    "Other": "(?!)",
}


class Activity(BaseModel):
    id: int = 0
    description: str | None = None
    source_type: str = "text"
    source_ref: str = ""
    title: str = Field(min_length=1, max_length=4096)
    day: date
    kind: str = "activity"
    topic: str = ""
    category: str = "Other"
    project: str | None = None
    start_at: AwareDatetime | None = None
    end_at: AwareDatetime | None = None
    minutes: int | None = Field(default=None, ge=0, le=525600)
    status: Literal["CONFIRMED", "OBSERVED", "INFERRED", "PLANNED"] = "CONFIRMED"
    energy: str | None = None
    enjoyment: bool | None = None
    frustration: bool | None = None
    perceived_value: str | None = None
    frequency: str | None = None
    automation: bool | None = None
    delegation: bool | None = None
    confidence: str | None = "reported"
    all_day: bool = False
    cancelled: bool = False
    work_format: str | None = None
    work_band: str | None = None
    work_subset: str | None = None
    useful_minutes: int | None = None
    modified: AwareDatetime | None = None


def categories(cfg):
    return [s.strip() for s in cfg.categories.split(",") if s.strip()] or list(
        CATEGORIES
    )


def duration(text):
    text = re.sub(
        r"\b(two|three|four|five)\b",
        lambda m: str(["two", "three", "four", "five"].index(m[0]) + 2),
        text.lower(),
    )
    if re.search(r"\bhalf an hour\b", text, re.IGNORECASE):
        return 30
    m = re.search(
        r"\b(\d{1,5}|(?:another|an?|one|half)(?=\s))\s*(hours?|hrs?|h|minutes?|mins?|m)\b",
        text.lower(),
    )
    if not m:
        return None
    n = m[1]
    if n == "half" and not m[2].startswith("h"):
        return None
    return int(
        (int(n) if n.isdigit() else 0.5 if n == "half" else 1)
        * (60 if m[2].startswith("h") else 1)
    )


def relative(text, today):
    exact = re.search(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b", text)
    if exact:
        return date(int(exact[3]), int(exact[2]), int(exact[1]))
    if "yesterday" in text:
        return today - timedelta(days=1)
    if "tomorrow" in text:
        return today + timedelta(days=1)
    for i, name in enumerate(day_name):
        if re.search(r"\b" + name.lower() + r"\b", text) and "every " not in text:
            delta = (i - today.weekday()) % 7
            if "last " in text or (
                delta
                and re.search(r"\b(spent|worked|went|played)\b", text)
                and "next " not in text
            ):
                delta = delta - 7
            return today + timedelta(days=delta)
    return today


def local_time(day, h, m, zone):
    naive = datetime.combine(day, time(h, m))
    times = {naive.replace(tzinfo=zone, fold=f).astimezone(UTC) for f in [0, 1]}
    valid = [t for t in times if t.astimezone(zone).replace(tzinfo=None) == naive]
    return valid[0] if len(valid) == 1 else None


def topic(s):
    for group, pattern in {
        "reporting": "report|weekly figures|status numbers|chasing .*updates",
        "coordination": "scheduling|coordinating|arranging meetings",
        "data entry": "copying|manual data|retyping",
        "research": "research|looking for",
        "document preparation": "drafting|preparing .*document",
        "availability": "availability|who can play",
        "finding information": "finding information|looking up|searching for",
        "email": "inbox|emails?",
    }.items():
        if re.search(pattern, s):
            return group
    words = re.findall("[a-z]+", s)
    return (
        " ".join(
            w
            for w in words
            if w
            not in [
                "spent",
                "i",
                "today",
                "yesterday",
                "minutes",
                "mins",
                "hours",
                "hour",
                "on",
                "the",
                "working",
                "started",
                "finished",
                "work",
                "just",
                "a",
                "an",
                "for",
                "my",
                "did",
            ]
        )[:80]
        or s[:80]
    )


def parse(text, now, cfg):
    result = []
    local = now.astimezone(cfg.zone)
    for fragment in re.split(
        r"[;\n]+|\s+(?:and then|then|and (?=spent|worked|did|started|finished))\s*|(?<=\.)\s+(?=(?:I |Spent |Started |Finished |Worked ))",
        text,
        flags=re.IGNORECASE,
    ):
        title = fragment.strip(" .")
        if not title:
            continue
        s = title.lower()
        if result and s.startswith(
            ("this happens", "best part", "loved it", "really frustrating")
        ):
            title = result.pop().title + ". " + title
            s = title.lower()
        day = relative(s, local.date())
        if "tomorrow" in s and re.search(r"spent|worked|prepared", s):
            day = local.date()
        a = Activity(title=title[:4096], day=day, topic=topic(s), minutes=duration(s))
        a.category = next(
            (
                c
                for c in categories(cfg)
                if re.search(CATEGORIES.get(c, re.escape(c.lower())), s)
            ),
            "Other",
        )
        a.project = next(
            (
                p.strip()
                for p in cfg.projects.split(",")
                if p.strip() and p.strip().lower() in s
            ),
            None,
        )
        if re.search("frustrat|wasted|annoy|complain|hate", s) and not re.search(
            "not frustrat|not annoy", s
        ):
            a.frustration = True
        if re.search("loved|enjoyed|best part", s) and not re.search(
            "never enjoyed|not enjoyed", s
        ):
            a.enjoyment = True
        if "drain" in s or "exhausted" in s:
            a.energy = "low"
        if "energised" in s or "full of energy" in s:
            a.energy = "high"
        if "automate" in s:
            a.automation = True
        if "delegat" in s:
            a.delegation = True
        f = re.search(r"every \w+|daily|weekly|monthly", s)
        if f:
            a.frequency = f[0]
        span = re.search(
            r"(?:from|between) (\d{1,2})(?::(\d\d))?\s*(am|pm)?\s*(?:and|to|-)\s*(\d{1,2})(?::(\d\d))?\s*(am|pm)?",
            s,
        )
        if span:

            def stamp(i, span=span, day=day):
                h = int(span[i])
                suffix = span[i + 2]
                if suffix:
                    h = h % 12 + (12 if suffix == "pm" else 0)
                elif h < 12 and not span[i + 1]:
                    return None
                return local_time(day, h, int(span[i + 1] or 0), cfg.zone)

            start, end = stamp(1), stamp(4)
            if start and end and end >= start:
                a.start_at, a.end_at = start, end
                a.minutes = int((end - start).total_seconds() / 60)
            elif (
                not span[2]
                and not span[5]
                and not span[3]
                and not span[6]
                and 0 < int(span[4]) - int(span[1]) < 12
            ):
                a.minutes = (int(span[4]) - int(span[1])) * 60
        if (
            re.search(r"promis|need to|i will|i'll|remember to|must |plan to", s)
            or day > local.date()
        ):
            a.kind = "commitment"
            a.status = "PLANNED"
        elif s.endswith("?"):
            a.kind, a.status = "question", "OBSERVED"
        elif a.automation or a.delegation or s.startswith("idea"):
            a.kind = "idea"
            a.status = "OBSERVED"
        elif (
            re.search(r"\bstarted\b|^starting |^working on ", s)
            and day == local.date()
            and not span
        ):
            a.kind = "running"
            a.start_at = now.astimezone(UTC)
            a.status = "OBSERVED"
        elif re.search(r"\bfinished\b", s) and not a.minutes and not span:
            a.kind = "finish"
        elif re.search(r"achieved|shipped|completed|won ", s):
            a.kind = "achievement"
        elif re.search(r"reflect|i realised|learned", s):
            a.kind = "reflection"
        elif a.energy and not a.minutes:
            a.kind = "energy"
        elif a.frustration:
            a.kind = "friction"
        elif not (
            a.minutes is not None
            or a.enjoyment
            or re.search(
                r"spent|worked|did |played|went |met |had |trained|attended|finished", s
            )
        ):
            a.kind = "note"
            a.status = "OBSERVED"
        if re.search(r"daughter|son\b|family", s):
            a.category = "Family and relationships"
        if "idea" in s or s.startswith(("could we ", "what if ")):
            a.kind, a.status = "idea", "PLANNED" if day > local.date() else "OBSERVED"
        if a.topic == "reporting":
            a.category = "Administration"
        if "another " in s and a.minutes and a.topic == "reporting":
            a.kind = "activity"
        result.append(a)
    return result
