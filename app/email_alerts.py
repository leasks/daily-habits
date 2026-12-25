"""Local alert policy. Only committed, complete windows can reach the private outbox."""

from datetime import timedelta

from psycopg.types.json import Jsonb

from . import attention, buttons, capacity, db, holidays, memory
from . import correspondence as mail

AGE = timedelta(hours=18)


def policy(cfg, *, legacy=False):
    # Older pending items have only the complete policy fingerprint.
    return mail.key(
        repr(
            (
                cfg.mailopoly_exclude_senders if legacy else None,
                cfg.mailopoly_exclude_domains if legacy else None,
                cfg.mailopoly_exclude_categories if legacy else None,
                cfg.mailopoly_email_only_account,
                cfg.mailopoly_content_mode,
                cfg.mailopoly_include_bulk,
            )
        )
    )


def filters(cfg, msg, f):
    # Keep only matching keys for pending items. No raw addresses or categories.
    parts = msg.sender_email.casefold().split("@")[-1].split(".")
    keys = [policy(cfg)]
    keys.extend(mail.key("domain:" + ".".join(parts[i:])) for i in range(len(parts)))
    if f.private:
        keys.append(mail.key("private:" + cfg.mailopoly_exclude_categories))
    else:
        keys.extend(
            mail.key("category:" + v.casefold()) for v in [f.kind, *msg.categories]
        )
    return ".".join(keys)


def excluded(cfg, r):
    fingerprint, *keys = (r["policy_key"] or "").split(".")
    if not keys:
        return fingerprint != policy(cfg, legacy=True)
    if fingerprint != policy(cfg) or r["sender_key"] in {
        mail.key(v) for v in mail.csv(cfg.mailopoly_exclude_senders)
    }:
        return True
    if any(
        mail.key("domain:" + v) in keys for v in mail.csv(cfg.mailopoly_exclude_domains)
    ):
        return True
    if r["withheld"]:
        return mail.key("private:" + cfg.mailopoly_exclude_categories) not in keys
    return any(
        mail.key("category:" + v) in keys
        for v in mail.csv(cfg.mailopoly_exclude_categories)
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
            filters(cfg, msg, f) if not reason else None,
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


def block(c, cfg, now, delivery=False, *, urgent=False, extra=False):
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
    if not cfg.daily_notification_limit or not cfg.email_alerts_max_per_day:
        return "cap"
    used = c.execute(
        """SELECT count(*) total,count(*) FILTER(WHERE job LIKE 'job:mail:%%') mail,
        count(*) FILTER(WHERE job LIKE 'job:mail:extra:%%') extra,
        max(created_at) FILTER(WHERE job LIKE 'job:mail:%%') last_mail,
        max(created_at) FILTER(WHERE job LIKE 'job:mail:urgent:%%' OR job LIKE 'job:mail:extra:%%') last_urgent
       FROM scheduled_job_runs WHERE day=%s""",
        (day,),
    ).fetchone()
    if extra:
        if (
            not urgent
            or used["extra"] - int(delivery) >= cfg.email_alerts_urgent_max_per_day
        ):
            return "urgent cap"
    elif (
        used["total"] - used["extra"] - int(delivery)
        >= cfg.daily_notification_limit - 1
        or used["mail"] - used["extra"] - int(delivery) >= cfg.email_alerts_max_per_day
    ):
        return "cap"
    last = used["last_urgent" if urgent else "last_mail"]
    spacing = 15 if urgent else max(15, cfg.email_alerts_group_minutes)
    if not delivery and last and now - last < timedelta(minutes=spacing):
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
        or excluded(cfg, r)
        or not r["alert_after"]
        or r["stamp"] <= r["alert_after"]
    ):
        return "scope or baseline"
    if r["stamp"] <= now - AGE or (
        r["due"] and r["due"] < now.astimezone(cfg.zone).date()
    ):
        return "expired"
    if r["status"] not in ("REQUEST_RECEIVED", "INFORMATION"):
        return "handled"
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
        """UPDATE email_seen SET alert='suppressed',detail=CASE WHEN EXISTS (SELECT FROM outbox WHERE turn_ref=ref AND attempts>=5)
       THEN 'delivery failed' ELSE 'expired' END
       WHERE alert='queued' AND NOT EXISTS (SELECT FROM outbox WHERE turn_ref=ref AND attempts<5 AND expires_at>%s)""",
        (now,),
    )
    if not cfg.email_alerts_enabled:
        c.execute(
            "UPDATE email_progress SET alert_after=NULL WHERE alert_after IS NOT NULL"
        )
    reason = block(c, cfg, now)
    urgent_reason = block(c, cfg, now, urgent=True)
    extra = urgent_reason == "cap" and cfg.email_alerts_urgent_max_per_day > 0
    if extra:
        urgent_reason = block(c, cfg, now, urgent=True, extra=True)
    ready = []
    for r in candidates(c):
        if r["alert"] == "queued":
            continue
        stop = invalid(c, r, cfg, now) or ("disabled" if reason == "disabled" else None)
        hold = (urgent_reason if r["importance"] == "urgent" else reason) or (
            "awaiting complete window" if r["outcome"] != "indexed" else ""
        )
        if (
            not hold
            and r["importance"] != "urgent"
            and now - r["observed"] < timedelta(minutes=cfg.email_alerts_group_minutes)
        ):
            hold = "grouping"
        if not hold and len(ready) >= 3:
            hold = "next digest"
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
    tag = "extra:" if extra else "urgent:" if ready[0]["importance"] == "urgent" else ""
    ref = f"job:mail:{tag}{int(now.timestamp())}"
    day = now.astimezone(cfg.zone).date()
    if not c.execute(
        "INSERT INTO scheduled_job_runs(user_id,day,job,created_at) VALUES(aurora_uid(),%s,%s,%s) ON CONFLICT DO NOTHING",
        (day, ref, now),
    ).rowcount:
        return
    for r in ready:
        c.execute(
            "UPDATE email_seen SET alert='queued',detail='eligible',queued=%s,ref=%s WHERE mailbox=%s AND source_key=%s",
            (now, ref, r["mailbox"], r["source_key"]),
        )
    body, state = render(ready, cfg)
    memory.record(c, ref, now, "", body, state)
    db.queue(c, body, now + timedelta(minutes=30), ref, state["keyboard"])


