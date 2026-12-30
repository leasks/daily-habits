"""Deadline precision and expiring, owner-selected commitment actions."""

import re

from . import buttons, correspondence, timing
from .capacity import DAY
from .parsing import Activity, relative

DATE = r"\b(today|tomorrow|(?:mon|tues|wednes|thurs|fri|satur|sun)day|\d{1,2}/\d{1,2}/\d{4}|\d{4}-\d\d-\d\d)\b"


def deadline(a, cfg):
    s = a.title.lower()
    if len(re.findall(DATE, s)) > 1:
        a.clarification = "Several possible dates. Confirm one with /due ID DD/MM/YYYY."
        return None, None
    if len(re.findall(DATE, s)) != 1 or re.search(
        r"\b(?:every|next week|sometime|maybe)\b", s
    ):
        if re.search(
            r"\b(?:next week|next \w+day|\d{1,2}/\d{1,2}|today|tomorrow)\b", s
        ):
            a.clarification = "Which deadline? Please use /due ID DD/MM/YYYY and an optional 24-hour time."
        return None, None
    if "next " in s and re.search(r"next \w+day", s):
        a.clarification = "Please confirm the date with /due ID DD/MM/YYYY."
        return None, None
    m = re.search(rf"\b(?:by|at|before) ({timing.CLOCK})\b(?![/-])", s)
    if m and cfg:
        try:
            when = timing.stamp(a.day, timing.clock(m[1]), cfg.zone)
        except ValueError:
            a.clarification = "Time unclear. Use /due ID DD/MM/YYYY HH:MM."
        else:
            a.clarification = None
            return a.day, when
    return a.day, None


def opened(c):
    return c.execute("""SELECT a.id,a.title,a.reminder_at,k.*,k.xmin::text AS rev,
      EXISTS(SELECT FROM activity_events e WHERE e.activity_id=a.id AND e.action='commitment' AND NOT e.undone
             AND ((e.previous->>'due') IS DISTINCT FROM k.due::text OR (e.previous->>'due_at')::timestamptz IS DISTINCT FROM k.due_at)) corrected
      FROM commitments k JOIN activities a ON a.id=k.activity_id
      WHERE NOT k.done AND NOT a.cancelled ORDER BY k.due,k.due_at,a.id""").fetchall()


