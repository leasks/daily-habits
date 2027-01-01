import re
from datetime import UTC, datetime, timedelta

from psycopg import sql
from psycopg.types.json import Jsonb

from . import (
    attention,
    buttons,
    capabilities,
    capacity,
    correspondence,
    dialogue,
    durations,
    insights,
    intelligence,
    journal,
    memory,
    menus,
    personal,
    planning,
    polling,
    reasoning,
    reconcile,
    sessions,
    signals,
    timing,
    workday,
)
from . import promises as deadlines
from .parsing import Activity, categories, duration, parse
from .review import bounds, describe, opportunities, weekly
from .version import version


def history(c, day, cfg):
    rows = c.execute(
        """SELECT * FROM activities WHERE NOT cancelled AND topic!='coaching' AND
        (day BETWEEN %s AND %s OR coalesce(end_at,estimate_end) >= %s) ORDER BY day,id""",
        (day - timedelta(days=55), day, bounds(day - timedelta(days=55), cfg.zone)),
    ).fetchall()
    return [Activity.model_validate(r) for r in rows]


def promises(c):
    return [
        Activity.model_validate(r)
        for r in c.execute("""SELECT a.* FROM commitments k JOIN activities a ON a.id=k.activity_id
        WHERE NOT done AND NOT cancelled ORDER BY due NULLS LAST,a.id LIMIT 30""")
    ]


def report(c, day, cfg, mode, save=False):
    rows = history(c, day, cfg)
    work = [a for a in rows if a.source_type == "workday" and cfg.workday_enabled]
    rows = [a for a in rows if a.source_type != "workday"]
    if save:
        insights.listed(c, day)
    if mode not in ("week", "weekly", "automate"):
        body = insights.brief(
            c,
            rows,
            day,
            cfg,
            mode,
            promises(c) if mode in ("evening", "morning", "today") else [],
        )
        if mode != "morning" and (
            section := workday.summary([a for a in work if a.day == day])
        ):
            body = body.replace("\nNothing recorded here yet.", "") + "\n" + section
        from . import friction

        if mode == "today" and friction.rows(c, day, day):
            body += "\nReview friction · /friction"
        return body + (
            correspondence.digest(c, cfg, day)
            if mode in ("morning", "evening", "today")
            else ""
        )
    proposals = opportunities(
        rows
        + [a for a in work if a.delegation or a.automation or a.topic == "reporting"],
        day,
        cfg,
    )
    statuses = {
        r["topic"]: r["status"]
        for r in c.execute("SELECT topic,status FROM automation_opportunities")
    }
    hidden = {
        r["key"][9:]
        for r in c.execute(
            "SELECT key FROM user_preferences WHERE key LIKE ':pattern.%' AND value='dismiss'"
        )
    }
    proposals = [p for p in proposals if p["topic"] not in hidden]
    for p in proposals:
        p["status"] = statuses.get(p["topic"], "IDENTIFIED")
        if save:
            c.execute(
                """INSERT INTO automation_opportunities(user_id,topic,details) VALUES(aurora_uid(),%s,%s)
            ON CONFLICT(user_id,topic) DO UPDATE SET details=excluded.details,updated_at=now()""",
                (p["topic"], Jsonb(p)),
            )
    from . import friction, owner_controls

    body = weekly(rows, day, cfg, proposals)
    if achieved := owner_controls.achievements(c, day):
        body += f"\nGoal achievements · {len(achieved)} · /achievements"
    if friction.rows(c, day - timedelta(days=6), day):
        body += "\nReview friction · /friction"
    section = workday.summary(
        [a for a in work if a.day >= day - timedelta(days=6)], True
    )
    return (
        body
        + ("\n" + section if section else "")
        + correspondence.digest(c, cfg, day, True)
    )


def event(c, aid, action, previous=None):
    c.execute(
        "INSERT INTO activity_events(user_id,activity_id,action,previous) VALUES(aurora_uid(),%s,%s,%s)",
        (aid, action, Jsonb(previous) if previous else None),
    )


def suppress_conflict(c, a):
    """Retire stale advice in cached Telegram lists without changing decisions."""
    blocked = []
    if signals.protected(a) or a.automation is False:
        blocked.append("AUTOMATE")
    if signals.protected(a) or a.delegation is False:
        blocked.append("DELEGATE")
    if blocked:
        c.execute(
            """UPDATE automation_opportunities SET details=details || %s
                   WHERE topic=%s AND details->>'action'=ANY(%s)
                   AND status IN ('IDENTIFIED','INVESTIGATING','APPROVED')""",
            (
                Jsonb(
                    {
                        "action": "INVESTIGATE",
                        "next": "Review the owner’s preferences before considering changes.",
                        "weekly": None,
                        "annual": None,
                    }
                ),
                a.topic,
                blocked,
            ),
        )


