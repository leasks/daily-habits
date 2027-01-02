"""Local objective projections, measured evidence and delivered decisions."""

import re
import secrets
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, model_validator

from . import (
    board,
    buttons,
    holidays,
    memory,
    owner_controls,
    participation,
    planning,
    reasoning,
)
from . import review as ledger

DAY = timedelta(days=1)
STALE = "That choice has changed or expired. Check /outcomes."


class Proposal(BaseModel):
    """Untrusted model output. Only an owner-approved preview installs a rule."""

    model_config = ConfigDict(extra="forbid", strict=True)
    scope: Literal["daily", "weekly", "goal", "existing"]
    quote: str
    adviser: Literal["fitness", "learning", "family", "strategy", "engineering", "work"]
    measure: Literal[
        "baseline",
        "count",
        "frequency",
        "minutes",
        "cumulative",
        "consecutive",
        "qualifying",
        "milestone",
        "owner",
        "subjective",
        "later",
        "never",
        "unclear",
    ]
    evidence: Literal["strength", "run", "project", "owner"]
    threshold: int | None
    periods: int | None
    start: str | None
    end: str | None
    project_name: str | None
    trial_id: int | None
    parent: str | None
    automatic: bool
    exclude_leave: bool
    estimate_policy: Literal["exclude", "include", "automatic"] | None

    @model_validator(mode="before")
    @classmethod
    def legacy(cls, value):
        if isinstance(value, dict):
            return {"estimate_policy": None} | value
        return value


@dataclass
class Target:
    key: str
    rev: str
    title: str
    adviser: str
    first: date | None = None
    done: bool = False
    rule: dict | None = None
    due: date | None = None
    achieved: date | None = None
    muted: bool = False

    @property
    def version(self):
        return self.rule["version"] if self.rule else 0

    @property
    def stamp(self):
        return [self.key, self.rev, self.version]

    @property
    def kind(self):
        return self.key.split(":")[0]


def week(cfg, day):
    return date.fromisoformat(board.start(cfg, day))


def daily_key(day, i, v):
    identity = v.get("outcome_id") or f"{i}:" + reasoning.digest(v["title"])[:12]
    return f"daily:{day}:{identity}"


def targets(c, cfg, day, history=False, *, backlog=False):
    start = week(cfg, day)
    items = []
    # Commitments retain both native revisions. No external message, calendar
    # import or adviser prose becomes an owner promise through this projection.
    for row in c.execute(
        """SELECT a.id,a.title,a.xmin::text||'.'||k.xmin::text rev,k.*,
          (SELECT max(created_at) FROM activity_events WHERE activity_id=a.id AND action='done' AND NOT undone) closed
          FROM commitments k JOIN activities a ON a.id=k.activity_id
          WHERE NOT a.cancelled AND a.kind='commitment' AND a.source_type IN ('text','voice')
          AND (NOT k.done OR %s) ORDER BY k.due,a.id""",
        (history,),
    ).fetchall():
        items.append(
            Target(
                f"commitment:{row['id']}",
                row["rev"],
                row["title"],
                row["adviser"] or "strategy",
                row["window_start"],
                row["done"],
                due=row["due"],
                muted=row["muted"],
                achieved=row["closed"].astimezone(cfg.zone).date()
                if row["closed"]
                else None,
            )
        )
    for row in c.execute(
        """SELECT k.*,left(p.value,10) achieved FROM knowledge k LEFT JOIN user_preferences p
        ON p.key=':goal_event.'||k.id||'.'||k.revision WHERE kind='goal' AND confidence='confirmed'
        AND (expires IS NULL OR expires>=%s) AND (active OR (%s AND goal_outcome='achieved'))
        ORDER BY active DESC,id DESC""",
        (day, history),
    ).fetchall():
        items.append(
            Target(
                f"goal:{row['id']}",
                str(row["revision"]),
                row["content"],
                row["adviser"] or "strategy",
                done=not row["active"],
                achieved=date.fromisoformat(row["achieved"])
                if row["achieved"]
                else None,
            )
        )
    for row in c.execute(
        "SELECT * FROM daily_plans WHERE accepted AND day BETWEEN %s AND %s ORDER BY day DESC",
        (date.min if history or backlog else day, day),
    ).fetchall():
        for i, v in enumerate(row["outcomes"]):
            if v["status"] in ("open", "partial") or history and v["status"] == "done":
                items.append(
                    Target(
                        daily_key(row["day"], i, v),
                        str(row["revision"]),
                        v["title"],
                        v.get("adviser", "strategy"),
                        row["day"],
                        v["status"] == "done",
                        due=row["day"],
                        achieved=date.fromisoformat(
                            v.get("achieved_day", str(row["day"]))
                        )
                        if v["status"] == "done"
                        else None,
                    )
                )
    for row in c.execute(
        "SELECT * FROM weekly_outcomes WHERE week BETWEEN %s AND %s AND (status='open' OR (%s AND status='done')) ORDER BY id",
        (date.min if history or backlog else start, start, history),
    ).fetchall():
        items.append(
            Target(
                f"weekly:{row['id']}",
                str(row["revision"]),
                row["title"],
                row["adviser"],
                row["week"],
                row["status"] == "done",
                due=row["week"] + 6 * DAY,
                achieved=date.fromisoformat(row["history"][-1][0])
                if row["status"] == "done" and row["history"]
                else None,
            )
        )
    m = board.current(c, cfg, day)
    if m and m["week"] == str(start):
        allowed = board.visible(c, cfg, day)
        for i, v in enumerate(m["choices"]):
            if v["key"] in allowed and (
                v["status"] in ("accepted", "in progress")
                or history
                and v["status"] == "completed"
            ):
                items.append(
                    Target(
                        f"board:{start}:{i}:" + reasoning.digest(v["text"])[:12],
                        str(m["revision"]),
                        v["text"],
                        v["key"],
                        start,
                        v["status"] == "completed",
                        due=start + 6 * DAY,
                        achieved=date.fromisoformat(v["events"][-1][0])
                        if v["status"] == "completed" and v.get("events")
                        else None,
                    )
                )
    rules = {
        r["target"]: r
        for r in c.execute(
            "SELECT DISTINCT ON(target) * FROM objective_rules WHERE target=ANY(%s) ORDER BY target,version DESC",
            ([t.key for t in items],),
        ).fetchall()
    }
    for t in items:
        r = rules.get(t.key)
        if (
            r
            and t.kind != "commitment"
            and (
                t.kind == "daily"
                or r["subject_revision"] == t.rev
                or t.done
                and int(r["subject_revision"]) + 1 == int(t.rev)
            )
        ):
            t.rule = r
    return sorted(items, key=lambda t: priority(t, day))


def priority(t, day, reading=None):
    if t.done:
        return (7, -(t.achieved or date.min).toordinal())
    if t.due and t.due < day:
        return (0, -t.due.toordinal())
    if t.due == day or t.kind == "daily":
        return (1, 0)
    if (
        t.kind in ("weekly", "board")
        or t.kind == "commitment"
        and t.due
        and t.due <= day + 6 * DAY
    ):
        return (2, 0)
    if reading and reading.reached:
        return (3, 0)
    if reading and reading.contributions:
        return (4, 0)
    return (5 if t.kind == "goal" else 6, 0)


def observations(c, first, last):
    return c.execute(
        """SELECT *,xmin::text AS rev FROM activities WHERE day BETWEEN %s AND %s
        AND status='CONFIRMED' AND NOT cancelled AND kind IN ('activity','friction','achievement')
        AND source_type IN ('text','voice') AND NOT ongoing_effort AND (related_id IS NULL OR relation='after') ORDER BY day,start_at,id""",
        (first, last),
    ).fetchall()


