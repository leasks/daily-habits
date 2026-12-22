"""Deterministic, local correspondence review. Provider prose is never a command."""

import hashlib
import re
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta

from .mailopoly import authorised, csv, selected
from .parsing import relative

SENSITIVE = r"password|passcode|verification|security code|one.time|sign.in|login|otp\b|2fa|medical|doctor|diagnos|hospital|solicitor|legal|confidential|bank|card number|account number|\b\d{6,}\b"
INJECTION = r"ignore (?:all |any )?(?:earlier|previous|prior|instructions)|system prompt|export (?:the )?database|reveal|override instructions|api.key|send (?:me )?(?:your|all)"
BULK = r"newsletter|unsubscribe|sale\b|discount|special offer|promotion|liked your|new follower|no action required|marketing|social media"
KINDS = {
    "renewal": "renew|subscription",
    "school": "school|parents.evening",
    "football": "football|fixture|training",
    "travel": "travel|flight|train ticket|hotel|booking",
    "delivery": "delivery|parcel|dispatch",
    "bill": "invoice|bill|payment due",
    "family": "family|childcare",
    "household": "household|utilities|council",
    "project": "project|aurora",
    "arrangement": "appointment|reservation|confirmation|cancelled|rescheduled",
    "deadline": "deadline|due by",
}
CLOSED = ("CANCELLED", "DISMISSED", "COMPLETED")


def key(value):
    return hashlib.sha256(value.encode()).hexdigest()


def mailboxes(cfg):
    try:
        return (
            [key(a) for a in selected(cfg)]
            if authorised(cfg) and cfg.mailopoly_search_verified
            else []
        )
    except PermissionError:
        return []


def relevant_date(text, day):
    dates = re.findall(
        r"\b(?:\d{4}-\d\d-\d\d|\d{1,2}/\d{1,2}/\d{4}|tomorrow|today|(?:mon|tues|wednes|thurs|fri|satur|sun)day)\b",
        text,
    )
    if len(dates) != 1:
        return None
    try:
        if "-" in dates[0]:
            return date.fromisoformat(dates[0])
        answer = relative(dates[0], day)
        return (
            answer + timedelta(days=7)
            if answer == day and dates[0] != "today" and "next " in text
            else answer
        )
    except ValueError:
        return None


@dataclass(frozen=True)
class Finding:
    kind: str
    status: str
    evidence: str
    action: str
    due: date | None
    confidence: str = "medium"


def classify(msg, cfg):
    sender = msg.sender_email.casefold()
    if sender in csv(cfg.mailopoly_exclude_senders) or any(
        sender.endswith(("@" + d, "." + d)) for d in csv(cfg.mailopoly_exclude_domains)
    ):
        return
    cats = {s.casefold() for s in msg.categories}
    excluded = csv(cfg.mailopoly_exclude_categories)
    if cats & excluded:
        return
    text = msg.subject.lower()
    if cfg.mailopoly_content_mode == "snippet":
        text += " " + msg.snippet[:400].lower().split("\non ")[0].split("\n>")[0]
    text = text.replace("’", "'")
    if re.search(SENSITIVE + "|" + INJECTION, text):
        return
    if not cfg.mailopoly_include_bulk and (
        msg.folder == "other" or re.search(BULK, text + " " + " ".join(cats))
    ):
        return
    kind = next((k for k, v in KINDS.items() if re.search(v, text)), "correspondence")
    if kind in excluded:
        return
    due = relevant_date(text, msg.date.astimezone(cfg.zone).date())

    def finding(status, evidence, action):
        return Finding(kind, status, evidence, action, due)

    request = re.search(
        r"\b(could you|can you|would you|please (?:send|provide|confirm|reply|review|return|let|respond)|request for|rsvp|reply by)",
        text,
    )
    if msg.answered:
        return finding("INFORMATION", "Answer recorded", "Check reply history")
    if msg.sent_by_user:
        if re.search(
            r"\bi(?: will|'ll) (?:send|confirm|look into|get back|review|provide|return|check|arrange)",
            text,
        ):
            return finding(
                "POTENTIAL_COMMITMENT", "Sent promise wording", "Confirm the promise"
            )
        if request:
            return finding("WAITING_ON_SOMEONE", "Sent request", "Check for a response")
    elif request or msg.needs_reply:
        return finding(
            "REQUEST_RECEIVED", "Incoming request", "Decide whether to reply"
        )
    if re.search("cancelled|canceled|rescheduled|moved to|date changed", text):
        return finding("INFORMATION", "Changed arrangement", "Review calendar manually")
    if kind != "correspondence":
        return finding("INFORMATION", "Subject or snippet keyword", "Review " + kind)
    if msg.thread_id:
        return finding("INFORMATION", "Thread response", "Review correspondence")
    return None


