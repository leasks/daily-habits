from collections import defaultdict
from datetime import UTC, datetime, time, timedelta

from . import signals


def bounds(day, zone):
    return datetime.combine(day, time.min, zone).astimezone(UTC)


def endpoints(a):
    return (
        (a.start_at, a.end_at)
        if a.start_at and a.end_at
        else (a.estimate_start, a.estimate_end)
    )


def timing_class(a):
    if a.status == "PLANNED":
        return "Scheduled"
    if a.estimate_start or a.timing_precision == "estimated":
        return "Approximate"
    if a.start_at and a.end_at:
        return "Relative" if a.timing_precision == "relative" else "Explicit"
    if a.minutes is None:
        return "Unknown"
    return "Broad window" if a.time_window else "Duration only"


def eligible(a):
    if (
        a.cancelled
        or a.work_band
        or a.work_subset
        or a.relation in ("inside", "overlap")
    ):
        return False
    if a.source_type == "workday":
        return a.status in ("OBSERVED", "CONFIRMED") and a.minutes is not None
    return (
        a.status == "CONFIRMED"
        and a.kind not in ("running", "commitment", "idea", "note", "question")
        and not a.all_day
        and (a.minutes is not None or all(endpoints(a)))
    )


def uncertain(a):
    return a.confidence == "estimated" or timing_class(a) == "Approximate"


def evidence(rows):
    # A confirmed calendar copy with identical bounds and a manual log
    # cannot safely be claimed as additional effort.
    items = [a for a in rows if eligible(a)]
    manual = {
        endpoints(a) for a in items if a.source_type != "calendar" and all(endpoints(a))
    }
    seen = set()
    for a in items:
        if a.source_type == "calendar" and endpoints(a) in manual:
            continue
        if a.id and a.id in seen:
            continue
        seen.add(a.id)
        yield a


