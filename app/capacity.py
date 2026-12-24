"""Local calendar coverage. Never infer attendance, journeys or availability."""

import re
from datetime import UTC, datetime, time, timedelta

from . import memory, review, timing
from .parsing import Activity

DAY = timedelta(days=1)


def working(c, cfg, day):
    from . import holidays

    if (
        holidays.active(c, day)["release_hours"]
        or str(day) in cfg.workday_exclude.split(",")
        or c.execute(
            "SELECT 1 FROM work_checkins WHERE day=%s AND lower(step) IN ('day off','/workday off')",
            (day,),
        ).fetchone()
    ):
        return False
    return str(day) in cfg.workday_include.split(",") or str(
        day.weekday()
    ) in cfg.workday_days.split(",")


def events(c, cfg, day, days=1):
    return [
        Activity.model_validate(r)
        for r in c.execute(
            """
    SELECT a.* FROM activities a LEFT JOIN commitments k ON k.activity_id=a.id
    WHERE NOT cancelled AND NOT coalesce(k.done,false) AND start_at < %s AND end_at > %s
    AND (source_type='calendar' OR status IN ('PLANNED','CONFIRMED'))
    ORDER BY start_at,id""",
            (review.bounds(day + days * DAY, cfg.zone), review.bounds(day, cfg.zone)),
        )
    ]


def clashes(items, cfg):
    timed = [a for a in items if not a.all_day and a.status == "PLANNED"]
    gap = timedelta(minutes=cfg.transition_minutes + cfg.preparation_minutes)
    for i, a in enumerate(timed):
        for b in timed[i + 1 :]:
            if b.start_at >= a.end_at + gap:
                break
            if b.related_id == a.id or a.related_id == b.id:
                continue
            yield a, b, "Clash" if b.start_at < a.end_at else "Tight transition"


def protected(c, day):
    for f in memory.facts(c, day, ["boundary"]):
        text = f["content"].lower()
        if (
            day.strftime("%A").lower() in text
            or "every day" in text
            or ("weekend" in text and day.weekday() >= 5)
        ):
            yield next(
                (
                    (start, end)
                    for name, start, end in [
                        ("morning", 0, 12),
                        ("afternoon", 12, 18),
                        ("evening", 18, 24),
                    ]
                    if name in text
                ),
                (0, 24),
            )


def suggestion(c, cfg, day, now=None, minutes=60, tonight=False):
    def at(clock):
        return datetime.combine(day, clock, cfg.zone).astimezone(UTC)

    def hour(h):
        return at(time(h)) if h < 24 else review.bounds(day + DAY, cfg.zone)

    cursor = hour(18 if tonight else 8)
    if now:
        cursor = max(cursor, now.astimezone(UTC))
        if cursor.second or cursor.microsecond:
            cursor = cursor.replace(second=0, microsecond=0) + timedelta(minutes=1)
    end = hour(21)
    blocks = [
        (
            a.start_at - timedelta(minutes=cfg.preparation_minutes),
            a.end_at + timedelta(minutes=cfg.transition_minutes),
        )
        for a in events(c, cfg, day)
    ]
    blocks.extend((hour(a), hour(b)) for a, b in protected(c, day))
    if working(c, cfg, day):
        if cfg.workday_end <= cfg.workday_start:
            return "Working hours unclear. Check availability."
        blocks.append((at(cfg.workday_start), at(cfg.workday_end)))
    length = timedelta(minutes=minutes)
    for start, stop in sorted(blocks + [(end, end)]):
        if cursor + length <= min(start, end):
            return (
                "Possible window "
                + timing.display(cursor, cursor + length, cfg.zone)
                + " · check availability."
            )
        cursor = max(cursor, stop)
    return "No clear window in the hours checked."


def query(c, cfg, now, s):
    day = now.astimezone(cfg.zone).date()
    target = day + DAY if "tomorrow" in s else day
    if re.match(
        r"(find me (?:an hour|\d+ minutes)|when could i fit|where could i protect)", s
    ):
        from .parsing import duration

        return (
            f"{target:%a %d %b} · "
            + suggestion(c, cfg, target, now, duration(s) or 60, "tonight" in s)
            + " Employer calendar unknown."
        )
    if re.match(r"(do i have any|show|any|are there any) (?:clashes|conflicts)", s):
        return (
            "\n".join(
                f"{kind} · {a.title[:55]} / {b.title[:55]} at {b.start_at.astimezone(cfg.zone):%H:%M}"
                for a, b, kind in clashes(events(c, cfg, target), cfg)
            )
            or "No timed clashes visible. Employer calendar unknown."
        )
    if "busiest day this week" in s:
        first = day - day.weekday() * DAY
        loads = []
        for i in range(7):
            d = first + i * DAY
            rows = [
                a.model_copy(update={"status": "CONFIRMED"})
                for a in events(c, cfg, d)
                if a.source_type == "calendar" and not a.all_day
            ]
            loads.append((sum(review.totals(rows, d, d, cfg.zone)[0].values()), d))
        n, d = max(loads)
        return (
            f"{d:%A %d %b} · {n} scheduled minutes on the visible calendar, excluding overlaps. Employer calendar unknown."
            if n
            else "No timed calendar evidence this week."
        )