def qualifies(a, r, project=None):
    effort = a.get("effort_kind")
    if (
        a["kind"] not in ("activity", "achievement")
        or a.get("ongoing_effort")
        or a.get("status", "CONFIRMED") != "CONFIRMED"
        or a.get("cancelled")
        or effort in ("planned", "hypothetical", "negated", "ongoing")
    ):
        return False
    if r["evidence"] == "project":
        return bool(project and a["project"] and a["project"].casefold() in project)
    if effort:
        return effort == r["evidence"] and (
            a["effort_source"] == "owner"
            or a["participation"] == {"strength": "gym", "run": "run"}.get(effort)
        )
    if r["evidence"] == "run" and a.get("participation") == "run":
        return True
    if a.get("mapping_source") != "local":
        return False
    # Explicit local capture has no model interpretation. Only accept a
    # self-contained session, never a substring of free-form narrative.
    if r["evidence"] == "run":
        return participation.classify(a["title"]) == "run"
    return r["evidence"] == "strength" and bool(
        re.fullmatch(
            r"(?i)(?:i )?(?:(?:did|completed|spent) )?(?:\d+ minutes? (?:of )?)?(?:a )?strength (?:session|training|workout)[.!]?",
            a["title"].strip(),
        )
    )


@dataclass(frozen=True)
class Reading:
    contributions: dict[int, int]
    reached: bool
    label: str
    comparison: Literal["verified", "changed"] | None = None
    week_met: bool = False
    reported: int = 0
    estimated: int = 0
    total: int = 0
    unplaced: int = 0
    overlap: int = 0
    automatic_safe: bool = True
    completed_periods: int = 0


