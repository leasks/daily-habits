"""A review is a bounded, voluntary conversation. Only the requested edit is saved."""

import re
from datetime import UTC, date, timedelta

from . import buttons, timeline, timing
from .buttons import add, watch
from .durations import normalise
from .parsing import Activity, duration
from .review import describe

STALE = "That entry has changed. Open the timeline to review its current details."
UNKNOWN = "Which activity? Reply to its log or choose one from the timeline."
ELIGIBLE = """NOT cancelled AND status='CONFIRMED' AND source_type!='workday'
AND kind NOT IN ('commitment','running','question','note','idea')"""


def lookup(c, aid):
    if not 0 < aid < 2**63:
        return None
    row = c.execute(
        f"SELECT * FROM activities WHERE id=%s AND {ELIGIBLE} FOR UPDATE", (aid,)
    ).fetchone()
    return Activity.model_validate(row) if row else None


def without_times(c, state, day=None, offset=0, review=False):
    rows = c.execute(
        f"""SELECT *,count(*) OVER() AS n FROM activities WHERE {ELIGIBLE}
        AND end_at IS NULL AND (%s::date IS NULL OR day=%s)
        ORDER BY day DESC,id DESC LIMIT 8 OFFSET %s""",
        (day, day, offset),
    ).fetchall()
    if not rows:
        return "No more activities without confirmed times here."
    batch = [Activity.model_validate(r) for r in rows]
    state.update(batch=[a.id for a in batch], scope=str(day or "all"), offset=offset)
    if review:
        return focus(c, batch[0].id, state, remaining=state["batch"][1:])
    count = rows[0]["n"]
    add(
        state,
        ("Review activities", "say review activities"),
        ("Leave as recorded", "say leave as recorded"),
        ("Review later", "say review later"),
    )
    if count > offset + len(batch):
        add(state, ("Next page", "say next page"))
    for a in batch:
        add(state, (f"Set time #{a.id}", f"focus {a.id}"))
        watch(c, state, a.id)
    return (
        f"{count} {'activity' if count == 1 else 'activities'} without confirmed times\n"
        + "\n".join(f"{a.day:%d %b %Y} · {describe(a)}" for a in batch)
        + "\nSaved separately so possible overlaps don’t inflate your timed total."
    )


def focus(c, aid, state, remaining=None, edit=False):
    a = lookup(c, aid)
    if not a:
        return UNKNOWN
    state.update(ids=[aid], placing=aid, remaining=remaining or [])
    watch(c, state, aid)
    choices = [
        "Just finished",
        "Morning",
        "Afternoon",
        "Evening",
        "Enter exact time",
        "Link to another activity",
        "Change date",
        "Edit duration",
        "Keep duration only",
        "Skip",
        "Stop",
    ]
    if not a.minutes:
        choices.remove("Just finished")
        choices.remove("Keep duration only")
    if a.related_id:
        choices.insert(0, "Unlink")
    if edit:
        choices.insert(0, "Change category")
    add(state, *[(t, "say " + t.lower()) for t in choices])
    current = describe(a)
    return f"{a.day} · {current}\nWhen was this? Say a time, a window or “skip”. You can stop at any point."


def next_item(c, state, old, message):
    rest = old.get("remaining", [])
    if rest:
        return message + "\n\n" + focus(c, rest[0], state, rest[1:])
    if buttons.preference(c) != "minimal":
        add(state, ("Timeline", "run timeline"), ("Review more", "run unplaced"))
    return message


def valid_pair(a, b, kind):
    if a.day != b.day:
        return False
    if kind == "inside" and a.minutes and b.minutes and a.minutes > b.minutes:
        return False
    if a.start_at and a.end_at and b.start_at and b.end_at:
        if kind == "inside":
            return b.start_at <= a.start_at and a.end_at <= b.end_at
        if kind == "after":
            return a.start_at >= b.end_at
        return a.start_at < b.end_at and b.start_at < a.end_at
    return True


def compatible(c, a):
    if a.related_id:
        b = lookup(c, a.related_id)
        if not b or not valid_pair(a, b, a.relation):
            return False
    for row in c.execute(
        "SELECT * FROM activities WHERE related_id=%s AND NOT cancelled FOR UPDATE",
        (a.id,),
    ):
        if not valid_pair(Activity.model_validate(row), a, row["relation"]):
            return False
    return True


