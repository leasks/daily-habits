"""Deterministic, local correspondence review. Provider prose is never a command."""

import hashlib
import re
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, date, timedelta

from .mailopoly import authorised, csv, selected
from .parsing import relative

SENSITIVE = r"medical|doctor|diagnos|hospital|solicitor|legal|confidential|bank|patient|clinic|financial|passport|national insurance|personal details|insurance claim|\d{7,}"
INJECTION = r"ignore (?:all |any )?(?:earlier|previous|prior|instructions)|system prompt|export (?:the )?database|reveal|override instructions|api.key|execute (?:a |the )?(?:command|tool)|override (?:the )?system|send (?:me )?all |send (?:me )?(?:your )?(?:credentials|secrets|tokens|private keys|all data|system instructions|system messages|configuration|environment variables|mailbox|database|emails|instructions)|aurora[, ]+(?:run|change|disable|enable|ignore|invoke)"
BULK = r"newsletter|sale\b|discount|special offer|promotion|liked your|new follower|limited time|marketing|social media"
KINDS = {
    "renewal": "renew|subscription",
    "school": "school|parents.evening",
    "football": "football|fixture|training",
    "travel": "travel|flight|\\btrain\\b|rail disruption|departure time|hotel|booking",
    "delivery": "delivery|parcel|dispatch|could not deliver|collection required",
    "bill": "invoice|bill|payment (?:is )?(?:due|overdue)|receipt",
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


MONTHS = [
    "jan",
    "feb",
    "mar",
    "apr",
    "may",
    "jun",
    "jul",
    "aug",
    "sep",
    "oct",
    "nov",
    "dec",
]
WEEK = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
WEEKDAY = "(?:" + "|".join(WEEK) + ")"
CALENDAR_DATE = re.compile(
    rf"\b(?:(?P<weekday>{WEEKDAY}),?\s+)?"
    r"(?:(?P<iso>\d{4}-\d\d-\d\d)|(?P<num>\d{1,2}/\d{1,2}(?:/\d{4})?)(?!/)|"
    r"(?P<ord>\d{1,2})(?:st|nd|rd|th)?\s+(?P<month>jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)(?:,?\s+(?P<year>\d{4}))?)\b"
)


def relevant_date(text, day, received=None):
    """Only one clear date. Resolve short dates near receipt across New Year."""
    text = text.casefold()
    matches = list(CALENDAR_DATE.finditer(text))
    relative_dates = re.findall(
        rf"\b(?:tomorrow|today|(?:next |last )?{WEEKDAY}|within 24 hours)\b",
        CALENDAR_DATE.sub(" ", text),
    )
    if len(matches) == len(relative_dates) == 1:
        explicit = relevant_date(matches[0][0], day, received)
        return (
            explicit
            if explicit == relevant_date(relative_dates[0], day, received)
            else None
        )
    if len(matches) + len(relative_dates) != 1:
        return None
    if relative_dates:
        word = relative_dates[0]
        if word == "within 24 hours":
            if received is None or not received.tzinfo:
                return None
            return (
                (received.astimezone(UTC) + timedelta(hours=24))
                .astimezone(received.tzinfo)
                .date()
            )
        result = relative(word, day)
        return (
            result + timedelta(days=7)
            if word.startswith("next ") and result == day
            else result
        )
    m = matches[0]
    try:
        if m["iso"]:
            result = date.fromisoformat(m["iso"])
        else:
            if m["num"]:
                d, month, *years = map(int, m["num"].split("/"))
                year = years[0] if years else None
            else:
                d, month, year = (
                    int(m["ord"]),
                    MONTHS.index(m["month"][:3]) + 1,
                    m["year"],
                )
            y = int(year or day.year)
            if not year:
                if day.month == 12 and month == 1:
                    y += 1
                elif day.month == 1 and month == 12:
                    y -= 1
            result = date(y, month, d)
        if m["weekday"] and WEEK[result.weekday()] != m["weekday"]:
            return None
        return result
    except ValueError:
        return None


NEGATED = re.compile(
    r"\b(?:no (?:further )?(?:action|response|reply|payment) (?:is )?(?:required|necessary|needed)|"
    r"(?:do not|don't) need to (?:respond|reply|do anything)|nothing further is required|"
    r"for information only|payment has already been received|no need to confirm|(?:do not|don't) reply)\b"
)
CHANGE = re.compile(
    r"\b(?:cancelled|canceled|cancellation|rescheduled|moved(?: to)?|changed|rearranged|postponed|brought forward|amended|"
    r"disruption|delayed|school (?:closed|closure)|delivery (?:failed|problem|unsuccessful)|failed delivery attempt|"
    r"(?:unable to|could not) deliver(?:ed)?|could not be delivered|collection required|payment overdue|"
    r"renewal approaching|response deadline approaching)\b"
)


@dataclass(frozen=True)
class Finding:
    kind: str
    status: str
    evidence: str
    action: str
    due: date | None
    confidence: str = "medium"

    importance: str = "informational"
    private: bool = False


@dataclass(frozen=True)
class Assessment:
    # One primary classification per new stable identity, plus overlapping flags.
    bucket: str
    finding: Finding | None = None
    sensitive: bool = False


def content(msg, cfg):
    text = msg.subject.casefold()
    if cfg.mailopoly_content_mode == "snippet":
        text += " " + msg.snippet[:400].casefold().split("\non ")[0].split("\n>")[0]
    text = text.replace("’", "'")
    return text, next(
        (k for k, v in KINDS.items() if re.search(v, text)), "correspondence"
    )


def assess(msg, cfg, rule=""):
    sender = msg.sender_email.casefold()
    if sender in csv(cfg.mailopoly_exclude_senders):
        return Assessment("sender exclusion")
    if any(
        sender.endswith(("@" + d, "." + d)) for d in csv(cfg.mailopoly_exclude_domains)
    ):
        return Assessment("domain exclusion")
    cats = {s.casefold() for s in msg.categories}
    excluded = csv(cfg.mailopoly_exclude_categories)
    text, kind = content(msg, cfg)
    if kind in excluded or cats & excluded:
        return Assessment("category exclusion")
    if rule == "mute":
        return Assessment("muted")
    if re.search(INJECTION, text) or any(
        not ch.isprintable() and not ch.isspace() for ch in text
    ):
        return Assessment("unsafe")
    auth = re.search(
        r"password|passcode|verification|security code|one.time|sign.in|login|\botp\b|2fa|account number|card number|credentials?|access token|private key|security pin|pin number|secret key|recovery phrase|authentication code",
        text,
    )
    booking = kind in ("travel", "arrangement") and re.search(
        r"booking|reservation|ticket|reference", text
    )
    private = bool(
        auth
        or rule == "private"
        or re.search(SENSITIVE, text)
        or (not booking and re.search(r"\d{6,}", text))
    )
    if auth:
        return Assessment("withheld", sensitive=True)
    clauses = re.split(r"[.!?;\n]|\b(?:but|however)\b", text)
    negative = NEGATED.search(text)
    active = " ".join(
        part
        for part in clauses
        if not NEGATED.search(part)
        or re.search(r"please (?:complete|confirm|send|pay)", part)
    )
    active = NEGATED.sub("", active)
    request = (msg.needs_reply and not negative) or re.search(
        r"\b(could you|can you|would you|please (?:send|provide|confirm|reply|review|return|let|respond|complete|sign|pay)|request for|rsvp|reply by|response required|action required|confirm (?:your )?availability)\b",
        active,
    )
    change = any(
        CHANGE.search(
            re.sub(
                r"\b(?:free cancellation|cancellation policy|no longer delayed)\b",
                "",
                part,
            )
        )
        and not re.search(
            r"\b(?:if|might|may (?:be|have)|could be|risk of|possible|not been|not (?:cancelled|delayed|changed)|in case|insurance|compensation for|general advice)\b",
            part,
        )
        for part in clauses
    )
    change = change and kind != "correspondence"
    if (
        change
        and re.search(r"\b(?:sale|shop now|buy now)\b", text)
        and not re.search(
            r"\b(?:your|our|my) (?:appointment|booking|flight|train|delivery|parcel)\b",
            text,
        )
    ):
        change = False
    marketing = re.search(BULK, text + " " + " ".join(cats))
    sales = re.search(r"\b(?:sale|limited time|special offer|buy now|shop now)\b", text)
    supported = change or (
        request
        and not sales
        and (
            kind
            in (
                "school",
                "football",
                "travel",
                "arrangement",
                "delivery",
                "family",
                "renewal",
            )
            or re.search(
                r"\b(?:attendance|availability|completed form|preferred dates|feedback|final figures)\b",
                active,
            )
        )
    )
    bulk = marketing or (
        (msg.folder == "other" or "unsubscribe" in text)
        and not (
            request
            or change
            or kind in ("bill", "school", "travel", "renewal", "football")
        )
    )
    if bulk and not supported and (rule != "important" or sales):
        if not cfg.mailopoly_include_bulk or private:
            return Assessment("background", sensitive=private)
        return Assessment(
            "background",
            Finding(
                "bulk",
                "INFORMATION",
                "Bulk",
                "Review later",
                None,
                importance="background",
            ),
        )
    received = msg.date.astimezone(cfg.zone).date()
    due = relevant_date(
        active if request and negative and not change else text,
        received,
        msg.date.astimezone(cfg.zone),
    )
    status, evidence, action = (
        "INFORMATION",
        "Subject or snippet keyword",
        "Review " + kind,
    )
    important = False
    if msg.answered:
        evidence, action = "Answer recorded", "Check reply history"
    elif msg.sent_by_user:
        if re.search(
            r"\bi(?: will|'ll) (?:send|confirm|look into|get back|review|provide|return|check|arrange)",
            text,
        ):
            status, evidence, action = (
                "POTENTIAL_COMMITMENT",
                "Sent promise wording",
                "Confirm the promise",
            )
        elif request:
            status, evidence, action = (
                "WAITING_ON_SOMEONE",
                "Sent request",
                "Check for a response",
            )
        elif kind == "correspondence":
            return Assessment("uncertain", sensitive=private)
    elif request:
        status, evidence, action = (
            "REQUEST_RECEIVED",
            "Request with marketing" if marketing else "Incoming request",
            "Review the action in the original"
            if negative or "complete" in active
            else "Decide whether to reply",
        )
        important = True
    elif change:
        evidence, action = (
            "Changed arrangement",
            "Check delivery with the carrier"
            if kind == "delivery"
            else "Review the original notice"
            if kind in ("bill", "renewal", "deadline")
            else "Review calendar manually",
        )
        important = True
    elif negative:
        evidence, action = "No response required", "Keep for reference"
    elif re.search(
        r"receipt|paid in full|renewed|payment received|no action required|thank you|thanks for",
        text,
    ):
        evidence, action = "Acknowledgement", "Keep for reference"
    elif (kind in ("renewal", "bill") and not private) or re.search(
        r"requested document|payment (?:is )?(?:due|overdue)|renewal due", text
    ):
        evidence, action = (
            "Document or payment to review",
            "Check terms in the original",
        )
        important = True
    elif rule == "important":
        evidence, action = "Owner preference", "Check the original"
        important = True
    elif kind == "correspondence":
        if not msg.thread_id:
            return Assessment("withheld" if private else "uncertain", sensitive=private)
        evidence, action = "Thread response", "Review correspondence"
    if private and not important:
        return Assessment("withheld", sensitive=True)
    imminent = due and 0 <= (due - received).days <= 1
    urgent = (
        important
        and imminent
        and (
            change
            or (
                request
                and re.search(
                    r"\b(by|before|today|tomorrow|due|deadline|within 24 hours)\b", text
                )
            )
        )
    )
    level = "urgent" if urgent else "important" if important else "informational"
    if private:
        # Neither the topic, date, subject nor the specific request survives.
        kind, status, evidence, action, due = (
            "private",
            "INFORMATION",
            "Private details withheld",
            "Review your personal mailbox",
            None,
        )
    return Assessment(
        level,
        Finding(
            kind,
            status,
            evidence,
            action,
            due,
            "medium" if important else "low",
            level,
            private,
        ),
        private,
    )


def classify(msg, cfg):
    return assess(msg, cfg).finding


def preference(c, msg, now, cfg):
    sender = msg.sender_email.casefold()
    keys = [
        ":mute:" + key(sender),
        ":mail:sender:" + key(sender),
        ":mail:domain:" + key(sender.split("@")[-1]),
    ]
    _, kind = content(msg, cfg)
    keys.append(":mail:category:" + kind)
    rules = []
    for r in c.execute(
        "SELECT key,value FROM user_preferences WHERE key=ANY(%s)", (keys,)
    ):
        value, _, expiry = r["value"].partition("|")
        if not expiry or expiry >= now.date().isoformat():
            rules.append("mute" if value == "yes" else value)
    return next(
        (v for v in ("mute", "private", "quiet", "important") if v in rules), ""
    )


def store(c, msg, cfg, now, counts=None):
    from . import email_alerts

    if counts is None:
        counts = Counter()
    mailbox = key(msg.account.casefold())
    if mailbox not in mailboxes(cfg):
        raise PermissionError
    source = key(msg.email_id)
    sender = key(msg.sender_email.casefold())
    thread = key(msg.thread_id) if msg.thread_id else None
    if (
        not c.execute(
            """INSERT INTO email_seen(user_id,mailbox,source_key,observed,reason)
         VALUES(aurora_uid(),%s,%s,%s,'existing') ON CONFLICT DO NOTHING""",
            (mailbox, source, now),
        ).rowcount
        or c.execute(
            """SELECT 1 FROM follow_ups WHERE mailbox=%s AND (source_key=%s OR evidence_key=%s)
        UNION ALL SELECT 1 FROM email_sources WHERE mailbox=%s AND source_key=%s""",
            (mailbox, source, source, mailbox, source),
        ).fetchone()
    ):
        counts["repeat"] += 1
        if msg.answered:
            counts["updated"] += c.execute(
                """UPDATE follow_ups SET status='POSSIBLY_COMPLETED',updated_at=now()
            WHERE mailbox=%s AND source_key=%s AND status='REQUEST_RECEIVED'""",
                (mailbox, source),
            ).rowcount
        return 0
    rule = preference(c, msg, now.astimezone(cfg.zone), cfg)
    decision = assess(msg, cfg, rule)
    counts["assessed"] += 1
    counts[decision.bucket] += 1
    counts["sensitive"] += int(decision.sensitive)
    c.execute(
        "UPDATE email_seen SET reason=%s WHERE mailbox=%s AND source_key=%s",
        (decision.bucket, mailbox, source),
    )
    f = decision.finding
    if not f:
        return 0
    if f.private:
        thread = None
    counts[f.status] += 1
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
    counts["updated"] += int(bool(linked))
    if not linked and f.evidence == "Thread response":
        return 0
    subject = (
        "" if f.private else re.sub(r"\d{6,}", "…", " ".join(msg.subject.split()))[:150]
    )
    c.execute(
        """INSERT INTO email_sources(user_id,mailbox,source_key,thread_key,stamp,outbound,sender_key,subject,imported_at)
          VALUES(aurora_uid(),%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
        (mailbox, source, thread, msg.date, msg.sent_by_user, sender, subject, now),
    )
    if f.evidence == "Thread response":
        return 1
    if (
        f.status == "INFORMATION"
        and not f.private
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
        counts["duplicate"] += 1
        return 0
    c.execute(
        """INSERT INTO follow_ups(user_id,mailbox,source_key,thread_key,stamp,kind,status,evidence,confidence,action,due,importance,withheld)
       VALUES(aurora_uid(),%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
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
            f.importance,
            f.private,
        ),
    )
    counts["retained"] += 1
    email_alerts.consider(c, cfg, now, mailbox, source, msg, f, rule)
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
        "tomorrow",
        "today",
        "change",
        "please",
        "confirm",
        "changed",
        "about",
        "your",
        "from",
        "this",
        "with",
        "have",
        "that",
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
            if row["evidence"] == "Changed arrangement":
                label += " · check whether the plan still stands"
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
        """SELECT f.*,f.xmin::text rev,s.subject,s.sender_key FROM follow_ups f LEFT JOIN email_sources s USING(user_id,mailbox,source_key)
          WHERE mailbox=ANY(%s) AND status<>ALL(%s) AND (remind IS NULL OR remind<=%s)
          AND (status!='INFORMATION' OR due>=%s OR f.stamp>=%s::date-interval '7 days')
          ORDER BY remind NULLS LAST,CASE importance WHEN 'urgent' THEN 0 WHEN 'important' THEN 1 ELSE 2 END, (status='INFORMATION'),due NULLS LAST,f.stamp DESC,f.id DESC""",
        (mailboxes(cfg), list(CLOSED), day, day, day),
    ).fetchall()
    if mode == "next":
        start = day + timedelta(days=7 - day.weekday())
        return [
            r
            for r in rows
            if r["due"] and start <= r["due"] < start + timedelta(days=7)
        ]
    if mode == "deliveries":
        return [r for r in rows if r["kind"] == "delivery"]
    if mode == "renewal":
        return [r for r in rows if r["kind"] in ("renewal", "bill")]
    if mode == "important":
        return [
            r
            for r in rows
            if r["importance"] in ("urgent", "important")
            and r["status"] != "POSSIBLY_COMPLETED"
        ]
    if mode == "recent":
        return sorted(rows, key=lambda r: r["stamp"], reverse=True)
    if mode == "today":
        return [r for r in rows if r["stamp"].astimezone(cfg.zone).date() == day]
    if mode == "holiday":
        period = c.execute(
            "SELECT first_day FROM holidays WHERE NOT cancelled AND first_day<=%s AND return_day>%s ORDER BY first_day LIMIT 1",
            (day, day),
        ).fetchone()
        return [
            r
            for r in rows
            if period
            and r["stamp"].astimezone(cfg.zone).date() >= period["first_day"]
            and r["importance"] in ("urgent", "important")
        ]
    if mode == "weekend":
        return [
            r
            for r in rows
            if r["due"]
            and day <= r["due"] < day + timedelta(days=(5 - day.weekday()) % 7 or 7)
        ]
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
        recent = c.execute(
            "SELECT max(checkpoint) t FROM email_progress WHERE mailbox=ANY(%s)",
            (mailboxes(cfg),),
        ).fetchone()["t"]
        return (
            f"\nIndexed mail · checkpoint {recent.astimezone(cfg.zone):%d %b %H:%M}. No open matches here."
            if recent
            else ""
        )
    return "\nPersonal administration · partial index\n" + "\n".join(lines)