def insert(c, a, cfg=None):
    # ON CONFLICT alone consumes a bigserial value even for a replay.
    # Filter before evaluating defaults. Keep the unique constraint as a backstop.
    if a.source_type == "calendar":
        a.mapping_source = "import"
    values = a.model_dump(exclude={"id"})
    row = c.execute(
        sql.SQL("""INSERT INTO activities(user_id,{})
      SELECT aurora_uid(),{} WHERE NOT EXISTS (
        SELECT 1 FROM activities
        WHERE user_id=aurora_uid() AND source_type=%s AND source_ref=%s
      )
      ON CONFLICT(user_id,source_type,source_ref) DO NOTHING RETURNING id""").format(
            sql.SQL(",").join(map(sql.Identifier, values)),
            sql.SQL(",").join(sql.Placeholder() for _ in values),
        ),
        [*values.values(), a.source_type, a.source_ref],
    ).fetchone()
    if not row:
        return None
    a.id = row["id"]
    if a.source_type in ("workday", "text", "voice") and a.status in (
        "CONFIRMED",
        "OBSERVED",
    ):
        suppress_conflict(c, a)
    if a.source_type != "calendar":
        event(c, a.id, "create")
    if a.kind == "commitment":
        due, exact = deadlines.deadline(a, cfg)
        c.execute(
            "INSERT INTO commitments(user_id,activity_id,due,due_at) VALUES(aurora_uid(),%s,%s,%s)",
            (a.id, due, exact),
        )
    if a.kind == "note" and a.mapping_source == "local":
        c.execute(
            "INSERT INTO interpretation_queue(user_id,activity_id) VALUES(aurora_uid(),%s)",
            (a.id,),
        )
    if a.project:
        c.execute(
            "INSERT INTO projects(user_id,name) VALUES(aurora_uid(),%s) ON CONFLICT DO NOTHING",
            (a.project,),
        )
    return a.id


def remember(c, topic, value):
    c.execute(
        """INSERT INTO user_preferences(user_id,key,value) VALUES(aurora_uid(),%s,%s)
    ON CONFLICT(user_id,key) DO UPDATE SET value=excluded.value""",
        (topic, value),
    )


def change(c, a, action, **changes):
    if "category" in changes:
        changes["mapping_source"] = "owner"
    if (
        changes.keys() & {"title", "participation", "category", "domains"}
        and "effort_kind" not in changes
    ):
        changes.update(effort_kind=None, effort_source=None)
    previous = a.model_dump(mode="json", include=set(changes))
    if "category" in changes and not a.taxonomy:
        old = c.execute(
            "SELECT value FROM user_preferences WHERE key=%s", (a.topic,)
        ).fetchone()
        previous["preference"] = old["value"] if old else None
        remember(c, a.topic, changes["category"])
    event(c, a.id, action, previous)
    update(c, a.id, changes)
    if changes.keys() & {"automation", "delegation", "enjoyment", "perceived_value"}:
        suppress_conflict(c, a.model_copy(update=changes))


def update(c, aid, changes):
    assignments = sql.SQL(",").join(
        sql.SQL("{}=%s").format(sql.Identifier(k)) for k in changes
    )
    c.execute(
        sql.SQL("UPDATE activities SET {},updated_at=now() WHERE id=%s").format(
            assignments
        ),
        [*changes.values(), aid],
    )


def undo(c):
    e = c.execute("""SELECT * FROM activity_events WHERE NOT undone AND action NOT IN ('undo','sync','interpret')
       ORDER BY id DESC LIMIT 1 FOR UPDATE""").fetchone()
    if not e:
        return "Nothing to undo."
    aid = e["activity_id"]
    changes = e["previous"] or {"cancelled": True}
    if e["action"] == "commitment":
        c.execute(
            "UPDATE commitments SET waiting=%s,muted=%s,due=%s,due_at=%s WHERE activity_id=%s",
            (
                changes["waiting"],
                changes["muted"],
                changes["due"],
                changes["due_at"],
                aid,
            ),
        )
        if "window_start" in changes:
            c.execute(
                "UPDATE commitments SET window_start=%s,review_on=%s WHERE activity_id=%s",
                (changes["window_start"], changes["review_on"], aid),
            )
        update(c, aid, {"reminder_at": changes["reminder_at"]})
    elif e["action"] == "done":
        c.execute("UPDATE commitments SET done=false WHERE activity_id=%s", (aid,))
    else:
        if "preference" in changes:
            key = c.execute(
                "SELECT topic FROM activities WHERE id=%s", (aid,)
            ).fetchone()["topic"]
            old = changes.pop("preference")
            if old:
                remember(c, key, old)
            else:
                c.execute("DELETE FROM user_preferences WHERE key=%s", (key,))
        update(c, aid, changes)
    c.execute("UPDATE activity_events SET undone=true WHERE id=%s", (e["id"],))
    event(c, aid, "undo")
    return f"Undid {e['action']} #{aid}."


