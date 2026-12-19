from datetime import time

from .activities import report
from .db import queue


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
    for name in due(cfg, now):
        if c.execute(
            "INSERT INTO scheduled_job_runs(user_id,job,day) VALUES(aurora_uid(),%s,%s) ON CONFLICT DO NOTHING",
            (name, day),
        ).rowcount:
            queue(c, report(c, day, cfg, name, True))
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
