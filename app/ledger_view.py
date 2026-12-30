"""Server-rendered pages. Only literal templates and previously escaped fragments are HTML."""

from datetime import date, datetime
from html import escape
from zoneinfo import ZoneInfo

from . import review
from .ledger_metrics import DAY, PERIODS, allocation, dividend, period
from .parsing import Activity
from .version import VERSION


class HTML(str):
    pass


def h(template, *values):
    return HTML(
        template.format(*(v if isinstance(v, HTML) else escape(str(v)) for v in values))
    )


def join(parts):
    return HTML("".join(h("{}", x) for x in parts))


ICONS = {
    "portfolio": "M3 6h18v14H3ZM8 6V3h8v3M3 11h18",
    "board": "M4 4h16v16H4ZM8 9h8M8 13h8M8 17h4",
    "inbox": "M2 5h20v14H2ZM2 6l10 8L22 6",
    "today": "M3 10 12 3l9 7v10H15v-7H9v7H3Z",
    "time": "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l3 2",
    "opportunities": "M9 18v-2a7 7 0 1 1 6 0v2H9Zm1 3h4",
    "progress": "M3 18l6-7 4 3 8-9m-6 0h6v6",
    "system": "M2 12h5l3-8 4 16 3-8h5",
    "attention": "M21 12a9 9 0 1 1-9-9m4 9a4 4 0 1 1-4-4m0 4 9-9m-4 1v3h3",
    "calendar": "M4 5h16v16H4ZM8 3v4m8-4v4M4 10h16m-12 4h1m3 0h1m3 0h1m-9 3h1m3 0h1",
    "arrow": "M4 12h16m-6-6 6 6-6 6",
    "refresh": "M20 10a8 8 0 1 0-1 7m1-13v6h-6",
    "lock": "M5 10h14v11H5ZM8 10V7a4 4 0 1 1 8 0v3m-4 5v2",
    "chart": "M11 3a9 9 0 1 0 10 10H11Zm3 0v7h7a8 8 0 0 0-7-7Z",
    "wait": "M5 3h14M5 21h14M7 3v4l5 5-5 5v4m10-18v4l-5 5 5 5v4",
    "leaf": "M4 19C-1 7 13 8 20 3c1 14-4 18-14 16m-3 3 12-11",
}


def icon(key):
    return h(
        '<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="{}"/></svg>',
        ICONS[key],
    )


BRAND = HTML("""<div class="brand"><svg viewBox="0 0 48 44" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
<path d="M4 28a20 20 0 0 1 40 0M10 28a14 14 0 0 1 28 0M16 28a8 8 0 0 1 16 0M1 29h46M6 34h36M13 39h22"/></svg>
<div>AURORA<small>LEDGER</small></div></div>""")
DOC = """<!doctype html><html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#103a34"><link rel="manifest" href="/manifest.webmanifest"><link rel="apple-touch-icon" href="/aurora192.png">
<title>{} · Aurora Ledger</title><link rel="stylesheet" href="/ledger.css"></head><body>{}</body></html>"""
UNKNOWN = "Not yet known"


def login(message=""):
    return h(
        DOC,
        "Sign in",
        h(
            """<main class="login">{}<form method="post" action="/login"><h1>Welcome back</h1>
        <label>Ledger access key<input type="password" name="key" autocomplete="current-password" required maxlength="128"></label>
        <p role="alert">{}</p><button>Sign in</button></form></main>""",
            BRAND,
            message,
        ),
    )


def dur(n):
    if n is None:
        return UNKNOWN
    hours, mins = divmod(abs(round(n)), 60)
    return (
        ("−" if n < 0 else "")
        + (f"{hours}h" + (" " if mins else "") if hours else "")
        + (f"{mins}m" if mins or not hours else "").strip()
    )


def badge(text, kind=""):
    return h('<span class="badge {}">{}</span>', kind, text)


def link(path, text):
    return h('<a class="more" href="/{}">{} {}</a>', path, text, icon("arrow"))


def card(key, title, body, action="", cls=""):
    return h(
        '<section class="card {}"><header><h2>{}{}</h2>{}</header>{}</section>',
        cls,
        icon(key),
        title,
        action,
        body,
    )


def item(name, value="", detail=""):
    return h(
        '<div class="line"><div><b>{}</b><small>{}</small></div><strong>{}</strong></div>',
        name,
        detail,
        value,
    )


def note(text):
    return h('<p class="note">{}</p>', text)


def breakdown(a):
    return join(
        [
            note(" · ".join(f"{key} {dur(n)}" for key, n in a["classes"].items())),
            item(
                "Accounted clock time",
                dur(a["firm"]),
                f"Firm intervals + {dur(a['incremental'])} approximate coverage · {dur(a['overlap'])} overlap removed",
            ),
            note(
                f"Effort includes {dur(a['estimates'])} of estimates. Durations may overlap."
            )
            if a["effort"]
            else "",
            item(
                "Professional effort",
                dur(a["professional"]),
                "Separate · may overlap personal logs",
            )
            if a["professional"]
            else "",
        ]
    )