def title(row):
    if not row.get("corrected"):
        return row["title"]
    cleaned = re.sub(
        rf"\b(?:at|by|before) {timing.CLOCK}\b(?![/-])",
        "",
        row["title"],
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(
        r"(?:\b(?:on|by|before|next) )?" + DATE, "", cleaned, flags=re.IGNORECASE
    )
    return " ".join(cleaned.split()) or "Updated commitment"


def label(r, cfg, now):
    day = now.astimezone(cfg.zone).date()
    when = r["due_at"]
    overdue = when < now if when else r["due"] and r["due"] < day
    due = (
        when.astimezone(cfg.zone).strftime("%a %d %b %H:%M")
        if when
        else r["due"].strftime("%a %d %b")
        if r["due"]
        else "date unknown"
    )
    return (
        ("Overdue · " if overdue else "")
        + ("Waiting · " if r["waiting"] else "")
        + (
            f"{r['adviser']} review {r['review_on']:%d %b} · "
            if r.get("review_on")
            else ""
        )
        + f"#{r['id']} {title(r)[:90]} · {due}"
        + (
            f" · reminder {r['reminder_at'].astimezone(cfg.zone):%d %b %H:%M}"
            if r["reminder_at"]
            else ""
        )
    )


def respond(c, cfg, now, s, old, state):
    from .activities import change, correct, event

    day = now.astimezone(cfg.zone).date()
    waiting = s in ("/waiting", "who am i waiting for")
    overdue = s in ("what is overdue", "what's overdue")
    before = re.fullmatch(r"what needs doing before (\w+day)", s)
    upcoming = s == "what's coming up next week"
    if (
        s in ("/commitments", "what have i promised people", "what have i promised")
        or waiting
        or overdue
        or before
        or upcoming
    ):

        def fits(due):
            if before:
                return due and due < relative(before[1], day)
            if upcoming:
                return due and 7 <= (due - day).days + day.weekday() < 14
            return True

        rows = [
            r
            for r in opened(c)
            if (not waiting or r["waiting"])
            and fits(r["due"])
            and (not overdue or label(r, cfg, now).startswith("Overdue"))
        ]
        from .chief import bind

        bind(c, state, rows)
        if len(rows) == 1:
            state.update(promise=rows[0]["id"], promise_rev=rows[0]["rev"])
            buttons.watch(c, state, rows[0]["id"])
        from . import family_notes

        if len(rows) == 1 and rows[0]["adviser"] == "family":
            state["note_target"] = state["targets"][0]

        lines = [
            label(r, cfg, now)
            + (
                " · " + note
                if r["adviser"] == "family" and (note := family_notes.shown(c, r))
                else ""
            )
            for r in rows[:20]
        ]
        if upcoming:
            from .capacity import events

            lines.extend(
                f"Plan · {a.day:%a %d %b} · {a.title[:60]}"
                for a in events(c, cfg, day + (7 - day.weekday()) * DAY, 7)
                if a.source_type == "calendar"
            )
        if correspondence.mailboxes(cfg):
            mode = "waiting" if waiting else "next" if upcoming else "followups"
            mail = [
                r
                for r in correspondence.items(c, cfg, day, mode)
                if fits(r["due"]) and (not overdue or r["due"] and r["due"] < day)
            ]
            if mail:
                state["mail_ids"] = [
                    r["id"]
                    for r in mail[:5]
                    if not rows
                    and (
                        s != "/commitments"
                        or r["status"] in ("POTENTIAL_COMMITMENT", "CONFIRMED")
                    )
                ]
                state["mail_versions"] = {
                    str(r["id"]): r["rev"]
                    for r in mail[:5]
                    if r["id"] in state["mail_ids"]
                }
                lines.extend(correspondence.line(c, r) for r in mail[:5])
        return (
            "\n".join(lines)
            or "No open promises or matching follow-ups in the available records."
        )
    m = re.fullmatch(r"/due #?(\d{1,18}) (.+)", s)
    if not m and s not in (
        "that's done",
        "that is no longer necessary",
        "move that to next week",
        "remind me tomorrow morning",
        "i'm waiting for someone else",
        "don't remind me again",
    ):
        return
    if not m and old.get("mail_ids") and not old.get("promise"):
        return
    aid = int(m[1]) if m else old.get("promise")
    row = c.execute(
        """SELECT a.*,k.xmin::text AS rev,k.waiting,k.muted,k.due,k.due_at,k.window_start,k.review_on FROM activities a JOIN commitments k ON k.activity_id=a.id
        WHERE a.id=%s AND NOT k.done AND NOT a.cancelled FOR UPDATE""",
        (aid,),
    ).fetchone()
    if not row or (
        not m and (row["rev"] != old.get("promise_rev") or not buttons.current(c, old))
    ):
        return "Which current promise? Check /commitments or use /done ID."
    if s == "that's done":
        return correct(c, f"/done {aid}", cfg)
    if s == "that is no longer necessary":
        return correct(c, f"/skip {aid}", cfg)
    if s == "remind me tomorrow morning":
        if not cfg.daily_notification_limit:
            return "Notifications are disabled."
        if cfg.morning == "off":
            return "Morning time isn't set. Use /remind ID for an hour."
        try:
            when = timing.stamp(day + DAY, timing.clock(cfg.morning), cfg.zone)
        except ValueError:
            return "That time is ambiguous. Choose a different reminder."
        change(c, Activity.model_validate(row), "reminder", reminder_at=when)
        return f"Reminder for #{aid} requested tomorrow at {cfg.morning}, subject to quiet hours and limits."
    if m or s == "move that to next week":
        value = m[2] if m else ""
        parts = value.split()
        if not m:
            return f"Which date next week? Use /due {aid} DD/MM/YYYY with an optional HH:MM."
        try:
            if len(parts) > 2 or not re.fullmatch(DATE, parts[0]):
                raise ValueError
            due = timing.on_day(value, relative(value, day), day)
            exact = (
                timing.stamp(due, timing.clock(parts[1]), cfg.zone)
                if len(parts) == 2
                else None
            )
        except (ValueError, OverflowError):
            return "Check the date and use an unambiguous 24-hour time."
        c.execute(
            "UPDATE commitments SET due=%s,due_at=%s,window_start=least(window_start,%s),review_on=CASE WHEN review_on IS NULL THEN NULL ELSE %s END WHERE activity_id=%s",
            (due, exact, due, due, aid),
        )
    else:
        mute = s.startswith("don't")
        c.execute(
            "UPDATE commitments SET waiting=waiting OR %s, muted=muted OR %s WHERE activity_id=%s",
            (not mute, mute, aid),
        )
        if mute:
            c.execute("UPDATE activities SET reminder_at=NULL WHERE id=%s", (aid,))
    event(
        c,
        aid,
        "commitment",
        {
            k: v.isoformat() if hasattr(v, "isoformat") else v
            for k, v in row.items()
            if k
            in (
                "waiting",
                "muted",
                "due",
                "due_at",
                "reminder_at",
                "window_start",
                "review_on",
            )
        },
    )
    return f"Updated commitment #{aid}. /undo to reverse."
