"""Render from owner records. Never use the outbound message as AI context."""

import hashlib

from . import (
    attention,
    buttons,
    capacity,
    correspondence,
    memory,
    personal,
    planning,
    promises,
    workday,
)
from .capacity import DAY


def fingerprint(value):
    return hashlib.sha256(value.encode()).hexdigest()


def debrief(c, cfg, day):
    rows = workday.entries(c, day - 7 * DAY, day - DAY)
    options = []
    if any(a.delegation for a in rows):
        options.append("You flagged work to hand over. Has anything changed?")
    if any(a.topic == "reporting" and a.frustration for a in rows):
        options.append("You mentioned reporting friction. Did it recur today?")
    if any(
        "strateg" in f["content"].lower()
        for f in memory.facts(c, day, ["goal", "priority"])
    ):
        options.append("Did you manage to protect any strategic time today?")
    if not options:
        return workday.PROMPT
    previous = c.execute(
        "SELECT response FROM conversation_turns WHERE ref LIKE 'job:workday_prompt:%' ORDER BY occurred DESC LIMIT 1"
    ).fetchone()
    question = next(
        (q for q in options if not previous or q not in previous["response"]), None
    )
    return (
        workday.PROMPT
        if not question
        else question + "\n" + workday.PROMPT.split("\n")[1]
    )


def reduced(c, cfg, now, name, save=False):
    """No optional attention, AI or portfolio state. Honour leave restrictions."""
    from . import holidays
    from .activities import report

    day = now.astimezone(cfg.zone).date()
    if holidays.active(c, day)["full_mode"]:
        return holidays.digest(c, cfg, now, name)
    return report(c, day, cfg, name, save)


def render(c, cfg, now, name, state, save=False):
    from . import engineering

    body = _render(c, cfg, now, name, state, save)
    if name == "morning" and (summary := engineering.overnight(c, now)):
        body += "\nOvernight engineering\n" + summary
    if name in ("morning", "evening"):
        from . import board, holidays

        day = now.astimezone(cfg.zone).date()
        if (
            memory.mode(c, cfg, day) != "quiet"
            and attention.mode(c, cfg) != "off"
            and not holidays.active(c, day)["away"]
            and name == "evening"
        ):
            # Optional prose must never prevent delivery of the underlying briefing.
            from . import checkin, followthrough, job_health

            body += job_health.attempt(
                c,
                now,
                "deferred-advice",
                lambda: checkin.deferred(c, cfg, day),
                default="",
            )

            associations = list(followthrough.pairs(c, cfg, day))
            confirmed = {
                t[1]
                for t, result, *_ in associations
                if t[0] == "promise" and result in ("yes", "partial")
            }
            if name == "evening" and any(
                result is None and a["day"] == day
                for _, result, _, _, a in associations
            ):
                body += "\nPossible progress · review privately with /progress."
            for r in promises.opened(c):
                if (
                    r["review_on"]
                    and r["review_on"] <= day
                    and (not r["last_review"] or r["last_review"] < r["review_on"])
                    and not r["muted"]
                    and not r["waiting"]
                    and not r["reminder_at"]
                    and r["adviser"] in board.visible(c, cfg, day)
                    and name == "evening"
                ):
                    if r["id"] in confirmed:
                        body += "\nProgress recorded, completion still open."
                    body += f"\nReview · {r['title'][:90]} — complete, adjust or leave open? /commitments"
                    state.setdefault("checks", []).append(
                        [r["id"], str(r["review_on"])]
                    )
                    if len(state["checks"]) >= 3:
                        break
        if (
            name == "morning"
            and memory.mode(c, cfg, day) != "quiet"
            and attention.mode(c, cfg) == "off"
            and not holidays.active(c, day)["full_mode"]
        ):
            agreed = planning.get(c, day)
            if agreed and agreed["accepted"]:
                body += "\n" + planning.show(c, cfg, now, day, state, True)
        meetings = board.history(c, 1)
        if meetings and meetings[0]["week"] == str(
            day - ((day.weekday() - cfg.board_day) % 7) * board.DAY
        ):
            allowed = board.visible(c, cfg, day)
            for p in meetings[0]["choices"]:
                if p["status"] in ("accepted", "in progress") and p["key"] in allowed:
                    body += "\nWeekly priority · " + p["text"]
                    break
    return body


