"""Deterministic capture. No invented start times, durations or sentiment."""

import re
from calendar import day_name
from datetime import UTC, date, datetime, time, timedelta
from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field, field_validator

from . import durations, signals, timing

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
    timing_precision: str | None = None
    time_window: str | None = None
    reminder_at: AwareDatetime | None = None
    estimate_start: AwareDatetime | None = None
    estimate_end: AwareDatetime | None = None
    relation: str | None = None
    related_id: int | None = None
    clarification: str | None = Field(default=None, exclude=True)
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
    mapping_source: str = "local"
    taxonomy: str | None = None
    opportunity: str | None = None
    effort_kind: str | None = None
    effort_source: str | None = None
    ongoing_effort: bool = False
    participation: str | None = None
    domains: list[str] = Field(default_factory=list)

    @field_validator("start_at", "end_at", "estimate_start", "estimate_end")
    @classmethod
    def elapsed_utc(cls, value):
        # DB session time zones can differ. London wall-time subtraction skips
        # a repeated hour or counts a non-existent one at a clock change.
        return value.astimezone(UTC) if value else None


def categories(cfg):
    return [s.strip() for s in cfg.categories.split(",") if s.strip()] or list(
        CATEGORIES
    )


def duration(text):
    text = timing.spoken(durations.normalise(text))
    if timing.RANGE.search(text):
        return None
    match = durations.SIMPLE.search(timing.AGO.sub("", text))
    if match:
        return durations.minutes_for(match)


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
        "admin": r"\badmin\b",
        "walking": r"\bwalk\b",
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
    normal = timing.spoken(durations.normalise(text))
    pair = re.fullmatch(
        rf"(.+?) (followed by|including|and) ((?:about |roughly )?{timing.AMOUNT} .+)",
        normal,
    )
    if (
        pair
        and duration(pair[1])
        and not timing.not_done(normal)
        and not re.search(r"[;\n]|\bat |\d:", normal)
    ):
        left = parse(pair[1], now, cfg)
        right = parse(pair[3], now, cfg)
        if len(left) == len(right) == 1 and all(
            a.minutes and a.status == "CONFIRMED" for a in left + right
        ):
            a, b = left[0], right[0]
            if not timing.DATE.search(pair[3]):
                b.day = a.day
            if pair[2] == "including":
                if b.minutes > a.minutes:
                    raise ValueError
                b.relation = "inside"
            elif (
                pair[2] == "followed by"
                and (a.end_at or a.estimate_end)
                and a.day == b.day
            ):
                end = a.end_at or a.estimate_end
                for item in (b, a):
                    start = end - timedelta(minutes=item.minutes)
                    for k, v in timing.interval(
                        start,
                        end,
                        cfg.zone,
                        "estimated" if timing.UNCERTAIN.search(normal) else "relative",
                    ).items():
                        setattr(item, k, v)
                    end = start
            elif pair[2] == "followed by":
                b.relation = "after"
            return [a, b]
    # Split only when a new verb and duration identify a separate observation.
    text = re.sub(
        r",\s+(?=went shopping for (?:about |roughly )?\d+ minutes?\b)",
        "; ",
        text,
        flags=re.IGNORECASE,
    )
    for fragment in re.split(
        r"[;\n]+|\s+(?:and then|then|and (?=spent|worked|did|started|finished))\s*|(?<=\.)\s+(?=(?:I |Spent |Started |Finished |Worked ))",
        text,
        flags=re.IGNORECASE,
    ):
        title = fragment.strip(" .")
        if not title:
            continue
        s = timing.spoken(durations.normalise(title))
        if result and (
            s.startswith(
                ("this happens", "best part", "loved it", "really frustrating")
            )
            or (
                not duration(s)
                and signals.extract(title)
                and re.search(r"\b(this|it|that)\b", s)
            )
        ):
            title = result.pop().title + ". " + title
            s = timing.spoken(durations.normalise(title))
        day = timing.on_day(s, relative(s, local.date()), local.date())
        if (
            "tomorrow" in s
            and re.search("prepar|planning", s)
            and re.search(r"spent|worked|prepared", s)
        ):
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
        if re.search(
            "frustrat|becoming ridiculous|wasted|annoy|complain|hate", s
        ) and not re.search("not frustrat|not annoy", s):
            a.frustration = True
        if re.search("loved|enjoyed|best part", s) and not re.search(
            "never enjoyed|not enjoyed", s
        ):
            a.enjoyment = True
        if "drain" in s or "exhausted" in s:
            a.energy = "low"
        if "energised" in s or "full of energy" in s:
            a.energy = "high"
        for key, value in signals.extract(title).items():
            setattr(a, key, value)
        f = re.search(r"every \w+|daily|weekly|monthly", s)
        if f:
            a.frequency = f[0]
        if band := timing.RANGE.search(s):
            a.work_band = band[0]
            a.minutes = None
            a.confidence = "estimated"
            a.status = "OBSERVED"
            result.append(a)
            continue
        if timing.not_done(s) and not (
            s.startswith("could we ")
            or ((a.automation or a.delegation) and not a.minutes)
        ):
            a.kind, a.status, a.minutes = (
                "question" if "?" in s else "note",
                "OBSERVED",
                None,
            )
            result.append(a)
            continue
        if (
            timing.UNCERTAIN.search(s)
            and a.minutes
            and not re.search(r"\b(?:around|about|roughly) \d{1,2}:\d\d", s)
        ):
            a.confidence = "estimated"
        span = (
            False
            if timing.RANGE.search(s)
            else timing.capture_time(a, s, now, cfg.zone)
        )
        if (
            re.search(r"promis|need to|i will|i'll|remember to|must |plan to", s)
            or day > local.date()
        ):
            a.kind = "commitment"
            a.status = "PLANNED"
        elif s.endswith("?"):
            a.kind, a.status = "question", "OBSERVED"
        elif ((a.automation or a.delegation) and not a.minutes) or s.startswith("idea"):
            a.kind = "idea"
            a.status = "OBSERVED"
        elif (
            timing.START.match(s)
            and "finished" not in s
            and day == local.date()
            and not span
        ):
            a.kind = "running"
            at = re.search(rf"\bat ({timing.CLOCK})\b", s)
            ago = timing.AGO.search(s)
            a.start_at = (
                timing.stamp(day, timing.clock(at[1]), cfg.zone)
                if at
                else now.astimezone(UTC).replace(second=0, microsecond=0)
                - timedelta(minutes=duration(ago[1]) if ago else 0)
            )
            if a.start_at > now:
                raise ValueError
            a.day = a.start_at.astimezone(cfg.zone).date()
            a.minutes = None
            a.timing_precision = "explicit" if at else "relative"
            a.status = "OBSERVED"
        elif (
            timing.FINISH.match(s)
            and not a.minutes
            and not span
            and ("completed" not in s or "just completed" in s)
        ):
            a.kind = "finish"
        elif re.search(r"achieved|shipped|completed|won ", s):
            a.kind = "achievement"
        elif re.search(r"reflect|i realised|learned", s):
            a.kind = "reflection"
        elif not a.minutes and signals.veto(a):
            a.kind, a.status = "preference", "OBSERVED"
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
        from . import participation

        evidence = participation.classify(title, a.category, a.topic)
        if (
            evidence == "learning"
            and a.kind in ("note", "preference")
            and re.match(r"^(?:read a |really enjoyed learning|i read a )", s)
        ):
            a.kind, a.status = "activity", "CONFIRMED"
        if (
            evidence
            and evidence != "learning"
            and a.category in ("Other", "Learning and creativity")
        ):
            a.category = participation.HEALTH
        if (
            not evidence
            and a.category in (participation.HEALTH, participation.LEARNING)
            and re.search(r"\b(?:running|reading|walking)\b", s)
        ):
            a.category = "Administration" if a.topic == "email" else "Other"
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
