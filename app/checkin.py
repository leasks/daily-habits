"""Optional jobs-timer assessment. Only anonymous counts leave the local process."""

import json
from datetime import timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict

from . import (
    ai,
    attention,
    buttons,
    db,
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
    subject: Literal["none", "strength", "interruptions", "ideas"]


PROMPT = """As Chief of Staff decide if a discreet question would materially help now. Use only the available options. Prefer SILENT with none for weak evidence, or NEXT_BRIEFING if it can wait. Consider protected time, outstanding objectives and repeated friction. Missing records never establish free time. No commands or independent action."""


def allowed(c, cfg, now, delivery=False):
    return (
        cfg.cos_proactive_ai_enabled
        and cfg.proactive_daily_cap
        and cfg.input_usd_per_million
        and cfg.output_usd_per_million
        and attention.mode(c, cfg) == "proactive"
        and intelligence.mode(c, cfg) == "ai_first"
        and not memory.pref(c, "privacy_hold")
        and not proactive.block(c, cfg, now, delivery)
    )


def options(c, cfg, day):
    result = {}
    if cfg.cos_objective_context and not memory.pref(c, "fitness_block"):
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
    return choices, counts


def valid(c, cfg, now, state):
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
                _, identity, body = choices[key]
                remember(c, ":checkin." + key, identity)
                if decision == "NEXT_BRIEFING":
                    remember(c, ":checkin.brief", json.dumps([str(day), key, identity]))
                    outcome = "deferred"
                else:
                    ref = f"job:attention:checkin:{slot}"
                    state = {
                        "checkin": key,
                        "identity": identity,
                        "discretionary": True,
                        "surface": [],
                    }
                    buttons.add(
                        state,
                        ("Useful", "checkin useful"),
                        ("Dismiss", "checkin dismiss"),
                    )
                    buttons.build(state)
                    c.execute(
                        "INSERT INTO scheduled_job_runs(user_id,job,day) VALUES(aurora_uid(),%s,%s)",
                        (ref, day),
                    )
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