def _render(c, cfg, now, name, state, save=False):
    from .activities import report

    day = now.astimezone(cfg.zone).date()
    from . import holidays

    if holidays.active(c, day)["full_mode"]:
        body = holidays.digest(c, cfg, now, name)
        if (
            cfg.email_alerts_during_holiday
            and correspondence.mailboxes(cfg)
            and memory.mode(c, cfg, day) != "quiet"
        ):
            rows = correspondence.items(c, cfg, day, "important")
            body += f"\nPersonal inbox · {len(rows)} open important or urgent items in the index. See /inbox."
        return body
    enabled = attention.mode(c, cfg) != "off" and memory.mode(c, cfg, day) != "quiet"
    simple = buttons.preference(c) == "minimal"
    if not enabled:
        return report(c, day, cfg, name, save) + (
            personal.due(c, day) if name in ("evening", "weekly") else ""
        )
    lines = []
    ready = attention.ranked(c, True, day)
    if name == "morning":
        lines.append(f"Good morning, {cfg.preferred_name} · {day:%A %d %B}")
        scheduled = [a for a in capacity.events(c, cfg, day) if a.status == "PLANNED"]
        if scheduled:
            lines.append("Scheduled · attendance unknown")
            lines.extend(
                (
                    "All day"
                    if a.all_day
                    else a.start_at.astimezone(cfg.zone).strftime("%H:%M")
                )
                + " · "
                + a.title[:55]
                for a in scheduled[:4]
            )
        values, note, _, _ = planning.proposed(c, day)
        if values:
            lines.append(planning.show(c, cfg, now, day, state, True))
            if "Low energy" not in note and not any(v.get("basis") for v in values):
                lines.append(
                    capacity.suggestion(c, cfg, day, now, tonight="tonight" in note)
                )
            if any(v.get("promise") for v in values):
                lines.append(
                    "Check the earliest deadline before choosing a focus block."
                )
        else:
            buttons.add(
                state,
                ("Plan today", "run plan"),
                ("Review attention", "run attention"),
                ("Timeline", "run timeline"),
            )
        other = [
            r
            for r in promises.opened(c)
            if not r["muted"] and (not r["due"] or r["due"] > day + 2 * DAY)
        ]
        if other:
            lines.append("Open · " + promises.label(other[0], cfg, now))
        if boundary := memory.facts(c, day, ["boundary"]):
            lines.append("Protect · " + boundary[0]["content"][:70])
        if mail := correspondence.digest(c, cfg, day):
            lines.append(mail.strip()[:280])
        if trial := c.execute(
            "SELECT id,review_on FROM experiments WHERE status='active' AND review_on=%s ORDER BY id LIMIT 1",
            (day,),
        ).fetchone():
            lines.append(f"Trial #{trial['id']} · review today with /experiments")
        if cfg.energy_check:
            lines.append("How is your energy?")
        ready = [
            r
            for r in ready
            if r["band"] != "WEEKLY_REVIEW" and not r["source"].startswith("mail:")
        ]
    else:
        base = report(c, day, cfg, name, save)
        if name == "evening":
            if cfg.workday_enabled and (entries := workday.entries(c, day, day)):
                section = workday.summary(entries)
                base = (
                    base.replace(
                        "\n" + section, "\nWorkday recorded · /workday for the detail."
                    )
                    if section
                    else base
                )
            if comparison := planning.compare(c, day):
                lines.append(comparison)
            if planning.proposed(c, day + DAY)[0]:
                lines.append(planning.show(c, cfg, now, day + DAY, state, True))
            buttons.add(
                state,
                ("Review today", "run plan"),
                ("Tomorrow", "run tomorrow"),
                ("Finish for today", "finish"),
            )
        lines.insert(0, base + personal.due(c, day))
        ready = [
            r
            for r in ready
            if r["band"] == "WEEKLY_REVIEW"
            or (
                name == "evening"
                and r["source"].startswith(("decision:", "prep:", "clash:"))
            )
        ]
    # Avoid giving three prompts for one pair of conflicting appointments.
    pairs = {e[0] for r in ready[:3] for e in r["evidence"].get("events", [])}
    ready = [
        r
        for r in ready
        if "event" not in r["evidence"] or r["evidence"]["event"][0] not in pairs
    ]
    if ready:
        state["surface"] = [[r["id"], r["revision"]] for r in ready[:3]]
        lines.append("Needs attention")
        lines.extend(attention.line(r) for r in ready[:3])
        buttons.add(state, ("Review items", "run attention"))
    if name == "morning" and len(lines) == 1:
        lines.append("Nothing recorded here yet.")
    if simple:
        state.pop("_options", None)
    return "\n".join(lines)
