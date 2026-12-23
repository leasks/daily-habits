"""Half-open local date ranges. Never modify an operator setting."""

import calendar
import re
from datetime import date, datetime, timedelta

from . import buttons

DAY = timedelta(days=1)


def active(c, day):
    return c.execute(
        """SELECT count(*)>0 AS away, bool_or(full_mode) AS full_mode,
        bool_or(release_hours) AS release_hours, bool_or(late) AS late, bool_or(pause_builder) AS pause
        FROM holidays WHERE NOT cancelled AND first_day<=%s AND return_day>%s""",
        (day, day),
    ).fetchone()


def effective(c, cfg, day):
    h = active(c, day)
    if not h["away"]:
        return cfg
    morning = cfg.morning
    if h["late"] and morning != "off":
        morning = max(morning, "09:00")
    return cfg.model_copy(update={"workday_prompt": "off", "morning": morning})


def parse_day(value, today):
    if value == "tomorrow":
        return today + DAY
    for i, name in enumerate(calendar.day_name):
        if value == name.lower():
            return today + DAY * ((i - today.weekday()) % 7 or 7)
    for fmt in ("%d/%m/%Y", "%d %B %Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            pass
    for year in (today.year, today.year + 1):
        try:
            d = datetime.strptime(f"{value} {year}", "%d %B %Y").date()
            if d >= today:
                return d
        except ValueError:
            pass
    raise ValueError


def offer(state, first, end, ask=False, adjust=False):
    state["leave"] = [str(first), str(end)]
    if ask:
        state["return_question"] = True
        buttons.add(
            state,
            ("Return that day", "leave return"),
            ("Last day off", "leave last"),
            ("Cancel", "leave stop"),
        )
        return f"Are you returning to work on {end:%d %B %Y}?"
    if adjust:
        buttons.add(
            state,
            ("09:00 · pause builder", "leave late"),
            ("09:00 · continue", "leave continue"),
            ("Normal hours · pause", "leave protected"),
        )
        detail = "09:00 options release working hours for planning. Normal hours keeps them protected. Full mode applies."
    else:
        buttons.add(
            state,
            ("Pause Workday only", "leave work"),
            ("Full Holiday Mode", "leave full"),
            ("Adjust settings", "leave adjust"),
        )
        detail = "Workday only keeps approved jobs. Full mode pauses jobs, lightens reviews and frees work hours for personal plans."
    buttons.add(state, ("Cancel", "leave stop"))
    return f"Off from {first:%d %b %Y}, returning {end:%d %b %Y}. {detail}"


def choose(c, day, state, old, action):
    if action == "stop":
        return "No holiday added."
    first, end = map(date.fromisoformat, old["leave"])
    if action == "last":
        end += DAY
    if end <= first or end <= day:
        return "Choose a later return date."
    if action in ("last", "return", "adjust"):
        return offer(state, first, end, adjust=action == "adjust")
    if action not in ("work", "full", "late", "continue", "protected"):
        return "Open /holiday again."
    c.execute(
        """INSERT INTO holidays(user_id,first_day,return_day,full_mode,release_hours,late,pause_builder)
          VALUES(aurora_uid(),%s,%s,%s,%s,%s,%s)""",
        (
            first,
            end,
            action != "work",
            action not in ("work", "protected"),
            action in ("late", "continue"),
            action in ("full", "late", "protected"),
        ),
    )
    return status(c, day)


def status(c, day):
    lines = []
    for row in c.execute(
        "SELECT * FROM holidays WHERE NOT cancelled AND return_day>%s ORDER BY first_day LIMIT 20",
        (day,),
    ):
        lines.append(
            f"#{row['id']} · {row['first_day']} → return {row['return_day']} · "
            + ("Full" if row["full_mode"] else "Workday only")
            + (" · free hours" if row["release_hours"] else "")
            + (" · morning from 09:00" if row["late"] else "")
            + (" · builder paused" if row["pause_builder"] else " · builder unchanged")
        )
    return (
        "\n".join(lines) or "No active or upcoming holidays."
    ) + "\n/holiday DD/MM/YYYY DD/MM/YYYY (start and return) · /holiday cancel ID"


def respond(c, day, s, old, state):
    if old.get("return_question") and s in ("yes", "no", "last day off"):
        return choose(c, day, state, old, "return" if s == "yes" else "last")
    if s in ("/holiday", "/holiday status", "show my upcoming holidays"):
        suggestion = c.execute(
            """SELECT day FROM activities WHERE source_type='calendar' AND status='PLANNED' AND NOT cancelled
            AND day BETWEEN %s AND %s AND title ILIKE '%%holiday%%' ORDER BY day LIMIT 1""",
            (day, day + 30 * DAY),
        ).fetchone()
        return status(c, day) + (
            f"\nCalendar suggests leave on {suggestion['day']}. Confirm dates yourself."
            if suggestion
            else ""
        )
    if s in (
        "cancel holiday mode",
        "i'm back at work",
        "/holiday cancel",
    ) or re.fullmatch(r"/holiday cancel \d{1,18}", s):
        ident = int(s.split()[-1]) if s.split()[-1].isdigit() else None
        c.execute(
            """UPDATE holidays SET cancelled=true WHERE NOT cancelled AND return_day>%s
         AND (%s::bigint IS NULL OR id=%s) AND (%s OR first_day<=%s)""",
            (day, ident, ident, s != "i'm back at work", day),
        )
        # Retire earlier, still-visible confirmation buttons.
        c.execute(
            "UPDATE conversation_turns SET subject=subject-'ui'-'leave'-'return_question' WHERE subject ? 'leave'"
        )
        return "Holiday settings updated. " + status(c, day)
    try:
        if s == "i'm off work next week":
            first = day + DAY * (7 - day.weekday())
            return offer(state, first, first + 7 * DAY)
        if m := re.fullmatch("i'm taking ([a-z]+) off", s):
            first = parse_day(m[1], day)
            return offer(state, first, first + DAY)
        if m := re.fullmatch(
            r"(?:i'm on holiday|pause workday check-ins) until (.+)", s
        ):
            end = parse_day(m[1], day)
            if day <= end < date.max:
                return offer(state, day, end, True)
            raise ValueError
        if s.startswith("/holiday "):
            _, a, b = s.split()
            first, end = parse_day(a, day), parse_day(b, day)
            if day <= first < end:
                return offer(state, first, end)
            raise ValueError
    except (ValueError, OverflowError):
        return "Use /holiday DD/MM/YYYY DD/MM/YYYY with a future return after the first day off."


def digest(c, cfg, now, name):
    from . import capacity, promises

    day = now.astimezone(cfg.zone).date()
    lines = [f"Holiday · {name} · {day:%a %d %b}"]
    lines.extend(
        a.title[:80] + " (planned)"
        for a in capacity.events(c, cfg, day)[:5]
        if a.status == "PLANNED"
    )
    lines.extend(
        promises.title(r)[:90]
        for r in promises.opened(c)
        if r["due"] == day and not r["muted"]
    )
    return "\n".join(lines[:10])
