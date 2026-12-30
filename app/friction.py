"""Owner-only annotations. Effort stays on the original activity."""

from datetime import timedelta

FILTERS = {
    "all": "true",
    "frustrated": "frustration",
    "leave": "signals LIKE '%%leave interrupted%%'",
    "repeated": "signals LIKE '%%interruption%%' OR signals LIKE '%%leave interrupted%%'",
    "delegate": "NOT protected AND coalesce(delegation,opportunity='DELEGATE')",
    "automate": "NOT protected AND coalesce(automation,opportunity='AUTOMATE')",
    "simplify": "NOT protected AND opportunity='SIMPLIFY'",
    "unresolved": "frustration AND signals LIKE '%%unresolved%%'",
    "avoidable": "signals LIKE '%%avoidable interruption%%'",
}


def rows(c, first, last, kind="all", limit=30):
    return c.execute(
        f"""SELECT * FROM (SELECT a.id,a.category,a.relation,a.topic,a.minutes,a.day,a.project,a.opportunity,a.frustration,a.automation,a.delegation,
        coalesce(a.enjoyment OR a.opportunity='PROTECT' OR a.perceived_value='protected',false) AS protected,p.value signals
        FROM activities a LEFT JOIN user_preferences p ON p.key=':friction.'||a.id
        WHERE NOT a.cancelled AND a.kind!='running' AND a.status IN ('OBSERVED','CONFIRMED') AND a.source_type IN ('text','voice')
        AND a.day BETWEEN %s AND %s AND (p.value IS NOT NULL OR a.frustration OR a.delegation OR a.automation OR a.opportunity IN ('SIMPLIFY','DELEGATE','AUTOMATE','INVESTIGATE','ELIMINATE'))
        ) evidence WHERE ({FILTERS[kind]}) ORDER BY day DESC,id DESC LIMIT %s""",
        (first, last, limit),
    ).fetchall()


def line(r):
    notes = [r["signals"] or ""]
    if r["frustration"]:
        notes.append("frustration")
    if r["protected"]:
        notes.append("protect")
    else:
        if r["delegation"] or (
            r["delegation"] is None and r["opportunity"] == "DELEGATE"
        ):
            notes.append("consider delegation")
        if r["automation"] or (
            r["automation"] is None and r["opportunity"] == "AUTOMATE"
        ):
            notes.append("consider automation")
        if r["opportunity"] in ("SIMPLIFY", "INVESTIGATE", "ELIMINATE"):
            notes.append("review " + r["opportunity"].lower())
    return (
        f"#{r['id']} · {r['day']} · {r['topic']} · {r['minutes'] or 'unknown'} min · "
        + ", ".join(filter(None, notes))
    )


def report(c, first, last, limit=8):
    items = rows(c, first, last)
    if not items:
        return "No recorded friction or improvement candidates in this period."
    return "Friction and possible improvements · effort, not savings\n" + "\n".join(
        map(line, items[:limit])
    )


def annotate(c, a, item):
    from .activities import remember

    if item.signals and a.status == "CONFIRMED" and a.kind != "running":
        remember(c, f":friction.{a.id}", ", ".join(dict.fromkeys(item.signals)))
    if a.frustration or item.signals:
        n = sum(
            r["project"] == a.project
            and r["category"] == a.category
            and r["topic"] == a.topic
            and bool(item.signals)
            and set((r["signals"] or "").split(", ")) == set(item.signals)
            for r in rows(c, a.day - timedelta(days=6), a.day)
        )
        if n or a.frustration:
            return (
                " · holiday interruption flagged for review"
                if "leave interrupted" in item.signals
                else " · flagged for review"
            ) + (f" ({n} similar {a.topic} observations)" if n > 1 else "")
    return ""


def query(c, day, kind, period, message):
    from collections import Counter
    from datetime import date

    from . import tools

    help_text = "Use /friction report leave, frustrated, repeated, delegate, automate, simplify, unresolved, avoidable or all, optionally followed by today, this week, last week or YYYY-MM-DD to YYYY-MM-DD."
    if kind not in FILTERS:
        return help_text
    try:
        if " to " in period:
            left, right = period.split(" to ")
            if left not in message or right not in message:
                return help_text
            first, last = date.fromisoformat(left), date.fromisoformat(right)
        else:
            if (
                period
                and period
                not in (
                    "today",
                    "yesterday",
                    "this week",
                    "last week",
                    "rolling seven days",
                    "last seven days",
                    "this month",
                )
                and period not in message
            ):
                return help_text
            first, last = tools.dates(period or "rolling seven days", day)
        if not first <= last <= day or (last - first).days > 366:
            return help_text
    except (ValueError, OverflowError):
        return help_text
    items = rows(c, first, last, kind, 301)
    scope = f"{first} to {last} · {kind}"
    if kind == "leave":
        scope += " · explicitly reported leave interruptions only"
    if len(items) > 300:
        return scope + " · More than 300 matches. Choose a shorter period."

    def pattern(r):
        return (
            r["topic"],
            r["project"],
            r["category"],
            tuple(sorted((r["signals"] or "").split(", "))),
        )

    if kind == "repeated":
        counts = Counter(map(pattern, items))
        items = [r for r in items if counts[pattern(r)] >= 2]
        scope += " · similar reports, cause unverified"
    if not items:
        return scope + "\nNo matching observations recorded."
    effort = [
        r["minutes"]
        for r in items
        if r["minutes"] is not None and r["relation"] != "inside"
    ]
    amount = f"{sum(effort)} min recorded" if effort else "duration unknown"
    return (
        scope
        + f"\n{len(items)} observations · {amount}. Coverage may be partial. Overlap possible. No savings inferred.\n"
        + "\n".join(map(line, items[:8]))
        + ("\nShowing latest eight." if len(items) > 8 else "")
        + "\nReview the evidence before choosing an experiment."
    )