def correct(c, text, cfg):
    ident = re.search(r"#(\d+)|^/\w+ (\d+)", text)
    minutes = duration(text)
    target = int(ident[1] or ident[2]) if ident else None
    if text.startswith("/") and not target:
        return "Which record ID? See /today."
    if target and target > 2**63 - 1:
        return "Invalid record ID."
    if target:
        row = c.execute(
            "SELECT * FROM activities WHERE id=%s AND NOT cancelled FOR UPDATE",
            (target,),
        ).fetchone()
    else:
        term = next(
            (w for w in ["meeting", "football", "report", "aurora"] if w in text), ""
        )
        row = c.execute(
            "SELECT * FROM activities WHERE NOT cancelled AND status<>'PLANNED' AND title ILIKE %s ORDER BY id DESC LIMIT 1 FOR UPDATE",
            ("%" + term + "%",),
        ).fetchone()
    if not row:
        return "Which record? Try /today for IDs."
    a = Activity.model_validate(row)
    if a.kind == "running" and a.source_type not in ("text", "voice"):
        return "Imported running record. Review at source."
    if (
        a.kind == "running"
        and minutes is not None
        and (
            not a.start_at
            or a.end_at
            or a.minutes is not None
            or not 0 < minutes <= 720
            or a.start_at + timedelta(minutes=minutes) > datetime.now(UTC)
        )
    ):
        return "Check /timer and supply the actual duration with /stop."
    exact = text.split(maxsplit=2)
    category = next(
        (
            k
            for k in categories(cfg)
            if len(exact) == 3 and k.casefold() == exact[-1].casefold()
        ),
        None,
    )
    if category:
        minutes = None
    else:
        category = next((k for k in categories(cfg) if k.lower() in text), None)
    if (
        a.source_type == "workday"
        and minutes is not None
        and 0 <= minutes <= 1440
        and text.startswith("/correct")
    ):
        change(
            c,
            a,
            "work minutes",
            minutes=minutes,
            confidence="reported",
            work_band=None,
            useful_minutes=a.useful_minutes
            if (a.useful_minutes or 0) <= minutes
            else None,
        )
        return f"Updated #{a.id}. /undo to reverse."
    if a.source_type == "workday" and not text.startswith("/skip"):
        return "Use /correct ID 30 minutes or /skip ID for a work entry."
    if (
        text.startswith("/correct ")
        and len(exact) == 3
        and exact[2].startswith("sport ")
    ):
        from typing import get_args

        from .semantic import Sport

        sport = exact[2].removeprefix("sport ")
        if (
            sport not in get_args(Sport)
            or a.source_type not in ("text", "voice")
            or a.status != "CONFIRMED"
            or a.kind == "running"
        ):
            return (
                "For a completed personal activity choose sport "
                + ", ".join(get_args(Sport))
                + "."
            )
        domains = [key for key in a.domains if key != "fitness"]
        if sport not in ("none", "unknown"):
            domains.append("fitness")
        change(
            c, a, "sport", participation=sport, domains=domains, mapping_source="owner"
        )
        return f"Updated #{a.id} · sport {sport}. /undo to reverse."
    if text.startswith("/done"):
        if not c.execute(
            "UPDATE commitments SET done=true WHERE activity_id=%s AND NOT done",
            (a.id,),
        ).rowcount:
            return "No open promise there."
        event(c, a.id, "done")
    elif text.startswith("/skip"):
        if c.execute(
            "SELECT 1 FROM activities WHERE related_id=%s AND NOT cancelled", (a.id,)
        ).fetchone():
            return "Unlink the activities that refer to this entry before skipping it."
        change(c, a, "skip", cancelled=True)
    elif text.startswith("/confirm"):
        if a.all_day:
            return "All-day plan. Log actual minutes with /correct ID 30 minutes."
        change(c, a, "confirm", status="CONFIRMED")
    elif minutes is not None and minutes <= 525600:
        if (
            a.estimate_start
            or a.relation
            or c.execute(
                "SELECT 1 FROM activities WHERE related_id=%s AND NOT cancelled",
                (a.id,),
            ).fetchone()
        ):
            if not minutes:
                return "Please use a positive duration."
            updates = reconcile.edit_time(
                a, f"{minutes} minutes", datetime.now(UTC), cfg
            )
            if not reconcile.compatible(c, a.model_copy(update=updates), cfg.zone):
                return "Check the duration against the linked activity."
            change(c, a, "duration", **updates)
            return f"Updated #{a.id}. /undo to reverse."
        change(
            c,
            a,
            "duration",
            minutes=minutes,
            kind="activity" if a.kind == "running" else a.kind,
            status="CONFIRMED",
            end_at=a.start_at + timedelta(minutes=minutes)
            if a.start_at and not a.all_day
            else None,
            start_at=None if a.all_day else a.start_at,
            all_day=False,
            timing_precision=(
                "relative" if a.timing_precision == "relative" else "explicit"
            )
            if a.start_at and not a.all_day
            else "window"
            if a.time_window
            else "duration",
        )
    elif category:
        change(c, a, "category", category=category)
    else:
        return "Which duration or category? Try /correct 42 30 minutes."
    return f"Updated #{a.id}. /undo to reverse."


