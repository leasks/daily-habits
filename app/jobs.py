from datetime import UTC, datetime, time, timedelta

from . import attention, briefings, buttons, email_sync, memory, proactive, workday
from .activities import history
from .db import queue
from .review import window


def quiet(cfg, now):
    if "off" in (cfg.quiet_start, cfg.quiet_end):
        return False
    clock = now.astimezone(cfg.zone).strftime("%H:%M")
    start, end = cfg.quiet_start, cfg.quiet_end
    return start <= clock < end if start < end else clock >= start or clock < end


def due(cfg, now):
    local = now.astimezone(cfg.zone)
    if quiet(cfg, now):
        return
    for name in ("morning", "evening", "weekly", "workday_prompt"):
        if name == "workday_prompt":
            day = local.date()
            if (
                not cfg.workday_enabled
                or str(day) in cfg.workday_exclude.split(",")
                or (
                    str(day) not in cfg.workday_include.split(",")
                    and str(day.weekday()) not in cfg.workday_days.split(",")
                )
            ):
                continue
        clock = getattr(cfg, name)
        if clock == "off" or (name == "weekly" and local.weekday() != cfg.weekly_day):
            continue
        target = time.fromisoformat(clock)
        if 0 <= (local.hour - target.hour) * 60 + local.minute - target.minute < 120:
            yield name


def heartbeat(c, name, now):
    c.execute(
        """INSERT INTO integration_sync_state(user_id,name,updated_at)
        VALUES(aurora_uid(),%s,%s) ON CONFLICT(user_id,name) DO UPDATE SET updated_at=excluded.updated_at""",
        (name, now),
    )