def donut(a):
    if not a["effort"]:
        return note("No personal durations recorded yet.")
    offset = 0
    bars = []
    labels = []
    for i, (name, n) in enumerate(
        sorted(a["effort_categories"].items(), key=lambda kv: -kv[1])
    ):
        fraction = 100 * n / a["effort"]
        bars.append(
            h(
                '<circle class="c{}" pathLength="100" cx="60" cy="60" r="51" stroke-dasharray="{} 100" stroke-dashoffset="{}"/>',
                i % 10,
                max(0.05, fraction - 0.7),
                -offset,
            )
        )
        labels.append(
            h(
                '<div><i class="c{}"></i><span>{}</span><b>{}</b></div>',
                i % 10,
                name,
                dur(n),
            )
        )
        offset += fraction
    return h(
        """<div class="allocation"><div class="ring"><svg viewBox="0 0 120 120" aria-hidden="true">{}</svg>
        <div><strong>{}</strong><small>Effort</small></div></div><div class="legend">{}</div></div>""",
        join(bars),
        dur(a["effort"]),
        join(labels),
    )


def options(s):
    return [
        p
        for p in s["options"]
        if p["action"] != "PROTECT" and p["score"] > 0 and p["history"] > 1
    ]


def title(p):
    return p["topic"].capitalize()


def todo(r, day, away=False):
    due = date.fromisoformat(r["due"]) if r["due"] else None
    when = (
        "Overdue"
        if r["late"] and not away
        else "Today"
        if due == day
        else due.strftime("%d %b")
        if due
        else "Undated"
    )
    return item(
        r["title"],
        badge(when, "red" if r["late"] and not away else "amber" if due == day else ""),
        f"#{r['id']} · {due:%d %b} {r['time'] or ''}" if due else f"#{r['id']}",
    )


def today(s, rows, now, zone, q):
    day = now.date()
    a = allocation(rows, day, day, zone)
    events = sorted(
        [
            r
            for r in rows
            if r.source_type == "calendar"
            and r.status == "PLANNED"
            and r.end_at
            and r.end_at > now
            and r.start_at
        ],
        key=lambda a: a.start_at,
    )
    open_ = [r for r in s["todo"] if not r["waiting"]]
    waiting = [r for r in s["todo"] if r["waiting"]]
    focus = [r for r in open_ if r["due"] and r["due"] <= str(day)]
    late = sum(r["late"] for r in focus)
    best = options(s)
    greeting = (
        "morning" if now.hour < 12 else "afternoon" if now.hour < 18 else "evening"
    )
    status = "On holiday" if s["away"] else "Working day" if s["working"] else "Day off"
    brief = (
        "You’re on holiday. Workday check-ins are paused."
        if s["away"]
        else (
            f"You have {len(focus)} commitment{'s' if len(focus) != 1 else ''} to review"
            + (f", including {late} overdue." if late else " today.")
            if focus
            else "No outstanding deadlines today."
        )
    )
    if not s["away"]:
        if events:
            first = events[0]
            when = first.start_at.astimezone(zone)
            brief += (
                f" Next up at {when:%H:%M} — {first.title}."
                if when.date() == day and when > now and not first.all_day
                else "Check the calendar for upcoming plans."
            )
        elif not rows:
            brief += " Send your first activity in Telegram to start your day here."
    hero = h(
        """<div class="hero"><div><div class="eyebrow">{} <span>·</span> {}</div>
        <h1>Good {}, {}.</h1><p>{}</p></div></div>""",
        day.strftime("%A, %-d %B %Y"),
        status,
        greeting,
        s["name"],
        brief,
    )
    attention = join(
        h('<div class="priority"><span>{}</span>{}</div>', i, todo(r, day, s["away"]))
        for i, r in enumerate(open_[:3], 1)
    ) or note("No open promises. Check /commitments in Telegram for follow-ups.")
    if len(open_) > 3:
        attention = join(
            [
                attention,
                h(
                    "<details><summary>{} more commitments</summary>{}</details>",
                    len(open_) - 3,
                    join(todo(r, day, s["away"]) for r in open_[3:]),
                ),
            ]
        )
    if waiting:
        attention = join(
            [
                attention,
                h(
                    '<details class="waiting"><summary>{} Waiting for <b>{}</b></summary>{}</details>',
                    icon("wait"),
                    len(waiting),
                    join(todo(r, day, s["away"]) for r in waiting),
                ),
            ]
        )
    schedule = join(
        h(
            '<div class="event"><time>{}</time><div><b>{}</b><small>{} · Planned</small></div></div>',
            "All day" if e.all_day else e.start_at.astimezone(zone).strftime("%H:%M"),
            e.title,
            e.start_at.astimezone(zone).strftime("%a %d %b")
            if e.start_at.astimezone(zone).date() != day
            else dur((e.end_at - e.start_at).total_seconds() / 60)
            if not e.all_day
            else "Today",
        )
        for e in events[:5]
    )
    if not best or s["away"]:
        change = note(
            "Enjoy the break. Your opportunities will still be here when you return."
            if s["away"]
            else "Log repeated tasks and friction in Telegram to compare possible improvements."
        )
    else:
        p = best[0]
        change = h(
            '<div class="spot"><div>{}<strong>~{} / week</strong></div><h3>{}</h3><p>{}</p><small>25% scenario · {} recent observations</small></div>',
            badge(p["action"].title()),
            dur(p["weekly"]),
            title(p),
            p["next"],
            len(p["evidence"]),
        )
    net = dividend(s["trials"])["net"]
    progress = item(
        "Time Dividend", dur(net), "Owner-verified net across comparable runs"
    )
    return join(
        [
            hero,
            h(
                '<div class="grid">{}{}{}{}{}</div>',
                card(
                    "leaf" if s["away"] else "attention",
                    "Open commitments" if s["away"] else "Needs attention",
                    attention,
                    badge(len(open_), "count"),
                ),
                card(
                    "chart",
                    "Recorded effort",
                    join(
                        [
                            donut(a),
                            breakdown(a),
                            h(
                                '<div class="foot">{} {} unplaced · {} missing duration</div>',
                                icon("time"),
                                dur(a["unplaced_minutes"]),
                                a["unknown"],
                            ),
                        ]
                    ),
                    link("time", "View time"),
                ),
                card(
                    "calendar",
                    "Up next",
                    schedule
                    or note("No upcoming calendar plans in the next seven days."),
                    link("time#calendar", "Calendar"),
                ),
                card(
                    "opportunities",
                    "Top opportunity",
                    change,
                    link("opportunities", "View all"),
                ),
                card(
                    "progress",
                    "Progress",
                    progress,
                    link("progress", "View progress"),
                    "wide",
                ),
            ),
        ]
    )


