"""Local advisers. Only the coordinator queries owner records, never an adviser."""

import re
from collections import Counter
from dataclasses import dataclass
from datetime import timedelta

from . import fitness, holidays, review
from .parsing import Activity

DAY = timedelta(days=1)


@dataclass(frozen=True)
class Specialist:
    name: str
    sources: tuple[str, ...]
    remit: str
    cadence: str = "weekly"
    tools: tuple = ()
    external_budget: int = 0
    privacy: str = "local"


REGISTRY = {
    "fitness": Specialist(
        "Fitness Coach", ("exercise", "fitness goals"), "Training consistency"
    ),
    "family": Specialist(
        "Family and Home PA", ("plans",), "Upcoming commitments and clashes"
    ),
    "work": Specialist(
        "Work Strategist", ("workday",), "Meeting and administration effort"
    ),
    "learning": Specialist(
        "Personal Development Coach", ("learning",), "Enjoyment and practice"
    ),
    "engineering": Specialist(
        "Engineering Manager", ("pipeline",), "Trials before builds"
    ),
    "strategy": Specialist("Strategy Adviser", ("goals",), "Explicit objectives"),
}


@dataclass(frozen=True)
class Assessment:
    specialist: str
    period: str
    references: tuple
    observation: str
    suggestion: str = ""
    completeness: str = "partial"
    confidence: str = "recorded only"
    privacy: str = "local"
    ai_used: bool = False
    cost: int = 0


def enabled(cfg, key):
    return (
        key in REGISTRY
        and key not in cfg.specialists_disabled.lower().replace(" ", "").split(",")
        and (key != "work" or cfg.workday_enabled)
    )


def route(text):
    s = text.lower().strip().rstrip("?.")
    if s.startswith("/"):
        return (s[1:],) if s[1:] in REGISTRY else ()
    if not re.match(
        r"^(ask|get|give|help|how|why|which|what|is|review|where|am|when|should|could|can)\b",
        s,
    ):
        return ()
    if re.search(
        r"board.s view|across all areas|prioritise next week|am i neglecting", s
    ):
        return tuple(REGISTRY)
    if re.search(r"exercise|running|fitness|exercised|my runs", s):
        return ("fitness", "family", "work") if "make time" in s else ("fitness",)
    if "aurora" in s and re.search("worth|investment", s):
        return ("learning", "engineering", "strategy")
    for key, pattern in [
        ("family", "family pa|before the weekend|family arrangements"),
        ("work", "work strategist|delegate at work|workload"),
        ("learning", "development coach|learning progress"),
        ("engineering", "engineering manager|worth building"),
        ("strategy", "objectives.*neglect|strategy adviser"),
    ]:
        if re.search(pattern, s):
            return (key,)
    return ()


SPORTS = {
    "run": r"run|running|jog|jogging",
    "walk": "walk|walking",
    "ride": "cycle|cycling|bike|ride",
    "swim": "swim|swimming",
    "gym": "gym|workout|exercise|strength",
}
LEARN = "learning|reading|coding|programming|aurora|software development"


def project(c, key, source, day):
    if source not in REGISTRY[key].sources:
        raise PermissionError(source)
    if source in ("exercise", "learning", "workday"):
        work = source == "workday"
        pattern = (
            ".*"
            if work
            else r"\m("
            + ("|".join(SPORTS.values()) if source == "exercise" else LEARN)
            + r")\M"
        )
        rows = c.execute(
            """SELECT * FROM activities WHERE NOT cancelled AND day BETWEEN %s AND %s
        AND source_type=ANY(%s) AND title ~* %s ORDER BY day DESC,id DESC""",
            (
                day - DAY * (55 if source == "exercise" else 6),
                day,
                ["workday"] if work else ["text", "voice"],
                pattern,
            ),
        )
        result = []
        for a in review.evidence(Activity.model_validate(r) for r in rows):
            if source == "exercise" and re.search(
                r"\b(?:run (?:the |a )?(?:report|test|script|meeting|errands)|running (?:a |the )?(?:meeting|report|test|script|late|errands)|walk through|exercise plan|planning a run)\b",
                a.title,
                re.IGNORECASE,
            ):
                continue
            if not a.minutes:
                continue
            kind = (
                next(
                    (
                        k
                        for k, v in SPORTS.items()
                        if re.search(r"\b(" + v + r")\b", a.title, re.IGNORECASE)
                    ),
                    "other",
                )
                if source == "exercise"
                else source
            )
            if work:
                kind = (
                    "admin"
                    if a.topic in ("admin", "reporting")
                    or a.category in ("Administration", "Reporting")
                    else "other"
                )
            result.append(
                (
                    a.id,
                    a.day,
                    a.minutes,
                    kind,
                    a.enjoyment is True,
                    a.work_format == "Meeting",
                    review.uncertain(a),
                )
            )
        if source == "exercise":
            workouts = [
                fitness.Workout(str(i), d, m, k, e, u) for i, d, m, k, e, _, u in result
            ]
            return [
                (
                    int(w.identity),
                    w.day,
                    w.minutes,
                    w.sport,
                    w.enjoyed,
                    False,
                    w.estimated,
                )
                for w in fitness.reconcile(workouts, day - 55 * DAY, day)
            ]
        return result
    if source == "plans":
        return c.execute(
            """SELECT a.id,coalesce(k.due,a.day) AS day,a.start_at,a.end_at FROM activities a
        LEFT JOIN commitments k ON k.activity_id=a.id WHERE NOT a.cancelled AND
        ((a.source_type='calendar' AND a.status='PLANNED') OR (NOT k.done AND NOT k.muted AND k.due IS NOT NULL))
        AND coalesce(k.due,a.day) BETWEEN %s AND %s ORDER BY day,a.id""",
            (day + DAY, day + 7 * DAY),
        ).fetchall()
    if source == "pipeline":
        from .ledger_export import trials
        from .ledger_metrics import dividend

        counts = c.execute("""SELECT (SELECT count(*) FROM automation_opportunities WHERE status IN ('IDENTIFIED','INVESTIGATING')) AS cases,
        (SELECT count(*) FROM engineering_jobs WHERE status IN ('scheduled','running','review')) AS jobs""").fetchone()
        return counts, dividend(trials(c, day))["net"]
    return [
        r["id"]
        for r in c.execute(
            """SELECT id FROM knowledge WHERE kind=ANY(%s) AND active
        AND confidence='confirmed' AND (expires IS NULL OR expires>=%s) AND content ~* %s ORDER BY id DESC LIMIT 30""",
            (
                ["goal", "priority"] if key == "strategy" else ["goal"],
                day,
                ".*" if key == "strategy" else r"\m(fitness|running|exercise|run)\M",
            ),
        )
    ]


