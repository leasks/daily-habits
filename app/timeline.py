"""Owner-local calendar and activity views. Only attendance can promote a plan."""

from datetime import timedelta

from . import buttons, workday
from .review import bounds, describe, summary, totals, window
from .timing import display


def render(c, day, cfg, state, view="timeline"):
    from .activities import history

    rows = window(history(c, day, cfg), day, day, cfg.zone)
    lo, hi = bounds(day, cfg.zone), bounds(day + timedelta(days=1), cfg.zone)
    confirmed = [
        a for a in rows if a.status == "CONFIRMED" and a.source_type != "workday"
    ]
    exact = sorted(
        [a for a in confirmed if a.start_at and a.end_at],
        key=lambda a: (a.start_at, a.id),
    )
    plans = sorted(
        [a for a in rows if a.source_type == "calendar" and a.status == "PLANNED"],
        key=lambda a: a.start_at or lo,
    )
    estimates = [a for a in confirmed if a.time_window or a.estimate_start]
    loose = [
        a
        for a in confirmed
        if not a.end_at and not a.time_window and not a.estimate_start
    ]

    def line(a):
        return (
            (
                "All day"
                if a.all_day
                else display(max(lo, a.start_at), min(hi, a.end_at), cfg.zone)
                if a.start_at and a.end_at
                else "Time unknown"
            )
            + (" · relative " if a.timing_precision == "relative" else " ")
            + describe(a.model_copy(update={"minutes": None}))
        )

    def hint(a):
        return (
            display(a.estimate_start, a.estimate_end, cfg.zone)
            if a.estimate_start
            else a.time_window
        )

    overlap = []
    longest = None
    for a in exact:
        if longest and a.start_at < longest.end_at:
            overlap.append(f"#{longest.id} and #{a.id} · shared minutes counted once")
        if not longest or a.end_at > longest.end_at:
            longest = a
    for a in confirmed:
        if a.relation:
            word = {"overlap": "overlaps", "inside": "included in", "after": "after"}[
                a.relation
            ]
            overlap.append(f"#{a.id} {word} #{a.related_id}")
    lines = [f"{view.title()} · {day:%a %d %b %Y}"]

    def section(title, items):
        if items:
            lines.append(title + "\n" + "\n".join(items))

    if view == "timeline":
        if headline := summary(rows, day, day, cfg.zone):
            lines.append(headline)
        minutes = sum(totals(exact, day, day, cfg.zone)[0].values())
        section(
            f"Confirmed timeline · {minutes}m",
            [line(a) for a in exact] or ["No confirmed intervals."],
        )
        section(
            "Estimated activities · times unconfirmed",
            [
                f"≈ {hint(a)} · "
                + describe(
                    a.model_copy(update={"time_window": None, "estimate_start": None})
                )
                for a in estimates
            ],
        )
        section(
            "Duration recorded, timing unknown",
            [describe(a) for a in loose if a.minutes is not None],
        )
        section(
            "Other records without times",
            [describe(a) for a in loose if a.minutes is None],
        )
        if estimates or loose:
            lines.append(
                "These records are saved separately because their minutes may overlap."
            )
            buttons.add(state, ("Review activities", "review " + str(day)))
        if professional := workday.summary(
            [a for a in rows if a.source_type == "workday"]
        ):
            lines.append(professional)
    if view != "overlaps":
        section(
            "Scheduled calendar events awaiting confirmation", [line(a) for a in plans]
        )
        for a in plans[:3]:
            if not a.all_day:
                buttons.watch(c, state, a.id)
                buttons.add(state, (f"Attended #{a.id}", f"confirm {a.id}"))
        if view == "calendar":
            section(
                "Confirmed calendar activities",
                [line(a) for a in exact if a.source_type == "calendar"],
            )
            if len(lines) == 1:
                lines.append("No recorded events. Availability unknown.")
    if view != "calendar":
        section("Potential overlaps and links", overlap)
        if view == "overlaps" and not overlap:
            lines.append("No overlaps established from confirmed intervals.")
        for a in (loose + estimates + exact)[:4]:
            buttons.watch(c, state, a.id)
            buttons.add(state, (f"Edit #{a.id}", f"edit {a.id}"))
    return "\n\n".join(lines)