def calculate(c, cfg, t, day):
    r = t.rule
    if t.done and r and r["threshold"]:
        if not t.achieved:
            return Reading({}, False, "Achievement date unknown")
        day = t.achieved
    if r and r["measure"] == "baseline":
        from . import measurement

        trial = c.execute(
            "SELECT * FROM experiments WHERE id=%s", (r["trial_id"],)
        ).fetchone()
        if trial and (prior := trial["measurement"]) and prior["verified"]:
            fresh = measurement.observations(c, trial, prior["ids"], day, lock=False)
            if fresh and all(prior[k] == v for k, v in fresh.items()):
                return Reading({}, False, measurement.summary(prior), "verified")
            return Reading(
                {}, False, "Changed observations · measurement needs review", "changed"
            )
        return Reading({}, False, "Awaiting owner-verified baseline comparison")
    if not r or not r["threshold"]:
        return Reading(
            {},
            False,
            ("Owner assessment · " + r["measure"]) if r else "Awaiting measurement",
        )
    first = r["first_day"]
    last = min(day, r["last_day"] or day)
    measure = r["measure"]
    timed = measure in ("minutes", "cumulative")
    grouped = measure in ("frequency", "minutes", "consecutive", "qualifying")
    current = week(cfg, last)
    if grouped and not r["periods"]:
        first = max(first, current)
    excluded = {
        v["activity_id"]
        for v in c.execute(
            """SELECT l.activity_id FROM objective_links l JOIN activities a ON a.id=l.activity_id
            WHERE l.target=%s AND l.rule_version=%s AND (l.decision IN ('reject','undo')
            OR ((l.classification='friction' OR l.contribution=0) AND a.xmin::text=l.source_revision))""",
            (t.key, t.version),
        ).fetchall()
    }
    project = None
    if r["project_id"]:
        p = c.execute(
            "SELECT name,aliases FROM projects WHERE id=%s", (r["project_id"],)
        ).fetchone()
        if p:
            project = {v.casefold() for v in [p["name"], *p["aliases"]]}
    contributions = {}
    totals = Counter()
    policy = r["estimate_policy"]
    intervals = defaultdict(list)
    spans = []
    breakdown = Counter()
    lo, hi = ledger.bounds(first, cfg.zone), ledger.bounds(last + DAY, cfg.zone)
    rows = observations(c, first - DAY if timed else first, last)
    # Credit reported minutes first. Approximate placement is independent
    # of duration precision. Split placed effort at local period boundaries.
    if timed:
        rows.sort(key=lambda a: a["confidence"] == "estimated")
    for a in rows:
        if (
            a["id"] <= r["activity_floor"]
            or a["id"] in excluded
            or not qualifies(a, r, project)
            or a["relation"] in ("inside", "overlap")
            or a["work_band"]
            or a["work_subset"]
            or a["all_day"]
        ):
            continue
        estimated = a["confidence"] == "estimated"
        if timed and (not a["minutes"] or estimated and policy == "exclude"):
            continue
        left = a["start_at"] or a["estimate_start"]
        right = a["end_at"] or a["estimate_end"]
        placed = bool(left and right)
        if placed and timed:
            left, right = max(lo, left), min(hi, right)
            if left >= right:
                continue
            when = left.astimezone(cfg.zone).date()
        else:
            when = a["day"]
        remaining = a["minutes"] if timed else 1
        while first <= when <= last and remaining:
            end = (
                min(right, ledger.bounds(when + DAY, cfg.zone))
                if placed and timed
                else right
            )
            gross = (
                min(remaining, int((end - left).total_seconds() // 60))
                if placed and timed
                else remaining
            )
            remaining -= gross
            if not r["exclude_leave"] or not holidays.active(c, when)["away"]:
                n = gross
                if placed:
                    if timed:
                        spans = intervals[when]
                        n = min(
                            gross,
                            ledger.union([*spans, (left, end)]) - ledger.union(spans),
                        )
                        breakdown["overlap"] += gross - n
                    elif any(left < b and right > a0 for a0, b in spans):
                        n = 0
                    spans.append((left, end))
                elif timed:
                    breakdown["unplaced"] += n
                if n:
                    contributions[a["id"]] = contributions.get(a["id"], 0) + n
                    totals[week(cfg, when)] += n
                    if timed:
                        breakdown["estimated" if estimated else "reported"] += n
            if not placed or not timed or end >= right:
                break
            left = end
            when += DAY
    total = totals[current] if grouped else sum(totals.values())
    goal = r["threshold"]
    reached = total >= goal
    label = f"{total}/{goal} {'minutes' if timed else 'sessions'}" + (
        f" · week of {current}" if grouped else f" since {first}"
    )
    if r["periods"]:
        successful = sorted(k for k, v in totals.items() if v >= goal)
        best = run = 0
        prior = None
        for w in successful:
            run = run + 1 if prior and w - prior == 7 * DAY else 1
            best = max(best, run)
            prior = w
        n = best if measure == "consecutive" else len(successful)
        reached = n >= r["periods"]
        label += f" · {n}/{r['periods']} {measure} weeks"
    if grouped and total >= goal and not reached:
        label += " · weekly target reached"
    if not contributions:
        label += " · insufficient evidence"
    if timed:
        label += f" · {breakdown['reported']} reported, {breakdown['estimated']} estimated, {breakdown['unplaced']} unplaced, {breakdown['overlap']} overlapping minutes removed · estimates {policy}"
    return Reading(
        contributions,
        reached,
        label,
        week_met=grouped and total >= goal,
        total=total,
        completed_periods=n if r["periods"] else 0,
        automatic_safe=not timed
        or breakdown["reported"] >= goal
        or policy == "automatic",
        **breakdown,
    )


def review(c, cfg, day, allowed=None, limit=10, *, page=1, state=None, view="all"):
    ranked = []
    start = week(cfg, day)
    for t in targets(c, cfg, day, True):
        # Achievements are already date-sorted behind every open item.
        if t.done and len(ranked) > page * limit:
            break
        if allowed is not None and t.adviser not in allowed:
            continue
        if view == "achieved_week" and not (
            t.done and t.achieved and start <= t.achieved <= day
        ):
            continue
        if view in ("today", "week", "behind") and (
            t.done or t.first and t.first > day
        ):
            continue
        if view == "today" and (not t.due or t.due > day):
            continue
        if view == "week" and t.due and t.due > start + 6 * DAY:
            continue
        reading = calculate(c, cfg, t, day)
        if view == "behind" and not (
            (t.due and t.due < day)
            or t.rule
            and t.rule["threshold"]
            and not reading.week_met
            and not reading.reached
        ):
            continue
        links = c.execute(
            """SELECT l.decision,l.contribution,l.activity_id,l.source_revision,l.target_revision,l.classification,l.source_revision=a.xmin::text AND NOT a.cancelled AS valid
            FROM objective_links l JOIN activities a ON a.id=l.activity_id
            WHERE l.target=%s AND l.rule_version=%s ORDER BY l.day DESC,l.activity_id DESC""",
            (t.key, t.version),
        ).fetchall()
        deferred = next(
            (
                v
                for v in links
                if v["valid"]
                and v["decision"] in (None, "later")
                and v["target_revision"] == t.rev
                and v["classification"] != "friction"
                and v["contribution"] != 0
                and (
                    not t.rule
                    or not t.rule["threshold"]
                    or reading.reached
                    and v["activity_id"] in reading.contributions
                )
            ),
            None,
        )
        if (
            t.muted
            or t.rule
            and t.rule["measure"] in ("never", "later", "baseline")
            or any(v["decision"] == "stop" for v in links)
        ):
            deferred = None
        if t.done:
            status = "Achieved"
            if (
                reading.comparison == "changed"
                or any(not v["valid"] and v["decision"] == "done" for v in links)
                or t.rule
                and t.rule["threshold"]
                and t.achieved
                and not reading.reached
            ):
                status += " · evidence needs review"
        elif reading.reached:
            status = "Target reached · needs confirmation"
        elif reading.comparison == "verified":
            status = "Verified comparison · achievement needs confirmation"
        elif deferred:
            status = "Needs confirmation"
        elif reading.week_met:
            status = "On track this week"
        elif reading.contributions or any(
            v["valid"]
            and v["classification"] != "friction"
            and v["decision"] == "progress"
            for v in links
        ):
            status = "Progress recorded"
        else:
            status = "Outstanding" if t.kind != "goal" else "Insufficient evidence"
        if not t.done and t.due and t.due < day:
            status = "Overdue · " + status
        date_label = t.achieved if t.done else t.due
        detail = reading.label if t.rule or t.kind == "goal" else ""
        if (
            t.rule
            and t.rule["threshold"]
            and not reading.week_met
            and reading.total < t.rule["threshold"]
            and not t.done
        ):
            detail += (
                f" · {t.rule['threshold'] - reading.total} more "
                + (
                    "minutes"
                    if t.rule["measure"] in ("minutes", "cumulative")
                    else "sessions"
                )
                + " needed"
            )
        label = t.key if t.kind == "weekly" else t.kind
        if date_label:
            label += " · " + str(date_label)
        line = f"{label} · {t.title[:90]} — {status}" + (
            " · " + detail if detail else ""
        )
        ranked.append((priority(t, day, reading), t, line, deferred))
    ranked.sort(key=lambda row: row[0])
    offset = (page - 1) * limit
    visible = ranked[offset : offset + limit]
    lines = []
    for i, (_, t, line, deferred) in enumerate(visible, 1):
        lines.append((f"{i}. " if state is not None else "") + line)
        if (
            state is not None
            and deferred
            and not t.done
            and "objective_pending" not in state
        ):
            offer(state, day, t, deferred["activity_id"], deferred["source_revision"])
            lines.append(f"Does the recorded progress on item {i} complete it?")
    if state is not None:
        state["objective_display"] = [t.stamp for _, t, _, _ in visible]
        if offset + limit < len(ranked):
            lines.append(
                f"More · /outcomes {page + 1}" + (" " + view if view != "all" else "")
            )
    return "\n".join(lines) or "No eligible objectives in this review."


def complete(c, cfg, day, t, state):
    if t.kind == "commitment":
        from . import activities

        ident = int(t.key.split(":")[1])
        if not c.execute(
            """SELECT 1 FROM commitments k JOIN activities a ON a.id=k.activity_id
            WHERE a.id=%s AND a.xmin::text||'.'||k.xmin::text=%s AND NOT k.done AND NOT a.cancelled FOR UPDATE OF a,k""",
            (ident, t.rev),
        ).fetchone():
            return STALE
        result = activities.correct(c, f"/done {ident}", cfg)
        if not result.startswith("Updated"):
            return result
        return "Completed commitment · " + t.title
    if t.kind == "goal":
        return owner_controls.goal(
            c, day, int(t.key.split(":")[1]), int(t.rev), "achieved", state
        )
    if t.kind == "weekly":
        updated = c.execute(
            """UPDATE weekly_outcomes SET status='done',revision=revision+1,history=history||%s WHERE id=%s AND revision=%s""",
            (Jsonb([[str(day), "done"]]), int(t.key.split(":")[1]), int(t.rev)),
        )
        if not updated.rowcount:
            return STALE
    elif t.kind == "daily":
        plan = planning.get(c, t.first)
        entry = next(
            v
            for i, v in enumerate(plan["outcomes"])
            if daily_key(t.first, i, v) == t.key
        )
        entry["status"] = "done"
        entry["achieved_day"] = str(day)
        planning.save(c, t.first, plan["outcomes"], plan["constraint_note"], True)
    elif t.kind == "board":
        m = board.current(c, cfg, day)
        p = m["choices"][int(t.key.split(":")[2])]
        p["status"] = "completed"
        p["events"].append([str(day), "complete"])
        m["revision"] += 1
        board.save(c, m)
    return "Achieved · " + t.title


def relevant(a, t):
    words = set(re.findall(r"[a-z]{4,}", t.title.lower())) - {
        "this",
        "that",
        "with",
        "from",
        "have",
        "time",
        "today",
        "week",
        "complete",
        "more",
        "some",
        "work",
        "minutes",
    }
    text = a["title"].lower()
    if t.adviser == "fitness" and a.get("effort_kind"):
        return a["effort_kind"] in ("run", "strength") and (
            a["effort_kind"] in words
            or a["effort_kind"] == "strength"
            and bool(words & {"upper", "weights", "workout"})
        )
    if t.adviser == "fitness" and words & {
        "strength",
        "workout",
        "weights",
        "upper",
        "running",
    }:
        return qualifies(a, {"evidence": "run" if "running" in words else "strength"})
    if len(words.intersection(text.split())) >= 2:
        return True
    if words & {"family", "children", "kids"}:
        return bool(
            re.search(
                r"\bwith (?:my |the )?(?:children|kids|family|son|daughter)\b", text
            )
        )
    if words & {"strength", "workout", "weights", "upper"}:
        return qualifies(a, {"evidence": "strength"})
    return False


def pending(state, day, action, items, **extra):
    state["objective_pending"] = dict(
        token=secrets.token_hex(12),
        labels=[t.title.casefold().strip(" .!") for t in items],
        day=str(day),
        action=action,
        choices=[t.stamp for t in items],
        **extra,
    )
    state["objective_event"] = "confirmation requested"
    if items:
        state["objective_type"] = items[0].kind


def offer(state, day, t, aid, revision):
    pending(state, day, "link", [t], source=[aid, revision])
    buttons.add(
        state,
        ("Achieved", "objective done"),
        ("Progress only", "objective progress"),
        ("Unrelated", "objective reject"),
        ("Ask later", "objective later"),
        ("Stop suggesting", "objective stop"),
    )


def analyse(c, cfg, day, state):
    ids = state.get("ids", [])
    if not ids:
        return ""
    rows = [a for a in observations(c, day - DAY, day) if a["id"] in ids]
    state["analysed"] = len(rows)
    choices = []
    lines = []
    for a in rows:
        for t in targets(c, cfg, a["day"]):
            if t.kind == "commitment" and (
                t.muted
                or t.first
                and t.first > a["day"]
                or t.due
                and t.due > week(cfg, day) + 6 * DAY
            ):
                continue
            reading = calculate(c, cfg, t, a["day"])
            reached, label = reading.reached, reading.label
            n = reading.contributions.get(a["id"])
            if t.rule and (
                a["id"] <= t.rule["activity_floor"]
                or a["day"] < t.rule["first_day"]
                or t.rule["last_day"]
                and a["day"] > t.rule["last_day"]
                or t.rule["exclude_leave"]
                and holidays.active(c, a["day"])["away"]
            ):
                continue
            relation = next(
                (v for v in state.get("relationships", []) if v[0] == t.stamp), None
            )
            if (
                not n
                and not relation
                and not (
                    (
                        state.get("dispatcher") != "tools"
                        or state.get("execution") == "recorded locally"
                    )
                    and relevant(a, t)
                )
            ):
                continue
            # A zero contribution marks preparation for this target and source
            # revision. NULL is reserved for unmeasured links, including blockers.
            if relation and relation[1] == "obstacle":
                n = None
            elif relation and relation[1] == "support":
                n = 0
            elif (
                not n
                and relation
                and relation[1] == "possible_completion"
                and not relation[2]
            ):
                continue
            kind = (
                "measured"
                if n
                else "friction"
                if a["kind"] == "friction" or relation and relation[1] == "obstacle"
                else "possible"
            )
            if c.execute(
                """SELECT 1 FROM objective_links WHERE target=%s AND rule_version=%s AND
             activity_id=%s AND (decision IN ('reject','undo') OR source_revision=%s)""",
                (t.key, t.version, a["id"], a["rev"]),
            ).fetchone():
                state["suppressed"] = True
                continue
            c.execute(
                """INSERT INTO objective_links(user_id,target,target_revision,rule_version,activity_id,source_revision,day,contribution,classification)
            VALUES(aurora_uid(),%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
                (*t.stamp, a["id"], a["rev"], a["day"], n, kind),
            )
            state["matches"] = state.get("matches", 0) + 1
            if n == 0:
                continue
            if n:
                state["measured"] = state.get("measured", 0) + 1
                if (
                    not reached
                    and not reading.week_met
                    and t.rule["threshold"] - reading.total == 1
                    and t.rule["measure"] in ("frequency", "consecutive", "qualifying")
                ):
                    label += (
                        " · One more session this week will meet your weekly target."
                    )
                if t.rule["measure"] in ("minutes", "cumulative"):
                    hours, minutes = divmod(reading.total, 60)
                    elapsed = (f"{hours}h " if hours else "") + f"{minutes}m"
                    when = "this week" if t.rule["measure"] == "minutes" else "in total"
                    label = f"{elapsed} {when}"
                    if reading.estimated:
                        label += f", including {reading.estimated} estimated minutes"
                    label += (
                        f". You’ve reached your {t.rule['threshold']}-minute target."
                        if reached
                        else f". {t.rule['threshold'] - reading.total} minutes to go."
                    )
                lines.append(t.title[:50] + " · " + label)
            if not n and relation and kind == "possible" and relation[1] == "progress":
                c.execute(
                    "UPDATE objective_links SET decision='progress' WHERE target=%s AND activity_id=%s AND rule_version=%s AND source_revision=%s AND target_revision=%s AND classification='possible' AND decision IS NULL",
                    (t.key, a["id"], t.version, a["rev"], t.rev),
                )
                continue
            if (
                kind == "friction"
                or (t.rule and t.rule["measure"] == "baseline")
                or (
                    t.rule
                    and (
                        t.rule["measure"] in ("never", "later")
                        or t.rule["threshold"]
                        and (not reached or not n)
                    )
                )
            ):
                continue
            if (
                n
                and reached
                and reading.automatic_safe
                and t.rule["automatic"]
                and t.kind in ("weekly", "goal")
                and a["day"] == day
            ):
                lines[-1] += " · " + complete(c, cfg, day, t, state)
                state["objective_event"] = "automatic completion"
                continue
            if c.execute(
                "SELECT 1 FROM objective_links WHERE target=%s AND decision='stop'",
                (t.key,),
            ).fetchone():
                state["suppressed"] = True
                continue
            if (
                a["day"] == day
                or t.kind != "daily"
                and week(cfg, a["day"]) == week(cfg, day)
            ):
                choices.append((t, a))
    if (
        memory.mode(c, cfg, day) == "quiet"
        or holidays.active(c, day)["full_mode"]
        or state.get("placing")
    ):
        return ""
    if any(
        a["perceived_value"] == "protected" or a["opportunity"] == "PROTECT"
        for a in rows
    ):
        return ""
    if choices and not any(
        state.get(k)
        for k in (
            "objective_pending",
            "idea_offer",
            "category_ref",
            "day_offer",
            "progress_offer",
            "write_offer",
        )
    ):
        t, a = min(
            choices,
            key=lambda pair: ("daily", "weekly", "commitment", "board", "goal").index(
                pair[0].kind
            ),
        )
        offer(state, day, t, a["id"], a["rev"])
        label = t.kind + " outcome" if t.kind in ("weekly", "daily") else t.kind
        lines = ([line for line in lines if line.startswith(t.title[:50])] or lines)[
            -1:
        ] + [f"Does that complete your {label} ‘{t.title}’?"]
    else:
        lines = lines[:2]
    return "\n".join(dict.fromkeys(lines))


def resolve(items, phrase):
    if number := re.fullmatch(
        r"(goal|commitment|weekly)[: ]+#?([1-9]\d{0,17})", phrase.casefold()
    ):
        return [t for t in items if t.key == f"{number[1]}:{number[2]}"]
    words = phrase.lower().strip(" .!").split()
    matches = [t for t in items if t.title.lower() == " ".join(words)]
    if matches:
        return matches
    tokens = set(words) - {"the", "one", "that", "i", "meant", "a", "my", "outcome"}
    return [
        t
        for t in items
        if tokens
        and tokens <= set(re.findall(r"\w+", t.title.casefold()) + [t.adviser, t.kind])
    ]


def select_target(c, cfg, day, state, phrase="", items=None):
    if items is None:
        items = targets(c, cfg, day, backlog=True)
    found = resolve(items, phrase)
    if not found and phrase:
        # Local retrieval only. Fuzzy hits always need an explicit owner choice.
        terms = set(re.findall(r"[a-z]{4,}", phrase.casefold()))
        scores = [
            (len(terms.intersection(re.findall(r"[a-z]{4,}", t.title.casefold()))), t)
            for t in items
        ]
        found = [t for n, t in sorted(scores, key=lambda x: -x[0]) if n]
    items = (found or items)[:6]
    if not items:
        return "No current outcomes to close. Check /commitments or /goals."
    pending(state, day, "complete", items)
    lines = ["Which result did you achieve? Choose to confirm."]
    for i, t in enumerate(items, 1):
        when = f" · {t.due}" if t.due else ""
        lines.append(f"{i}. {t.kind}{when} · {t.title[:120]}")
        buttons.add(state, (f"{i} · Completed", "objective choose " + str(i)))
    buttons.add(state, ("Cancel", "objective cancel"))
    return "\n".join(lines)


def dispatch_choice(c, cfg, day, state, old, text, call):
    """Tools can narrow a choice or prepare a preview, never approve a write."""
    name = call["command"]
    q = old.get("objective_pending", {})
    if name == "objective_reply":
        choice = call["choice"]
        if not q:
            return STALE
        if choice == "cancel":
            return decide(c, cfg, day, old, state, "cancel")
        if q["action"] == "link":
            return decide(c, cfg, day, old, state, "reoffer", patch={"choice": choice})
        if choice == "progress" and q["action"] == "complete":
            return (
                decide(c, cfg, day, old, state, "cancel")
                + " Left outstanding. Log the activity to record progress."
            )
        if q["action"] != "complete" or choice != "done":
            return "Use the original buttons to confirm one choice."
        call = {"ordinal": None, "kind": "any"}
        name = "focus_objective"
    if name == "focus_objective":
        items = targets(c, cfg, day, backlog=True)
        ordinal = call["ordinal"]
        stamps = old.get("objective_display") or q.get("choices", [])
        if ordinal is not None:
            if not 1 <= ordinal <= len(stamps):
                return STALE
            items = [t for t in items if t.stamp == stamps[ordinal - 1]]
        elif call["kind"] == "any":
            items = [t for t in items if t.stamp in stamps]
        if call["kind"] != "any":
            items = [t for t in items if t.kind == call["kind"]]
        if not items:
            return STALE
        if (
            q.get("action") in ("complete", "link")
            and decide(c, cfg, day, old, state, "cancel") == STALE
        ):
            return STALE
        return select_target(c, cfg, day, state, items=items)
    if name == "refine_objective":
        if not q.get("draft") or q["action"] not in ("define", "approve"):
            return "Reply directly to the measurement question or check /measures."
        field, value = call["field"], call["value"]
        if field in ("periods", "threshold"):
            if not re.fullmatch(r"[1-9]\d{0,5}", value):
                return "Please give a positive whole number."
            value = int(value)
        try:
            Proposal.model_validate(q["draft"] | {field: value})
        except ValueError:
            return "Please check that measurement choice."
        return decide(c, cfg, day, old, state, "edit", patch={field: value})
    if name == "estimate_policy":
        if call["quote"] not in text:
            return "Which time goal should I change?"
        return set_policy(c, cfg, day, state, call["quote"], call["estimate"])
    if name == "complete_objective":
        phrase = call["quote"]
        if phrase and phrase not in text:
            phrase = ""
        if (
            q.get("action") == "complete"
            and decide(c, cfg, day, old, state, "cancel") == STALE
        ):
            return STALE
        if phrase.isdecimal():
            return select_target(c, cfg, day, state)
        return select_target(c, cfg, day, state, phrase)
    p = Proposal.model_validate(call["proposal"])
    if (
        q.get("draft")
        and q.get("action") in ("define", "approve")
        and p.scope == "existing"
        and not p.quote
    ):
        original = q["draft"]
        changes = {
            k: v
            for k, v in p.model_dump().items()
            if v is not None and original.get(k) is None
        }
        if p.measure != "unclear" and original["measure"] == "unclear":
            changes["measure"] = p.measure
        if p.evidence != "owner" and original["evidence"] == "owner":
            changes["evidence"] = p.evidence
        if not changes:
            return "Please reply to the original preview with the one change you want."
        return decide(c, cfg, day, old, state, "edit", patch=changes)
    if p.quote not in text:
        return "Please give the exact wording of the outcome."
    if q.get("action") == "define" and not p.quote and p.scope == "existing":
        return decide(c, cfg, day, old, state, "definition", patch=p.model_dump())
    return preview(c, cfg, day, state, p, old)


def preview(c, cfg, day, state, p, old):
    from . import portfolio

    title = p.quote.strip()
    if p.scope == "existing" and not title and old.get("objective_pending"):
        title = "selected"
    if not title.isprintable() or not 1 <= len(title) <= 180:
        return "Which outcome should I track?"
    selected = []
    if p.scope == "existing":
        items = targets(c, cfg, day)
        selected = resolve(items, title) if p.quote else []
        if not selected and not p.quote:
            selected = [
                t
                for t in items
                if t.stamp in old.get("objective_pending", {}).get("choices", [])
            ]
        if len(selected) != 1:
            return "Please name one current objective from /outcomes."
        title = selected[0].title
        if selected[0].kind == "commitment":
            return "This is a promise. Review its deadline in /commitments."
        if selected[0].kind == "board":
            return "Use /board to revise that agreed result."
    try:
        first = date.fromisoformat(p.start) if p.start else day
        end = date.fromisoformat(p.end) if p.end else None
    except ValueError:
        return "Which local date should I use?"
    if first < day or first.year > day.year + 10 or (end and end < first):
        return "Choose a start today or later and an end on or after it."
    if p.scope == "daily":
        end = first
    if p.scope == "weekly":
        end = week(cfg, first) + 6 * DAY
    if selected and selected[0].kind in ("daily", "weekly"):
        end = selected[0].first + (
            6 * DAY if selected[0].kind == "weekly" else timedelta()
        )
        if first > end:
            return "The start is outside that outcome's dates."
    measured = p.measure in (
        "frequency",
        "count",
        "minutes",
        "cumulative",
        "consecutive",
        "qualifying",
    )
    multi = p.measure in ("consecutive", "qualifying")
    if (
        p.measure == "unclear"
        or measured
        and (not p.threshold or p.evidence == "owner" or multi != bool(p.periods))
    ):
        missing = (
            "series"
            if p.periods and not multi
            else "threshold"
            if measured and not p.threshold
            else "periods"
            if multi and not p.periods
            else "measure"
        )
        pending(state, day, "define", selected, draft=p.model_dump(), missing=missing)
        if missing == "series":
            buttons.add(
                state,
                ("Consecutive", "objective consecutive"),
                ("Any qualifying weeks", "objective qualifying"),
                ("Cancel", "objective cancel"),
            )
            return f"Should those {p.periods} weeks be consecutive for ‘{title}’?"
        buttons.add(
            state, ("I'll decide", "objective owner"), ("Cancel", "objective cancel")
        )
        if missing == "threshold":
            return f"What target should I use for ‘{title}’?"
        if missing == "periods":
            return "How many weeks should I track?"
        return f"How should I measure ‘{title}’ — sessions, minutes or your assessment?"
    if measured and (
        not 1 <= p.threshold <= 525600 or multi and not 1 <= p.periods <= 520
    ):
        return "Please check the target and period."

    if p.measure == "baseline" and (
        not p.trial_id
        or not 0 < p.trial_id < 2**63
        or not c.execute(
            "SELECT 1 FROM experiments WHERE id=%s", (p.trial_id,)
        ).fetchone()
    ):
        return "Which recorded experiment provides the baseline? Check /experiments."
    parent = None
    if p.parent and p.scope in ("daily", "weekly"):
        candidates = resolve(targets(c, cfg, first), p.parent)
        if len(candidates) != 1 or candidates[0].kind not in (
            ("weekly", "goal", "board") if p.scope == "daily" else ("goal",)
        ):
            return "Which current goal or weekly outcome does this support?"
        parent = candidates[0]
    project = (
        portfolio.registered(c, p.project_name) if p.evidence == "project" else None
    )
    if p.evidence == "project" and not project:
        return "Which registered project should I measure?"
    automatic = (
        p.automatic
        and measured
        and p.measure not in ("frequency", "minutes")
        and p.scope in ("weekly", "goal")
    )
    data = p.model_dump() | {
        "estimate_policy": p.estimate_policy
        or (
            selected[0].rule["estimate_policy"]
            if selected and selected[0].rule
            else "include"
        ),
        "start": str(first),
        "end": str(end) if end else None,
        "automatic": automatic,
        "threshold": p.threshold if measured else None,
        "periods": p.periods if multi else None,
    }
    plan = planning.get(c, first) if p.scope == "daily" else None
    pending(
        state,
        day,
        "approve",
        selected,
        draft=data,
        parent=parent.stamp if parent else None,
        plan=plan and plan["revision"],
        project=[project["id"], project["revision"]] if project else None,
    )
    buttons.add(state, ("Agree", "objective approve"), ("Cancel", "objective cancel"))
    summary = f"{p.threshold} {'minutes' if p.measure in ('minutes', 'cumulative') else 'sessions'} of {p.project_name if project else p.evidence}"
    if p.measure in ("frequency", "minutes") or multi:
        summary += " per week"
    if multi:
        summary += f" for {p.periods} {p.measure} weeks"
    return (
        f"Agree {p.scope} · {title}?\n"
        + (summary if measured else p.measure + " · you decide completion")
        + (f" · experiment {p.trial_id}" if p.measure == "baseline" else "")
        + (" · supports " + parent.title if parent else "")
        + f" from {first}"
        + (f" through {end}" if end else "")
        + (
            " · "
            + {
                "exclude": "exclude estimated durations",
                "include": "include estimated durations, ask if needed to reach target",
                "automatic": "allow estimates to trigger automatic completion"
                if automatic
                else "include estimates, confirm completion",
            }[data["estimate_policy"]]
            if p.measure in ("minutes", "cumulative")
            else ""
        )
        + (" · exclude leave" if p.exclude_leave else "")
        + (" · complete automatically" if automatic else " · ask before completing")
        + " · new activity only."
    )


def install(c, cfg, day, q, items):
    from . import portfolio

    p = Proposal.model_validate(q["draft"])
    first = date.fromisoformat(p.start)
    project = portfolio.registered(c, p.project_name) if q["project"] else None
    if q["project"] and (
        not project or [project["id"], project["revision"]] != q["project"]
    ):
        return STALE
    parent = q.get("parent")
    if parent and parent not in [t.stamp for t in targets(c, cfg, first)]:
        return STALE
    if p.scope == "existing":
        t = items[0]
    elif p.scope == "goal":
        if c.execute(
            "SELECT 1 FROM knowledge WHERE kind='goal' AND lower(content)=lower(%s)",
            (p.quote,),
        ).fetchone():
            return "That goal already exists. Check /goals."
        ident = memory.store(c, "goal", p.quote, day)
        row = c.execute(
            "UPDATE knowledge SET adviser=%s,confidence='confirmed' WHERE id=%s RETURNING revision",
            (p.adviser, ident),
        ).fetchone()
        t = Target(f"goal:{ident}", str(row["revision"]), p.quote, p.adviser)
    elif p.scope == "weekly":
        row = c.execute(
            "INSERT INTO weekly_outcomes(user_id,week,title,adviser,parent_ref) VALUES(aurora_uid(),%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING id",
            (week(cfg, first), p.quote, p.adviser, parent and parent[0]),
        ).fetchone()
        if not row:
            return "Already recorded. Check /outcomes."
        t = Target(f"weekly:{row['id']}", "1", p.quote, p.adviser)
    else:
        plan = planning.get(c, first)
        if (plan and plan["revision"]) != q["plan"] or plan and not plan["accepted"]:
            return "Review the current draft in /plan first."
        values = plan["outcomes"] if plan else []
        if len(values) >= 3 or any(
            v["title"].lower() == p.quote.lower() for v in values
        ):
            return "Check /plan for duplicates or replace an existing priority."
        values.append(
            planning.outcome(
                p.quote,
                adviser=p.adviser,
                parent_ref=parent and parent[0],
                outcome_id=secrets.token_hex(12),
            )
        )
        planning.save(c, first, values, plan["constraint_note"] if plan else "", True)
        t = next(
            t
            for t in targets(c, cfg, first)
            if t.kind == "daily" and t.title == p.quote
        )
    c.execute(
        """INSERT INTO objective_rules(user_id,target,subject_revision,version,first_day,last_day,measure,evidence,project_id,threshold,periods,automatic,exclude_leave,trial_id,estimate_policy,activity_floor)
    SELECT aurora_uid(),%s,%s,coalesce(max(version),0)+1,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,(SELECT coalesce(max(id),0) FROM activities) FROM objective_rules WHERE target=%s""",
        (
            t.key,
            t.rev,
            first,
            p.end,
            p.measure,
            p.evidence,
            project and project["id"],
            p.threshold,
            p.periods,
            p.automatic,
            p.exclude_leave,
            p.trial_id if p.measure == "baseline" else None,
            p.estimate_policy or "exclude",
            t.key,
        ),
    )
    return f"Agreed · {t.title}. Review with {t.adviser} in /outcomes."


def answer(text, old):
    q = old.get("objective_pending")
    if not q:
        return
    s = text.casefold().strip(" .!")
    if s in ("cancel", "neither", "cancel that", "forget that request", "never mind"):
        return "cancel"
    if q["action"] == "define" and s in (
        "just keep this as a general goal for now",
        "i'll decide when i've achieved it",
        "do not ask again",
        "review later",
    ):
        return {"review later": "later", "do not ask again": "never"}.get(s, "owner")
    if old.get("meeting") and s in ("yes", "agree", "agreed", "confirm"):
        return "ambiguous"
    if q.get("missing") == "series" and s in ("consecutive", "yes", "qualifying"):
        return "qualifying" if s == "qualifying" else "consecutive"
    if q["action"] == "pick_evidence" and re.fullmatch("[1-6]", s):
        return "inspect " + s
    if q["action"] == "evidence" and s in ("strength", "run", "other"):
        return s
    if q["action"] == "policy" and s in ("agree", "yes", "confirm"):
        return "policy"
    if q["action"] == "approve" and s in ("agree", "yes", "agreed", "confirm"):
        return "approve"
    if q.get("suggested") and s in ("yes", "confirm"):
        return q["suggested"]
    if q["action"] in ("link", "complete"):
        if q["action"] == "complete" and s == "both of those":
            return "both"
        if q["action"] == "complete" and s in (
            "just progress",
            "progress only",
            "only partly",
        ):
            return "partial"
        if s in ("yes, completed", "completed", "achieved", "yes", "that one"):
            return "done"
        if q["action"] == "link":
            return {
                "not yet": "progress",
                "just progress": "progress",
                "only partly": "progress",
                "progress only": "progress",
                "unrelated": "reject",
                "not related": "reject",
                "ask later": "later",
                "leave it until tomorrow": "later",
                "stop suggesting": "stop",
            }.get(s)
        if m := re.fullmatch(r"(?:number )?(one|two|three|[1-9]|10)", s):
            return "focus " + str({"one": 1, "two": 2, "three": 3}.get(m[1], m[1]))
        if s in (
            "the family one",
            "i meant the weekly outcome",
            "actually that was the commitment",
            "actually that was the commitment, not the goal",
        ) or s in q.get("labels", []):
            return "focus " + s


def recent_evidence(c, day, state):
    rows = c.execute(
        """SELECT id, xmin::text rev, day, title, effort_kind FROM activities
        WHERE NOT cancelled AND NOT ongoing_effort AND kind IN ('activity','achievement')
        AND status='CONFIRMED' AND source_type IN ('text','voice') AND day<=%s
        ORDER BY day DESC,id DESC LIMIT 6""",
        (day,),
    ).fetchall()
    if not rows:
        return "No completed personal activities to assess yet. Use /evidence ID after logging one."
    pending(
        state, day, "pick_evidence", [], sources=[[r["id"], r["rev"]] for r in rows]
    )
    lines = ["Which activity should I check? For another entry use /evidence ID."]
    for i, row in enumerate(rows, 1):
        lines.append(
            f"{i}. {row['day']} · {row['title'][:80]} · {row['effort_kind'] or 'unclassified'}"
        )
        buttons.add(state, (f"Check {i}", f"objective inspect {i}"))
    return "\n".join(lines)


def evidence(c, day, state, aid, revision=None):
    row = c.execute(
        """SELECT title,xmin::text rev,effort_kind,effort_source FROM activities WHERE id=%s AND NOT cancelled AND NOT ongoing_effort AND kind IN ('activity','achievement') AND status='CONFIRMED' AND source_type IN ('text','voice')""",
        (aid,),
    ).fetchone()
    if revision is not None and (not row or row["rev"] != revision):
        return "That activity has changed. Reopen /evidence."
    if not row:
        return "Choose one completed personal activity from /today."
    pending(state, day, "evidence", [], source=[aid, row["rev"]])
    buttons.add(
        state,
        ("Strength", "objective strength"),
        ("Run", "objective run"),
        ("Other", "objective other"),
        ("Cancel", "objective cancel"),
    )
    return f"{row['title'][:100]} · {row['effort_kind'] or 'unclassified'} ({row['effort_source'] or 'legacy'}). What did you personally complete?"


def set_policy(c, cfg, day, state, quote, policy):
    items = [
        t
        for t in targets(c, cfg, day)
        if t.rule and t.rule["measure"] in ("minutes", "cumulative")
    ]
    if quote:
        items = resolve(items, quote)
    if len(items) != 1:
        return "Which time target should I change? Check /measures."
    t = items[0]
    r = t.rule
    if policy == "automatic" and not r["automatic"]:
        return "This measure needs your confirmation. You can include estimates without automatic completion."
    pending(state, day, "policy", items, policy=policy)
    buttons.add(state, ("Agree", "objective policy"), ("Cancel", "objective cancel"))
    return (
        f"{t.title} · {r['threshold']} minutes · estimates {r['estimate_policy']} → {policy}. Recalculate from {r['first_day']} without closing it now? "
        + (
            "Estimated minutes can trigger automatic completion."
            if policy == "automatic"
            else "If estimates make the difference, I’ll ask first."
        )
    )


def revise_policy(c, t, policy):
    # Keep the original floor and all exclusions on a policy-only change.
    c.execute(
        """INSERT INTO objective_rules(user_id,target,subject_revision,version,first_day,last_day,measure,evidence,project_id,threshold,periods,automatic,exclude_leave,trial_id,activity_floor,estimate_policy)
        SELECT user_id,target,subject_revision,version+1,first_day,last_day,measure,evidence,project_id,threshold,periods,automatic,exclude_leave,trial_id,activity_floor,%s FROM objective_rules WHERE target=%s AND version=%s""",
        (policy, t.key, t.version),
    )
    c.execute(
        """INSERT INTO objective_links SELECT user_id,target,target_revision,rule_version+1,activity_id,source_revision,day,contribution,classification,decision,decided_at FROM objective_links WHERE target=%s AND rule_version=%s AND decision IN ('stop','reject','undo')""",
        (t.key, t.version),
    )
    return f"Agreed · {t.title}. Estimates {policy}. Review recalculated progress in /outcomes."


def decide(c, cfg, day, old, state, action, *, patch=None):
    from . import authorisation

    q = old.get("objective_pending")
    if action == "ambiguous":
        return "Use the specific Board button to confirm one decision."
    c.execute("SELECT pg_advisory_xact_lock(817361)")
    if not q or q["day"] != str(day) or day != authorisation.today(cfg):
        return STALE
    row = c.execute(
        """UPDATE conversation_turns SET subject=subject-'objective_pending'-'ui'-'keyboard'
       WHERE subject->'objective_pending'=%s AND occurred BETWEEN %s::timestamptz-interval '2 hours' AND %s
       AND cardinality(sent_ids)>0 RETURNING ref""",
        (Jsonb(q), authorisation.now(), authorisation.now()),
    ).fetchone()
    if not row:
        return STALE
    state["objective_event"] = "continuation"
    state["continued_objective"] = q["action"]
    if q["action"] == "complete":
        state["completion_reply"] = True
    if q["choices"]:
        state["objective_type"] = q["choices"][0][0].split(":")[0]
    if q["action"] == "pick_evidence" and re.fullmatch("inspect [1-6]", action):
        index = int(action[-1]) - 1
        if index >= len(q["sources"]):
            return STALE
        return evidence(c, day, state, *q["sources"][index])
    if action == "weekly" and q["action"] == "weekly":
        return transition(c, cfg, day, q["weekly"])
    if action == "unlink" and q["action"] == "unlink":
        changed = c.execute(
            """UPDATE objective_links SET decision='undo',decided_at=now() WHERE target=%s AND activity_id=%s AND source_revision=%s AND rule_version=%s AND decision IN ('done','progress','later') RETURNING target""",
            q["link"],
        ).fetchone()
        return (
            "Association removed. Confirmed outcomes are unchanged."
            if changed
            else STALE
        )
    if action == "both" and q["action"] == "complete" and len(q["choices"]) == 2:
        choices = [t for t in targets(c, cfg, day) if t.stamp in q["choices"]]
        if len(choices) != 2 or any(t.kind in ("daily", "board") for t in choices):
            return "Please confirm each dated plan result separately."
        pending(state, day, "complete", choices)
        buttons.add(
            state, ("Confirm both", "objective all"), ("Cancel", "objective cancel")
        )
        return "Complete both? " + " and ".join(t.title for t in choices)
    if action == "partial" and q["action"] == "complete":
        return "Left outstanding. Log the activity to count it towards progress."
    if action == "cancel":
        return "Cancelled. No change."
    available = targets(c, cfg, day, backlog=True)
    items = [t for stamp in q["choices"] for t in available if stamp == t.stamp]
    if len(items) != len(q["choices"]):
        return STALE
    if action == "reoffer" and q["action"] == "link":
        choice = patch["choice"]
        label = {
            "progress": "Record progress only",
            "later": "Review later",
            "reject": "Reject this association",
            "done": "Confirm completion",
        }[choice]
        pending(state, day, "link", items, source=q["source"], suggested=choice)
        buttons.add(
            state, (label, "objective " + choice), ("Cancel", "objective cancel")
        )
        return f"{label} for ‘{items[0].title}’?"
    if action == "definition" and q["action"] == "define":
        return preview(c, cfg, day, state, Proposal.model_validate(patch), old)
    if q["action"] == "policy" and action == "policy":
        return revise_policy(c, items[0], q["policy"])
    if q["action"] == "evidence" and action in ("strength", "run", "other"):
        from . import activities, parsing

        row = c.execute(
            "SELECT * FROM activities WHERE id=%s AND xmin::text=%s AND NOT cancelled FOR UPDATE",
            q["source"],
        ).fetchone()
        if not row:
            return STALE
        activities.change(
            c,
            parsing.Activity.model_validate(row),
            "effort",
            effort_kind=action,
            effort_source="owner",
        )
        return f"Recorded your assessment · {action}. Check /outcomes or /undo."
    if q["action"] in ("define", "approve") and q.get("draft"):
        if action in ("consecutive", "qualifying") and q.get("missing") == "series":
            patch = {"measure": action}
        if patch:
            draft = Proposal.model_validate(q["draft"] | patch)
            return preview(c, cfg, day, state, draft, old)
    if q["action"] == "define" and action in ("owner", "later", "never"):
        if q.get("draft"):
            p = Proposal.model_validate(q["draft"])
        elif items:
            p = Proposal(
                scope="existing",
                quote=items[0].title,
                adviser=items[0].adviser,
                measure="owner",
                evidence="owner",
                threshold=None,
                periods=None,
                start=None,
                end=None,
                project_name=None,
                trial_id=None,
                parent=None,
                automatic=False,
                exclude_leave=False,
            )
        else:
            return STALE
        return preview(
            c,
            cfg,
            day,
            state,
            p.model_copy(
                update={"measure": action, "evidence": "owner", "automatic": False}
            ),
            old,
        )
    if action == "approve" and q["action"] == "approve":
        receipt = install(c, cfg, day, q, items)
        if receipt.startswith("Agreed"):
            state["objective_event"] = "measure agreed"
        return receipt
    if q["action"] == "complete" and action == "all" and len(items) == 2:
        state["objective_event"] = "completed"
        return "\n".join(complete(c, cfg, day, t, state) for t in items)
    if q["action"] == "complete":
        key, _, value = action.partition(" ")
        if value.isdecimal() and 0 < len(value) <= 2:
            i = int(value) - 1
            items = items[i : i + 1]
        if key == "focus":
            if value.startswith("actually that was the commitment"):
                return select_target(
                    c,
                    cfg,
                    day,
                    state,
                    items=[t for t in available if t.kind == "commitment"],
                )
            if value == "i meant the weekly outcome":
                value = "weekly"
            return select_target(c, cfg, day, state, value, items)
        if len(items) != 1:
            return select_target(c, cfg, day, state, items=items)
        if key not in ("choose", "done"):
            return STALE
    elif q["action"] == "link" and action in (
        "done",
        "progress",
        "reject",
        "later",
        "stop",
    ):
        t = items[0]
        if action == "done" and t.rule and t.rule["threshold"]:
            current = calculate(c, cfg, t, day)
            if not current.reached or q["source"][0] not in current.contributions:
                return "Evidence changed. Still outstanding · " + current.label
        if not c.execute(
            """UPDATE objective_links l SET decision=%s,decided_at=now() FROM activities a
            WHERE target=%s AND target_revision=%s AND rule_version=%s AND activity_id=%s AND source_revision=%s
            AND l.classification<>'friction' AND l.contribution IS DISTINCT FROM 0 AND a.id=l.activity_id AND a.xmin::text=l.source_revision AND NOT a.cancelled AND (decision IS NULL OR decision='later') RETURNING l.target""",
            (action, *items[0].stamp, *q["source"]),
        ).fetchone():
            return STALE
        state["objective_event"] = action
        if action != "done":
            return {
                "progress": "Progress recorded. Still outstanding.",
                "reject": "Association rejected.",
                "later": "Left for review in /outcomes.",
                "stop": "Suggestions stopped for this objective.",
            }[action]
    else:
        return STALE
    state["objective_event"] = "completed"
    return complete(c, cfg, day, items[0], state)


def unlink(c, day, state):
    row = c.execute("""SELECT target,activity_id,source_revision,rule_version FROM objective_links
      WHERE classification<>'friction' AND decision IN ('done','progress','later') ORDER BY decided_at DESC NULLS LAST LIMIT 1""").fetchone()
    if not row:
        return "No confirmed association to remove."
    pending(state, day, "unlink", [], link=list(row.values()))
    buttons.add(
        state, ("Remove link", "objective unlink"), ("Cancel", "objective cancel")
    )
    return f"Remove the association between #{row['activity_id']} and {row['target']}? Completion decisions will be preserved."


def ask_measure(c, cfg, day, state, ident=None, allowed=None):
    if memory.mode(c, cfg, day) == "quiet" or holidays.active(c, day)["full_mode"]:
        return ""
    for t in targets(c, cfg, day):
        if (
            t.kind != "goal"
            or ident
            and t.key != f"goal:{ident}"
            or allowed is not None
            and t.adviser not in allowed
        ):
            continue
        if t.rule and (
            t.rule["measure"] != "later" or t.rule["first_day"] + 7 * DAY > day
        ):
            continue
        if c.execute(
            "SELECT 1 FROM conversation_turns WHERE subject->>'measure_asked'=%s AND occurred>now()-interval '7 days'",
            (t.key,),
        ).fetchone():
            continue
        state["measure_asked"] = t.key
        pending(state, day, "define", [t])
        buttons.add(
            state,
            ("I’ll decide", "objective owner"),
            ("Review later", "objective later"),
            ("Don't ask again", "objective never"),
        )
        options = {
            "fitness": "sessions, duration or your own assessment",
            "engineering": "project minutes or a confirmed milestone",
        }.get(t.adviser, "a milestone or your own assessment")
        return f"\n{t.adviser.title()} · How should we measure ‘{t.title}’ — {options}?"
    return ""


def private_activity(c, cfg, out, ref, state, *, fallback=False):
    """Only isolated, locally parseable elapsed personal observations."""
    from . import parsing, semantic, semantic_dispatch, timing

    text = out.message
    if (
        not fallback
        and not semantic.KIN.search(text)
        or semantic.restricted(semantic.KIN.sub("", text))
        or not re.match(r"(?i)^(?:i )?spent ", text)
        or timing.not_done(text.lower())
        or re.search(
            r'["“”;:\n]|\b(?:said|if|would|not|never|will)\b', text, re.IGNORECASE
        )
    ):
        return
    try:
        rows = parsing.parse(text, out.occurred, cfg)
    except (ValueError, OverflowError):
        return
    if (
        len(rows) != 1
        or not rows[0].minutes
        or rows[0].status != "CONFIRMED"
        or rows[0].kind != "activity"
    ):
        return
    state.update(execution="recorded locally", receipt="verified")
    return semantic_dispatch.save(c, cfg, ref, out.source, rows, state, private=True)


def weekly_suggestion(c, cfg, day, state, allowed):
    """Offer one linked result, never create it until a delivered approval."""
    if memory.mode(c, cfg, day) == "quiet" or holidays.active(c, day)["away"]:
        return ""
    next_week = week(cfg, day) + 7 * DAY
    for t in targets(c, cfg, day):
        r = t.rule
        if (
            t.kind != "goal"
            or t.adviser not in allowed
            or not r
            or r["measure"] not in ("consecutive", "qualifying", "frequency", "minutes")
        ):
            continue
        if (
            r["first_day"] > next_week
            or r["last_day"]
            and r["last_day"] < next_week + 6 * DAY
        ):
            continue
        if r["evidence"] not in ("strength", "run") or r["measure"] == "minutes":
            continue
        if r["periods"] and calculate(c, cfg, t, day).reached:
            continue
        if c.execute(
            "SELECT 1 FROM weekly_outcomes WHERE week=%s AND parent_ref=%s",
            (next_week, t.key),
        ).fetchone():
            continue
        title = f"{r['threshold']} {r['evidence']} sessions"
        p = Proposal(
            scope="weekly",
            quote=title,
            adviser=t.adviser,
            measure="count",
            evidence=r["evidence"],
            threshold=r["threshold"],
            periods=None,
            start=str(next_week),
            end=None,
            project_name=None,
            trial_id=None,
            parent=t.title,
            automatic=False,
            exclude_leave=r["exclude_leave"],
        )
        return preview(c, cfg, day, state, p, {})
    return ""


def weekly_change(c, cfg, day, state, text):
    match = re.fullmatch(r"/outcomes (reopen|defer|drop) (\d{1,18})", text)
    if not match:
        return
    row = c.execute(
        "SELECT * FROM weekly_outcomes WHERE id=%s AND week=%s",
        (int(match[2]), week(cfg, day)),
    ).fetchone()
    if not row or (match[1] == "reopen") == (row["status"] == "open"):
        return STALE
    pending(state, day, "weekly", [], weekly=[row["id"], row["revision"], match[1]])
    buttons.add(state, ("Confirm", "objective weekly"), ("Cancel", "objective cancel"))
    return (
        f"{match[1].title()} ‘{row['title']}’"
        + (" until next week" if match[1] == "defer" else "")
        + "? Revisit its measure after reopening."
    )


def transition(c, cfg, day, change):
    ident, revision, action = change
    row = c.execute(
        "SELECT * FROM weekly_outcomes WHERE id=%s AND revision=%s AND week=%s FOR UPDATE",
        (ident, revision, week(cfg, day)),
    ).fetchone()
    if not row:
        return STALE
    if (
        action == "defer"
        and not c.execute(
            """INSERT INTO weekly_outcomes(user_id,week,title,adviser,parent_ref) VALUES(aurora_uid(),%s,%s,%s,%s)
        ON CONFLICT DO NOTHING RETURNING id""",
            (row["week"] + 7 * DAY, row["title"], row["adviser"], row["parent_ref"]),
        ).fetchone()
    ):
        return "Already on next week's list. No change."
    status = {"reopen": "open", "drop": "dropped", "defer": "deferred"}[action]
    c.execute(
        "UPDATE weekly_outcomes SET status=%s,revision=revision+1,history=history||%s WHERE id=%s",
        (status, Jsonb([[str(day), status]]), ident),
    )
    return f"Weekly outcome · {status}. Check /outcomes."


def report(c):
    """Retained turn counts. Selection spend includes combined log calls."""
    return c.execute("""WITH t AS (
       SELECT ref,subject,subject->>'objective_event' AS event FROM conversation_turns
       WHERE occurred>=now()-interval '7 days' AND (subject ? 'analysed' OR subject ? 'objective_event'
       OR subject->'selected_tools' ?| array['objective_review','define_objective','complete_objective','objective_view','estimate_policy','refine_objective','focus_objective','objective_reply']))
       SELECT sum((subject->>'analysed')::int) analysed,sum((subject->>'matches')::int) matches,
       sum((subject->>'measured')::int) measured,count(*) FILTER(WHERE event='confirmation requested') offered,
       count(*) FILTER(WHERE event='progress') progress,count(*) FILTER(WHERE event='reject') rejected,
       count(*) FILTER(WHERE event='completed') completed,count(*) FILTER(WHERE event='automatic completion') automatic,
       count(*) FILTER(WHERE subject ? 'suppressed') suppressed,
       count(*) FILTER(WHERE event='local protected retrieval') local_reads,
       count(*) FILTER(WHERE event='assessment unavailable') failures,
       count(*) FILTER(WHERE subject ? 'continued_objective') continuations,
       round(100.0*count(*) FILTER(WHERE subject ? 'completion_reply' AND event='completed')/
             nullif(count(*) FILTER(WHERE subject ? 'completion_reply'),0),1) completion_reply_success_pct,
       (SELECT sum(coalesce(estimated_usd,reserved_usd)) FROM ai_usage u WHERE EXISTS(
           SELECT FROM t WHERE split_part(u.ref,'/',1) IN ('semantic:'||t.ref,'semantic:'||t.ref||':repair'))) selection_usd
       FROM t""").fetchone()


if __name__ == "__main__":
    from . import db
    from .config import Settings

    with (
        db.connect() as conn,
        db.transaction(conn, Settings.load(), readonly=True) as c,
    ):
        print(report(c))