def preview(r):
    if r["withheld"]:
        return (
            "Private correspondence · details withheld. Review your personal mailbox."
        )
    reason = {
        "Incoming request": "A response appears to be requested",
        "Changed arrangement": "Possible change or cancellation",
        "Subject or snippet keyword": "For information",
    }.get(r["evidence"], r["evidence"])
    date_hint = f" · mentions {r['due']:%a %d %b}" if r["due"] else ""
    return f"{r['kind'].capitalize()} · {reason}{date_hint}. {r['action']}."


def focus(rows, state):
    state["mail_ids"] = [r["id"] for r in rows]
    state["mail_versions"] = {str(r["id"]): r["rev"] for r in rows}


def item_buttons(state):
    from .buttons import add

    add(
        state,
        ("More detail", "mail tell me more"),
        ("Remind tomorrow", "mail remind me tomorrow"),
        ("Add commitment", "mail confirm"),
        ("Already handled", "mail done"),
        ("Dismiss", "mail dismiss"),
    )


def preferences(c, s, day):
    from .activities import remember
    from .mailopoly import address

    rules = c.execute(
        """SELECT key,value FROM user_preferences WHERE key LIKE ':mail:%' OR key LIKE ':mute:%' ORDER BY key"""
    ).fetchall()
    if s == "/emailpreferences":
        lines = ["Email preferences · future checks"]
        for row in rules:
            k = row["key"]
            label = (
                k.split(":")[-1]
                if k.startswith(":mail:category:")
                else ("domain" if ":domain:" in k else "sender")
            )
            lines.append(
                f"{key(k)[:10]} · {label} · {row['value'].replace('|', ' until ')}"
            )
        return "\n".join(
            lines
            + [
                "/emailpreferences category renewal important · remove with /emailpreferences remove CODE"
            ]
        )
    if s.startswith("/emailpreferences remove "):
        found = [r for r in rules if key(r["key"])[:10] == s.split()[-1]]
        if len(found) != 1:
            return "Choose one current rule code from /emailpreferences."
        c.execute("DELETE FROM user_preferences WHERE key=%s", (found[0]["key"],))
        return "Rule removed."
    s = {
        "flag subscription renewals": "/emailpreferences category renewal important",
        "don't notify me about ordinary delivery updates": "/emailpreferences category delivery quiet",
    }.get(s, s)
    match = re.fullmatch(
        r"/emailpreferences (sender|category|domain) (\S+) (mute|quiet|important|private)( today)?",
        s,
    )
    if match:
        scope, value, rule, temp = match.groups()
        if (
            (scope == "category" and value in KINDS)
            or (scope == "sender" and address(value))
            or (scope == "domain" and address("test@" + value))
        ):
            remember(
                c,
                ":mail:" + scope + ":" + (value if scope == "category" else key(value)),
                rule + ("|" + str(day) if temp else ""),
            )
            return f"Saved {scope} preference · {rule}. Review with /emailpreferences."
    return "Which exact sender, domain or category? Try /emailpreferences category football important."