def save(c, a, changes, old, state, cfg):
    from .activities import change

    updated = Activity.model_validate({**a.model_dump(), **changes})
    if not compatible(c, updated):
        return "That conflicts with a linked activity. Check both times or say “unlink” on the linked entry."
    change(c, a, "timing", **{key: getattr(updated, key) for key in changes})
    state["ids"] = [a.id]
    watch(c, state, a.id)
    detail = updated.time_window or "timing unknown"
    if updated.start_at and updated.end_at:
        detail = timing.display(updated.start_at, updated.end_at, cfg.zone)
    if updated.estimate_start:
        detail = "estimated " + timing.display(
            updated.estimate_start, updated.estimate_end, cfg.zone
        )
    if buttons.preference(c) != "minimal":
        buttons.offer_undo(c, state, a.id)
    return next_item(
        c,
        state,
        old,
        f"Updated #{a.id} · {updated.day} · {detail}"
        + (f" · {updated.minutes} minutes" if updated.minutes is not None else "")
        + (f" · {updated.relation} #{updated.related_id}" if updated.relation else ""),
    )


def propose(c, a, changes, old, state, cfg, question=None):
    if question or (
        a.minutes is not None
        and changes.get("minutes", a.minutes) != a.minutes
        and (changes.get("end_at") or changes.get("estimate_end"))
    ):
        state.update(
            proposal=a.model_copy(update=changes).model_dump(
                mode="json", include=set(changes)
            ),
            placing=a.id,
            ids=[a.id],
            remaining=old.get("remaining", []),
        )
        watch(c, state, a.id)
        add(
            state,
            ("Yes", "say yes"),
            ("Change time", "say change time"),
            ("Leave as recorded", "say leave as recorded"),
        )
        return (
            question
            or f"#{a.id} has {a.minutes} minutes. Those times give {changes['minutes']} minutes. Use the new duration?"
        )
    return save(c, a, changes, old, state, cfg)


def link(c, a, s, old, state, cfg, ids):
    if s == "unlink":
        return save(c, a, {"relation": None, "related_id": None}, old, state, cfg)
    kind = (
        "after"
        if s.startswith("after")
        else "inside"
        if re.search("part of|inside|included|contained", s)
        else "overlap"
    )
    number = re.search(r"#?(\d{1,18})$", s)
    target = (
        int(number[1])
        if number
        else ids[0]
        if len(ids) == 2 and "same time" in s
        else None
    )
    if target:
        b = lookup(c, target)
        if not b or b.id == a.id or b.related_id or not valid_pair(a, b, kind):
            return "Choose another compatible activity on the same day. Check its duration and times."
        return save(c, a, {"relation": kind, "related_id": b.id}, old, state, cfg)
    matches = [
        Activity.model_validate(r)
        for r in c.execute(
            f"SELECT * FROM activities WHERE {ELIGIBLE} AND id<>%s AND day=%s AND related_id IS NULL ORDER BY id DESC LIMIT 20",
            (a.id, a.day),
        )
    ]
    if "meeting" in s:
        matches = [
            b
            for b in matches
            if "meeting" in b.title.lower()
            and (not duration(s) or duration(s) == b.minutes)
        ]
    if "afternoon" in s:
        matches = [
            b
            for b in matches
            if b.time_window == "afternoon"
            or (b.start_at and 12 <= b.start_at.astimezone(cfg.zone).hour < 18)
            or "afternoon" in b.title.lower()
        ]
    if not matches:
        return "No matching confirmed activity that day. Scheduled events need attendance confirmation first."
    state.update(placing=a.id, ids=[a.id], remaining=old.get("remaining", []))
    watch(c, state, a.id)
    for b in matches[:5]:
        watch(c, state, b.id)
        for option in ["overlap", "inside"] if "link" in s else [kind]:
            add(state, (f"{option.title()} #{b.id}", f"say {option} #{b.id}"))
    return "Choose the other record. Say “inside #12” or “overlap #12”.\n" + "\n".join(
        map(describe, matches[:5])
    )


