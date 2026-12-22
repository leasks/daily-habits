"""Convert owner-supplied evidence to instants. All arithmetic is elapsed UTC."""

import re
from datetime import UTC, date, timedelta

HOURS = [
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
]
CLOCK = r"(?:half past )?(?:\d{1,2}(?::\d{2})?|" + "|".join(HOURS) + r")(?:\s*[ap]m)?"
SPAN = re.compile(rf"\b(?:between |from )?({CLOCK})\s*(?:and |to |[-–]|\s+)({CLOCK})\b")
WINDOW = re.compile(r"\b(before lunch|after lunch|morning|afternoon|evening|tonight)\b")
RELATIVE = re.compile(
    r"\b(?:just finished|(?:the )?(?:last|past) (?:(?:an? |one |half an )?hour\b|\d+[- ]?(?:h(?:ours?)?|m(?:in(?:ute)?s?)?)\b))"
)
DATE = re.compile(r"\b(yesterday|today|\d{4}-\d\d-\d\d|\d{1,2}/\d{1,2}/\d{4})\b")
FIELDS = (
    "start_at",
    "end_at",
    "estimate_start",
    "estimate_end",
    "time_window",
    "timing_precision",
)


class Unclear(ValueError):
    pass


def on_day(s, default, today):
    match = DATE.search(s)
    if not match:
        return default
    token = match[0]
    if token in ("yesterday", "today"):
        return today - timedelta(days=int(token == "yesterday"))
    if "/" in token:
        return date(*reversed([int(x) for x in token.split("/")]))
    return date.fromisoformat(token)


def clock(value):
    value = value.strip()
    half = value.startswith("half past ")
    value = value.removeprefix("half past ")
    suffix = value[-2:] if value.endswith(("am", "pm")) else ""
    hour, _, mins = value.removesuffix(suffix).strip().partition(":")
    h = HOURS.index(hour) + 1 if hour in HOURS else int(hour)
    if suffix:
        if not 1 <= h <= 12:
            raise ValueError
        h = h % 12 + 12 * (suffix == "pm")
    elif not mins and 0 < h <= 12 and not hour.startswith("0"):
        raise Unclear(
            "Morning or afternoon? Please use 24-hour times, e.g. 10:00 or 22:00."
        )
    m = 30 if half and not mins else int(mins or 0)
    if h > 23 or m > 59 or (half and mins):
        raise ValueError
    return h, m


def stamp(day, hm, zone):
    from .parsing import local_time

    value = local_time(day, *hm, zone)
    if value is None:
        raise Unclear(
            "That local time is skipped or repeated when the clocks change. Please choose an unambiguous time."
        )
    return value


def interval(start, end, zone, precision="explicit"):
    minutes = int((end - start).total_seconds() // 60)
    if not 0 < minutes <= 525600:
        raise ValueError
    changes = dict.fromkeys(FIELDS)
    changes.update(
        day=start.astimezone(zone).date(), minutes=minutes, timing_precision=precision
    )
    if precision == "estimated":
        changes.update(estimate_start=start, estimate_end=end)
    else:
        changes.update(start_at=start, end_at=end)
    return changes


def floating(day, minutes, window=None):
    changes = dict.fromkeys(FIELDS)
    changes.update(
        day=day,
        minutes=minutes,
        time_window=window,
        timing_precision="window"
        if window
        else "duration"
        if minutes is not None
        else "unknown",
    )
    return changes


def evidence(s, day, now, zone, minutes, *, capture=False):
    """Return a partial update, or no time evidence. Never anchor plain duration."""
    from .parsing import duration

    estimated = bool(re.search(r"\b(about|around|roughly|approximately|approx)\b", s))
    precision = "estimated" if estimated else "explicit"
    clean = DATE.sub("", s).strip()
    span = SPAN.search(clean)
    if span and (
        not capture or re.search(r"\b(from|between)\b|:|\d(?:am|pm)", span[0])
    ):
        left, right = clock(span[1]), clock(span[2])
        start = stamp(day, left, zone)
        end = stamp(day + timedelta(days=int(right < left)), right, zone)
        return interval(start, end, zone, precision)
    if (not DATE.search(s) or "today" in s) and (
        RELATIVE.search(s) or re.search(r"\bstarted .* ago\b", s)
    ):
        ago = "ago" in s
        amount = duration(s) or (
            60 if re.search(r"\b(last|past) hour\b", s) else minutes
        )
        if amount:
            anchor = now.astimezone(UTC).replace(second=0, microsecond=0)
            start = anchor - timedelta(minutes=amount)
            end = (
                start + timedelta(minutes=minutes)
                if ago and minutes and not capture
                else anchor
            )
            return interval(
                start, end, zone, "estimated" if estimated or ago else "relative"
            )
    single = re.search(
        rf"\b(start(?:ed)?|finish(?:ed)?|end(?:ed)?|at) (?:at )?(?:about |around )?({CLOCK})\b(?![- ]?(?:hours?|minutes?|mins?)\b)",
        clean,
    )
    if not capture and not single:
        single = re.fullmatch(rf"()(?:about |around )?({CLOCK})", clean)
    if single:
        t = stamp(day, clock(single[2]), zone)
        if not minutes:
            raise Unclear("Please give both times or a duration.")
        length = timedelta(minutes=minutes)
        start = t - length if single[1].startswith(("end", "finish")) else t
        return interval(start, start + length, zone, precision)
    if window := WINDOW.search(s):
        return floating(day, minutes, window[0])
    return None


def capture_time(a, s, now, zone):
    """Keep a useful duration even where a range requires clarification."""
    try:
        changes = evidence(s, a.day, now, zone, a.minutes, capture=True)
    except (ValueError, OverflowError) as exc:
        if (
            (
                match := re.search(
                    r"\b(?:from|between) (\d{1,2}) (?:and|to) (\d{1,2})\b", s
                )
            )
            and 0 < int(match[2]) - int(match[1]) < 12
            and a.minutes is None
        ):
            a.minutes = 60 * (int(match[2]) - int(match[1]))
        a.clarification = (
            str(exc) if isinstance(exc, Unclear) else "Please check the times."
        )
        return True
    if not changes:
        return False
    if a.minutes and changes["minutes"] != a.minutes:
        a.clarification = f"The times imply {changes['minutes']} minutes. I kept {a.minutes} minutes. Which times should I use?"
        return True
    for key, value in changes.items():
        setattr(a, key, value)
    return True


def display(start, end, zone):
    left, right = start.astimezone(zone), end.astimezone(zone)
    spec = "%H:%M %Z" if left.utcoffset() != right.utcoffset() else "%H:%M"
    return (
        left.strftime(spec)
        + "–"
        + right.strftime(("%d %b " if right.date() != left.date() else "") + spec)
    )