def heading(title, text):
    return h('<div class="intro"><h1>{}</h1><p>{}</p></div>', title, text)


def time_page(s, rows, now, zone, q):
    day = now.date()
    first, last = period(day, q)
    a = allocation(rows, first, last, zone)
    filters = join(
        h(
            '<a href="/time?period={}" class="{}">{}</a>',
            k,
            "chosen" if q.get("period", "today") == k else "",
            v,
        )
        for k, v in PERIODS.items()
    )
    form = h(
        """<div class="filters">{}<details><summary>Custom dates</summary>
    <form action="/time"><input type="hidden" name="period" value="custom">
    <label>From<input type="date" name="from" min="{}" max="{}" value="{}" required></label>
    <label>To<input type="date" name="to" min="{}" max="{}" value="{}" required></label><button>Apply</button></form></details></div>""",
        filters,
        day - 55 * DAY,
        day,
        first,
        day - 55 * DAY,
        day,
        last,
    )
    coverage = join(
        [
            breakdown(a),
            item(
                "Recorded without a start time",
                dur(a["unplaced_minutes"]),
                "Included in effort. May overlap.",
            ),
            item(
                "Calendar only",
                dur(a["scheduled"]),
                "Scheduled intervals, excluding all-day events",
            ),
            item("Missing duration", a["unknown"]),
            item("Overlapping records", len(a["overlaps"])),
            *[
                item(
                    f"{domain.title()} participation",
                    dur(metrics["effort"]),
                    f"Manual records including {dur(metrics['linked_effort'])} in linked concurrent activities. Domains can overlap. Never add to elapsed time.",
                )
                for domain, metrics in review.participation(
                    rows, first, last, zone
                ).items()
            ],
        ]
    )
    timeline = []
    for i in range((last - first).days + 1):
        d = last - i * DAY
        subset = review.window(a["intervals"], d, d, zone)
        entries = []
        for r in subset:
            start = max(review.endpoints(r)[0], review.bounds(d, zone)).astimezone(zone)
            end = min(review.endpoints(r)[1], review.bounds(d + DAY, zone)).astimezone(
                zone
            )
            entries.append(
                item(
                    r.title,
                    f"{start:%H:%M %Z} – {end:%H:%M %Z}"
                    if start.utcoffset() != end.utcoffset()
                    else f"{start:%H:%M} – {end:%H:%M}",
                    f"#{r.id} · {review.timing_class(r)} · {r.category}"
                    + (" · Overlap" if r.id in a["overlaps"] else ""),
                )
            )
        if entries:
            minutes = review.account(subset, d, d, zone)["firm"]
            timeline.append(
                h(
                    "<details {}><summary>{} · {}</summary>{}</details>",
                    "open" if not timeline else "",
                    d.strftime("%a %-d %b"),
                    dur(minutes) + " firm",
                    join(entries),
                )
            )
    loose = []
    for r in reversed(a["loose"]):
        if r.estimate_start:
            continue
        why = (
            f"{r.relation} #{r.related_id}"
            if r.relation
            else r.time_window
            or (
                "Approximate start"
                if r.estimate_start
                else "Start unknown"
                if not r.start_at
                else "End unknown"
            )
        )
        loose.append(
            item(
                r.title,
                dur(r.minutes),
                f"#{r.id} · {r.day:%d %b} · {why}"
                + (
                    " · Needs clarification"
                    if r.minutes is None
                    else " · Estimated duration"
                    if review.uncertain(r)
                    else ""
                ),
            )
        )
    work = (
        join(
            [
                item("Reported", dur(a["reported"]) if a["work_count"] else UNKNOWN),
                item(
                    "Estimated", dur(a["approximate"]) if a["work_count"] else UNKNOWN
                ),
                item("Missing duration", a["unknown_work"]),
                item(
                    "Meetings within these figures",
                    dur(a["meetings"]) if a["meetings"] else UNKNOWN,
                    f"{dur(a['useful'])} marked useful" if a["useful"] else "",
                ),
                *[
                    item(
                        r.day.strftime("%d %b"),
                        r.work_band or dur(r.minutes),
                        "Range excluded" if r.work_band else "Included elsewhere",
                    )
                    for r in a["work"]
                    if r.work_band or r.work_subset
                ],
                note(
                    "Kept separate from personal logs. Never add these figures together."
                ),
            ]
        )
        if a["work"]
        else note("No Workday observations in this period.")
    )
    calendar = join(
        item(
            r.title,
            "All day"
            if r.all_day
            else r.start_at.astimezone(zone).strftime("%H:%M")
            if r.start_at
            else UNKNOWN,
            f"{r.day:%d %b} · Planned only",
        )
        for r in a["plans"]
    )
    span = (last - first) + DAY
    prior = allocation(rows, first - span, first - DAY, zone)
    compare = note(
        "More comparable days are needed. Partial periods and gaps can distort comparisons."
    )
    if (
        last < day
        and first - span >= day - 55 * DAY
        and a["effort"]
        and prior["effort"]
    ):
        compare = join(
            [
                note(
                    f"Recorded effort vs {first - span:%d %b} – {first - DAY:%d %b}. Differences may reflect incomplete capture."
                ),
                *[
                    item(
                        k,
                        dur(n),
                        f"Earlier period · {dur(prior['effort_categories'][k])}",
                    )
                    for k, n in a["effort_categories"].items()
                    if k in prior["effort_categories"]
                ],
            ]
        )
    return join(
        [
            heading("Time", f"{first:%d %b %Y} – {last:%d %b %Y} · {s['zone']}"),
            form,
            h(
                '<div class="grid">{}</div>',
                join(
                    [
                        card("chart", "Recorded effort", donut(a)),
                        card("time", "Coverage", coverage),
                        card(
                            "time",
                            "Daily timeline",
                            join(timeline) or note("No confirmed intervals."),
                        ),
                        card(
                            "wait",
                            "Recorded without a start time",
                            join(
                                [
                                    note(
                                        "Durations count as effort. Only missing durations need clarification."
                                    ),
                                    *loose,
                                    *[
                                        item(k, dur(n), "Unplaced subtotal")
                                        for k, n in a["loose_categories"].items()
                                    ],
                                ]
                            )
                            if loose
                            else note("No floating records."),
                        ),
                        card(
                            "calendar",
                            "Calendar plans",
                            h(
                                '<div id="calendar">{}</div>',
                                calendar or note("No planned events here."),
                            ),
                        ),
                        card("chart", "Workday", work),
                        card("progress", "Changes by category", compare, cls="wide"),
                    ]
                ),
            ),
        ]
    )