def edit_time(a, s, now, cfg):
    s = normalise(s)
    today = now.astimezone(cfg.zone).date()
    day = timing.on_day(s, a.day, today)
    if day > today and day != a.day:
        raise timing.Unclear("Please choose today or an earlier date.")
    if (
        timing.DATE.search(s)
        and re.search(r"\d", timing.DATE.sub("", s))
        and not duration(s)
        and not timing.SPAN.search(timing.DATE.sub("", s))
        and not re.fullmatch(
            r"(?:start(?:ed)? |end |finished at |at )?(?:about |around )?"
            + timing.CLOCK,
            timing.DATE.sub("", s).strip(),
        )
    ):
        raise ValueError
    if s == "keep duration only":
        return timing.floating(day, a.minutes)
    changes = timing.evidence(s, day, now, cfg.zone, a.minutes)
    if changes:
        return changes
    minutes = duration(s)
    if minutes is None and not timing.DATE.search(s):
        raise timing.Unclear(
            "Try 14:00, “end 15:00”, “yesterday afternoon” or “45 minutes”."
        )
    if minutes is not None and not 0 < minutes <= 525600:
        raise ValueError
    minutes = minutes or a.minutes
    start = a.start_at or a.estimate_start
    if start and minutes:
        if a.day != day:
            local = start.astimezone(cfg.zone)
            start = timing.stamp(day, (local.hour, local.minute), cfg.zone)
        return timing.interval(
            start,
            start + timedelta(minutes=minutes),
            cfg.zone,
            "estimated" if a.estimate_start else "explicit",
        )
    return timing.floating(day, minutes, a.time_window)