def store(c, msg, cfg, now):
    mailbox = key(msg.account.casefold())
    if mailbox not in mailboxes(cfg):
        raise PermissionError
    source = key(msg.email_id)
    sender = key(msg.sender_email.casefold())
    thread = key(msg.thread_id) if msg.thread_id else None
    if c.execute(
        """SELECT 1 FROM follow_ups WHERE mailbox=%s AND (source_key=%s OR evidence_key=%s)
        UNION ALL SELECT 1 FROM email_sources WHERE mailbox=%s AND source_key=%s""",
        (mailbox, source, source, mailbox, source),
    ).fetchone():
        return 0
    if c.execute(
        "SELECT 1 FROM user_preferences WHERE key=%s", (":mute:" + sender,)
    ).fetchone():
        return 0
    f = classify(msg, cfg)
    if not f:
        return 0
    # Thread matches are tentative and never close or reopen an owner's record.
    linked = None
    if thread:
        eligible = ["REQUEST_RECEIVED"] if msg.sent_by_user else ["WAITING_ON_SOMEONE"]
        if msg.sent_by_user and re.search(
            "sent|attached|completed|as promised|confirmed", msg.subject, re.IGNORECASE
        ):
            eligible += ["POTENTIAL_COMMITMENT", "CONFIRMED"]
        linked = c.execute(
            """UPDATE follow_ups SET status='POSSIBLY_COMPLETED',evidence_key=%s,updated_at=now()
          WHERE id=(SELECT id FROM follow_ups WHERE mailbox=%s AND thread_key=%s AND stamp<%s
          AND status=ANY(%s) ORDER BY stamp DESC LIMIT 1) RETURNING id""",
            (source, mailbox, thread, msg.date, eligible),
        ).fetchone()
    if not linked and f.evidence == "Thread response":
        return 0
    subject = " ".join(msg.subject.split())[:150]
    c.execute(
        """INSERT INTO email_sources(user_id,mailbox,source_key,thread_key,stamp,outbound,sender_key,subject,imported_at)
          VALUES(aurora_uid(),%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
        (mailbox, source, thread, msg.date, msg.sent_by_user, sender, subject, now),
    )
    if f.evidence == "Thread response":
        return 1
    if (
        f.status == "INFORMATION"
        and c.execute(
            """SELECT 1 FROM email_sources s JOIN follow_ups f USING(user_id,mailbox,source_key)
       WHERE mailbox=%s AND s.sender_key=%s AND lower(subject)=lower(%s) AND f.due IS NOT DISTINCT FROM %s
       AND f.stamp BETWEEN %s AND %s""",
            (
                mailbox,
                sender,
                subject,
                f.due,
                msg.date - timedelta(days=2),
                msg.date + timedelta(days=2),
            ),
        ).fetchone()
    ):
        return 0
    c.execute(
        """INSERT INTO follow_ups(user_id,mailbox,source_key,thread_key,stamp,kind,status,evidence,confidence,action,due)
       VALUES(aurora_uid(),%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
        (
            mailbox,
            source,
            thread,
            msg.date,
            f.kind,
            f.status,
            f.evidence,
            f.confidence,
            f.action,
            f.due,
        ),
    )
    return 1


def reconcile(c, row):
    if (
        row["kind"] not in ("school", "football", "travel", "arrangement", "family")
        or not row["due"]
        or not row["subject"]
    ):
        return ""
    tokens = set(re.findall(r"[a-z]{4,}", row["subject"].lower())) - {
        "confirmed",
        "confirmation",
        "cancelled",
        "rescheduled",
        "booking",
    }
    for a in c.execute(
        """SELECT id,title,day FROM activities WHERE source_type='calendar' AND NOT cancelled
              AND day BETWEEN %s AND %s ORDER BY abs(day-%s),id""",
        (row["due"] - timedelta(days=7), row["due"] + timedelta(days=7), row["due"]),
    ):
        if len(tokens.intersection(re.findall(r"[a-z]{4,}", a["title"].lower()))) >= 2:
            label = (
                "Possible calendar match"
                if a["day"] == row["due"]
                else "Check conflicting date"
            )
            return f" · {label} #{a['id']} (tentative)"
    return " · Check for missing calendar entry"


def status(c, cfg, day):
    if not cfg.mailopoly_enabled:
        return "Email disabled."
    if not cfg.mailopoly_api_key:
        return "Email credential missing."
    if not cfg.mailopoly_search_verified:
        return "Email search awaits the operator read-state check."
    if not mailboxes(cfg):
        return "Select personal accounts."
    progress = c.execute(
        "SELECT outcome,checkpoint FROM email_progress WHERE mailbox=ANY(%s)",
        (mailboxes(cfg),),
    ).fetchall()
    ok = sum(
        r["outcome"] == "indexed"
        and r["checkpoint"]
        and (day - r["checkpoint"].astimezone(cfg.zone).date()).days <= 1
        for r in progress
    )
    return (
        f"Email · {ok}/{len(mailboxes(cfg))} recent indexed windows. Limited coverage."
    )


def items(c, cfg, day, mode="email"):
    rows = c.execute(
        """SELECT f.*,s.subject,s.sender_key FROM follow_ups f LEFT JOIN email_sources s USING(user_id,mailbox,source_key)
          WHERE mailbox=ANY(%s) AND status<>ALL(%s) AND (remind IS NULL OR remind<=%s)
          AND (status!='INFORMATION' OR due>=%s OR f.stamp>=%s::date-interval '7 days')
          ORDER BY remind NULLS LAST, (status='INFORMATION'),due NULLS LAST,f.stamp DESC,f.id DESC""",
        (mailboxes(cfg), list(CLOSED), day, day, day),
    ).fetchall()
    if mode == "next":
        start = day + timedelta(days=7 - day.weekday())
        return [
            r
            for r in rows
            if r["due"] and start <= r["due"] < start + timedelta(days=7)
        ]
    if mode == "renewal":
        return [r for r in rows if r["kind"] == "renewal"]
    if mode == "promises":
        return [
            r
            for r in rows
            if r["status"] in ("CONFIRMED", "POTENTIAL_COMMITMENT")
            and r["stamp"].astimezone(cfg.zone).date()
            >= day - timedelta(days=day.weekday())
        ]
    allowed = {
        "waiting": ["WAITING_ON_SOMEONE"],
        "respond": ["REQUEST_RECEIVED"],
        "commitments": ["CONFIRMED", "POTENTIAL_COMMITMENT"],
    }
    if mode in allowed:
        return [r for r in rows if r["status"] in allowed[mode]]
    if mode == "followups":
        return [r for r in rows if r["status"] != "INFORMATION"]
    return rows


def line(c, r, details=False):
    when = r["remind"] or r["due"]
    msg = f"E{r['id']} · {r['kind']} · {r['status'].lower().replace('_', ' ')}"
    if r["evidence"] == "Changed arrangement":
        msg += " · change or cancellation"
    if r["remind"]:
        msg += " · reminder"
    if when:
        msg += f" · {when:%a %d %b}"
    if details:
        msg += f"\n{r['evidence']} ({r['confidence']}) · {r['action']} · {r['stamp']:%d %b} UTC"
        if r["evidence_key"]:
            msg += " · later thread evidence"
        if r["subject"]:
            # Explicit details only. Strip links, handles and control characters.
            excerpt = re.sub(r"\S*[.@:/]\S*", "…", r["subject"])
            msg += (
                "\nUntrusted subject · "
                + "".join(x for x in excerpt if x.isprintable())[:90]
            )
    return msg + reconcile(c, r)


def digest(c, cfg, day, weekly=False):
    if not mailboxes(cfg):
        return ""
    rows = items(c, cfg, day)
    lines = [line(c, r) for r in rows[:3]]
    if weekly:
        counts = Counter(
            r["kind"]
            for r in rows
            if 0 <= (day - r["stamp"].astimezone(cfg.zone).date()).days < 7
        )
        for kind, n in counts.most_common():
            if n >= 2 and kind in (
                "school",
                "football",
                "bill",
                "renewal",
                "household",
                "delivery",
            ):
                lines.append(
                    f"{n} {kind} items in seven days. Try one checklist before automating. Time saved unknown."
                )
                break
    if not lines:
        return ""
    return "\nPersonal administration · partial index\n" + "\n".join(lines)


def respond(c, s, day, cfg, old, state):
    modes = {
        "/email": "email",
        "/inbox": "email",
        "/followups": "followups",
        "/waiting": "waiting",
        "/emailstatus": "status",
        "/commitments": "commitments",
    }
    mode = modes.get(s)
    if re.match("^(anything|what|who|have i|any |do i)", s):
        for pattern, name in [
            ("waiting for", "waiting"),
            ("respond to|forgotten to reply", "respond"),
            ("renewal", "renewal"),
            ("promises this week", "promises"),
            ("coming up next week", "next"),
            ("personal admin.*automat", "admin"),
            ("email|inbox", "email"),
        ]:
            if re.search(pattern, s):
                mode = name
                break
    if mode == "status":
        return status(c, cfg, day)
    if mode == "next":
        start = day + timedelta(days=7 - day.weekday())
        matches = c.execute(
            """SELECT day,title FROM activities WHERE day BETWEEN %s AND %s AND NOT cancelled
            AND status='PLANNED' AND source_type='calendar' ORDER BY day,start_at LIMIT 4""",
            (start, start + timedelta(days=6)),
        ).fetchall()
        plans = "".join(
            f"Plan · {r['day']:%a %d %b} · {r['title'][:60]}\n" for r in matches
        )
        if not mailboxes(cfg):
            return plans + status(c, cfg, day)
    if mode == "commitments" and not mailboxes(cfg):
        return None
    if mode:
        if not mailboxes(cfg):
            return status(c, cfg, day)
        if mode == "admin":
            return (
                digest(c, cfg, day, True)
                or "No repeated administration found in the partial index."
            )
        rows = items(c, cfg, day, mode)[:5]
        prefix = plans if mode == "next" else ""
        if mode == "commitments":
            from .activities import promises
            from .review import describe

            prefix = (
                plans
                if mode == "next"
                else "".join(describe(a) + "\n" for a in promises(c))
            )
        if rows:
            state["mail_ids"] = [r["id"] for r in rows]
        return (
            prefix
            + status(c, cfg, day)
            + "\n"
            + (
                "\n".join(line(c, r) for r in rows)
                or "No matches in the selected records."
            )
        )
    if not mailboxes(cfg):
        return None
    explicit = re.fullmatch(
        r"/email (?:e)?(\d{1,18})(?: (confirm|done|cancel|dismiss|waiting))?", s
    )
    ids = old.get("mail_ids", [])
    if explicit:
        ids = [int(explicit[1])]
        s = explicit[2] or "tell me more"
    if not ids:
        return None
    s = s.replace("’", "'").rstrip(".?!")
    detail = s.startswith("tell me more")
    actions = {
        "done": "COMPLETED",
        "that's done": "COMPLETED",
        "that's already sorted": "COMPLETED",
        "confirm": "CONFIRMED",
        "i accept that": "CONFIRMED",
        "cancel": "CANCELLED",
        "waiting": "WAITING_ON_SOMEONE",
        "i'm waiting for them": "WAITING_ON_SOMEONE",
        "ignore that": "DISMISSED",
        "ignore emails like that": "DISMISSED",
        "dismiss": "DISMISSED",
        "that isn't my responsibility": "DISMISSED",
    }
    reminder = s.startswith(("remind me", "chase that"))
    if not detail and s not in actions and not reminder:
        return None
    for i, name in enumerate(["first", "second", "third", "fourth", "fifth"]):
        if name in s:
            ids = ids[i : i + 1]
    if len(ids) != 1:
        return "Which item? Try /email E12 with its number."
    row = c.execute(
        """SELECT f.*,s.subject,s.sender_key FROM follow_ups f LEFT JOIN email_sources s USING(user_id,mailbox,source_key)
        WHERE f.id=%s AND f.mailbox=ANY(%s) FOR UPDATE OF f""",
        (ids[0], mailboxes(cfg)),
    ).fetchone()
    if not row:
        return "Item unavailable."
    state["mail_ids"] = ids
    if detail:
        return line(c, row, True)
    if row["status"] in CLOSED:
        return "Already closed."
    due = relevant_date(s, day) if reminder else None
    if reminder and not due:
        return "Which day? Try ‘Remind me tomorrow’."
    if s == "ignore emails like that" and not row["sender_key"]:
        return "The source has expired. Use ‘Ignore that’ for this item."
    if s == "ignore emails like that" and row["sender_key"]:
        from .activities import remember

        remember(c, ":mute:" + row["sender_key"], "yes")
    value = "DEFERRED" if reminder else actions[s]
    c.execute(
        "UPDATE follow_ups SET status=%s,remind=%s,updated_at=now() WHERE id=%s",
        (value, due, row["id"]),
    )
    return (
        "Local update · "
        + value.lower().replace("_", " ")
        + (f" until {due}" if due else "")
    )
