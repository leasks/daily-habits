"""Scheduled local checks run under the existing owner lock and notification budget."""

from datetime import datetime, time, timedelta

from . import attention, buttons, capacity, holidays, memory
from .db import queue


def eligible(c, cfg, now):
    mode = attention.mode(c, cfg)
    rows = []
    for r in attention.ranked(c, True):
        if (
            r["band"] == "IMMEDIATE"
            or (
                mode == "proactive"
                and r["source"].startswith("clash:")
                and now < r["deadline_at"] <= now + timedelta(hours=2)
            )
        ) and r["deadline_at"] > now + timedelta(minutes=5):
            rows.append(r)
    if mode == "proactive" and cfg.portfolio_attention:
        personal = [
            r
            for r in attention.ranked(c, True)
            if r["source"].startswith("personal:")
            and r["deadline"] <= now.astimezone(cfg.zone).date()
        ]
        if holidays.active(c, now.astimezone(cfg.zone).date())[
            "away"
        ] or not capacity.working(c, cfg, now.astimezone(cfg.zone).date()):
            return personal[:1] if cfg.personal_holiday_prompts else rows
        work = [
            r
            for r in attention.ranked(c, True)
            if (
                cfg.project_interruptions
                and r["source"].startswith("project:")
                and r["reason"] == "Blocker recorded"
                and not memory.pref(c, "mute." + r["source"])
            )
            or (cfg.incident_interruptions and r["source"].startswith("incident:"))
        ]
        return rows or personal[:1] or work[:1]
    return rows


def block(c, cfg, now, delivery=False, personal=False):
    from .jobs import quiet

    local = now.astimezone(cfg.zone)
    day = local.date()
    if attention.mode(c, cfg) not in ("balanced", "proactive"):
        return "mode"
    if quiet(cfg, now) or memory.mode(c, cfg, day) == "quiet":
        return "quiet"
    if holidays.active(c, day)["full_mode"] or (
        (holidays.active(c, day)["away"] or not capacity.working(c, cfg, day))
        and not (personal and cfg.personal_holiday_prompts)
    ):
        return "leave"
    if any(start <= local.hour < end for start, end in capacity.protected(c, day)):
        return "protected"
    if any(a.start_at <= now < a.end_at for a in capacity.events(c, cfg, day)):
        return "occupied"
    for name in ("morning", "evening", "weekly", "workday_prompt"):
        clock = getattr(cfg, name)
        if (
            clock == "off"
            or (name == "weekly" and local.weekday() != cfg.weekly_day)
            or (name == "workday_prompt" and not cfg.workday_enabled)
        ):
            continue
        when = datetime.combine(day, time.fromisoformat(clock), cfg.zone)
        if abs((when - now).total_seconds()) <= 1800:
            return "briefing"
    if (
        not delivery
        and c.execute(
            """SELECT 1 FROM proactive_runs WHERE ref IS NOT NULL AND stamp>%s LIMIT 1""",
            (now - timedelta(minutes=cfg.proactive_cooldown_minutes),),
        ).fetchone()
    ):
        return "cooldown"
    issued = c.execute(
        "SELECT count(*) n FROM scheduled_job_runs WHERE day=%s AND job LIKE 'job:attention:%%'",
        (day,),
    ).fetchone()["n"]
    if issued - int(delivery) >= min(2, cfg.discretionary_limit):
        return "cap"
    # Leave a place for an explicit request even if none is currently queued.
    used = c.execute(
        "SELECT count(*) n FROM scheduled_job_runs WHERE day=%s", (day,)
    ).fetchone()["n"]
    reserved = c.execute(
        """SELECT count(*) n FROM commitments k JOIN activities a ON k.activity_id=a.id
        WHERE NOT k.done AND NOT a.cancelled AND a.reminder_at<%s""",
        (datetime.combine(day + capacity.DAY, time.min, cfg.zone),),
    ).fetchone()["n"]
    if used - int(delivery) + max(1, reserved) >= cfg.daily_notification_limit:
        return "cap"


def cycle(c, cfg, now):
    if attention.mode(c, cfg) == "off":
        return "off"
    seconds = 60 * cfg.proactive_interval_minutes
    slot = int(now.timestamp()) // seconds * seconds
    if not c.execute(
        """INSERT INTO proactive_runs(user_id,slot,stamp,result)
        VALUES(aurora_uid(),%s,%s,'idle') ON CONFLICT DO NOTHING""",
        (slot, now),
    ).rowcount:
        return "checked"
    attention.refresh(c, cfg, now)
    rows = eligible(c, cfg, now)
    if not rows:
        return "idle"
    result = block(c, cfg, now, personal=rows[0]["source"].startswith("personal:"))
    ref = None
    day = now.astimezone(cfg.zone).date()
    if not result:
        prefix = rows[0]["source"].partition(":")[0] + ":"
        selected = [r for r in rows if r["source"].startswith(prefix)][:3]
        result = "queued"
        ref = f"job:attention:{slot}"
        state = {"surface": [[r["id"], r["revision"]] for r in selected]}
        if prefix in ("personal:", "project:", "incident:"):
            state["discretionary"] = True
        if buttons.preference(c) != "minimal":
            if state.get("discretionary"):
                attention.options(state, selected[0])
            buttons.add(
                state, ("Review items", "run attention"), ("Settings", "run proactive")
            )
            buttons.build(state)
        body = "Coming up\n" + "\n".join(attention.line(r) for r in selected)
        expires = min(
            now + timedelta(minutes=20),
            min(r["deadline_at"] or now + timedelta(minutes=20) for r in selected),
        )
        c.execute(
            "INSERT INTO scheduled_job_runs(user_id,job,day) VALUES(aurora_uid(),%s,%s)",
            (ref, day),
        )
        memory.record(c, ref, now, "", body, state)
        queue(c, body, expires, ref, state.get("keyboard"))
    c.execute(
        "UPDATE proactive_runs SET result=%s,ref=%s WHERE slot=%s", (result, ref, slot)
    )
    return result


