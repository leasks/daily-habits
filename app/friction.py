"""Owner-only annotations. Effort stays on the original activity."""

from datetime import timedelta


def rows(c, first, last):
    return c.execute(
        """SELECT a.id,a.topic,a.minutes,a.day,a.project,a.opportunity,a.frustration,a.automation,a.delegation,
        a.enjoyment OR a.opportunity='PROTECT' OR a.perceived_value='protected' AS protected,p.value signals
        FROM activities a LEFT JOIN user_preferences p ON p.key=':friction.'||a.id
        WHERE NOT a.cancelled AND a.kind!='running' AND a.status IN ('OBSERVED','CONFIRMED') AND a.source_type IN ('text','voice')
        AND a.day BETWEEN %s AND %s AND (p.value IS NOT NULL OR a.frustration OR a.delegation OR a.automation OR a.opportunity IN ('SIMPLIFY','DELEGATE','AUTOMATE','INVESTIGATE','ELIMINATE'))
        ORDER BY a.day DESC,a.id DESC LIMIT 30""",
        (first, last),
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
            r["topic"] == a.topic and bool(r["signals"] or r["frustration"])
            for r in rows(c, a.day - timedelta(days=6), a.day)
        )
        if n:
            return (
                " · holiday interruption flagged for review"
                if "leave interrupted" in item.signals
                else " · flagged for review"
            ) + (f" ({n} recent {a.topic} observations)" if n > 1 else "")
    return ""