def opportunity(p, by_id, number=None):
    protected = p["action"] == "PROTECT"
    evidence = [by_id[i] for i in p["evidence"] if i in by_id]
    reason = f"{p['history']} observations in 56 days, {len(p['evidence'])} in the last week. {p['friction']} recent friction signals."
    cost = (
        "No positive return"
        if p["net"] is not None and p["net"] <= 0
        else f"{p['payback']:.1f} weeks"
        if p["payback"] is not None
        else UNKNOWN
    )
    facts = [
        note(reason),
        item("Average recorded duration", dur(p["average"])),
        item(
            "Conservative effort · 7 days",
            dur(p["minutes"]),
            "Each day uses the larger of placed coverage and independently supported durations.",
        ),
        item("Reported frequency", p["frequency"] or UNKNOWN),
    ]
    if not protected:
        facts.extend(
            [
                item(
                    "Estimated weekly saving",
                    dur(p["weekly"]),
                    "25% scenario before maintenance",
                ),
                item("Setup estimate", dur(p["build"])),
                item("Weekly maintenance", dur(p["upkeep"])),
                item("Weekly potential after upkeep", dur(p["net"])),
                item("Estimated payback", cost),
                item("Confidence", p["confidence"].title()),
                note(p["risk"]),
            ]
        )
    facts.extend(
        [
            item(
                r.title, dur(r.minutes), f"#{r.id} · {r.day:%d %b} · {r.status.title()}"
            )
            for r in evidence
        ]
    )
    facts.append(
        note(
            "Review in Telegram with /automate. Decisions stay in chat."
            if not protected
            else "Retain this time when reviewing your week."
        )
    )
    return h(
        """<article class="option"><div class="tags">{} {}</div><h3>{}{}</h3>
        <p>{}</p><details><summary>Evidence and assumptions</summary>{}</details></article>""",
        badge(p["action"].title()),
        badge(p["status"].title(), "plain"),
        f"{number}. " if number else "",
        title(p),
        p["next"],
        join(facts),
    )