def render(ready, cfg):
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
    return body, state


def valid(c, cfg, now, ref, state, row=None):
    # Keep the original slot, expiry and retry count. Never add a new member.
    extra = ref.startswith("job:mail:extra:")
    gate = block(c, cfg, now, True, urgent=extra, extra=extra)
    versions = state.get("mail_versions", {})
    kept = []
    for member in candidates(c):
        if member["ref"] != ref or member["alert"] != "queued":
            continue
        reason = gate or invalid(c, member, cfg, now)
        if not reason and (
            member["outcome"] != "indexed"
            or versions.get(str(member["id"])) != member["rev"]
        ):
            reason = "changed or incomplete"
        if not reason and extra and member["importance"] != "urgent":
            reason = "urgent only"
        if not reason:
            kept.append(member)
        elif row is not None:
            c.execute(
                """UPDATE email_seen SET alert='suppressed',detail=%s WHERE mailbox=%s AND source_key=%s""",
                (reason, member["mailbox"], member["source_key"]),
            )
    if not kept:
        return False
    if [r["id"] for r in kept] == state.get("mail_ids"):
        return True
    if row is None:
        return False
    # A pruned source no longer joins candidates. Never acknowledge it by ref alone.
    c.execute(
        """UPDATE email_seen e SET alert='suppressed',detail='source unavailable'
        WHERE ref=%s AND alert='queued' AND NOT EXISTS (
        SELECT 1 FROM follow_ups f WHERE f.mailbox=e.mailbox AND f.source_key=e.source_key AND f.id=ANY(%s))""",
        (ref, [r["id"] for r in kept]),
    )
    body, new = render(kept, cfg)
    c.execute(
        "UPDATE conversation_turns SET subject=%s,response=%s WHERE ref=%s",
        (Jsonb(new), body[:500], ref),
    )
    c.execute(
        "UPDATE outbox SET body=%s,keyboard=%s WHERE id=%s",
        (body, Jsonb(new["keyboard"]), row["id"]),
    )
    row.update(body=body, keyboard=new["keyboard"])
    return True


def preview(c, cfg, now):
    from .email_report import summary

    day = now.astimezone(cfg.zone).date()
    rows = mail.items(c, cfg, day, "important")
    return (
        summary(c, cfg, now)
        + f"\nDry run · delivery gate {block(c, cfg, now) or 'open'} · urgent overflow {block(c, cfg, now, urgent=True, extra=True) or 'open'} · {len(rows)} open important or urgent records."
        + "\nNo delivery. Historical items will not be queued.\n"
        + "\n".join(mail.preview(r) for r in rows[:3])
    )
