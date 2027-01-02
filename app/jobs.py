from datetime import UTC, datetime, time, timedelta

from . import attention, briefings, buttons, email_sync, memory, proactive, workday
from . import job_health as health
from .activities import history
from .db import queue
from .review import window


def quiet(cfg, now):
    if "off" in (cfg.quiet_start, cfg.quiet_end):
        return False
    clock = now.astimezone(cfg.zone).strftime("%H:%M")
    start, end = cfg.quiet_start, cfg.quiet_end
    return start <= clock < end if start < end else clock >= start or clock < end


def due(cfg, now, *, include_quiet=False):
    local = now.astimezone(cfg.zone)
    if not include_quiet and quiet(cfg, now):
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

    # Remove expired drafts independently of ordinary inbox retention.
    def expire():
        c.execute(
            """UPDATE conversation_turns SET subject=subject-'ui'-'keyboard'-'assessment_grants'-'profile_draft'-'idea_draft'-'draft_info'-'privacy_offer'
        WHERE (subject ? 'privacy_offer' AND occurred<=%s-%s*interval '1 minute')
        OR (subject ?| array['assessment_grants','idea_draft','profile_draft'] AND occurred<=%s-interval '2 hours')""",
            (now, cfg.privacy_override_timeout_minutes, now),
        )
        c.execute(
            "DELETE FROM user_preferences WHERE key=':checkin.brief' AND substring(value from 3 for 10)<>%s",
            (str(day),),
        )

    health.attempt(c, now, "draft-expiry", expire)
    from . import holidays

    cfg = holidays.effective(c, cfg, day)
    if cfg.board_enabled:
        cfg = cfg.model_copy(
            update={"weekly": cfg.board_time, "weekly_day": cfg.board_day}
        )
    health.attempt(
        c, now, "email-prune", lambda: email_sync.prune(c, cfg, now), retry=True
    )
    # Owner-requested reminders use the same notification cap and private outbox.
    if cfg.daily_notification_limit and not quiet(cfg, now):
        successful = health.attempt(
            c,
            now,
            "reminders",
            lambda: reminders(c, cfg, now, day),
            default=False,
            essential=True,
        )
        health.attempt(
            c, now, "board-review", lambda: reviews(c, cfg, now, day), retry=True
        )
    else:
        successful = True
    for name in due(cfg, now, include_quiet=True):
        if c.execute(
            "SELECT 1 FROM scheduled_job_runs WHERE day=%s AND job=%s", (day, name)
        ).fetchone():
            continue
        ref = f"job:{'board' if name == 'weekly' and cfg.board_enabled else name}:{day}"
        if quiet(cfg, now):
            health.receipt(c, ref, "suppressed", now)
            continue
        status = health.attempt(
            c,
            now,
            "generate." + name,
            lambda name=name: generate(c, cfg, now, day, name),
            default="failed",
            essential=True,
        )
        if status == "queued":
            health.receipt(c, ref, "generated", now)
        health.receipt(c, ref, status, now)
        successful &= status != "failed"
    if cfg.engineering_monitoring:
        from . import incidents

        health.attempt(
            c, now, "monitoring", lambda: incidents.observe(c, cfg, now), retry=True
        )
    result = health.attempt(
        c, now, "proactive", lambda: proactive.cycle(c, cfg, now), retry=True
    )
    if result not in (None, "checked", "off"):
        heartbeat(c, "jobs.proactive", now)
    from . import email_alerts

    health.attempt(
        c, now, "email-alerts", lambda: email_alerts.cycle(c, cfg, now), retry=True
    )
    if successful:
        heartbeat(c, "jobs", now)
        health.recovered(c, "tick")
    for row in c.execute(
        "SELECT turn_ref FROM outbox WHERE expires_at<=%s AND sent_at IS NULL AND turn_ref LIKE 'job:%%'",
        (now,),
    ):
        health.receipt(c, row["turn_ref"], "expired", now)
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
    health.finish(c, now, successful)
    return successful


def reminders(c, cfg, now, day):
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
    return True


def reviews(c, cfg, now, day):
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


def generate(c, cfg, now, day, name):
    if (
        c.execute(
            "SELECT count(*) n FROM scheduled_job_runs WHERE day=%s", (day,)
        ).fetchone()["n"]
        >= cfg.daily_notification_limit
    ):
        return "suppressed"
    if name == "workday_prompt" and (
        c.execute("SELECT 1 FROM work_checkins WHERE day=%s", (day,)).fetchone()
        or workday.entries(c, day, day)
        or memory.mode(c, cfg, day) == "quiet"
    ):
        return "suppressed"
    if name == "weekly" and cfg.board_enabled:
        from . import board

        if memory.mode(c, cfg, day) == "quiet" or board.current(c, cfg, day):
            return "suppressed"
    if c.execute(
        "INSERT INTO scheduled_job_runs(user_id,job,day) VALUES(aurora_uid(),%s,%s) ON CONFLICT DO NOTHING",
        (name, day),
    ).rowcount:
        target = datetime.combine(day, time.fromisoformat(getattr(cfg, name)), cfg.zone)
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
                return "queued"
            meeting = board.create(c, cfg, day)

            response = board.render(c, cfg, day, meeting, state)
            buttons.build(state)
            from . import adviser_ai

            def stage_analysis():
                proposed = state.copy()
                adviser_ai.stage(c, cfg, day, proposed, "board", "prioritise")
                return proposed

            state = health.attempt(
                c, now, "board-analysis", stage_analysis, default=state
            )
            state.pop("_role", None)
            state["digest"] = briefings.fingerprint(response)
            ref = f"job:board:{day}"
            memory.record(c, ref, now, "", response, state)
            queue(c, response, expires, ref, state.get("keyboard"))
            return "queued"
        if name == "workday_prompt":
            state = {}
            prompt = workday.buttons(c, day, "prompt", state, cfg)
            if attention.mode(c, cfg) != "off":
                prompt = health.attempt(
                    c,
                    now,
                    "debrief",
                    lambda: briefings.debrief(c, cfg, day),
                    default=prompt,
                )
            memory.record(c, ref, now, "", prompt, state)
            queue(c, prompt, expires, ref, state["keyboard"])
            return "queued"

        def enriched():
            if attention.mode(c, cfg) != "off":
                attention.refresh(c, cfg, now)
            state = {}
            return briefings.render(c, cfg, now, name, state, True), state

        result = health.attempt(c, now, "enrichment." + name, enriched)
        if result:
            response, subject = result
        else:
            response = briefings.reduced(c, cfg, now, name, True)
            subject = {"reduced": True}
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
                return "suppressed"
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
        return "queued"