def handle(
    c,
    text,
    now,
    cfg,
    ref,
    source="text",
    incoming=None,
    reply=None,
    *,
    interpretation=None,
):
    from time import monotonic

    started = monotonic()
    c.execute("SELECT pg_advisory_xact_lock(817361)")
    cached = c.execute(
        "SELECT response FROM conversation_turns WHERE ref=%s", (str(ref),)
    ).fetchone()
    if cached:
        return cached["response"]
    state = {}
    try:
        from . import semantic, semantic_dispatch

        old = memory.recent(c, now, reply, consume=False)
        from . import dispatch, objectives

        day = now.astimezone(cfg.zone).date()
        from . import privacy

        if text.strip() == "/feedback":
            from . import feedback

            response = (
                feedback.prompt(c, now, reply, state) if reply else feedback.report(c)
            )
        elif control := privacy.command(text):
            response = privacy.panel(c, cfg, state, control)
        elif (hold := memory.pref(c, "privacy_hold")) and text.strip() != "/new":
            if hold == "next":
                remember(c, ":privacy_hold", "")
            state.update(_reason="private", restricted=True)
            response = (
                objectives.private_activity(
                    c, cfg, semantic.Outcome(text, now, source), ref, state
                )
                or "Kept local. Use /new to end local conversation or /log for local capture."
            )
        elif dispatch.draft_reply(text, old):
            response = dispatch.resume_draft(c, cfg, now, ref, state, reply, text, old)
        elif cmd := correspondence.local_read(text):
            state.update(
                restricted=True,
                objective_event="local protected retrieval",
                _reason="mail_private",
            )
            response = correspondence.respond(c, cmd, day, cfg, {}, state, now)
        elif action := objectives.answer(text, old):
            if (
                not reply
                and action
                in (
                    "approve",
                    "done",
                    "progress",
                    "reject",
                    "both",
                    "policy",
                    "strength",
                    "run",
                    "other",
                    "stop",
                    "later",
                    "consecutive",
                    "qualifying",
                )
                and c.execute(
                    """SELECT count(*)>1 AS ambiguous FROM conversation_turns WHERE occurred BETWEEN %s::timestamptz-interval '2 hours' AND %s AND cardinality(sent_ids)>0 AND subject->'objective_pending'->>'action'=%s""",
                    (now, now, old["objective_pending"]["action"]),
                ).fetchone()["ambiguous"]
            ):
                response = "Several choices are open. Reply directly or use the button on the one you mean."
            else:
                response = objectives.decide(c, cfg, day, old, state, action)
        elif match := re.fullmatch(r"/evidence #?([1-9]\d{0,17})", text.strip()):
            response = objectives.evidence(c, day, state, int(match[1]))
        elif match := re.fullmatch(
            r"/outcomes ([1-9]\d{0,5})(?: (today|week|behind|achieved_week))?",
            text.strip(),
        ):
            response = objectives.review(
                c, cfg, day, state=state, page=int(match[1]), view=match[2] or "all"
            )
        elif text.strip() in ("/outcomes", "/measures"):
            response = objectives.review(
                c, cfg, day, state=state if text.strip() == "/outcomes" else None
            )
            if text.strip() == "/measures":
                response += objectives.ask_measure(c, cfg, day, state)
        elif text.startswith("/outcomes "):
            response = (
                objectives.weekly_change(c, cfg, day, state, text.strip())
                or "Use /outcomes reopen, defer or drop with the weekly number."
            )
        elif text.strip() == "/unlink":
            response = objectives.unlink(c, day, state)
        elif text.strip() in ("/new", "/context") or dispatch.bound(text, old):
            if text.strip() == "/new":
                response = dispatch.fresh(c, state)
            elif text.strip() == "/context":
                state["context_inspection"] = True
                topic = (
                    "protected local conversation"
                    if dispatch.protected(old)
                    else "objective awaiting a decision"
                    if old.get("objective_pending")
                    else "idea awaiting confirmation"
                    if old.get("idea_offer")
                    else "selected project"
                    if old.get("portfolio_project")
                    else "selected idea"
                    if old.get("portfolio_idea")
                    else old.get("semantic_intent", "no active selection")
                )
                response = "Current topic · " + topic
            else:
                response = dispatch.confirm(
                    c, cfg, now, old, dispatch.answer(text), state, reply
                )
        else:
            response = None
        if response is not None:
            return finish_turn(
                c,
                cfg,
                now,
                ref,
                state,
                response,
                text,
                source,
                incoming,
                interpretation,
                started,
            )
        if not interpretation and semantic.automatic(c, cfg, text.strip(), old):
            interpretation = semantic.Outcome(text, now, source, reason="disabled")
        if interpretation:
            response = semantic_dispatch.apply(
                c, cfg, interpretation, ref, now, reply, state
            )
        else:
            response = semantic_dispatch.controls(
                c,
                cfg,
                text.strip(),
                old,
                state,
                now.astimezone(cfg.zone).date(),
                ref=ref,
                now=now,
            )
            if response is None:
                durations.normalise(text)
                response = respond(c, text, now, cfg, ref, source, state, reply)
    except durations.InvalidDuration:
        response = "Please check the duration. Try 1.5 hours or 1 hour 30 minutes."
    return finish_turn(
        c,
        cfg,
        now,
        ref,
        state,
        response,
        text,
        source,
        incoming,
        interpretation,
        started,
    )