def opportunities(s, rows, now, zone, q):
    by_id = {r.id: r for r in rows}
    best = options(s)[:3]
    top = join(
        h(
            '<a class="pick" href="#pick{}"><small>{} · {}</small><h3>{}</h3><strong>~{} / week</strong><small>Potential · {} confidence</small></a>',
            i,
            i,
            p["action"].title(),
            title(p),
            dur(p["weekly"]),
            p["confidence"],
        )
        for i, p in enumerate(best, 1)
    )
    groups = []
    for action in (
        "ELIMINATE",
        "SIMPLIFY",
        "DELEGATE",
        "AUTOMATE",
        "PROTECT",
        "INVESTIGATE",
    ):
        body = []
        for p in s["options"]:
            group = (
                p["action"]
                if p["action"] == "PROTECT" or p["weekly"]
                else "INVESTIGATE"
            )
            if group != action:
                continue
            index = best.index(p) + 1 if p in best else None
            block = opportunity(p, by_id, index)
            body.append(
                h('<div id="pick{}">{}</div>', index, block) if index else block
            )
        if body:
            groups.append(
                card(
                    "leaf" if action == "PROTECT" else "opportunities",
                    action.title(),
                    join(body),
                    badge(len(body), "count"),
                )
            )
    return join(
        [
            heading(
                "Opportunities",
                f"7 days to {now:%-d %B %Y} · Estimates are scenarios. Never add them together.",
            ),
            h('<div class="picks">{}</div>', top)
            if top
            else note(
                "No ranked change yet. Record a recurring task with its duration in Telegram."
            ),
            h(
                '<details class="explain"><summary>How these are prioritised</summary>{}</details>',
                note(
                    "Only explicit improvement signals, friction or supplied costs qualify. We rank repeat tasks by a quarter of conservative recorded effort, less known weekly upkeep. Low confidence reduces the weight to 60%. High risk halves it. We deduct one twelfth of known setup time, then break ties by frequency and friction. Unknown costs stay unresolved. Decisions and protected time stay outside the shortlist."
                ),
            ),
            h('<div class="grid">{}</div>', join(groups)),
            link("progress", "Decisions and trials"),
        ]
    )


def progress(s, rows, now, zone, q):
    result = dividend(s["trials"])
    trial_cards = []
    for t in s["trials"]:
        body = (
            note(
                "Estimates inform planning only. Use /experiments to compare three baseline days with at least two later runs."
            )
            if t["status"] == "active"
            else note("No comparable observation set.")
        )
        if t.get("stale"):
            body = note("Evidence changed. Review the measurement in Telegram.")
        elif "gross" in t:
            body = join(
                [
                    item(
                        "Average per run",
                        f"{dur(t['before'])} → {dur(t['after'])}",
                        f"{t['runs']} observed runs after the change",
                    ),
                    item("Gross difference", dur(t["gross"])),
                    item(
                        "Setup · review · upkeep",
                        " + ".join(
                            dur(t[k]) for k in ("setup", "review", "maintenance")
                        ),
                    ),
                    item(
                        "Owner-verified net" if t["verified"] else "Estimated net",
                        dur(t["net"]),
                    ),
                ]
            )
        trial_cards.append(
            h(
                "<article><h3>#{} · {}</h3><small>{} · Review {}</small>{}</article>",
                t["id"],
                t["proposal"],
                t["status"].title(),
                date.fromisoformat(t["review_on"]).strftime("%d %b %Y"),
                body,
            )
        )
    summary = h(
        """<div class="hero"><div><div class="eyebrow">TIME DIVIDEND · ALL VERIFIED RUNS</div>
        <h1>{}</h1><p>{}</p></div></div>""",
        dur(result["net"]) if result["count"] else "No verified savings yet",
        f"{dur(result['gross'])} gross less {dur(result['cost'])} in setup, review and maintenance across {result['count']} trials."
        if result["count"]
        else "Start with one repeated task. Record comparable runs before and after a change.",
    )
    decisions = join(
        item(d["topic"].capitalize(), badge(d["status"].title(), "plain"))
        for d in s["history"]
    )
    recurring = join(
        item(
            title(p),
            dur(p["minutes"]),
            f"7 days · {dur(p['weekly'])} potential before costs",
        )
        for p in options(s)[:3]
    )
    return join(
        [
            summary,
            note(
                "Only current owner-verified samples count. Gross is the change in average effort multiplied by the number of later runs. Include preparation and corrections in recorded costs."
                + (
                    f" Excluded {result['conflicts']} trials sharing evidence."
                    if result["conflicts"]
                    else ""
                )
            ),
            h(
                '<div class="grid">{}{}{}{}</div>',
                card(
                    "progress",
                    "Improvement trials",
                    join(trial_cards)
                    or note("No experiments yet. Use /experiments in Telegram."),
                ),
                h(
                    '<div class="stack">{}{}</div>',
                    card(
                        "attention",
                        "Decisions",
                        decisions or note("No recorded decisions."),
                    ),
                    card(
                        "time",
                        "Recurring effort",
                        recurring or note("No comparable recurring tasks."),
                    ),
                ),
                assignments(s),
                "",
            ),
        ]
    )


def assignments(s):
    trials = {t["id"]: t for t in s["trials"]}
    details = []
    for job in s["jobs"]:
        t = trials.get(job["experiment"])
        lines = [
            f"Revision {job['revision']}",
            f"Base {job['base'] or UNKNOWN}",
            f"Tests {job['tests'] or UNKNOWN}",
        ]
        if "remaining" in job:
            lines.append(f"{dur(job['remaining'])} window left")
        if t:
            lines.append(f"Trial #{t['id']} {t['status']}")
            if t.get("verified"):
                lines.append(f"{dur(t['net'])} verified")
        details.append(
            item(
                f"#{job['id']} · {job['topic'] or 'Assignment'}",
                badge(job["status"].title()),
                " · ".join(lines),
            )
        )
    return card(
        "system",
        "Engineering assignments",
        join(details) or note("No assignments. Builder access is optional."),
        cls="wide",
    )