def respond(c, s, now, cfg, old, state):
    today = now.astimezone(cfg.zone).date()
    cmd, _, arg = s.partition(" ")
    session = old.get("placing") or old.get("batch")
    if session and s in (
        "stop",
        "cancel",
        "leave as recorded",
        "leave unplaced",
        "no",
        "review later",
        "/stop",
    ):
        return "Left as recorded. You can review again whenever you like."
    if old.get("batch") and s in ("review activities", "next page"):
        return without_times(
            c,
            state,
            None if old["scope"] == "all" else date.fromisoformat(old["scope"]),
            old["offset"] + 8 * int(s == "next page"),
            s == "review activities",
        )
    if cmd in ("/unplaced", "/reconcile", "/timeline", "/calendar", "/overlaps"):
        try:
            if arg and not timing.DATE.fullmatch(arg):
                raise ValueError
            day = timing.on_day(arg, today, today)
        except (OverflowError, ValueError):
            return "Use today, yesterday or a date like 2026-06-14."
        if cmd in ("/unplaced", "/reconcile"):
            return without_times(c, state, day if arg else None)
        return timeline.render(c, day, cfg, state, cmd[1:])
    ids = old.get("ids", [])
    if cmd == "/edit":
        if len(ids) == 1 and lookup(c, ids[0]):
            return focus(c, ids[0], state, edit=True)
        rows = c.execute(
            f"SELECT * FROM activities WHERE {ELIGIBLE} ORDER BY id DESC LIMIT 6"
        ).fetchall()
        for row in rows:
            watch(c, state, row["id"])
            add(state, (f"Edit #{row['id']}", f"edit {row['id']}"))
        return (
            "Choose a recent activity.\n"
            + "\n".join(describe(Activity.model_validate(r)) for r in rows)
            if rows
            else "No recent activities."
        )
    explicit = re.fullmatch(r"/place #?(\d{1,18})(?: (.+))?", s)
    if cmd == "/place" and not explicit:
        return "Use /place ID 14:00 [15:00] or /place ID end 15:00."
    link_words = re.search(
        r"^(?:that was (?:part of|included in)|those two .*same time|after my .*meeting|link to another activity|(?:inside|overlap|after) #?\d+$|unlink$)",
        s,
    )
    follow = re.search(
        r"^(?:(?:that|it) (?:was |happened )(?:actually )?(?:between|from|at |yesterday |before lunch|after lunch|this (?:morning|afternoon|evening))|(?:the meeting |that |it )?(?:started (?:at|about|around)|finished at|ended at)|i've been doing that for the (?:past|last))",
        s,
    )
    placing = old.get("placing")
    if not explicit and (s.startswith("/") or old.get("work_day") and not placing):
        return None
    if placing and re.match(
        r"^(?:i )?(?:spent|worked|played|had |went |just finished .+|i promised|i need|log |did )",
        s,
    ):
        return None
    if not (
        explicit
        or link_words
        or follow
        or placing
        or (
            ids
            and s
            in (
                "just finished",
                "morning",
                "afternoon",
                "evening",
                "before lunch",
                "after lunch",
                "enter exact time",
                "keep duration only",
                "change date",
                "edit duration",
            )
        )
    ):
        return None
    if explicit:
        aid = int(explicit[1])
        old = {}
        s = explicit[2] or ""
        link_words = re.match(r"(?:overlap|inside|after|unlink|link)\b", s)
    else:
        aid = placing or (
            ids[-1] if len(ids) == 1 or (len(ids) == 2 and link_words) else None
        )
        if not aid:
            return UNKNOWN
        if not buttons.current(c, old):
            return STALE
    a = lookup(c, aid)
    if not a:
        return UNKNOWN
    if s.startswith("the meeting") and "meeting" not in a.title.lower():
        return UNKNOWN
    if s == "skip":
        return next_item(c, state, old, "Skipped. Nothing changed.")
    if s in ("yes", "confirm") and old.get("proposal"):
        return save(c, a, old["proposal"], old, state, cfg)
    if link_words:
        return link(c, a, s, old, state, cfg, ids)
    prompts = {
        "change date": "Which date? Say yesterday or give DD/MM/YYYY.",
        "change category": "Which category? For example, Administration.",
        "edit duration": "How long? For example, 45 minutes.",
        "enter exact time": "Send 14:00, 14:00 15:00 or end 15:00.",
        "change time": "What time instead?",
    }
    if s in prompts or not s:
        state.update(
            placing=aid, ids=[aid], remaining=old.get("remaining", []), field=s
        )
        watch(c, state, aid)
        add(state, ("Stop", "say stop"))
        return prompts.get(s, prompts["enter exact time"])
    if old.get("field") == "change category":
        from .activities import correct

        return correct(c, f"/category {aid} {s}", cfg)
    if old.get("endpoint") == "end" and re.fullmatch(timing.CLOCK, s):
        s = "end " + s
    if s == "just finished" and a.minutes:
        log = c.execute(
            """SELECT occurred FROM conversation_turns WHERE ref=%s""",
            (a.source_ref.split(":")[0],),
        ).fetchone()
        logged = bool(
            log
            and a.source_type in ("text", "voice")
            and log["occurred"].astimezone(cfg.zone).date() == a.day
        )
        stamp = log["occurred"] if logged else now
        end = stamp.astimezone(UTC).replace(second=0, microsecond=0)
        start = end - timedelta(minutes=a.minutes)
        changes = timing.interval(start, end, cfg.zone, "estimated")
        return propose(
            c,
            a,
            changes,
            old,
            state,
            cfg,
            f"#{aid} · {a.minutes} minutes · {'logged' if logged else 'now'} at {end.astimezone(cfg.zone):%d %b %H:%M}. Save an estimate of {timing.display(start, end, cfg.zone)}?",
        )
    try:
        changes = edit_time(a, s, now, cfg)
    except (ValueError, OverflowError) as exc:
        state.update(placing=aid, ids=[aid], remaining=old.get("remaining", []))
        watch(c, state, aid)
        if "24-hour" in str(exc):
            endpoint = "end" if re.search(r"\b(?:finished|ended|end)\b", s) else "start"
            state["endpoint"] = endpoint
            if not timing.SPAN.search(s) and (
                match := re.search(rf"({timing.CLOCK})$", s)
            ):
                for suffix in ("am", "pm"):
                    hour, minute = timing.clock(match[1] + suffix)
                    label = f"{hour:02}:{minute:02}"
                    add(state, (label, "say " + endpoint + " " + label))
        add(state, ("Stop", "say stop"))
        return (
            str(exc)
            if isinstance(exc, timing.Unclear)
            else "Check the date, duration and times. Try 14:00 15:00."
        )
    if re.fullmatch(rf"(?:duration )?{timing.AMOUNT}", normalise(s)):
        return save(c, a, changes, old, state, cfg)
    return propose(c, a, changes, old, state, cfg)
