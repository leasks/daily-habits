"""Optional jobs-timer assessment. Uses bounded counts and pseudonymous references."""

import json
from datetime import timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import (
    ai,
    attention,
    buttons,
    capacity,
    db,
    holidays,
    intelligence,
    memory,
    objectives,
    proactive,
    reasoning,
)


class Advice(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    decision: Literal[
        "SILENT",
        "NEXT_BRIEFING",
        "ASK_QUESTION",
        "SUGGEST_ACTION",
        "PROPOSE_ADVISER_REVIEW",
    ]
    subject: str = Field(max_length=32)
    proposed_minutes: int | None

    @model_validator(mode="before")
    @classmethod
    def legacy(cls, data):
        if isinstance(data, dict) and "proposed_minutes" not in data:
            return data | {"proposed_minutes": None}
        return data


PROMPT = """As Chief of Staff decide if a discreet question would materially help now. Use only the available options. Prefer SILENT with none for weak evidence, or NEXT_BRIEFING if it can wait. Consider protected time, outstanding objectives and repeated friction. Missing records never establish free time. Use subject exactly as supplied. Weigh deadline proximity, remaining effort, prior dismissals and possible windows. Propose a realistic 5-90 minute session only for a measurable target, otherwise proposed_minutes null. Never infer availability or subjective completion. No commands or independent action."""


def allowed(c, cfg, now, delivery=False):
    return (
        cfg.cos_proactive_ai_enabled
        and cfg.proactive_daily_cap
        and cfg.input_usd_per_million
        and cfg.output_usd_per_million
        and attention.mode(c, cfg) == "proactive"
        and intelligence.mode(c, cfg) == "ai_first"
        and not memory.pref(c, "ai_pause")
        and not proactive.block(c, cfg, now, delivery)
    )


def extended(c, cfg, day):
    # Separate operator opt-in. No titles, names, profile facts, event text or time of day.
    result = {}
    for t in objectives.targets(c, cfg, day):
        if len(result) >= 8:
            break
        if (
            t.muted
            or t.kind == "board"
            or t.adviser == "work"
            or (t.adviser == "fitness" and memory.pref(c, "fitness_block"))
        ):
            continue
        rule = t.rule
        due = t.due or (rule and rule["last_day"])
        if (
            t.kind == "goal"
            and not c.execute(
                "SELECT 1 FROM knowledge WHERE id=%s AND shareable",
                (int(t.key.split(":")[1]),),
            ).fetchone()
        ):
            continue
        if t.kind == "commitment":
            # Reminder and attention own timed commitments. Never compete with them.
            aid = int(t.key.split(":")[1])
            if (
                not due
                or due > day + 2 * objectives.DAY
                or not c.execute(
                    """SELECT 1 FROM activities a JOIN commitments k ON k.activity_id=a.id
                WHERE a.id=%s AND NOT a.ai_excluded AND a.reminder_at IS NULL AND k.due_at IS NULL AND NOT k.waiting
                AND NOT EXISTS(SELECT FROM attention WHERE source=%s AND last_sent IS NOT NULL)
                AND NOT EXISTS(SELECT FROM scheduled_job_runs WHERE day=%s AND job LIKE %s)""",
                    (aid, f"promise:{aid}", day, f"remind-{aid}-%"),
                ).fetchone()
            ):
                continue
        facts = {
            "kind": t.kind,
            "family": t.adviser == "family",
            "days_to_deadline": (due - day).days if due else None,
        }
        signature = [t.stamp]
        description = "family outcome" if facts["family"] else t.kind + " priority"
        line = f"Your {description} is still open. Review it together?"
        if t.kind == "commitment":
            line = f"A commitment is still open, due {due:%a %d %b}. Review it now?"
        if rule and rule["threshold"]:
            if rule["first_day"] > day or rule["last_day"] and rule["last_day"] < day:
                continue
            evidence = rule["evidence"]
            if (
                evidence not in ("project", "strength", "run")
                or (evidence == "project" and not cfg.portfolio_attention)
                or (evidence in ("strength", "run") and memory.pref(c, "fitness_block"))
            ):
                continue
            reading = objectives.calculate(c, cfg, t, day)
            if (
                reading.reached
                or reading.week_met
                or c.execute(
                    "SELECT 1 FROM activities WHERE id=ANY(%s) AND ai_excluded",
                    (list(reading.contributions),),
                ).fetchone()
            ):
                continue
            target = rule["threshold"]
            left = target - reading.total
            unit = (
                "minutes"
                if rule["measure"] in ("minutes", "cumulative")
                else "sessions"
            )
            facts.update(
                measure=rule["measure"],
                evidence=evidence,
                total=reading.total,
                target=target,
                remaining=left,
                unit=unit,
                estimated_minutes=reading.estimated,
                periods=rule["periods"],
                met_periods=reading.completed_periods,
            )
            signature.extend(
                [
                    sorted(reading.contributions.items()),
                    objectives.week(cfg, day).isoformat(),
                ]
            )
            period = "" if rule["measure"] == "cumulative" else " this week"
            label = {"project": "project", "strength": "strength", "run": "running"}[
                evidence
            ]
            line = (
                f"You have {left} {unit} remaining towards your {label} target{period}."
            )
            if reading.estimated:
                line += " Includes estimated time."
            line += " Review tomorrow’s plan?"
        elif t.kind == "goal" and not due:
            continue
        key = "O" + reasoning.digest(t.key)[:12]
        result[key] = (facts, reasoning.digest(signature), line)
    return result


def options(c, cfg, day):
    result = {}
    if cfg.cos_proactive_aggregates:
        result.update(extended(c, cfg, day))
    elif cfg.cos_objective_context and not memory.pref(c, "fitness_block"):
        for t in objectives.targets(c, cfg, day):
            if not (
                t.kind == "goal"
                and t.rule
                and t.rule["measure"] == "frequency"
                and t.rule["evidence"] == "strength"
                and t.rule["threshold"]
                and t.rule["first_day"] <= day
                and (not t.rule["last_day"] or t.rule["last_day"] >= day)
            ):
                continue
            if not c.execute(
                "SELECT 1 FROM knowledge WHERE id=%s AND shareable",
                (int(t.key.split(":")[1]),),
            ).fetchone():
                continue
            reading = objectives.calculate(c, cfg, t, day)
            if (
                not reading.reached
                and reading.total
                and not c.execute(
                    "SELECT 1 FROM activities WHERE id=ANY(%s) AND ai_excluded",
                    (list(reading.contributions),),
                ).fetchone()
            ):
                target = t.rule["threshold"]
                result["strength"] = (
                    [reading.total, target],
                    reasoning.digest([t.stamp, sorted(reading.contributions)]),
                    f"You’ve recorded {reading.total} of {target} strength sessions. Would a short session fit tomorrow’s plan?",
                )
                break
    rows = c.execute(
        """SELECT a.id FROM activities a JOIN user_preferences p ON p.key=':friction.'||a.id
    WHERE a.day BETWEEN %s AND %s AND NOT a.cancelled AND NOT a.ai_excluded AND a.status='CONFIRMED' AND a.source_type IN ('text','voice')
    AND (p.value LIKE '%%leave interrupted%%' OR p.value LIKE '%%avoidable interruption%%') ORDER BY a.id LIMIT 20""",
        (day - 6 * objectives.DAY, day),
    ).fetchall()
    if len(rows) >= 2:
        result["interruptions"] = (
            len(rows),
            reasoning.digest(rows),
            "You’ve recorded several interruptions. Would it help to look for a common cause?",
        )
    if cfg.portfolio_attention and cfg.project_interruptions:
        rows = c.execute(
            """SELECT id,revision FROM ideas WHERE stage='captured' AND project_id IS NOT NULL ORDER BY id LIMIT 20"""
        ).fetchall()
        if len(rows) >= 2:
            result["ideas"] = (
                len(rows),
                reasoning.digest(rows),
                "Several project ideas are awaiting assessment. Would you like an Engineering review?",
            )
    return result


def snapshot(c, cfg, day):
    choices = options(c, cfg, day)
    for key in list(choices):
        if memory.pref(c, "checkin." + key) == choices[key][1] or memory.pref(
            c, "dismiss." + key
        ) == str(day):
            del choices[key]
    counts = c.execute(
        """SELECT count(*) FILTER(WHERE kind='activity' AND status='CONFIRMED' AND day=%s) activities,
    count(*) FILTER(WHERE kind='commitment' AND EXISTS(SELECT 1 FROM commitments k WHERE k.activity_id=a.id AND NOT done AND NOT muted AND due<=%s)) due
    FROM activities a WHERE NOT cancelled AND NOT ai_excluded AND source_type IN ('text','voice')""",
        (day, day),
    ).fetchone()
    counts["accepted_plan"] = bool(
        c.execute(
            "SELECT 1 FROM daily_plans WHERE day=%s AND accepted", (day,)
        ).fetchone()
    )
    if cfg.cos_proactive_aggregates:
        tomorrow = day + objectives.DAY
        window = not holidays.active(c, tomorrow)["away"] and capacity.suggestion(
            c, cfg, tomorrow
        ).startswith("Possible window")
        counts.update(
            coverage="partial; availability unknown",
            possible_hour_tomorrow=window,
            protected_periods_tomorrow=len(list(capacity.protected(c, tomorrow))),
            recent=c.execute(
                """SELECT count(*) FILTER(WHERE subject ? 'checkin') suggestions,
            count(*) FILTER(WHERE subject->>'checkin_feedback'='dismiss') dismissals FROM conversation_turns
            WHERE (occurred AT TIME ZONE %s)::date BETWEEN %s AND %s""",
                (cfg.timezone, day - 6 * objectives.DAY, day),
            ).fetchone(),
        )
        if cfg.portfolio_attention and cfg.project_interruptions:
            counts["blocked_projects"] = c.execute(
                "SELECT count(*) n FROM projects WHERE state='active' AND coalesce(blocker,'')<>''"
            ).fetchone()["n"]
    return choices, counts


def valid(c, cfg, now, state):
    day = now.astimezone(cfg.zone).date()
    if state.get("window") and (
        holidays.active(c, day + objectives.DAY)["away"]
        or not capacity.suggestion(c, cfg, day + objectives.DAY).startswith(
            "Possible window"
        )
    ):
        return False
    return bool(
        allowed(c, cfg, now, True)
        and options(c, cfg, now.astimezone(cfg.zone).date()).get(
            state["checkin"], (None, None)
        )[1]
        == state["identity"]
    )


async def assess(conn, cfg, now):
    from .activities import remember

    local = now.astimezone(cfg.zone)
    day = local.date()
    clock = local.strftime("%H:%M")
    if (
        not cfg.cos_proactive_ai_enabled
        or clock not in cfg.cos_proactive_ai_times.split(",")
    ):
        return
    # Negative slots cannot collide with the existing Unix interval scheduler.
    slot = -(day.toordinal() * 1440 + local.hour * 60 + local.minute)
    with db.transaction(conn, cfg) as c:
        c.execute("SELECT pg_advisory_xact_lock(817361)")
        if not c.execute(
            "INSERT INTO proactive_runs(user_id,slot,stamp,result) VALUES(aurora_uid(),%s,%s,'suppressed') ON CONFLICT DO NOTHING",
            (slot, now),
        ).rowcount:
            return
        if (
            c.execute(
                "SELECT count(*) n FROM proactive_runs WHERE slot<0 AND (stamp AT TIME ZONE %s)::date=%s AND result!='suppressed'",
                (cfg.timezone, day),
            ).fetchone()["n"]
            >= 2
        ):
            return
        if not allowed(c, cfg, now):
            return
        choices, counts = snapshot(c, cfg, day)
        if not choices:
            c.execute(
                "UPDATE proactive_runs SET result='silent-local' WHERE slot=%s", (slot,)
            )
            return
        c.execute("UPDATE proactive_runs SET result='attempt' WHERE slot=%s", (slot,))

    def current(c):
        return bool(allowed(c, cfg, now) and snapshot(c, cfg, day) == (choices, counts))

    data = counts | {"options": {k: v[0] for k, v in choices.items()}}
    outcome = "silent"
    ref = None
    try:
        answer = await ai.request(
            conn,
            cfg,
            f"proactive:checkin:{slot}",
            coach=PROMPT,
            text=json.dumps(data),
            contract=Advice,
            authorise=current,
        )
        decision, key = answer["decision"], answer["subject"]
    except ai.Deferred as exc:
        decision = "SILENT"
        outcome = "budget" if str(exc) == "budget" else "withheld"
    except Exception:
        decision = "SILENT"
        outcome = "unavailable"
    with db.transaction(conn, cfg) as c:
        c.execute("SELECT pg_advisory_xact_lock(817361)")
        c.execute(
            "UPDATE ai_usage SET result=NULL WHERE split_part(ref,'/',1)=%s",
            (f"proactive:checkin:{slot}",),
        )
        if decision != "SILENT":
            outcome = "suppressed"
            if key in choices and current(c):
                facts, identity, body = choices[key]
                minutes = answer.get("proposed_minutes")
                if (
                    isinstance(facts, dict)
                    and facts.get("measure")
                    and minutes
                    and 5 <= minutes <= 90
                ):
                    body = (
                        body.split(" Review tomorrow")[0]
                        + f" Consider a {minutes}-minute session? Review tomorrow’s plan?"
                    )
                if (
                    isinstance(facts, dict)
                    and facts.get("measure")
                    and counts.get("possible_hour_tomorrow")
                ):
                    body += " There may be an hour tomorrow. Calendar coverage is incomplete."
                remember(c, ":checkin." + key, identity)
                if decision == "NEXT_BRIEFING":
                    remember(c, ":checkin.brief", json.dumps([str(day), key, identity]))
                    outcome = "deferred"
                else:
                    ref = f"job:attention:checkin:{slot}"
                    state = {
                        "checkin": key,
                        "identity": identity,
                        "window": bool(
                            isinstance(facts, dict)
                            and facts.get("measure")
                            and counts.get("possible_hour_tomorrow")
                        ),
                        "discretionary": True,
                        "surface": [],
                    }
                    buttons.add(
                        state,
                        ("Useful", "checkin useful"),
                        ("Dismiss", "checkin dismiss"),
                        ("Review now", "checkin review"),
                    )
                    buttons.build(state)
                    c.execute(
                        "INSERT INTO scheduled_job_runs(user_id,job,day) VALUES(aurora_uid(),%s,%s)",
                        (ref, day),
                    )
                    state["checkin_day"] = str(day)
                    memory.record(c, ref, now, "", body, state)
                    db.queue(
                        c, body, now + timedelta(minutes=20), ref, state["keyboard"]
                    )
                    outcome = "queued"
        c.execute(
            "UPDATE proactive_runs SET result=%s,ref=%s WHERE slot=%s",
            (outcome, ref, slot),
        )


def deferred(c, cfg, day):
    value = memory.pref(c, "checkin.brief")
    if (
        value
        and cfg.cos_proactive_ai_enabled
        and not memory.pref(c, "ai_pause")
        and attention.mode(c, cfg) == "proactive"
        and intelligence.mode(c, cfg) == "ai_first"
    ):
        date, key, identity = json.loads(value)
        if (
            date == str(day)
            and (choice := options(c, cfg, day).get(key))
            and choice[1] == identity
        ):
            return "\n" + choice[2]
    return ""


def review(c, cfg, now, old, state):
    from . import friction, idea_review, planning

    day = now.astimezone(cfg.zone).date()
    key = old["checkin"]
    choice = options(c, cfg, day).get(key)
    if (
        not choice
        or old.get("checkin_day") != str(day)
        or choice[1] != old.get("identity")
        or not cfg.cos_proactive_ai_enabled
        or attention.mode(c, cfg) != "proactive"
        or memory.pref(c, "dismiss." + key) == str(day)
    ):
        return "That suggestion changed. Review /plan or /progress."
    state["checkin_feedback"] = "review"
    if key == "interruptions":
        return friction.report(c, day - 6 * objectives.DAY, day)
    if key == "ideas":
        ident = c.execute(
            "SELECT id FROM ideas WHERE stage='captured' AND project_id IS NOT NULL ORDER BY id LIMIT 1"
        ).fetchone()["id"]
        return (
            "Engineering review · check sharing for the first idea before asking for an assessment.\n"
            + idea_review.command(c, cfg, now, f"/ideashare {ident}", state)
        )
    if key == "strength" or choice[0].get("measure"):
        tomorrow = day + objectives.DAY
        return (
            capacity.suggestion(c, cfg, tomorrow)
            + " Employer calendar unknown.\n"
            + planning.show(c, cfg, now, tomorrow, state)
        )
    return objectives.review(c, cfg, day, state=state)