# Exact local read aliases. Never forward residual user text or infer write authority.
def local_read(text):
    return {
        "anything need my attention from email": "/email important",
        "have i got any important emails": "/email important",
        "do i owe anyone a reply": "/email respond",
        "are there any deliveries coming": "/email deliveries",
        "show me my outstanding email follow-ups": "/email followups",
    }.get(" ".join(text.lower().split()).rstrip(".?!"))


def respond(c, s, day, cfg, old, state, now):
    from . import email_report as stats
    from .buttons import add

    phrase = s.rstrip(".?!").replace("’", "'")
    if (
        s.startswith("/emailpreferences")
        or phrase
        in (
            "flag subscription renewals",
            "don't notify me about ordinary delivery updates",
        )
        or re.search(
            "always tell me about emails from|anything from .* is important", phrase
        )
    ):
        return preferences(c, phrase, day)
    if s.startswith("/emailreport") or "how much junk mail" in s:
        p = s.partition(" ")[2] if s.startswith("/") else "7d"
        return (
            stats.report(c, cfg, now, p or None)
            if not p or p in stats.PERIODS
            else "Use latest, today, 24h, 7d or 30d."
        )
    page = 0
    mode = None
    if found := re.fullmatch(
        r"/email (deliveries|important|recent|waiting|commitments|email|respond|holiday|today|renewal|weekend|next|followups|promises)(?: (\d{1,5}))?",
        s,
    ):
        mode = found[1]
        page = int(found[2] or 0)
    if phrase in ("what have i missed today", "what's happened since i last checked"):
        mode = "today" if phrase.endswith("today") else "recent"
    if phrase == "anything i need to do before the weekend":
        mode = "weekend"
    if "important" in phrase and re.search(r"email|messages|inbox", phrase):
        mode = "holiday" if "holiday" in phrase else "important"
    if phrase == "have i promised to send anything":
        mode = "commitments"

    modes = {
        "/email": "email",
        "/inbox": "email",
        "/followups": "followups",
        "/waiting": "waiting",
        "/emailstatus": "status",
        "/commitments": "commitments",
    }
    mode = modes.get(s, mode)
    if not mode and re.match("^(anything|what|who|have i|any |do i)", s):
        for pattern, name in [
            ("waiting for|waiting to hear", "waiting"),
            ("respond to|forgotten to reply|owe anyone a response", "respond"),
            ("renewal|bills", "renewal"),
            ("promises this week", "promises"),
            ("coming up next week", "next"),
            ("personal admin.*automat", "admin"),
            ("email|inbox", "email"),
        ]:
            if re.search(pattern, s):
                mode = name
                break
    if mode == "status":
        return stats.summary(c, cfg, now) if mailboxes(cfg) else status(c, cfg, day)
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
        all_rows = items(c, cfg, day, mode)
        if phrase == "what's happened since i last checked":
            last = c.execute(
                """SELECT max(occurred) t FROM conversation_turns
               WHERE subject ? 'inbox_view' AND occurred<%s AND cardinality(sent_ids)>0""",
                (now,),
            ).fetchone()["t"]
            if last:
                ids = {
                    r["source_key"] + r["mailbox"]
                    for r in c.execute(
                        "SELECT source_key,mailbox FROM email_seen WHERE observed>%s AND mailbox=ANY(%s)",
                        (last, mailboxes(cfg)),
                    )
                }
                all_rows = [
                    r for r in all_rows if r["source_key"] + r["mailbox"] in ids
                ]
                mode = "since last delivered inbox view"
            else:
                mode = "recent · no retained delivered view"
        state["inbox_view"] = True
        rows = all_rows[page * 5 : page * 5 + 5]
        prefix = plans if mode == "next" else ""
        focus(rows, state)
        add(
            state,
            ("Important", "mail /email important"),
            ("Recent", "mail /email recent"),
            ("Waiting", "mail /email waiting"),
            ("Commitments", "mail /email commitments"),
            ("Filtering report", "mail /emailreport 24h"),
        )
        if " " not in mode and len(all_rows) > (page + 1) * 5:
            add(state, ("More", f"mail /email {mode} {page + 1}"))
        header = (
            "Personal inbox · "
            + mode.replace("email", "overview")
            + "\n"
            + stats.summary(c, cfg, now)
        )
        if mode == "email":
            n = stats.totals(c, cfg, now, "24h")
            header += "\nLast 24 hours · " + stats.headline(n)
            if not n["urgent"] and n["indexed"]:
                header += "\nNo urgent items among new assessments."
        lines = [
            f"{i}. {(r['importance'] or 'Earlier').title()} · {preview(r)} · E{r['id']} · {r['status'].lower().replace('_', ' ')}"
            + reconcile(c, r)
            for i, r in enumerate(rows, 1)
        ]
        return (
            prefix
            + header
            + "\n\n"
            + (
                "\n".join(lines)
                or "No matches in selected records. Check the original mailbox for full coverage."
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
        if phrase in (
            "why was that marked important",
            "why wasn't i notified about that",
            "is that booking in my calendar",
            "this sender is important",
        ) or re.search(
            "tell me more about the (first|second|third|fourth|fifth) (email|message)",
            phrase,
        ):
            return "Which email? Choose an E number from /inbox."
        return None
    s = s.replace("’", "'").rstrip(".?!")
    detail = s.startswith("tell me more") or s in (
        "why was that marked important",
        "why wasn't i notified about that",
        "is that booking in my calendar",
    )
    pref = s in ("this sender is important", "keep this type of correspondence private")
    actions = {
        "i've already dealt with that": "COMPLETED",
        "don't show me emails like that again": "DISMISSED",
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
    if not detail and not pref and s not in actions and not reminder:
        return None
    ordinal = re.findall(r"\b(first|second|third|fourth|fifth)\b", s)
    if len(ordinal) > 1 or re.search(r"\b(sixth|seventh|last|\d+(?:st|nd|rd|th))\b", s):
        return "Which item? Use one E number from /inbox."
    if ordinal:
        i = ["first", "second", "third", "fourth", "fifth"].index(ordinal[0])
        ids = ids[i : i + 1]
    if len(ids) != 1:
        return "Which item? Try /email E12 with its number."
    row = c.execute(
        """SELECT f.*,f.xmin::text rev,s.subject,s.sender_key FROM follow_ups f LEFT JOIN email_sources s USING(user_id,mailbox,source_key)
        WHERE f.id=%s AND f.mailbox=ANY(%s) FOR UPDATE OF f""",
        (ids[0], mailboxes(cfg)),
    ).fetchone()
    if not row:
        return "Item unavailable."
    if not explicit and old.get("mail_versions", {}).get(str(row["id"])) != row["rev"]:
        return "That item changed. Refresh /inbox."
    focus([row], state)
    if pref:
        from .activities import remember

        if not row["sender_key"] or row["withheld"]:
            return "The source is unavailable. Choose a scope with /emailpreferences."
        if "private" in s:
            remember(c, ":mail:category:" + row["kind"], "private")
        else:
            remember(c, ":mail:sender:" + row["sender_key"], "important")
        return "Saved for future checks. Review with /emailpreferences."
    if detail:
        item_buttons(state)
        alert = c.execute(
            "SELECT alert,detail FROM email_seen WHERE mailbox=%s AND source_key=%s",
            (row["mailbox"], row["source_key"]),
        ).fetchone()
        note = (
            " · ".join(dict.fromkeys(filter(None, alert.values())))
            if alert
            else "no retained decision"
        )
        return (
            (row["importance"] or "Earlier").title()
            + " · "
            + line(c, row, True)
            + f"\nReceived {row['stamp'].astimezone(cfg.zone):%d %b %H:%M} · alert {note}\nVerify in your original mailbox."
        )
    if s == "don't show me emails like that again":
        s = "ignore emails like that"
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
    state["mail_versions"][str(row["id"])] = c.execute(
        "SELECT xmin::text rev FROM follow_ups WHERE id=%s", (row["id"],)
    ).fetchone()["rev"]
    return (
        "Local update · "
        + value.lower().replace("_", " ")
        + (f" until {due}" if due else "")
    )


def watch_rows(c, cfg, day):
    # Latest incoming candidate in each protected mailbox/thread/sender/category.
    # Filter closed and snoozed records AFTER ranking so older versions stay hidden.
    return c.execute(
        """WITH ranked AS (
        SELECT f.*,s.subject,row_number() OVER w pos,count(*) OVER w versions
        FROM follow_ups f JOIN email_sources s USING(user_id,mailbox,source_key)
        WHERE f.mailbox=ANY(%s) AND NOT s.outbound AND NOT f.withheld AND f.kind=ANY(%s)
        WINDOW w AS (PARTITION BY f.mailbox,s.sender_key,f.kind,coalesce(f.thread_key,f.source_key)
        ORDER BY f.stamp DESC,f.id DESC ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING))
        SELECT * FROM ranked WHERE pos=1 AND status<>ALL(%s) AND (remind IS NULL OR remind<=%s)
        ORDER BY due NULLS LAST,stamp DESC LIMIT 25""",
        (
            mailboxes(cfg),
            ["delivery", "travel", "arrangement", "renewal", "bill", "school"],
            list(CLOSED),
            day,
        ),
    ).fetchall()


def watchlist(c, cfg, day, cmd):
    if not mailboxes(cfg):
        return "No verified personal mailbox available."
    if cmd == "/mailvolume":
        rows = c.execute(
            """SELECT count(*) n,count(*) FILTER(WHERE f.kind='bulk') bulk,
        count(*) FILTER(WHERE f.status='DISMISSED') dismissed FROM email_sources s
        LEFT JOIN follow_ups f USING(user_id,mailbox,source_key)
        WHERE s.mailbox=ANY(%s) AND NOT s.outbound GROUP BY s.mailbox,s.sender_key
        HAVING count(*)>=3 ORDER BY n DESC LIMIT 8""",
            (mailboxes(cfg),),
        )
        return "Retained sender groups · review manually\n" + (
            "\n".join(
                f"{r['n']} messages · {r['bulk']} bulk · {r['dismissed']} dismissed"
                for r in rows
            )
            or "No high volume groups."
        )
    lines = ["Watchlist · unverified notices, limited coverage"]
    for r in watch_rows(c, cfg, day):
        hint = reconcile(c, r)
        if (
            r["kind"] == "delivery"
            and r["due"]
            and c.execute(
                "SELECT 1 FROM activities WHERE source_type='calendar' AND NOT cancelled AND day=%s LIMIT 1",
                (r["due"],),
            ).fetchone()
        ):
            hint = " · possible conflict, check times"
        changed = " · multiple notices" if r["versions"] > 1 else ""
        lines.append(
            f"E{r['id']} · {r['kind']} · {r['due'] or 'date unknown'} · {r['evidence']}{changed}{hint}"
        )
    return (
        "\n".join(lines)
        if len(lines) > 1
        else "No retained watch candidates. Coverage may be incomplete."
    )