def finish_turn(
    c, cfg, now, ref, state, response, text, source, incoming, interpretation, started
):
    from time import monotonic

    menus.contextual(
        c,
        state,
        "" if interpretation else capabilities.route(text.strip()).partition(" ")[0],
        cfg,
        now.astimezone(cfg.zone).date(),
    )
    if state.get("logged") and state.get("ids"):
        from copy import deepcopy

        from . import objectives

        try:
            candidate = deepcopy(state)
            with c.transaction():
                extra = objectives.analyse(
                    c, cfg, now.astimezone(cfg.zone).date(), candidate
                )
            state.update(candidate)
            if extra:
                state.pop("ack", None)
                response += "\n" + extra
        except Exception:
            state["objective_event"] = "assessment unavailable"
    buttons.build(state)
    role = state.pop("_role", None)
    reason = state.pop("_reason", "deterministic")
    if reason == "private" or intelligence.mode(c, cfg) == "local":
        c.execute(
            "UPDATE activities SET ai_excluded=true WHERE source_type IN ('text','voice') AND split_part(source_ref,':',1)=%s",
            (str(ref),),
        )
    if role in ("chat", "ask"):
        state["reasoned"] = True
        state.pop("pending", None)
    if (
        role
        or reason in ("private", "work_private", "mail_private", "local_mode", "simple")
        or intelligence.mode(c, cfg) == "local"
    ):
        c.execute(
            """DELETE FROM interpretation_queue WHERE activity_id IN
        (SELECT id FROM activities WHERE source_type IN ('text','voice') AND split_part(source_ref,':',1)=%s)""",
            (str(ref),),
        )
    if response == "Advice pending.":
        role = "advice"
    if response == "Coaching queued.":
        role = "coach"
    control = (
        not interpretation
        and capabilities.route(text.strip()).startswith("/")
        and not role
        and not state.get("advisers")
        and reason not in ("specialist", "board")
        and reason not in ("work_private", "mail_private")
    )
    intelligence.mark(
        c,
        ref,
        now,
        role or ("semantic" if interpretation else "control" if control else "local"),
        "pending" if role else reason,
        bool(role)
        or (
            not control
            and reason
            not in ("work_private", "mail_private", "private", "deterministic")
        ),
    )
    if interpretation and not role and reason == "generated":
        c.execute("UPDATE reply_metrics SET generated=true WHERE ref=%s", (str(ref),))
    if state.get("advisers"):
        c.execute(
            "UPDATE reply_metrics SET evidence=%s WHERE ref=%s",
            (Jsonb(dict.fromkeys(state["advisers"], 1)), str(ref)),
        )
    memory.record(
        c,
        ref,
        now,
        "" if any(k.startswith("work_") for k in state) else text,
        response,
        state,
        incoming,
        round(1000 * (monotonic() - started)),
    )
    return response