def system(s, rows, now, zone, q):
    a = s["system"]
    m = s["inbox"]

    def stamp(t):
        return (
            datetime.fromisoformat(t).astimezone(zone).strftime("%d %b %Y · %H:%M")
            if t
            else "Unknown"
        )

    def service(name, state, detail=""):
        kind = (
            "red"
            if state in ("Failed", "Degraded", "Stale")
            else ""
            if state == "Healthy"
            else "plain"
        )
        return item(name, badge(state, kind), detail)

    health = join(
        [
            service("Telegram polling", a["poll"]),
            item("Last processed message", stamp(a["processed"]), "Receipt time"),
            service(
                "Calendar",
                a["calendar_mode"],
                "Last successful feed · "
                + stamp(a["calendar_sync"])
                + " · last row change · "
                + stamp(a["calendar"]),
            ),
            service(
                "Mailopoly",
                m["health"],
                "Latest completed checkpoint · " + m["checkpoint"],
            ),
            service(
                "Scheduler", a["scheduler"], "Last local tick · " + stamp(a["tick"])
            ),
            item("Last scheduled entry", stamp(a["scheduled"]), "Delivery unconfirmed"),
            service(
                "Outgoing messages",
                "Failed" if a["failed"] else "No recorded failures",
                f"{a['failed']} exhausted retries",
            ),
            service("Database backup", "Unknown", "Verify on the server"),
        ]
    )
    settings = join(
        [
            item("Aurora", a["version"]),
            item("Ledger", VERSION),
            item("Schema · observed / expected", f"{a['observed']} / {a['schema']}"),
            service("Workday", a["work"]),
            service("Holiday", "Active" if s["away"] else "Inactive"),
            service("Builder", a["builder"]),
            item("Report created", stamp(s["stamp"]), s["zone"]),
        ]
    )
    usage = a["usage"]

    def total(k):
        return sum(u[k] or 0 for u in usage)

    def budget(key, spent):
        n = float(a[key])
        return (
            f"${max(0, n - float(a['spent'][spent])):.3f} of ${n:.2f}"
            if n
            else ("No monthly cap" if key == "budget" else "Disabled")
        )

    spend = sum(float(u["spend"] or 0) for u in usage)
    metrics = join(
        [
            item(
                "Conversation mode",
                a["ai_mode"],
                f"Briefings {a['briefing']} · opportunities {a['opportunity']} · email counts {a['email_ai']}",
            ),
            item("Failures this month", total("failed")),
            item("Completed calls today", total("today")),
            item(
                "Completed this month", total("calls"), f"{total('attempts')} attempts"
            ),
            item(
                "Estimated API spend",
                f"${spend:.3f}"
                if not usage or any(u["spend"] is not None for u in usage)
                else UNKNOWN,
                f"{total('unknown')} unpriced attempts",
            ),
            item(
                "Accounted today · UTC",
                f"${float(a['spent']['today']):.4f}",
                "Includes outstanding holds",
            ),
            item("Monthly budget left", budget("budget", "month")),
            item("Daily budget left", budget("daily", "today")),
            note(
                "USD limits use UTC and include reservations. Usage follows your local time. Codex subscriptions are separate."
            ),
        ]
    )
    breakdown = join(
        [
            item(
                "Local reviews",
                f"{a.get('specialists', 0)} specialist · {a.get('boards', 0)} board",
            ),
            item("Delivered replies", f"{a['local']} local · {a['assisted']} assisted"),
            *[
                item(
                    u["role"].title(),
                    f"{u['calls']} calls",
                    f"{u['incoming'] if u['incoming'] is not None else 'Unknown'} input · {u['outgoing'] if u['outgoing'] is not None else 'Unknown'} output tokens",
                )
                for u in usage
            ],
            note(
                "Ledger makes no API calls. Counts come from the retained usage and reply records."
            ),
        ]
    )
    engineering = a["engineering"]
    builder = join(
        [
            item("Builder enabled", a["builder_allowed"]),
            item("Execution permitted", a["execution"]),
            item("Scheduling permitted", a["scheduling"]),
            item("Configured authentication", a["auth"]),
            item(
                "Scheduled or running",
                engineering["active"],
                f"{engineering['drafts']} drafts",
            ),
            item("Last finish", stamp(engineering["finished"])),
            note(
                "Sockets, commission timer and actual sign-in state are unknown. Ledger never starts Codex or checks credentials."
            ),
        ]
    )
    mail = join(
        [
            item(
                "Mailopoly enabled", m["enabled"], f"Search attested · {m['verified']}"
            ),
            item(
                "Scheduled",
                m["scheduled"],
                f"Interval {m['interval']} min · {m['boxes']} selected",
            ),
            item("Last attempt", m["attempt"], " · ".join(m["outcomes"][:4])),
            item(
                "Next check",
                m["next"],
                f"{m['failures']} current failures · {m['partial']} partial",
            ),
            item(
                "Newly assessed · 24h",
                m["24h"]["assessed"],
                f"{m['24h']['retained']} retained",
            ),
            item("Alerts enabled", m["alerts"]),
            note(
                "Worker status follows polling evidence. A scheduled entry alone cannot verify completion."
            ),
        ]
    )
    return join(
        [
            heading("System", f"Local snapshot · {now:%d %B %Y, %H:%M %Z}"),
            h(
                '<div class="grid">{}{}{}{}{}{}</div>',
                card("system", "Operations", health),
                card("lock", "Installation", settings),
                card("inbox", "Email checks", mail, link("inbox", "Inbox")),
                card("progress", "Builder", builder),
                card("chart", "AI usage · " + now.strftime("%B"), metrics),
                card("progress", "By capability", breakdown),
            ),
        ]
    )


