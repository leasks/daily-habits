"""Local advisers. Only the coordinator queries owner records, never an adviser."""

import re
from collections import Counter
from dataclasses import dataclass, replace
from datetime import date, timedelta
from typing import NamedTuple

from . import fitness, holidays, memory, review
from .parsing import Activity
from .participation import classify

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
    reason: str = ""
    priority: int = 0
    summary: str = ""
    metrics: dict | None = None


def enabled(cfg, key):
    return (
        key in REGISTRY
        and key not in cfg.specialists_disabled.lower().replace(" ", "").split(",")
        and (key != "work" or cfg.workday_enabled)
    )


def route(text):
    s = text.casefold().strip().rstrip("?.")
    if s.startswith("/"):
        return (s[1:],) if s[1:] in REGISTRY else ()
    if s.startswith("did ") and not s.startswith("did i "):
        return ()
    if not re.match(
        r"^(does|ask|get|give|help|how|why|which|what|is|review|where|am|when|should|could|can|do|did|have|would)\b",
        s,
    ):
        return ()
    if re.search(
        r"\b(?:builder|software running|tests? running|running (?:tests?|reports?|late|a meeting)|server|process|service|timer|commands?)\b",
        s,
    ):
        return ()
    if re.search(
        r"what should i stop doing|what would you do in my position|board.s view|board recommend|across all areas|prioritise next week|spending too much time|recover .*hours?",
        s,
    ):
        return tuple(sorted(REGISTRY))
    if re.search(
        r"\b(?:exercis(?:e|ed|ing)|runs?|ran|running|jogging|fitness|workouts?|runna)\b",
        s,
    ):
        return (
            ("fitness", "family", "work")
            if re.search("make time|stop me|fit in|prevent", s)
            else ("fitness",)
        )
    if "aurora" in s and re.search("worth|investment", s):
        return ("learning", "engineering", "strategy")
    for key, pattern in [
        (
            "family",
            "family pa|before the weekend|family arrangements|impact on my family",
        ),
        ("work", "work strategist|delegate at work|workload|work.*delegat"),
        ("learning", "development coach|learning progress"),
        ("engineering", "engineering manager|worth building"),
        ("strategy", "objectives.*neglect|strategy adviser|progress.*goals"),
    ]:
        if re.search(pattern, s):
            return (key,)
    return ()


class Sample(NamedTuple):
    id: int
    day: date
    minutes: int | None
    kind: str
    enjoyed: bool
    meeting: bool
    estimated: bool
    start_hour: int | None = None


def samples(c, source, day, *, external=False, zone=None):
    from .reasoning import PRIVATE

    work = source == "workday"
    rows = c.execute(
        """SELECT a.*,EXISTS(SELECT FROM activity_events e WHERE e.activity_id=a.id
        AND e.action='category' AND NOT e.undone) AS corrected
        FROM activities a WHERE NOT cancelled AND day BETWEEN %s AND %s
        AND source_type=ANY(%s) AND (NOT %s OR NOT ai_excluded) ORDER BY day DESC,id DESC""",
        (
            day - DAY * (55 if source == "exercise" else 6),
            day,
            ["workday"] if work else ["text", "voice"],
            external,
        ),
    )
    result = []
    for raw in rows:
        a = Activity.model_validate(raw)
        if work:
            if not review.eligible(a) or not a.minutes:
                continue
            kind = (
                "admin"
                if a.topic == "reporting"
                or a.category in ("Administration", "Reporting")
                else "other"
            )
        else:
            if (
                a.status != "CONFIRMED"
                or a.all_day
                or a.work_band
                or a.work_subset
                or a.relation in ("inside", "overlap")
                or a.kind not in ("activity", "achievement", "reflection", "friction")
            ):
                continue
            if external and (
                PRIVATE.search(a.title)
                or re.search(
                    r"@|https?://|confidential|private|medical|heart rate|strava|healthkit|password|\bgps\b|\bemail",
                    a.title,
                    re.IGNORECASE,
                )
            ):
                continue
            if a.participation is not None:
                # Never reinterpret a persisted negative, even after changing modes.
                if raw["corrected"] and a.category not in (
                    "Health and energy",
                    "Learning and creativity",
                    "Software development",
                    "Family and relationships",
                    "Football and coaching",
                ):
                    continue
                if source == "learning":
                    kind = "learning" if "learning" in a.domains else None
                else:
                    kind = (
                        None
                        if a.participation in ("none", "unknown")
                        else a.participation
                    )
            else:
                kind = classify(a.title, a.category, a.topic, owner=raw["corrected"])
            if not kind or (kind == "learning") != (source == "learning"):
                continue
        result.append(
            Sample(
                a.id,
                a.day,
                a.minutes,
                kind,
                a.enjoyment is True,
                a.work_format == "Meeting",
                review.uncertain(a),
                a.start_at.astimezone(zone).hour
                if zone and a.start_at and not review.uncertain(a)
                else None,
            )
        )
    if source == "exercise":
        timed = [
            fitness.Workout(str(w.id), w.day, w.minutes, w.kind, w.enjoyed, w.estimated)
            for w in result
            if w.minutes
        ]
        unique = fitness.reconcile(timed, day - 55 * DAY, day)
        valid = {int(w.identity) for w in unique}
        result = [w for w in result if w.minutes is None or w.id in valid]
    return result


