"""Owner-local session changes. The activity row itself is the durable timer."""

import re
from datetime import UTC, datetime, timedelta

from . import buttons, dialogue, reconcile, timing
from .durations import normalise
from .parsing import Activity, duration


def subject(s):
    s = timing.AGO.sub("", s)
    s = re.sub(rf"\bat {timing.CLOCK}\b", "", s)
    s = timing.FINISH.sub("", timing.START.sub("", s))
    return re.sub(
        r"\b(?:with|that|it|now|my|the|to|working|work|on|just)\b", "", s
    ).strip()


def ask(c, a, state, end=None):
    state.update(
        ids=[a.id], duration_for=a.id, finish_at=end.isoformat() if end else None
    )
    buttons.watch(c, state, a.id)
    if buttons.preference(c) != "minimal":
        buttons.add(
            state,
            *[
                (f"{n} min" if n < 60 else "1 hour", f"duration {n} minutes")
                for n in (15, 30, 45, 60)
            ],
            ("Other", "duration other"),
            ("Leave duration unknown", "duration unknown"),
        )
    return "How long did " + (subject(timing.spoken(a.title)) or "that") + " take?"


def answer(c, old, state, s, cfg):
    from .activities import change

    a = reconcile.lookup(c, old["duration_for"])
    if not a or a.minutes is not None or not buttons.current(c, old):
        return reconcile.STALE
    if s in ("unknown", "leave duration unknown"):
        return "Left the duration unknown."
    if s == "other":
        state.update(
            {k: old[k] for k in ("ids", "duration_for", "finish_at", "versions")}
        )
        return "How long? For example, 35 minutes."
    n = duration(s)
    if not n or n > 1440:
        return (
            "Check the duration and use /correct "
            + str(a.id)
            + " followed by the minutes."
        )
    end = datetime.fromisoformat(old["finish_at"]) if old.get("finish_at") else None
    estimate = bool(timing.UNCERTAIN.search(s))
    changes = (
        timing.interval(
            end - timedelta(minutes=n),
            end,
            cfg.zone,
            "estimated" if estimate else "relative",
        )
        if end
        else timing.floating(a.day, n, a.time_window)
    )
    change(
        c, a, "duration", confidence="estimated" if estimate else "reported", **changes
    )
    return receipt(c, a.id, state, cfg)


def receipt(c, aid, state, cfg):
    a = reconcile.lookup(c, aid)
    buttons.watch(c, state, aid)
    state.update(ids=[aid], logged=True)
    text = f"Logged {dialogue.length(a.minutes)} on {a.project or subject(timing.spoken(a.title)) or dialogue.label(a)}."
    if a.confidence == "estimated":
        text = text.replace("Logged ", "Logged approximately ", 1)
    if a.start_at:
        text += " " + timing.display(a.start_at, a.end_at, cfg.zone)
    if a.estimate_start:
        text += " Estimated " + timing.display(
            a.estimate_start, a.estimate_end, cfg.zone
        )
    return text