def delivered(c, ref, now):
    if ref.startswith("job:mail:"):
        c.execute(
            "UPDATE email_seen SET alert='delivered',delivered=%s,detail='delivered' WHERE ref=%s AND alert='queued'",
            (now, ref),
        )
        return
    turn = c.execute(
        "SELECT subject FROM conversation_turns WHERE ref=%s", (ref,)
    ).fetchone()
    if not turn:
        if ref.startswith("job:health:"):
            c.execute("UPDATE proactive_runs SET delivered=%s WHERE ref=%s", (now, ref))
        return
    for aid, rev in turn["subject"].get("surface", []):
        c.execute(
            """UPDATE attention SET last_sent=%s,last_ref=%s,status='SURFACED',updated_at=%s
         WHERE id=%s AND revision=%s AND status='READY'""",
            (now, ref, now, aid, rev),
        )
    c.execute("UPDATE proactive_runs SET delivered=%s WHERE ref=%s", (now, ref))


def valid(c, cfg, row, now, *, rebuild=False):
    from . import briefings, workday
    from .jobs import due, quiet

    ref = row["turn_ref"]
    name = ref.split(":")[1]
    day = now.astimezone(cfg.zone).date()
    if (
        quiet(cfg, now)
        or not cfg.daily_notification_limit
        or (row["expires_at"] and row["expires_at"] <= now)
    ):
        return False
    if name == "health":
        from . import job_health

        stamp = job_health.stamps(c).get("jobs")
        return bool(
            stamp
            and ref == f"job:health:{int(stamp.timestamp())}"
            and job_health.stale(c, now)
            and not block(c, cfg, now, True)
        )
    if name == "review":
        from . import board

        return ref.removeprefix("job:review:") in board.review_due(c, cfg, day)
    if name == "remind":
        return bool(
            c.execute(
                """SELECT 1 FROM commitments k JOIN activities a ON k.activity_id=a.id
         WHERE NOT k.done AND NOT a.cancelled AND a.id=%s AND a.reminder_at IS NULL""",
                (int(ref.split(":")[2]),),
            ).fetchone()
        )
    turn = c.execute(
        "SELECT occurred,subject FROM conversation_turns WHERE ref=%s", (ref,)
    ).fetchone()
    if not turn or turn["occurred"].astimezone(cfg.zone).date() != day:
        return False
    state = turn["subject"]
    if state.get("checkin"):
        from . import checkin

        return checkin.valid(c, cfg, now, state)
    if name == "mail":
        from . import email_alerts

        return email_alerts.valid(c, cfg, now, ref, state, row if rebuild else None)
    if "packet" in state:
        from . import intelligence, reasoning

        role = "proactive" if name == "attention" else "review"
        if (
            not cfg.briefing_ai_enabled
            or intelligence.mode(c, cfg) not in ("smart", "ai_first")
            or (role == "proactive" and not cfg.proactive_daily_cap)
            or reasoning.digest(
                reasoning.packet(c, cfg, now, name + " briefing", role, ref)
            )
            != state["packet"]
        ):
            return False
    if name == "attention":
        attention.refresh(c, cfg, now)
        current = [[r["id"], r["revision"]] for r in eligible(c, cfg, now)]
        personal = bool(current) and eligible(c, cfg, now)[0]["source"].startswith(
            "personal:"
        )
        return not block(c, cfg, now, True, personal) and all(
            pair in current for pair in state["surface"]
        )
    cfg = holidays.effective(c, cfg, day)
    if name == "board":
        from . import adviser_ai, board

        if state.get("adviser_checked") and not adviser_ai.valid(
            c, cfg, state["analysis_scope"]
        ):
            return False

        if not cfg.board_enabled or memory.mode(c, cfg, day) == "quiet":
            return False
        cfg = cfg.model_copy(
            update={"weekly": cfg.board_time, "weekly_day": cfg.board_day}
        )
        if state.get("invitation"):
            from . import council

            return (
                "weekly" in due(cfg, now)
                and not board.current(c, cfg, day)
                and council.stage(c, cfg, now, {}, day, day, "Weekly review", True)
            )
        meetings = board.history(c, 1)
        return bool(
            meetings
            and "weekly" in due(cfg, now)
            and meetings[0]["day"] == str(day)
            and state.get("digest")
            == briefings.fingerprint(board.render(c, cfg, day, meetings[0]))
        )
    if name == "weekly" and cfg.board_enabled:
        return False
    if name not in due(cfg, now):
        return False
    if name == "workday_prompt":
        return (
            memory.mode(c, cfg, day) != "quiet"
            and not workday.entries(c, day, day)
            and bool(
                c.execute(
                    "SELECT 1 FROM work_checkins WHERE day=%s AND step='prompt'", (day,)
                ).fetchone()
            )
        )
    if state.get("reduced"):
        return state.get("digest") == briefings.fingerprint(
            briefings.reduced(c, cfg, turn["occurred"], name)
        )
    if attention.mode(c, cfg) != "off":
        attention.refresh(c, cfg, now)
    if state.get("synthesis"):
        from . import council

        if not cfg.briefing_ai_enabled or not council.current(
            c, cfg, state["brief"], state["synthesis"]
        ):
            return False
    rendered = briefings.render(c, cfg, turn["occurred"], name, {})
    return state.get("digest") == briefings.fingerprint(rendered)
