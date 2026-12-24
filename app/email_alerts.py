"""Local alert policy. Only committed, complete windows can reach the private outbox."""

from datetime import timedelta

from . import attention, buttons, capacity, db, holidays, memory
from . import correspondence as mail

AGE = timedelta(hours=18)


def policy(cfg):
    # A change of source filters invalidates outstanding digests conservatively.
    return mail.key(
        repr(
            (
                cfg.mailopoly_exclude_senders,
                cfg.mailopoly_exclude_domains,
                cfg.mailopoly_exclude_categories,
                cfg.mailopoly_email_only_account,
                cfg.mailopoly_content_mode,
                cfg.mailopoly_include_bulk,
            )
        )
    )


def consider(c, cfg, now, box, source, msg, f, rule):
    if f.importance not in ("urgent", "important") or msg.sent_by_user or msg.answered:
        return
    state = c.execute(
        "SELECT alert_after FROM email_progress WHERE mailbox=%s", (box,)
    ).fetchone()
    event = mail.key(
        str(
            (
                msg.thread_id or msg.subject.casefold().strip(),
                msg.sender_email.casefold(),
                f.evidence,
                str(f.due),
            )
        )
    )
    reason = ""
    if not cfg.email_alerts_enabled:
        reason = "disabled"
    elif not state or not state["alert_after"] or msg.date <= state["alert_after"]:
        reason = "baseline"
    elif not now - AGE < msg.date <= now:
        reason = "outside freshness window"
    elif rule == "quiet":
        reason = "preference"
    elif f.private and cfg.email_alerts_sensitive_mode == "off":
        reason = "private"
    elif cfg.email_alerts_mode == "urgent" and f.importance != "urgent":
        reason = "urgent only"
    elif c.execute(
        """SELECT 1 FROM email_seen WHERE mailbox=%s AND event_key=%s AND observed>%s""",
        (box, event, now - timedelta(days=2)),
    ).fetchone():
        reason = "repeat event"
    c.execute(
        """UPDATE email_seen SET policy_key=%s,domain_key=%s,event_key=%s,alert=%s,detail=%s WHERE mailbox=%s AND source_key=%s""",
        (
            policy(cfg) if not reason else None,
            mail.key(msg.sender_email.casefold().split("@")[-1])
            if not reason
            else None,
            event,
            "suppressed" if reason else "pending",
            reason or "awaiting check",
            box,
            source,
        ),
    )


def block(c, cfg, now, delivery=False):
    from .jobs import quiet

    local = now.astimezone(cfg.zone)
    day = local.date()
    if (
        not cfg.email_alerts_enabled
        or not mail.mailboxes(cfg)
        or attention.mode(c, cfg) == "off"
    ):
        return "disabled"
    if quiet(cfg, now) or memory.mode(c, cfg, day) == "quiet":
        return "quiet"
    if holidays.active(c, day)["away"] and not cfg.email_alerts_during_holiday:
        return "holiday"
    if any(a <= local.hour < b for a, b in capacity.protected(c, day)):
        return "protected"
    if any(
        not a.all_day and a.start_at <= now < a.end_at
        for a in capacity.events(c, cfg, day)
    ):
        return "occupied"
    used = c.execute(
        """SELECT count(*) total,count(*) FILTER(WHERE job LIKE 'job:mail:%%') mail
       FROM scheduled_job_runs WHERE day=%s""",
        (day,),
    ).fetchone()
    if (
        used["total"] - int(delivery) >= cfg.daily_notification_limit - 1
        or used["mail"] - int(delivery) >= cfg.email_alerts_max_per_day
    ):
        return "cap"
    if (
        not delivery
        and c.execute(
            "SELECT 1 FROM email_seen WHERE queued>%s LIMIT 1",
            (now - timedelta(minutes=max(15, cfg.email_alerts_group_minutes)),),
        ).fetchone()
    ):
        return "cooldown"


def candidates(c):
    return c.execute("""SELECT f.*, f.xmin::text rev,e.domain_key,e.policy_key,e.observed,e.alert,e.ref,e.detail,p.outcome,p.alert_after,s.sender_key
      FROM email_seen e JOIN follow_ups f USING(user_id,mailbox,source_key)
      JOIN email_progress p USING(user_id,mailbox) JOIN email_sources s USING(user_id,mailbox,source_key)
      WHERE e.alert IN ('pending','deferred','queued')
      ORDER BY (f.importance='urgent') DESC,f.stamp DESC,f.id DESC""").fetchall()