def tick(c, cfg, now):
    day = now.astimezone(cfg.zone).date()
    c.execute("SELECT pg_advisory_xact_lock(817361)")
    c.execute(
        "DELETE FROM conversation_turns WHERE occurred < %s - %s*interval '1 day'",
        (now, min(7, cfg.raw_days)),
    )
    from . import holidays

    cfg = holidays.effective(c, cfg, day)
    if cfg.board_enabled:
        cfg = cfg.model_copy(
            update={"weekly": cfg.board_time, "weekly_day": cfg.board_day}
        )
    email_sync.prune(c, cfg, now)
    # Owner-requested reminders use the same notification cap and private outbox.
    if cfg.daily_notification_limit and not quiet(cfg, now):
        pending = c.execute(
            """SELECT a.id,a.title,a.reminder_at FROM activities a JOIN commitments k ON k.activity_id=a.id
               WHERE NOT k.done AND NOT a.cancelled AND a.reminder_at<=%s
               ORDER BY a.reminder_at LIMIT 1 FOR UPDATE""",
            (now,),
        ).fetchone()
        if (
            pending
            and c.execute(
                """INSERT INTO scheduled_job_runs(user_id,job,day)
              SELECT aurora_uid(),%s,%s WHERE (SELECT count(*) FROM scheduled_job_runs WHERE day=%s)<%s
              ON CONFLICT DO NOTHING""",
                (
                    f"remind-{pending['id']}-{int(pending['reminder_at'].timestamp())}",
                    day,
                    day,
                    cfg.daily_notification_limit,
                ),
            ).rowcount
        ):
            aid = pending["id"]
            c.execute("UPDATE activities SET reminder_at=NULL WHERE id=%s", (aid,))
            queue(
                c,
                f"Commitment #{aid} · {pending['title'][:180]}",
                now + timedelta(hours=2),
                f"job:remind:{aid}:{day}",
            )
        if (
            now.astimezone(cfg.zone).hour >= 9
            and c.execute(
                "SELECT count(*) n FROM scheduled_job_runs WHERE day=%s", (day,)
            ).fetchone()["n"]
            < cfg.daily_notification_limit
        ):
            from . import board

            for token in board.review_due(c, cfg, day):
                name = "review:" + token
                if c.execute(
                    """INSERT INTO scheduled_job_runs(user_id,job,day) SELECT aurora_uid(),%s,%s WHERE NOT EXISTS(SELECT FROM scheduled_job_runs WHERE job=%s) ON CONFLICT DO NOTHING""",
                    (name, day, name),
                ).rowcount:
                    queue(
                        c,
                        "A board review is due. Check /board review.",
                        now + timedelta(hours=2),
                        "job:" + name,
                    )
                    break
    for name in due(cfg, now):
        if (
            c.execute(
                "SELECT count(*) n FROM scheduled_job_runs WHERE day=%s", (day,)
            ).fetchone()["n"]
            >= cfg.daily_notification_limit
        ):
            break
        if name == "workday_prompt" and (
            c.execute("SELECT 1 FROM work_checkins WHERE day=%s", (day,)).fetchone()
            or workday.entries(c, day, day)
            or memory.mode(c, cfg, day) == "quiet"
        ):
            continue
        if name == "weekly" and cfg.board_enabled:
            from . import board

            if memory.mode(c, cfg, day) == "quiet" or board.current(c, cfg, day):
                continue
        if c.execute(
            "INSERT INTO scheduled_job_runs(user_id,job,day) VALUES(aurora_uid(),%s,%s) ON CONFLICT DO NOTHING",
            (name, day),
        ).rowcount:
            target = datetime.combine(
                day, time.fromisoformat(getattr(cfg, name)), cfg.zone
            )
            expires = (target + timedelta(hours=2)).astimezone(UTC)
            ref = f"job:{name}:{day}"
            if name == "weekly" and cfg.board_enabled:
                state = {}
                from . import council

                if council.stage(
                    c, cfg, now, {}, day, day + timedelta(days=6), "Weekly review", True
                ):
                    # Never lock in a local plan before the owner opens the intelligent meeting.
                    ref = f"job:board:{day}"
                    response = "Ready for the weekly review? Open /board for adviser contributions and a proposed plan."
                    memory.record(c, ref, now, "", response, {"invitation": True})
                    queue(c, response, expires, ref)
                    continue
                meeting = board.create(c, cfg, day)

                response = board.render(c, cfg, day, meeting, state)
                buttons.build(state)
                from . import adviser_ai

                adviser_ai.stage(c, cfg, day, state, "board", "prioritise")
                state.pop("_role", None)
                state["digest"] = briefings.fingerprint(response)
                ref = f"job:board:{day}"
                memory.record(c, ref, now, "", response, state)
                queue(c, response, expires, ref, state.get("keyboard"))
                continue
            if name == "workday_prompt":
                state = {}
                prompt = workday.buttons(c, day, "prompt", state, cfg)
                if attention.mode(c, cfg) != "off":
                    prompt = briefings.debrief(c, cfg, day)
                memory.record(c, ref, now, "", prompt, state)
                queue(c, prompt, expires, ref, state["keyboard"])
                continue
            if attention.mode(c, cfg) != "off":
                attention.refresh(c, cfg, now)
            subject = {}
            response = briefings.render(c, cfg, now, name, subject, True)
            subject["digest"] = briefings.fingerprint(response)
            buttons.build(subject)
            # Avoid repeating an empty daily digest on consecutive days.
            if name in ("morning", "evening") and response.splitlines()[1:] == [
                "Nothing recorded here yet."
            ]:
                prior = c.execute(
                    "SELECT response FROM conversation_turns WHERE ref=%s",
                    (f"job:{name}:{day - timedelta(days=1)}",),
                ).fetchone()
                if (
                    prior
                    and prior["response"].splitlines()[1:] == response.splitlines()[1:]
                ):
                    c.execute(
                        "DELETE FROM scheduled_job_runs WHERE job=%s AND day=%s",
                        (name, day),
                    )
                    continue
            if name == "evening":
                plans = [
                    a.id
                    for a in window(history(c, day, cfg), day, day, cfg.zone)
                    if a.status == "PLANNED" and a.source_type == "calendar"
                ]
                if plans:
                    subject.update(ids=plans[:1], pending="calendar")
            memory.record(c, ref, now, "", response, subject)
            queue(c, response, expires, ref, subject.get("keyboard"))
    if cfg.engineering_monitoring:
        from . import incidents

        incidents.observe(c, cfg, now)
    proactive.cycle(c, cfg, now)
    from . import email_alerts

    email_alerts.cycle(c, cfg, now)
    heartbeat(c, "jobs", now)
    c.execute(
        "UPDATE proactive_runs SET result='expired' WHERE result='queued' AND delivered IS NULL AND ref IN (SELECT turn_ref FROM outbox WHERE expires_at<=%s)",
        (now,),
    )
    c.execute("DELETE FROM outbox WHERE expires_at<=%s", (now,))
    c.execute(
        "UPDATE personal_logs SET payload=NULL WHERE processed AND payload IS NOT NULL AND received<now()-%s*interval '1 day'",
        (cfg.raw_days,),
    )
    c.execute(
        "UPDATE ai_usage SET result=NULL WHERE result IS NOT NULL AND created_at<now()-%s*interval '1 day'",
        (cfg.raw_days,),
    )
    c.execute(
        "DELETE FROM outbox WHERE created_at<now()-%s*interval '1 day' AND (sent_at IS NOT NULL OR attempts>=5)",
        (cfg.raw_days,),
    )
