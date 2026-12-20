from datetime import UTC, datetime, time, timedelta

from . import memory
from .activities import history, report
from .db import queue
from .review import window


def due(cfg, now):
    local = now.astimezone(cfg.zone)
    for name in ("morning", "evening", "weekly"):
        clock = getattr(cfg, name)
        if clock == "off" or (name == "weekly" and local.weekday() != cfg.weekly_day):
            continue
        target = time.fromisoformat(clock)
        if 0 <= (local.hour - target.hour) * 60 + local.minute - target.minute < 120:
            yield name


def tick(c, cfg, now):
    day = now.astimezone(cfg.zone).date()
    c.execute(
        "DELETE FROM conversation_turns WHERE occurred < %s - %s*interval '1 day'",
        (now, min(7, cfg.raw_days)),
    )
    for name in due(cfg, now):
        if c.execute(
            "INSERT INTO scheduled_job_runs(user_id,job,day) VALUES(aurora_uid(),%s,%s) ON CONFLICT DO NOTHING",
            (name, day),
        ).rowcount:
            target = datetime.combine(
                day, time.fromisoformat(getattr(cfg, name)), cfg.zone
            )
            expires = (target + timedelta(hours=2)).astimezone(UTC)
            response = report(c, day, cfg, name, True)
            ref = f"job:{name}:{day}"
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
                    continue
            subject = {}
            if name == "evening":
                plans = [
                    a.id
                    for a in window(history(c, day, cfg), day, day, cfg.zone)
                    if a.status == "PLANNED" and a.source_type == "calendar"
                ]
                if plans:
                    subject = {"ids": plans[:1], "pending": "calendar"}
            memory.record(c, ref, now, "", response, subject)
            queue(c, response, expires, ref)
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