def respond(c, text, now, cfg, old, state):
    from .activities import change

    s = timing.spoken(normalise(text))
    if old.get("duration_for") and re.fullmatch(
        rf"(?:other|unknown|leave duration unknown|(?:about |roughly )?{timing.AMOUNT})",
        s,
    ):
        return answer(c, old, state, s, cfg)
    supplied = None
    correction = re.fullmatch(rf"actually (?:i )?finished at ({timing.CLOCK})", s)
    cancel = s == "cancel that activity"
    if correction or cancel:
        ids = old.get("ids", [])
        if len(ids) != 1 or not buttons.current(c, old):
            return reconcile.UNKNOWN
        row = c.execute(
            "SELECT * FROM activities WHERE id=%s AND NOT cancelled AND source_type IN ('text','voice') AND kind IN ('running','activity','finish') FOR UPDATE",
            (ids[0],),
        ).fetchone()
        if not row:
            return reconcile.UNKNOWN
        a = Activity.model_validate(row)
        if cancel:
            if c.execute(
                "SELECT 1 FROM activities WHERE related_id=%s AND NOT cancelled",
                (a.id,),
            ).fetchone():
                return "Please unlink the related activities first."
            change(c, a, "cancel", cancelled=True)
            return "Cancelled that activity. /undo to reverse."
        if not a.start_at or a.relation:
            return reconcile.UNKNOWN
        end = timing.stamp(
            (a.end_at or now).astimezone(cfg.zone).date(),
            timing.clock(correction[1]),
            cfg.zone,
        )
    else:
        if (
            not timing.FINISH.match(s)
            or timing.not_done(s)
            or timing.RANGE.search(s)
            or timing.DATE.search(s)
            or timing.WINDOW.search(s)
            or re.search(
                r"[;\n]|\b(?:first|second|promise|commitment|from|between)\b",
                text.lower(),
            )
        ):
            return
        supplied = duration(s)
        clean = timing.AGO.sub("", s)
        if supplied:
            if len(re.findall(rf"\b{timing.AMOUNT}", clean)) != 1 or re.search(
                r"\b(?:followed by|including|then)\b", clean
            ):
                return
            clean = re.sub(
                rf"\b(?:for |lasted )?(?:about |roughly |approximately )?{timing.AMOUNT}(?: of)?",
                "",
                clean,
            )
        name = subject(" ".join(clean.split()))
        rows = c.execute(
            "SELECT * FROM activities WHERE kind='running' AND NOT cancelled AND source_type IN ('text','voice') ORDER BY start_at DESC FOR UPDATE",
        ).fetchall()
        if any(
            not r["start_at"]
            or r["start_at"] > now
            or r["end_at"]
            or r["minutes"] is not None
            or r["source_type"] not in ("text", "voice")
            for r in rows
        ):
            return "Please check the running records with /timer before finishing."
        matches = [
            Activity.model_validate(r)
            for r in rows
            if not name
            or name == subject(timing.spoken(r["title"]))
            or name == (r["project"] or "").lower()
        ]
        if len(matches) > 1:
            return (
                "Which session did you finish? "
                + ", ".join(f"#{a.id} {a.title[:50]}" for a in matches[:5])
                + ". Say finished followed by its name."
            )
        if not matches:
            if (
                not supplied
                and not name
                and not old.get("ids")
                and not old.get("promise")
            ):
                return "Which activity did you finish?"
            return
        if not name and old.get("promise"):
            return "Do you mean the timed activity or the promise? Use /done ID for a promise."
        a = matches[0]
        end = finish_time(s, now, cfg)
    if end > now or not timedelta(minutes=1) <= end - a.start_at <= timedelta(hours=12):
        return f"Please check the elapsed time for #{a.id}. Use /correct {a.id} followed by the duration."
    start = a.start_at
    if supplied is not None:
        elapsed = int((end - start).total_seconds() // 60)
        if not supplied or abs(elapsed - supplied) > 5:
            return f"Timer #{a.id} shows {elapsed} minutes. You reported {supplied}. Which duration should I use? Send /correct {a.id} followed by the minutes."
        start = end - timedelta(minutes=supplied)
    changes = timing.interval(
        start,
        end,
        cfg.zone,
        "explicit"
        if a.timing_precision == "explicit" and (correction or " at " in s)
        else "relative",
    )
    if supplied and timing.UNCERTAIN.search(s):
        changes["confidence"] = "estimated"
    if not reconcile.compatible(c, a.model_copy(update=changes), cfg.zone):
        return "Check linked times in /timeline."
    change(c, a, "finish", kind="activity", status="CONFIRMED", **changes)
    return receipt(c, a.id, state, cfg)


def finish_time(s, now, cfg):
    if at := re.search(rf"\bat ({timing.CLOCK})\b", s):
        return timing.stamp(
            now.astimezone(cfg.zone).date(), timing.clock(at[1]), cfg.zone
        )
    ago = timing.AGO.search(s)
    return now.astimezone(UTC).replace(second=0, microsecond=0) - timedelta(
        minutes=duration(ago[1]) if ago else 0
    )