def respond(c, text, now, cfg, ref, source, state, reply):
    from . import owner_controls, portfolio

    if text in ("/outcomes", "/measures", "/evidence"):
        from . import objectives

        day = now.astimezone(cfg.zone).date()
        if text == "/evidence":
            return objectives.recent_evidence(c, day, state)
        return objectives.review(
            c, cfg, day, state=state if text == "/outcomes" else None
        )
    if text in ("/timer", "/achievements", "/friction"):
        return owner_controls.command(c, cfg, now, text, state, {})
    if text.startswith("/") and (
        answer := portfolio.command(c, cfg, now, text.strip(), state, ref, source)
    ):
        state["_reason"] = "private"
        return answer
    if intelligence.budget_query(text):
        from .ai import reconciliation

        return reconciliation(c, cfg)
    text = text.strip()
    day = now.astimezone(cfg.zone).date()
    old = memory.recent(c, now, reply)
    phrase = capabilities.normal(text)
    from . import commission, holidays

    if answer := commission.respond(c, cfg, now, text, phrase, old, state):
        state["_reason"] = "private"
        return answer

    if answer := holidays.respond(c, day, phrase, old, state):
        state["_reason"] = "private"
        return answer
    if old.get("placing") and phrase == "change time":
        return reconcile.respond(c, phrase, now, cfg, old, state)
    if old.get("batch") and phrase == "review activities":
        return reconcile.respond(c, phrase, now, cfg, old, state)
    text = capabilities.route(text)
    if old.get("compose") and not text.startswith("/"):
        if phrase in ("stop", "cancel"):
            return "Cancelled."
        text = old["compose"] + " " + text
    s = text.lower()
    cmd, _, arg = s.partition(" ")
    normal = capabilities.normal(text)
    if cmd.startswith("/") or ("interview" not in old and not old.get("work_input")):
        if msg := attention.respond(c, cfg, now, normal, old, state):
            return msg
        if msg := planning.respond(c, cfg, now, text, normal, old, state):
            return msg
        if msg := journal.respond(c, day, text, normal, old, state):
            return msg
        if msg := capacity.query(c, cfg, now, normal):
            return msg
        if msg := deadlines.respond(c, cfg, now, normal, old, state):
            if state.get("mail_ids"):
                state["_reason"] = "mail_private"
            return msg
    from . import board

    if not any(
        old.get(k) for k in ("compose", "work_input", "interview", "placing", "batch")
    ) and (answer := personal.reporting(c, cfg, day, text, old, state)):
        return answer

    if (
        text.startswith("/")
        or not any(
            old.get(k)
            for k in ("compose", "work_input", "interview", "placing", "batch")
        )
    ) and (answer := board.respond(c, cfg, day, text, state, old)):
        return answer
    if msg := menus.respond(c, cmd, arg, day, cfg, state):
        return msg
    if not any(old.get(k) for k in ("placing", "batch", "work_input", "interview")):
        try:
            if msg := sessions.respond(c, text, now, cfg, old, state):
                return msg
        except (ValueError, OverflowError):
            return "Please check the finish time. Use a 24-hour clock."
    if msg := reconcile.respond(
        c, s if cmd.startswith("/") else phrase, now, cfg, old, state
    ):
        return msg
    from . import assessment

    if msg := assessment.route(c, cfg, now, normal, state):
        return msg
    if msg := intelligence.command(c, cfg, now, s):
        return msg
    if (cmd == "/onboard" or ("interview" in old and not s.startswith("/"))) and (
        msg := personal.respond(c, cfg, day, text, old, state)
    ):
        return msg
    if msg := correspondence.respond(c, s, day, cfg, old, state, now):
        state["_reason"] = "mail_private"
        return msg
    if (
        old.get("mail_ids")
        and not cmd.startswith("/")
        and re.search(
            r"^(?:why|what about|can you|how should|tell me|is that|should i|does that|would you|what should|reply to|do i need)",
            normal,
        )
    ):
        state["_reason"] = "mail_private"
        return "Which E number should I check? I only have indexed details. Verify the original in your mailbox."
    if msg := workday.respond(c, s, day, cfg, ref, old, state):
        state["_reason"] = "work_private"
        if (
            cfg.workday_ai_enabled
            and cfg.workday_enabled
            and intelligence.mode(c, cfg) in ("smart", "ai_first")
            and not state.get("keyboard")
            and (
                state.get("work_day")
                or s.startswith(("how ", "what ", "am i ", "which "))
            )
            and s != "/workday"
        ):
            state["_role"] = "work"
        return msg
    if msg := personal.respond(c, cfg, day, text, old, state):
        return msg
    if cmd == "/version":
        return version()
    if cmd in ("/opportunities", "/delegate"):
        return insights.listed(c, day, "DELEGATE" if cmd == "/delegate" else None)
    if cmd == "/revisit":
        if c.execute(
            "UPDATE automation_opportunities SET status='IDENTIFIED',suggested=NULL,revisit=NULL WHERE topic=%s",
            (arg,),
        ).rowcount:
            return "Back on the review list."
        return "Which topic?"
    if (
        not s.startswith("/")
        and not duration(s)
        and "?" not in s
        and (intent := signals.extract(s))
        and (False in intent.values() or intent.get("enjoyment"))
        and re.search(r"\b(this|it|that|here)\b", s)
    ):
        ids = old.get("ids", [])
        if len(ids) != 1:
            return "Which activity do you mean? Reply to its log."
        a = reconcile.lookup(c, ids[0])
        if (
            not a
            or a.source_type not in ("text", "voice")
            or not buttons.current(c, old)
        ):
            return reconcile.STALE
        change(c, a, "preference", **intent)
        state["ids"] = ids
        buttons.watch(c, state, a.id)
        return "Preference noted for " + dialogue.label(a) + ". /undo to reverse."
    if msg := memory.manage(c, cfg, day, text, old, state):
        return msg
    if (
        not cmd.startswith("/")
        and not (
            old.get("reasoned")
            and s.rstrip("?")
            in (
                "can you expand on that",
                "what would that involve",
                "how much time would that save",
            )
        )
        and (msg := dialogue.follow(c, text, now, cfg, old, state))
    ):
        return msg
    if not (not cmd.startswith("/") and (False in signals.extract(text).values())) and (
        msg := reasoning.select(c, cfg, now, text, old, state)
    ):
        return msg
    if not cmd.startswith("/") and not state.get("_role"):
        local_cfg = (
            cfg
            if intelligence.mode(c, cfg) == "legacy"
            and state.get("_reason") != "private"
            else cfg.model_copy(update={"coaching": False})
        )
        if msg := insights.query(c, s, day, local_cfg, state):
            return msg
    if cmd == "/review":
        from .review import window

        plans = [
            a.id
            for a in window(history(c, day, cfg), day, day, cfg.zone)
            if a.source_type == "calendar" and a.status == "PLANNED"
        ]
        if plans:
            state.update(ids=plans[:1], pending="calendar")
    if cmd == "/settings":
        return (
            f"{cfg.timezone} · {cfg.morning} / {cfg.evening} / weekly {cfg.weekly}\n"
            + ", ".join(categories(cfg))
        )
    if cmd == "/status":
        row = c.execute("""SELECT (SELECT count(*) FROM interpretation_queue)+(SELECT count(*) FROM conversation_turns WHERE subject @> '{"coach":true}'::jsonb) AS waiting,
         (SELECT count(*) FROM conversation_turns WHERE subject ? 'unresolved') AS pending,
            (SELECT sum(estimated_usd) FROM ai_usage WHERE created_at>=date_trunc('day',now())) AS estimate,
            (SELECT coalesce(sum(coalesce(estimated_usd,reserved_usd)),0) FROM ai_usage WHERE created_at>=date_trunc('day',now())) AS cost""").fetchone()
        metrics = c.execute(
            """SELECT count(*) calls,count(*) FILTER(WHERE NOT completed) incomplete FROM ai_usage WHERE created_at>=date_trunc('day',now())"""
        ).fetchone()
        fallbacks = c.execute(
            "SELECT count(*) n FROM conversation_turns WHERE fallback AND occurred>=date_trunc('day',now())"
        ).fetchone()["n"]
        latency = c.execute(
            "SELECT round(avg(latency_ms)) ms FROM conversation_turns WHERE occurred>now()-interval '24 hours'"
        ).fetchone()["ms"]
        return f"{polling.status(c, cfg)}\n{version()} · {memory.mode(c, cfg, day)} · AI {'configured' if cfg.openai_api_key and cfg.daily_budget else 'disabled'} · calendar {'configured' if cfg.calendar_include or cfg.ics_subscription_url else 'off'} · workday {'on' if cfg.workday_enabled else 'off'}\n{correspondence.status(c, cfg, day)}\n{metrics['calls']} calls · {metrics['incomplete']} incomplete · {fallbacks} fallbacks · handling {latency or 0} ms\n{cfg.transport} · {row['waiting']} awaiting interpretation · {row['pending']} /pending · USD {row['cost']} held or priced today (UTC) · priced requests estimate USD {row['estimate'] if row['estimate'] is not None else 'unknown'}"
    if cmd == "/remind":
        if not re.fullmatch(r"#?[0-9]{1,18}", arg):
            return "Which commitment? Try “remind me about #12”."
        if not cfg.daily_notification_limit:
            return "Notifications are disabled in the server settings."
        row = c.execute(
            """SELECT a.* FROM activities a JOIN commitments k ON k.activity_id=a.id
            WHERE NOT k.done AND NOT a.cancelled AND a.id=%s FOR UPDATE""",
            (int(arg.lstrip("#")),),
        ).fetchone()
        if not row:
            return "No open promise there."
        a = Activity.model_validate(row)
        change(c, a, "reminder", reminder_at=now + timedelta(hours=1))
        buttons.offer_undo(c, state, a.id)
        return f"Reminder for #{a.id} requested in an hour, subject to quiet hours and daily limits."
    if cmd == "/undo":
        return undo(c)
    if cmd in (
        "/correct",
        "/done",
        "/category",
        "/confirm",
        "/skip",
        "actually",
        "actually,",
    ):
        return correct(c, s, cfg)
    if cmd in ("/accept", "/dismiss", "/defer"):
        status = {"/accept": "APPROVED", "/dismiss": "DISMISSED", "/defer": "DEFERRED"}[
            cmd
        ]
        if c.execute(
            "UPDATE automation_opportunities SET status=%s,updated_at=now() WHERE topic=%s",
            (status, arg),
        ).rowcount:
            return status
        return "Unknown topic. Check /week."
    if cmd == "/commitments" or "what have i promised" in s:
        return "\n".join(describe(a) for a in promises(c)) or "No open promises."
    if cmd in ("/week", "/automate") or "what should i automate" in s:
        return report(c, day, cfg, "week", True)
    if cmd == "/review" and attention.mode(c, cfg) != "off":
        from .briefings import render

        attention.refresh(c, cfg, now)
        return render(c, cfg, now, "evening", state)
    if cmd in ("/today", "/yesterday", "/review") or "what did i do" in s:
        yesterday = "yesterday" in s
        return report(
            c,
            day - timedelta(days=int(yesterday)),
            cfg,
            "yesterday" if yesterday else "evening" if cmd == "/review" else "today",
        )
    if cmd == "/coach" and (
        intelligence.mode(c, cfg) == "local" or reasoning.PRIVATE.search(arg)
    ):
        state["_reason"] = "private"
        return "Coaching unavailable for this input or mode."
    if cmd == "/coach" and (
        not cfg.coaching or not cfg.openai_api_key or not cfg.daily_budget
    ):
        return "Coaching is disabled. Your activity log still works."
    if cmd == "/coach" and cfg.coaching and arg:
        state.update(coach=True)
        return "Coaching queued."
    if cmd.startswith("/") and cmd not in ("/log", "/idea", "/friction"):
        return capabilities.help_text(cfg)
    if cmd in ("/log", "/idea", "/friction"):
        text = text[len(cmd) :].strip()
        if not text:
            return "What would you like to record?"
    try:
        items = parse(text, now, cfg)
    except (ValueError, OverflowError):
        return "Stored the original. Please check the date or duration."
    if (
        any(a.kind == "running" for a in items)
        and c.execute(
            """SELECT 1 FROM activities WHERE kind='running' AND NOT cancelled AND source_type IN ('text','voice') AND (lower(title)=ANY(%s) OR start_at IS NULL OR end_at IS NOT NULL OR minutes IS NOT NULL) LIMIT 1""",
            ([a.title.lower() for a in items if a.kind == "running"],),
        ).fetchone()
    ):
        return "Check /timer before starting another timer."
    logged = []
    known_projects = memory.facts(c, day, ["project"])
    for i, a in enumerate(items):
        a.source_type = source
        a.source_ref = f"{ref}:{i}"
        if (
            cmd == "/log"
            and a.kind == "note"
            and not timing.not_done(timing.spoken(a.title))
        ):
            a.kind, a.status = "activity", "CONFIRMED"
        for project in known_projects:
            if project["content"].lower() in a.title.lower():
                a.project = project["content"]
                break
        if cmd == "/idea":
            a.kind, a.status = "idea", "OBSERVED"
        if cmd == "/friction":
            a.kind, a.frustration = "friction", True
        pref = c.execute(
            "SELECT value FROM user_preferences WHERE key=%s", (a.topic,)
        ).fetchone()
        if pref:
            a.category = pref["value"]
        if a.status == "CONFIRMED" and a.timing_precision is None:
            a.timing_precision = "duration" if a.minutes is not None else "unknown"
        if a.relation and not a.related_id:
            a.related_id = logged[-1].id
        if a.kind == "finish":
            a.kind = "activity"
        if insert(c, a, cfg):
            logged.append(a)
    if not logged:
        return "Try /log followed by your observation."
    if all(
        a.status == "CONFIRMED" and a.kind not in ("idea", "finish") for a in logged
    ):
        state["logged"] = True
    if len(logged) == 1 and logged[0].kind == "commitment":
        aid = logged[0].id
        buttons.watch(c, state, aid)
        state.update(
            promise=aid,
            promise_rev=c.execute(
                "SELECT xmin::text rev FROM commitments WHERE activity_id=%s", (aid,)
            ).fetchone()["rev"],
        )
    if len(logged) == 1 and not logged[0].clarification:
        a = logged[0]
        if a.kind == "running":
            buttons.watch(c, state, a.id)
        if (
            a.kind == "activity"
            and a.status == "CONFIRMED"
            and a.minutes is None
            and timing.FINISH.match(timing.spoken(a.title))
        ):
            state.pop("_role", None)
            s = timing.spoken(a.title)
            end = (
                sessions.finish_time(s, now, cfg)
                if a.day == day
                and not a.time_window
                and (
                    timing.RECENT.search(s)
                    or timing.AGO.search(s)
                    or " at " in s
                    or "now" in s
                )
                else None
            )
            return sessions.ask(c, a, state, end)
    if any(a.clarification for a in logged):
        state.pop("_role", None)
        state["ids"] = [a.id for a in logged]
        if len(logged) == 1 and state.get("logged"):
            state["placing"] = logged[0].id
        return "\n".join(
            dialogue.describe(a) + ". " + (a.clarification or "") for a in logged
        )
    if (
        len(logged) == 1
        and logged[0].timing_precision in ("relative", "estimated")
        and logged[0].minutes
        and timing.RECENT.search(timing.spoken(text))
    ):
        state.pop("_role", None)
    if state.get("_role"):
        state["ids"] = [a.id for a in logged]
        return "\n".join(dialogue.describe(a) for a in logged)
    return dialogue.answer(c, logged, day, cfg, state)