def project(c, key, source, day, zone=None):
    if source not in REGISTRY[key].sources:
        raise PermissionError(source)
    if source in ("exercise", "learning", "workday"):
        return samples(c, source, day, zone=zone)
    if source == "plans":
        return c.execute(
            """SELECT a.id,coalesce(k.due,a.day) AS day,a.start_at,a.end_at,k.due IS NOT NULL AS deadline FROM activities a
        LEFT JOIN commitments k ON k.activity_id=a.id WHERE NOT a.cancelled AND
        ((a.source_type='calendar' AND a.status='PLANNED') OR (NOT k.done AND NOT k.muted AND k.due IS NOT NULL))
        AND coalesce(k.due,a.day) BETWEEN %s AND %s ORDER BY day,a.id""",
            (day + DAY, day + 7 * DAY),
        ).fetchall()
    if source == "pipeline":
        from .ledger_export import trials
        from .ledger_metrics import dividend

        counts = c.execute("""SELECT (SELECT array_agg(md5(topic) ORDER BY topic) FROM automation_opportunities WHERE status IN ('IDENTIFIED','INVESTIGATING')
        AND details->>'action' IS DISTINCT FROM 'PROTECT'
        AND NOT EXISTS(SELECT FROM user_preferences WHERE key=':pattern.'||topic AND value='dismiss')) AS cases,
        (SELECT count(*) FROM engineering_jobs WHERE status IN ('scheduled','running','review')) AS jobs""").fetchone()
        counts["ids"] = counts["cases"] or []
        counts["cases"] = len(counts["ids"])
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

    def report(msg, action="", ids=(), reason="", priority=0, summary="", **metrics):
        return Assessment(
            key,
            period,
            tuple(ids)[:24],
            msg,
            action,
            reason=reason,
            priority=priority,
            summary=summary or msg,
            metrics=metrics,
        )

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
        soon = any(r["deadline"] and r["day"] <= day + 2 * DAY for r in rows)
        return report(
            f"{len(rows)} upcoming plan{'s' if len(rows) != 1 else ''} · first {rows[0]['day']:%a %d %b} · {clashes} possible clashes.",
            "Review the approaching deadline."
            if soon
            else "Resolve overlapping plans."
            if clashes
            else "Confirm the next arrangement.",
            [
                r["id"]
                for r in rows
                if not soon or (r["deadline"] and r["day"] <= day + 2 * DAY)
            ],
            "due within two days"
            if soon
            else "overlapping plans"
            if clashes
            else "upcoming plans",
            5 if soon else 4 if clashes else 2,
            plans=len(rows),
            clashes=clashes,
            deadline=soon,
        )
    if key == "strategy":
        if not rows:
            return report(
                "No explicit objectives found. Which outcome would you like to protect?"
            )
        return report(
            f"{len(rows)} current {'goal or priority' if len(rows) == 1 else 'goals or priorities'}. Progress needs your judgement.",
            "Choose one goal to protect.",
            rows,
            "confirmed objective",
            3,
            goals=len(rows),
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
            ids=counts.get("ids", []),
            reason="open improvement case",
            priority=2,
            cases=counts["cases"],
            jobs=counts["jobs"],
            verified=net,
        )

    def days(rs):
        return len({r.day for r in rs})

    def total(rs):
        return sum(r.minutes or 0 for r in rs)

    def duration(rs):
        missing = sum(r.minutes is None for r in rs)
        return (
            (
                f"{total(rs)} min"
                if missing < len(rs) or not missing
                else "duration unknown"
            )
            + (" including estimates" if any(r.estimated for r in rs) else "")
            + (f" · {missing} untimed" if missing else "")
        )

    if key == "fitness":
        period = f"{day - 55 * DAY} – {day}"
        goals = len(packet["fitness goals"])
        lines = [f"{goals} recorded fitness goals · Strava offline."]
        week = [r for r in rows if (day - r.day).days <= day.weekday()]
        month = [r for r in rows if r.day >= day.replace(day=1)]
        for label, rs in (("Calendar week", week), ("Month to date", month)):
            lines.append(
                f"{label} · {len(rs)} sessions ({sum(r.kind == 'run' for r in rs)} runs), {duration(rs)}."
            )
        recent = [r for r in rows if (day - r.day).days < 7]
        prior = [r for r in rows if 7 <= (day - r.day).days < 14]
        for n in (7, 28):
            current = [r for r in rows if (day - r.day).days < n]
            previous = [r for r in rows if n <= (day - r.day).days < 2 * n]
            lines.append(
                f"Rolling {n} days · {len(current)} sessions on {days(current)} days, {duration(current)}. Previous {n} · {len(previous)} sessions, {duration(previous)}."
            )
        if current:
            types = Counter(r.kind for r in current)
            weekdays = Counter(r.day.strftime("%a") for r in current)
            lines.append(
                "Last 28 days · "
                + ", ".join(f"{k} {v}" for k, v in types.items())
                + f" · {sum(r.enjoyed for r in current)} marked enjoyable. Latest {current[0].day:%a %d %b}."
            )
            lines.append(
                "Days · "
                + ", ".join(f"{k} {v}" for k, v in weekdays.most_common())
                + "."
            )
        hours = Counter(
            "morning"
            if r.start_hour < 12
            else "afternoon"
            if r.start_hour < 18
            else "evening"
            for r in current
            if r.start_hour is not None
        )
        if hours.total() >= 3:
            lines.append(
                "Known starts · "
                + ", ".join(f"{k} {n}" for k, n in hours.most_common())
            )
        lines.append("Recorded only. Gaps do not imply inactivity.")
        decline = len(prior) > len(recent)
        return report(
            "\n".join(lines),
            "Protect a realistic exercise period." if recent or prior or goals else "",
            [r.id for r in rows],
            "confirmed fitness goal"
            if goals
            else "fewer recent records"
            if decline
            else "maintain recent activity",
            3 if goals else 2 if decline else 1,
            lines[3],
            sessions=len(recent),
            previous=len(prior),
            goals=goals,
            runs=sum(r.kind == "run" for r in week),
        )
    if not rows:
        return report("No eligible records this week.")
    ids = [r.id for r in rows]
    summary = f"{duration(rows)} across {days(rows)} days"
    if key == "work":
        admin = [r for r in rows if r.kind == "admin"]
        repeated = days(admin) > 1
        return report(
            summary
            + f" · {total(admin)} min reporting/admin on {days(admin)} days · {total([r for r in rows if r.meeting])} min meetings within the total.",
            "Check which parts of the repeated administration are still needed. Consider handing over preparation while retaining final review."
            if repeated
            else "",
            ids,
            "administration across multiple days",
            3 if days(admin) >= 3 else 2,
            admin_days=days(admin),
            minutes=total(rows),
        )
    enjoyed = sum(r.enjoyed for r in rows)
    return report(
        summary + f" · {enjoyed} marked enjoyable.",
        "Keep a learning block and review its time limit."
        if enjoyed or days(rows) > 1
        else "",
        ids,
        "reported enjoyment" if enjoyed else "repeated practice",
        2 if enjoyed else 1,
        minutes=total(rows),
        enjoyed=enjoyed,
    )


