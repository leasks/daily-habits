"""Pure Ledger calculations. The unit of time is a minute of evidence."""

from collections import Counter
from datetime import date, timedelta
from statistics import mean

from . import review

DAY = timedelta(days=1)
PERIODS = {
    "today": "Today",
    "yesterday": "Yesterday",
    "week": "This week",
    "previous": "Last week",
    "7": "Last 7 days",
    "30": "Last 30 days",
}


def period(day, query):
    monday = day - day.weekday() * DAY
    key = query.get("period", "today")
    choices = {
        "today": (day, day),
        "yesterday": (day - DAY, day - DAY),
        "week": (monday, day),
        "previous": (monday - 7 * DAY, monday - DAY),
        "7": (day - 6 * DAY, day),
        "30": (day - 29 * DAY, day),
    }
    if key == "custom":
        first, last = (
            date.fromisoformat(query.get("from", "")),
            date.fromisoformat(query.get("to", "")),
        )
        if day - 55 * DAY <= first <= last <= day:
            return first, last
    if key not in choices:
        raise ValueError
    return choices[key]


def allocation(rows, first, last, zone):
    items = review.window(rows, first, last, zone)
    work = [a for a in items if a.source_type == "workday"]
    manual = [
        a for a in items if a.source_type != "workday" and a.status == "CONFIRMED"
    ]
    plans = [a for a in items if a.source_type == "calendar" and a.status == "PLANNED"]
    placed, floating = review.totals(manual, first, last, zone)
    schedule = review.totals(
        [a.model_copy(update={"status": "CONFIRMED"}) for a in plans if not a.all_day],
        first,
        last,
        zone,
    )[0]
    exact = sorted(
        [a for a in manual if a.start_at and a.end_at], key=lambda a: (a.start_at, a.id)
    )
    loose = [
        a
        for a in manual
        if not (a.start_at and a.end_at)
        and (
            a.minutes is not None
            or a.kind not in ("idea", "commitment", "note", "reflection")
        )
    ]
    intervals = sorted(
        exact + [a for a in loose if a.estimate_start and a.estimate_end],
        key=lambda a: review.endpoints(a)[0],
    )
    loose_categories = Counter()
    for a in review.evidence(loose):
        if not a.estimate_start:
            loose_categories[a.category] += a.minutes
    overlaps = set()
    latest = None
    for a in intervals:
        if latest and review.endpoints(a)[0] < review.endpoints(latest)[1]:
            overlaps.update((latest.id, a.id))
        if not latest or review.endpoints(a)[1] > review.endpoints(latest)[1]:
            latest = a
    counted = list(review.evidence(work))
    return {
        **review.account(items, first, last, zone),
        "timed": sum(placed.values()),
        "categories": placed,
        "floating": sum(floating.values()),
        "unplaced": floating,
        "exact": exact,
        "intervals": intervals,
        "loose_categories": loose_categories,
        "loose": loose,
        "plans": plans,
        "scheduled": sum(schedule.values()),
        "overlaps": overlaps,
        "unknown": sum(a.minutes is None for a in loose),
        "estimated": sum(
            a.minutes or 0
            for a in loose
            if (a.time_window or a.estimate_start)
            and a.relation not in ("inside", "overlap")
        ),
        "work": work,
        "unknown_work": sum(
            a.minutes is None and not a.work_band and not a.work_subset for a in work
        ),
        "work_count": len(counted),
        "reported": sum(a.minutes for a in counted if a.confidence != "estimated"),
        "approximate": sum(a.minutes for a in counted if a.confidence == "estimated"),
        "meetings": sum(a.minutes for a in counted if a.work_format == "Meeting"),
        "useful": sum(
            a.useful_minutes or 0 for a in counted if a.work_format == "Meeting"
        ),
    }


def rank(rows, day, cfg, decisions, hidden):
    """Order options by evidence, never by proposed technology."""
    by_id = {a.id: a for a in rows}
    result = []
    for p in review.opportunities(rows, day, cfg):
        topic = p["topic"]
        d = decisions.get(topic, {})
        status = d.get("status", "IDENTIFIED")
        if topic in hidden or status in (
            "DISMISSED",
            "DEFERRED",
            "VERIFIED",
            "IMPLEMENTED",
            "MEASURING",
            "APPROVED",
        ):
            continue
        evidence = [by_id[i] for i in p["evidence"]]
        if any(
            a.enjoyment
            or a.category
            in (
                "Family and relationships",
                "Health and energy",
                "Rest and leisure",
                "Football and coaching",
            )
            for a in rows
            if a.topic == topic
        ):
            p.update(action="PROTECT", weekly=None, next=review.SOLUTIONS["PROTECT"])
        elif not (
            any(a.opportunity for a in evidence)
            or p["friction"]
            or p["action"] == "ELIMINATE"
            or d.get("build") is not None
            or any(a.automation or a.delegation for a in evidence)
        ):
            p.update(
                action="INVESTIGATE",
                next=review.SOLUTIONS["INVESTIGATE"],
            )
        build, upkeep = d.get("build"), d.get("maintenance")
        net = (
            p["weekly"] - upkeep
            if p["weekly"] is not None and upkeep is not None
            else None
        )
        durations = [
            a.minutes for a in review.evidence(evidence) if a.minutes is not None
        ]
        risk = d.get("risk") or p["risk"]
        # Conservative ties favour fewer dependencies and smaller initial effort.
        score = (net if net is not None else p["weekly"] or 0) * (
            1 if p["confidence"] == "medium" else 0.6
        )
        if p["action"] == "INVESTIGATE" and d.get("build") is None:
            score = 0
        if risk.lower().startswith("high"):
            score *= 0.5
        if build is not None:
            score -= build / 12
        p.update(
            build=build,
            upkeep=upkeep,
            net=net,
            status=status,
            risk=risk,
            score=score,
            average=mean(durations) if durations else None,
            payback=build / net if build is not None and net and net > 0 else None,
        )
        result.append(p)
    return sorted(
        result, key=lambda p: (-p["score"], -p["history"], -p["friction"], p["topic"])
    )


def dividend(trials):
    """Only current owner-verified, non-reused observations can contribute."""
    eligible = [t for t in trials if t.get("verified") and not t.get("stale")]
    uses = Counter(i for t in eligible for i in t["ids"])
    included = [t for t in eligible if all(uses[i] == 1 for i in t["ids"])]
    gross = sum(t["gross"] for t in included)
    cost = sum(t["cost"] for t in included)
    return {
        "count": len(included),
        "conflicts": len(eligible) - len(included),
        "gross": gross,
        "cost": cost,
        "net": gross - cost if included else None,
    }