def assess(key, day, packet):
    if set(packet) != set(REGISTRY[key].sources):
        raise PermissionError(key)
    rows = packet[REGISTRY[key].sources[0]]
    period = f"{day - 6 * DAY} – {day}"

    def report(msg, action="", ids=()):
        return Assessment(key, period, tuple(ids)[:20], msg, action)

    if key == "family":
        period = f"{day + DAY} – {day + 7 * DAY}"
        if not rows:
            return report(
                "No dated commitments or calendar plans found for the next seven days. Availability is uncertain."
            )
        clashes = sum(
            1
            for i, r in enumerate(rows)
            if r["start_at"]
            and r["end_at"]
            and any(
                t["start_at"]
                and t["end_at"]
                and t["start_at"] < r["end_at"]
                and t["end_at"] > r["start_at"]
                for t in rows[:i]
            )
        )
        return report(
            f"{len(rows)} upcoming plan{'s' if len(rows) != 1 else ''} · first {rows[0]['day']:%a %d %b} · {clashes} possible clashes.",
            "Check overlapping plans." if clashes else "Confirm the next arrangement.",
            [r["id"] for r in rows],
        )
    if key == "strategy":
        return report(
            f"{len(rows)} current goals or priorities. Progress needs your judgement."
            if rows
            else "No explicit objectives found.",
            "Choose one goal to protect."
            if rows
            else "Name one objective for the week.",
            rows,
        )
    if key == "engineering":
        counts, net = rows
        return report(
            f"{counts['cases']} open opportunities · {counts['jobs']} active assignments. "
            + (
                f"Verified Time Dividend · {net:g} min net."
                if net is not None
                else "No current verified trial result."
            ),
            "Test a simpler process before building." if counts["cases"] else "",
        )
    ids = [r[0] for r in rows]

    def total(rs):
        return sum(r[2] for r in rs)

    def days(rs):
        return len({r[1] for r in rs})

    if key == "fitness":
        period = f"{day - 55 * DAY} – {day}"
        goals = len(packet["fitness goals"])
        lines = [f"{goals} recorded fitness goals · Strava offline."]
        for n in (7, 28):
            current = [r for r in rows if (day - r[1]).days < n]
            previous = [r for r in rows if n <= (day - r[1]).days < 2 * n]
            lines.append(
                f"{n} days · {len(current)} sessions on {days(current)} days, {total(current)} min. Previous {n} · {len(previous)} sessions, {total(previous)} min."
            )
        if current:
            types = Counter(r[3] for r in current)
            lines.append(
                "Last 28 days · "
                + ", ".join(f"{k} {v}" for k, v in types.items())
                + f" · {sum(r[4] for r in current)} marked enjoyable. Latest {current[0][1]:%a %d %b}."
            )
            weekdays = Counter(r[1].strftime("%a") for r in current)
            lines.append(
                "Days · "
                + ", ".join(f"{k} {v}" for k, v in weekdays.most_common())
                + "."
            )
        if any(r[6] for r in rows):
            lines.append("Includes estimates.")
        month = [r for r in rows if r[1] >= day.replace(day=1)]
        lines.append(f"Month to date · {len(month)} sessions, {total(month)} min.")
        lines.append("Recorded only. Gaps do not imply inactivity.")
        return report(
            " ".join(lines),
            "Protect a realistic exercise period." if current or goals else "",
            ids,
        )
    if not rows:
        return report("No eligible timed records this week.")
    summary = f"{total(rows)} min across {days(rows)} days"
    if any(r[6] for r in rows):
        summary += " including estimates"
    if key == "work":
        admin = [r for r in rows if r[3] == "admin"]
        return report(
            summary
            + f" · {total(admin)} min reporting/admin · {total([r for r in rows if r[5]])} min meetings (may overlap).",
            "Measure one repeated admin step before delegating."
            if len(admin) > 1
            else "",
            ids,
        )
    return report(
        summary + f" · {sum(r[4] for r in rows)} marked enjoyable.",
        "Keep a learning block and review its time limit.",
        ids,
    )


def consult(c, cfg, day, keys):
    reports = []
    away = holidays.active(c, day)["away"]
    for key in dict.fromkeys(keys):
        if not enabled(cfg, key) or (away and key == "work"):
            continue
        try:
            with c.transaction():
                packet = {s: project(c, key, s, day) for s in REGISTRY[key].sources}
                reports.append(assess(key, day, packet))
        except (ValueError, ArithmeticError):
            reports.append(
                Assessment(
                    key,
                    str(day),
                    (),
                    "Evidence unavailable.",
                    completeness="unavailable",
                )
            )
    return reports