def consult(c, cfg, day, keys, *, explicit=False):
    reports = []
    away = holidays.active(c, day)["away"]
    for key in dict.fromkeys(keys):
        if not enabled(cfg, key) or (away and not explicit and key == "work"):
            continue
        try:
            with c.transaction():
                packet = {
                    s: project(c, key, s, day, cfg.zone) for s in REGISTRY[key].sources
                }
                report = assess(key, day, packet)
                if (
                    key == "fitness"
                    and not packet["exercise"]
                    and (packet["fitness goals"] or memory.pref(c, "adviser:fitness"))
                ):
                    check = "Insufficient recorded sessions to assess your target. Have you recorded workouts elsewhere?"
                    report = replace(
                        report,
                        suggestion=check,
                        observation=report.observation + "\n" + check,
                        reason="target needs evidence",
                        priority=3,
                    )
                if key == "family":
                    n = c.execute(
                        """SELECT count(*) n FROM activities WHERE day BETWEEN %s AND %s AND 'family'=ANY(domains)
                     AND NOT cancelled AND status='CONFIRMED' AND (relation IS NULL OR relation='after')""",
                        (day - 6 * DAY, day),
                    ).fetchone()["n"]
                    if n:
                        report = replace(
                            report,
                            observation=report.observation
                            + f" Family activities recorded in seven days · {n}.",
                        )
                reports.append(report)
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