def inbox(s, rows, now, zone, q):
    m = s["inbox"]
    period = q.get("period", "24h")
    labels = {"24h": "Last 24 hours", "7d": "Last 7 days", "30d": "Last 30 days"}
    if period not in labels:
        period = "24h"
    n = m[period]
    choices = join(
        h(
            '<a href="/inbox?period={}" aria-current="{}">{}</a>',
            p,
            "page" if p == period else "false",
            label,
        )
        for p, label in labels.items()
    )
    other = n["assessed"] - sum(
        n[k] for k in ("urgent", "important", "informational", "background")
    )
    bars = join(
        h(
            '<div class="mailbar"><span>{}</span><progress class="{}" value="{}" max="{}"></progress><b>{}</b></div>',
            label,
            style,
            num,
            max(1, n["assessed"]),
            num,
        )
        for label, style, num in [
            ("Urgent", "urgent", n["urgent"]),
            ("Important", "important", n["important"]),
            ("Informational", "info", n["informational"]),
            ("Bulk", "bulk", n["background"]),
            ("Other", "other", other),
        ]
    )
    headline = h(
        '<div class="mailtop"><div><span class="eyebrow">Newly assessed</span><strong>{}</strong></div><div><span class="eyebrow">Repeat scans</span><strong>{}</strong></div><div><span class="eyebrow">Private items</span><strong>{}</strong></div></div>',
        n["assessed"],
        n["repeat"],
        n["sensitive"],
    )
    needs = join(
        [
            item("Requests to review", m["requests"]),
            item("Waiting for a reply", m["waiting"]),
            item("Possible commitments", m["possible"]),
            item("Confirmed due within a week", m["due_soon"]),
            item(
                "Next mentioned date",
                m["next_date"] or "Unknown",
                "Check the date in the original",
            ),
            note(
                "Use /inbox in your private Telegram chat for details. A request is not a confirmed commitment."
            ),
        ]
    )
    checks = join(
        [
            item("Selected accounts", m["boxes"], " · ".join(m["outcomes"][:4])),
            item("Last attempt", m["attempt"]),
            item("Last successful check", m["last_success"]),
            item("Last checkpoint", m["checkpoint"]),
            item("Next scheduled check", m["next"]),
            item(
                "Incomplete attempts",
                f"{n['incomplete']} of {n['attempts']}",
                f"{m['failures']} current failures · {m['partial']} mid-page",
            ),
            note(
                "The index may lag behind your mailbox. Other includes uncertain, unsafe, excluded and withheld records."
            ),
        ]
    )
    filtering = join(
        [
            item(
                "Provider rows",
                n["rows"],
                f"{n['valid']} validated · {n['repeat']} previously seen",
            ),
            item(
                "Retained observations",
                n["retained"],
                f"{n['updated']} updated · {n['duplicate']} collapsed",
            ),
            item(
                "Excluded or muted",
                sum(
                    n[k]
                    for k in (
                        "sender exclusion",
                        "domain exclusion",
                        "category exclusion",
                        "muted",
                    )
                ),
            ),
            item("Unsafe input", n["unsafe"]),
            item("Insufficient evidence", n["uncertain"]),
            item("Withheld without follow-up", n["withheld"]),
            note(
                "Private items may also be important. Their content is withheld. Counts cover retained checks only."
            ),
        ]
    )
    alerts = join(
        [
            item(
                "Telegram alerts",
                "Enabled" if m["alerts"] else "Disabled",
                f"{m['baseline']} of {m['boxes']} baselines established",
            ),
            item("Digests queued", n["queued"]),
            item("Delivery confirmed", n["delivered"]),
            item("Items deferred", n["deferred"]),
            item("Items suppressed", n["suppressed"]),
            note(
                "One digest can cover several items. Deferred and suppressed counts describe current decisions for messages first seen in this period."
            ),
        ]
    )
    return join(
        [
            heading(
                "Personal inbox", "Indexed correspondence · " + labels[period].lower()
            ),
            h('<div class="filters">{}</div>', choices),
            h(
                '<div class="grid"><div class="stack">{}{}{}</div><div class="stack">{}{}{}</div></div>',
                card(
                    "inbox",
                    "Mail reviewed",
                    join(
                        [
                            headline,
                            bars,
                            note(
                                "New means first assessed in the retained index. Repeat scans never count as new mail."
                            ),
                        ]
                    ),
                ),
                card(
                    "system",
                    "Search coverage",
                    checks,
                    badge(m["health"], "" if m["health"] == "Healthy" else "amber"),
                ),
                card("wait", "Delivery", alerts),
                card("attention", "Open now", needs),
                card("chart", "Filtering", filtering),
                card(
                    "lock",
                    "Private by design",
                    note(
                        "Only counts and dates appear here. No subjects, addresses or message text."
                    ),
                    link("system", "System"),
                ),
            ),
        ]
    )


