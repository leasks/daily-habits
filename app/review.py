from collections import defaultdict
from datetime import UTC, datetime, time, timedelta


def bounds(day, zone):
    return datetime.combine(day, time.min, zone).astimezone(UTC)


def window(rows, first, last, zone):
    lo, hi = bounds(first, zone), bounds(last + timedelta(days=1), zone)
    return [
        a
        for a in rows
        if not a.cancelled
        and (
            a.start_at < hi and a.end_at > lo
            if a.start_at and a.end_at and a.end_at > a.start_at
            else first <= a.day <= last
        )
    ]


def totals(rows, first, last, zone):
    """Attribute intersections once to earliest start, then lowest ID."""
    timed, untimed = defaultdict(int), defaultdict(int)
    cursor = bounds(first, zone)
    hi = bounds(last + timedelta(days=1), zone)
    confirmed = [a for a in window(rows, first, last, zone) if a.status == "CONFIRMED"]
    for a in sorted(confirmed, key=lambda a: (a.start_at or hi, a.id)):
        if a.start_at and a.end_at:
            start = max(cursor, a.start_at)
            end = min(hi, a.end_at)
            if end > start:
                timed[a.category] += int((end - start).total_seconds() // 60)
                cursor = end
        elif a.minutes is not None and a.relation not in ("inside", "overlap"):
            untimed[a.category] += a.minutes
    return timed, untimed


def describe(a):
    length = f" · {a.minutes}m" if a.minutes is not None else ""
    hint = (
        " · " + a.time_window
        if a.time_window
        else " · estimated time"
        if a.estimate_start
        else ""
    )
    link = f" · {a.relation} #{a.related_id}" if a.relation else ""
    return f"#{a.id} {a.title[:120]}{length}{hint}{link}"


def daily(rows, day, cfg, mode="today", promises=(), hidden=()):
    items = window(rows, day, day, cfg.zone)
    lines = [f"{mode.title()} · {day:%a %d %b}"]
    planned = [
        a for a in items if a.status == "PLANNED" and a.source_type == "calendar"
    ]
    if mode != "morning":
        for label, status in [
            ("Confirmed", "CONFIRMED"),
            ("Observed", "OBSERVED"),
            ("Inferred", "INFERRED"),
        ]:
            matches = [describe(a) for a in items if a.status == status]
            if matches:
                lines.append(label + "\n" + "\n".join(matches[:12]))
        for label, values in zip(
            [
                "Timed (overlap removed)",
                "Duration recorded, timing unknown (may overlap)",
            ],
            totals(items, day, day, cfg.zone),
        ):
            if values:
                lines.append(
                    label + " · " + ", ".join(f"{k} {v}m" for k, v in values.items())
                )
        for label, attr in [
            ("Wins", lambda a: a.kind == "achievement"),
            ("Friction", lambda a: a.frustration),
            ("Ideas", lambda a: a.automation or a.delegation or a.kind == "idea"),
        ]:
            matches = [a.title[:70] for a in items if attr(a)]
            if matches:
                lines.append(label + " · " + " / ".join(matches[:3]))
        if mode == "evening":
            candidate = next(
                (
                    p
                    for p in opportunities(items, day, cfg)
                    if p["action"] != "PROTECT" and p["topic"] not in hidden
                ),
                None,
            )
            if candidate:
                lines.append(
                    "Consider · " + candidate["topic"] + " — " + candidate["next"]
                )
    if planned:
        lines.append(
            "Scheduled, attendance unknown\n"
            + "\n".join(
                (
                    a.start_at.astimezone(cfg.zone).strftime("%H:%M ")
                    if not a.all_day
                    else "All day "
                )
                + describe(a)
                for a in planned[:8]
            )
        )
    if promises:
        lines.append("Open promises\n" + "\n".join(describe(a) for a in promises[:6]))
        if mode == "morning" and promises[0].day <= day:
            lines.append("Follow up first · " + describe(promises[0]))
    if len(lines) == 1:
        lines.append("Nothing recorded here yet.")
    if mode == "morning" and cfg.energy_check:
        lines.append("How is your energy?")
    if mode == "evening" and planned:
        lines.append(f"Did you attend #{planned[0].id}? /confirm {planned[0].id}")
    return "\n".join(lines)


SOLUTIONS = {
    "AUTOMATE": "Prototype one reusable collection form and reminder. Compare with one manual run.",
    "SIMPLIFY": "Try one shared checklist. Measure the next run.",
    "ELIMINATE": "Check who needs this. Agree a trial pause first.",
    "DELEGATE": "Agree an owner and handover criteria before transferring.",
    "PROTECT": "Reserve a repeat slot and guard it against interruptions.",
}


def opportunities(rows, day, cfg):
    first = day - timedelta(days=6)
    history = defaultdict(list)
    for a in rows:
        if not a.cancelled and a.status != "PLANNED" and a.day <= day:
            history[a.topic].append(a)
    result = []
    for key, past in history.items():
        group = [a for a in past if a.day >= first]
        if not group:
            continue
        protected = any(
            a.enjoyment
            or (
                a.kind != "idea"
                and a.category
                in (
                    "Family and relationships",
                    "Rest and leisure",
                    "Health and energy",
                    "Football and coaching",
                )
            )
            for a in group
        )
        freq = next((a.frequency for a in group if a.frequency), None)
        friction = sum(bool(a.frustration) for a in group)
        auto = any(a.automation for a in group)
        delegate = any(a.delegation for a in group)
        if protected:
            action = "PROTECT"
        elif delegate:
            action = "DELEGATE"
        elif auto or (
            key in ("reporting", "availability", "email") and (len(past) > 1 or freq)
        ):
            action = "AUTOMATE"
        elif any("unnecessary" in a.title.lower() for a in group):
            action = "ELIMINATE"
        elif len(past) > 1 or freq or friction:
            action = "SIMPLIFY"
        else:
            continue
        timed, _ = totals(group, first, day, cfg.zone)
        # Use only the larger of a single floating observation and the placed union.
        known = max(
            [sum(timed.values())]
            + [
                a.minutes or 0
                for a in group
                if a.status == "CONFIRMED"
                and not a.start_at
                and a.relation not in ("inside", "overlap")
            ]
        )
        saving = known // 4 if known and not protected and len(past) > 1 else None
        result.append(
            {
                "topic": key,
                "action": action,
                "evidence": [a.id for a in group],
                "history": len(past),
                "frequency": freq,
                "friction": friction,
                "minutes": known or None,
                "weekly": saving,
                "annual": saving * 52 if saving else None,
                "assumption": "Trial scenario: save 25% of conservative recorded minutes for 52 similar weeks. Never add across proposals.",
                "effort": None,
                "payback": None,
                "burden": None,
                "predictability": "recurring" if freq else "unknown",
                "risk": "Check privacy and dependencies first",
                "confidence": "medium" if len(group) >= 3 and known else "low",
                "next": SOLUTIONS[action],
                "status": "IDENTIFIED",
            }
        )
    return sorted(
        result,
        key=lambda x: (
            x["action"] == "PROTECT",
            -(x["weekly"] or 0),
            -x["friction"],
            x["topic"],
        ),
    )


def weekly(rows, day, cfg, proposals):
    items = window(rows, day - timedelta(days=6), day, cfg.zone)
    lines = [
        f"Seven days to {day} · {sum(a.status == 'CONFIRMED' for a in items)} confirmed records"
    ]
    for label, values in zip(
        ["Timed", "Duration recorded, timing unknown (may overlap)"],
        totals(items, day - timedelta(days=6), day, cfg.zone),
    ):
        if values:
            lines.append(
                label + " · " + ", ".join(f"{k} {v}m" for k, v in values.items())
            )
    best = next(
        (
            p
            for p in proposals
            if p["action"] != "PROTECT"
            and p["status"] in ("IDENTIFIED", "INVESTIGATING", "APPROVED")
        ),
        None,
    )
    if best:
        p = best
        lines.extend(
            [
                f"{p['action']} · {p['topic']} ({p['status']})",
                f"Records {p['evidence'][:12]} · {p['history']} in history · reported {p['frequency'] or 'unknown'} · friction signals {p['friction']}",
                f"Predictability {p['predictability']} · confidence {p['confidence']}. {p['risk']}.",
                p["next"],
                f"Estimated {p['weekly']}m/week · {p['annual']}m/year from {p['minutes']}m. "
                + p["assumption"]
                if p["weekly"]
                else "Saving unknown.",
                "Effort, cognitive burden and payback unknown. No verified savings.",
                f"/accept {p['topic']} · /dismiss or /defer with same topic",
            ]
        )
    else:
        lines.append("No new improvement to prioritise.")
    protected = [p["topic"] for p in proposals if p["action"] == "PROTECT"]
    if protected:
        lines.append("Protect · " + ", ".join(protected[:5]))
    return "\n".join(lines)