def union(intervals):
    end = None
    seconds = 0
    for left, right in sorted(intervals):
        seconds += (
            (right - max(end or left, left)).total_seconds()
            if end is None or right > end
            else 0
        )
        end = max(end or right, right)
    return int(seconds // 60)


def account(rows, first, last, zone):
    lo, hi = bounds(first, zone), bounds(last + timedelta(days=1), zone)
    classes, categories = defaultdict(int), defaultdict(int)
    firm, approx = [], []
    estimated = unplaced = professional = 0
    items = window(rows, first, last, zone)
    for a in evidence(items):
        if a.source_type == "workday":
            professional += a.minutes
            continue
        left, right = endpoints(a)
        if left and right:
            span = max(lo, left), min(hi, right)
            n = int((span[1] - span[0]).total_seconds() // 60)
            (approx if timing_class(a) == "Approximate" else firm).append(span)
        else:
            n = a.minutes
            unplaced += n
        classes[timing_class(a)] += n
        categories[a.category] += n
        if uncertain(a):
            estimated += n
    # A linked overlap cannot establish extra effort, but its actual
    # endpoints can extend the represented clock beyond its parent.
    placed = sum(classes.values()) - unplaced
    for a in items:
        if (
            a.relation != "overlap"
            or a.status != "CONFIRMED"
            or a.source_type == "workday"
        ):
            continue
        left, right = endpoints(a)
        if left and right:
            span = max(lo, left), min(hi, right)
            placed += int((span[1] - span[0]).total_seconds() // 60)
            (approx if timing_class(a) == "Approximate" else firm).append(span)
    total = sum(classes.values())
    clock = union(firm)
    combined = union(firm + approx)
    return {
        "effort": total,
        "classes": classes,
        "effort_categories": categories,
        "firm": clock,
        "incremental": combined - clock,
        "overlap": max(0, placed - combined),
        "estimates": estimated,
        "unplaced_minutes": unplaced,
        "professional": professional,
    }


def summary(rows, first, last, zone):
    data = account(rows, first, last, zone)
    if not data["classes"]:
        return ""
    text = f"Recorded effort {data['effort']}m (includes {data['estimates']}m of estimates). Accounted clock time {data['firm']}m firm + {data['incremental']}m approximate."
    if data["overlap"]:
        text += f" {data['overlap']}m overlap removed from clock time."
    if data["unplaced_minutes"]:
        text += f" {data['unplaced_minutes']}m without a start may overlap."
    return text


def conservative(rows, first, day, zone):
    total = 0
    for i in range((day - first).days + 1):
        d = first + timedelta(days=i)
        items = window(rows, d, d, zone)
        data = account(items, d, d, zone)
        loose = {a.id: a.minutes for a in items if not all(endpoints(a))}
        # An explicit 'after' chain establishes distinct floating observations.
        previous = {a.id: a.related_id for a in items if a.relation == "after"}

        def chain(key, loose=loose, previous=previous):
            seen = set()
            while key in loose and key not in seen:
                seen.add(key)
                key = previous.get(key)
            return sum(loose[k] for k in seen)

        total += (
            max([data["firm"] + data["incremental"]] + [chain(k) for k in loose])
            if all(a.id for a in items)
            else max(
                [data["firm"] + data["incremental"]]
                + [a.minutes for a in items if not all(endpoints(a))]
            )
        )
    return total


def window(rows, first, last, zone):
    lo, hi = bounds(first, zone), bounds(last + timedelta(days=1), zone)
    return [
        a
        for a in rows
        if not a.cancelled
        and (
            left < hi and right > lo
            if (left := endpoints(a)[0]) and (right := endpoints(a)[1]) and right > left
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
        if a.start_at and a.end_at and timing_class(a) != "Approximate":
            start = max(cursor, a.start_at)
            end = min(hi, a.end_at)
            if end > start:
                timed[a.category] += int((end - start).total_seconds() // 60)
                cursor = end
        elif a.minutes is not None and a.relation not in ("inside", "overlap"):
            if a.estimate_start and a.estimate_end:
                untimed[a.category] += int(
                    (
                        min(hi, a.estimate_end)
                        - max(bounds(first, zone), a.estimate_start)
                    ).total_seconds()
                    // 60
                )
            else:
                untimed[a.category] += a.minutes
    return timed, untimed


def describe(a):
    length = f" · {a.minutes}m" if a.minutes is not None else ""
    hint = (
        " · " + a.time_window
        if a.time_window
        else " · relative"
        if a.timing_precision == "relative"
        else " · estimated time"
        if a.estimate_start
        else ""
    )
    if a.confidence == "estimated":
        hint += " · estimated duration"
    link = f" · {a.relation} #{a.related_id}" if a.relation else ""
    return f"#{a.id} {a.title[:120]}{length}{hint}{link}"


def daily(rows, day, cfg, mode="today", promises=(), hidden=()):
    items = window(rows, day, day, cfg.zone)
    lines = [f"{mode.title()} · {day:%a %d %b}"]
    planned = [
        a for a in items if a.status == "PLANNED" and a.source_type == "calendar"
    ]
    if headline := summary(items, day, day, cfg.zone):
        lines.append(headline)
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
    "BATCH": "Group related work into a single review.",
    "STANDARDISE": "Try a reusable template.",
    "REDUCE_FREQUENCY": "Check whether a longer interval would work.",
    "AUTOMATE": "Prototype one reusable collection form and reminder. Compare with one manual run.",
    "SIMPLIFY": "Try one shared checklist. Measure the next run.",
    "ELIMINATE": "Check who needs this. Agree a trial pause first.",
    "DELEGATE": "Agree an owner and handover criteria before transferring.",
    "INVESTIGATE": "Check whether changing this routine would actually help.",
    "PROTECT": "Reserve a repeat slot and guard it against interruptions.",
}


def opportunities(rows, day, cfg):
    first = day - timedelta(days=6)
    history = defaultdict(list)
    for a in [*evidence(rows), *(r for r in rows if not eligible(r))]:
        if (
            eligible(a)
            or (
                not a.cancelled
                and (
                    a.source_type != "workday"
                    or a.delegation
                    or a.automation
                    or signals.veto(a)
                )
                and a.status in ("CONFIRMED", "OBSERVED")
                and a.kind not in ("running", "note", "question", "commitment")
                and not a.relation
            )
        ) and a.day <= day:
            history[a.topic].append(a)
    result = []
    for key, past in history.items():
        group = window(past, first, day, cfg.zone)
        if not group:
            continue
        protected = any(
            signals.protected(a)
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
            for a in past
        )
        freq = next((a.frequency for a in group if a.frequency), None)
        friction = sum(bool(a.frustration) for a in group)
        auto = signals.supported(group, "automation")
        delegate = signals.supported(group, "delegation")
        mapped = [
            a for a in group if a.opportunity or a.taxonomy or a.mapping_source == "ai"
        ]
        if mapped:
            auto = auto and not any(a.automation is False for a in past)
            delegate = delegate and not any(a.delegation is False for a in past)
        choice = (
            max(mapped, key=lambda a: (a.day, a.id)).opportunity if mapped else None
        )
        if choice == "NONE" and not protected:
            continue
        if protected or choice == "PROTECT":
            protected = True
            action = "PROTECT"
        elif mapped:
            action = choice if choice in SOLUTIONS else "INVESTIGATE"
            if action in ("AUTOMATE", "DELEGATE") and not (
                auto if action == "AUTOMATE" else delegate
            ):
                action = "INVESTIGATE"
            if action == "INVESTIGATE" and not (
                friction or auto or delegate or len(past) > 1 or choice == "INVESTIGATE"
            ):
                continue
        elif delegate:
            action = "DELEGATE"
        elif auto:
            action = "AUTOMATE"
        elif any("unnecessary" in a.title.lower() for a in group):
            action = "ELIMINATE"
        elif len(past) > 1 or freq or friction:
            action = "SIMPLIFY"
        else:
            continue
        samples = list(evidence(group))
        signalled = bool(
            friction or auto or delegate or action in ("ELIMINATE", "PROTECT")
        )
        if not signalled and not mapped:
            action = "INVESTIGATE"
        known = conservative(samples, first, day, cfg.zone)
        recurring = sum(1 for _ in evidence(past)) > 1
        saving = (known + 2) // 4 if known and not protected and recurring else None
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
                "confidence": "medium"
                if len({a.day for a in samples}) >= 3
                and known
                and not any(uncertain(a) for a in samples)
                else "low",
                "next": SOLUTIONS[action],
                "status": "IDENTIFIED",
            }
        )
    return sorted(
        result,
        key=lambda x: (
            x["action"] == "PROTECT",
            x["action"] == "INVESTIGATE",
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
    if headline := summary(items, day - timedelta(days=6), day, cfg.zone):
        lines.append(headline)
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


def valid_pair(a, b, kind, zone=None):
    # A run starting yesterday can contain today's listening. Only
    # relax the calendar-day boundary if its interval actually spans it.
    if a.day != b.day:
        left, right = endpoints(b)
        if (
            not zone
            or not left
            or not right
            or kind == "after"
            or not (
                left < bounds(a.day + timedelta(days=1), zone)
                and right > bounds(a.day, zone)
            )
        ):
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


def participation(rows, first, last, zone):
    """Manual domain effort, including concurrent records. Never add it to account().

    Clip positioned evidence before counting. Keep duration-only links unplaced
    even if their parent has a known start. Do not infer a missing parent's time.
    """

    lo, hi = bounds(first, zone), bounds(last + timedelta(days=1), zone)
    by_id = {}
    for row in window(rows, first, last, zone):
        if (
            row.source_type in ("text", "voice")
            and row.status == "CONFIRMED"
            and not (row.all_day or row.work_band or row.work_subset)
            and row.kind in ("activity", "achievement", "reflection", "friction")
        ):
            by_id[row.id or id(row)] = row

    result = {}
    for domain in sorted({d for a in by_id.values() for d in a.domains}):
        firm, approx, others = [], [], []
        unplaced = linked = unknown = estimated = effort = stale = shared = 0
        for a in by_id.values():
            left, right = endpoints(a)
            span = (
                (max(lo, left), min(hi, right))
                if left and right and left < right
                else None
            )
            if domain not in a.domains:
                if span:
                    others.append(span)
                continue
            if span:
                minutes = int((span[1] - span[0]).total_seconds() // 60)
                (approx if timing_class(a) == "Approximate" else firm).append(span)
            elif a.minutes is not None:
                minutes = a.minutes
                unplaced += minutes
            else:
                unknown += 1
                continue
            effort += minutes
            if uncertain(a):
                estimated += minutes
            if len(set(a.domains)) > 1:
                shared += minutes
            if a.relation:
                parent = by_id.get(a.related_id)
                if not parent or not valid_pair(a, parent, a.relation, zone):
                    stale += 1
                elif a.relation in ("inside", "overlap"):
                    linked += minutes
        clock = union(firm)
        combined = union(firm + approx)
        result[domain] = {
            "effort": effort,
            "firm": clock,
            "incremental": combined - clock,
            "unplaced": unplaced,
            "estimated_subset": estimated,
            "unknown_entries": unknown,
            "linked_effort": linked,
            "shared_effort": shared,
            "unverified_links": stale,
            "internal_overlap": max(0, effort - unplaced - combined),
            "other_overlap": max(
                0, combined + union(others) - union(firm + approx + others)
            ),
        }
    return result