def board_page(s, rows, now, zone, q):
    meetings = s.get("board", [])
    parts = [heading("Weekly board", "Decisions stay in Telegram")]
    if duties := s.get("responsibilities"):
        parts.append(
            card(
                "board",
                "Goal reviews",
                join(
                    note(
                        f"{r['adviser'].title()} · {r['total']} confirmed · next review {r['next_review'] or 'unscheduled'}"
                    )
                    for r in duties
                ),
            )
        )
    if goals := s.get("objectives"):
        parts.append(
            card(
                "board",
                "Goals",
                note(
                    f"{goals['confirmed']} confirmed · {goals['reviews']} reviews in the next seven days. Open /goals privately in Telegram."
                ),
            )
        )
    if not meetings:
        parts.append(
            card(
                "board",
                "No meeting recorded",
                note("Send /board to Aurora to prepare your first review."),
            )
        )
    for i, m in enumerate(meetings):
        dates = m.get("review_dates", {})
        choices = join(
            item(
                title,
                badge(status.title()),
                name + (" · Review " + dates[name] if name in dates else ""),
            )
            for name, status, title in m["priorities"]
        )
        parts.append(
            card(
                "board",
                ("Previous · " if i else "Priorities · ") + m["day"],
                join(
                    [
                        note(
                            ("AI-assisted" if m.get("assisted") else "Local review")
                            + " · "
                            + (
                                "First to review — "
                                + next(
                                    (
                                        title
                                        for _, status, title in m["priorities"]
                                        if status
                                        in ("proposed", "accepted", "in progress")
                                    ),
                                    "No open priorities",
                                )
                            )
                        ),
                        choices or note("No priorities recorded."),
                    ]
                ),
            )
        )
        if not i:
            parts.append(
                card(
                    "leaf",
                    "Specialist reviews",
                    join(
                        [
                            join(item(name, status) for name, status in m["reviews"]),
                            note(
                                "Detailed evidence stays in Telegram. Strava is offline."
                            ),
                        ]
                    ),
                    link("progress", "Time Dividend"),
                )
            )
    return h('<div class="stack">{}</div>', join(parts))


def portfolio(s, rows, now, zone, q):
    data = s.get("portfolio", {})
    sections = [
        ("projects", "Projects · monthly manual minutes may overlap"),
        ("friction", "Friction · last seven days"),
        ("backlog", "Ideas and estimates"),
        ("watch", "Watchlist · check source dates"),
        ("issues", "Engineering"),
        ("attention", "Proactive suggestions"),
    ]
    return join(
        card(
            "portfolio",
            title,
            join(item(*row) for row in data[key])
            if data.get(key)
            else note("No visible records in this snapshot."),
        )
        for key, title in sections
    )


VIEWS = {
    "portfolio": portfolio,
    "today": today,
    "board": board_page,
    "inbox": inbox,
    "time": time_page,
    "opportunities": opportunities,
    "progress": progress,
    "system": system,
}


def page(s, section, query, demo):
    zone = ZoneInfo(s["zone"])
    now = datetime.fromisoformat(s["stamp"]).astimezone(zone)
    rows = [Activity.model_validate(r) for r in s["rows"]]
    content = VIEWS[section](s, rows, now, zone, query)
    if section in ("today", "board") and (
        s.get("daily_outcomes") or s.get("progress_links")
    ):
        lines = [
            note(f"{day} · {status} · {n} outcomes · {done} completed")
            for day, status, n, done in s["daily_outcomes"]
        ]
        lines.append(
            note(
                f"{s['progress_links']} recent progress links · check /progress privately"
            )
        )
        content = join([card("today", "Daily decisions", join(lines)), content])
    if section == "today" and s.get("board"):
        meeting = s["board"][0]
        content = join(
            [
                content,
                card(
                    "board",
                    "Weekly priorities",
                    note(
                        f"{len(meeting['priorities'])} priorities · reviewed {meeting['day']}"
                    ),
                    link("board", "Board"),
                ),
            ]
        )
    nav = join(
        h(
            '<a href="/{}" aria-current="{}">{}<span>{}</span></a>',
            key,
            "page" if key == section else "false",
            icon(key),
            key.title(),
        )
        for key in VIEWS
    )
    return h(
        DOC,
        section.title(),
        h(
            """<aside>{}<nav aria-label="Main">{}</nav><div class="owner">
        <span class="avatar">{}</span><div><b>{}</b><small>Personal workspace</small></div></div></aside>
        <main><div class="bar {}"><b>{}</b><div>{}<span class="stamp">Updated {}</span><a href="" aria-label="Refresh report">{}</a>{}</div></div>
        {}<footer>{} Read-only · {} · Aurora Ledger {}</footer></main>""",
            BRAND,
            nav,
            s["name"][:1],
            s["name"],
            section,
            section.title(),
            badge("Synthetic demo", "amber") if demo else badge("Private", "plain"),
            now.strftime("%H:%M %Z"),
            icon("refresh"),
            ""
            if demo
            else HTML(
                '<form method="post" action="/logout"><button>Sign out</button></form>'
            ),
            content,
            icon("lock"),
            s["zone"],
            VERSION,
        ),
    )