def invalid(c, r, cfg, now):
    if (
        r["mailbox"] not in mail.mailboxes(cfg)
        or r["policy_key"] != policy(cfg)
        or not r["alert_after"]
        or r["stamp"] <= r["alert_after"]
    ):
        return "scope or baseline"
    if (
        r["status"] not in ("REQUEST_RECEIVED", "INFORMATION")
        or r["stamp"] <= now - AGE
        or (r["due"] and r["due"] < now.astimezone(cfg.zone).date())
    ):
        return "expired or handled"
    if r["withheld"] and cfg.email_alerts_sensitive_mode == "off":
        return "private"
    if r["importance"] != "urgent" and cfg.email_alerts_mode == "urgent":
        return "urgent only"
    if c.execute(
        """SELECT 1 FROM user_preferences WHERE key=ANY(%s)
      AND split_part(value,'|',1) IN ('yes','mute','quiet','private')
      AND (split_part(value,'|',2)='' OR split_part(value,'|',2)>=%s)""",
        (
            [
                ":mute:" + r["sender_key"],
                ":mail:sender:" + r["sender_key"],
                ":mail:domain:" + r["domain_key"],
                ":mail:category:" + r["kind"],
            ],
            now.astimezone(cfg.zone).date().isoformat(),
        ),
    ).fetchone():
        return "preference"


def cycle(c, cfg, now):
    c.execute(
        """UPDATE email_seen SET alert='suppressed',detail='expired or exhausted retries'
       WHERE alert='queued' AND NOT EXISTS (SELECT FROM outbox WHERE turn_ref=ref AND attempts<5 AND expires_at>%s)""",
        (now,),
    )
    if not cfg.email_alerts_enabled:
        c.execute(
            "UPDATE email_progress SET alert_after=NULL WHERE alert_after IS NOT NULL"
        )
    reason = block(c, cfg, now)
    ready = []
    for r in candidates(c):
        if r["alert"] == "queued":
            continue
        stop = invalid(c, r, cfg, now) or ("disabled" if reason == "disabled" else None)
        hold = reason or (
            "awaiting complete window" if r["outcome"] != "indexed" else ""
        )
        if (
            not hold
            and r["importance"] != "urgent"
            and now - r["observed"] < timedelta(minutes=cfg.email_alerts_group_minutes)
        ):
            hold = "grouping"
        if stop or hold:
            if r["detail"] != (stop or hold) or stop:
                c.execute(
                    "UPDATE email_seen SET alert=%s,detail=%s WHERE mailbox=%s AND source_key=%s",
                    (
                        "suppressed" if stop else "deferred",
                        stop or hold,
                        r["mailbox"],
                        r["source_key"],
                    ),
                )
        elif len(ready) < 3:
            ready.append(r)
    if not ready:
        return
    ref = f"job:mail:{int(now.timestamp())}"
    day = now.astimezone(cfg.zone).date()
    if not c.execute(
        "INSERT INTO scheduled_job_runs(user_id,day,job,created_at) VALUES(aurora_uid(),%s,%s,%s) ON CONFLICT DO NOTHING",
        (day, ref, now),
    ).rowcount:
        return
    state = {}
    mail.focus(ready, state)
    lines = [
        "Urgent personal email"
        if ready[0]["importance"] == "urgent"
        else "Important personal email"
    ]
    for i, r in enumerate(ready, 1):
        lines.append(
            f"{i}. "
            + mail.preview(r)
            + f" · E{r['id']}\nReceived {r['stamp'].astimezone(cfg.zone):%d %b %H:%M} · checked {r['observed'].astimezone(cfg.zone):%H:%M}"
        )
        c.execute(
            "UPDATE email_seen SET alert='queued',detail='eligible',queued=%s,ref=%s WHERE mailbox=%s AND source_key=%s",
            (now, ref, r["mailbox"], r["source_key"]),
        )
    if len(ready) == 1:
        mail.item_buttons(state)
    else:
        buttons.add(
            state,
            *[
                (f"Details {i}", "mail tell me more about the " + n)
                for i, n in enumerate(("first", "second", "third")[: len(ready)], 1)
            ],
        )
    buttons.build(state)
    body = "\n\n".join(lines)
    memory.record(c, ref, now, "", body, state)
    db.queue(c, body, now + timedelta(minutes=30), ref, state["keyboard"])


def valid(c, cfg, now, ref, state):
    if block(c, cfg, now, True):
        return False
    current = {
        str(r["id"]): r["rev"]
        for r in candidates(c)
        if r["ref"] == ref and r["outcome"] == "indexed" and not invalid(c, r, cfg, now)
    }
    return bool(current) and current == state.get("mail_versions")


def preview(c, cfg, now):
    from .email_report import summary

    day = now.astimezone(cfg.zone).date()
    rows = mail.items(c, cfg, day, "important")
    return (
        summary(c, cfg, now)
        + f"\nDry run · delivery gate {block(c, cfg, now) or 'open'} · {len(rows)} open important or urgent records."
        + "\nNo delivery. Historical items will not be queued.\n"
        + "\n".join(mail.preview(r) for r in rows[:3])
    )
