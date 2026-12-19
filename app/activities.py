import re
from datetime import timedelta

from psycopg import sql
from psycopg.types.json import Jsonb

from .parsing import Activity, categories, duration, parse
from .review import bounds, daily, describe, opportunities, weekly, window


def history(c, day, cfg):
    rows = c.execute(
        """SELECT * FROM activities WHERE NOT cancelled AND
        (day BETWEEN %s AND %s OR end_at >= %s) ORDER BY day,id""",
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
    if mode not in ("week", "weekly", "automate"):
        return daily(
            rows,
            day,
            cfg,
            mode,
            promises(c) if mode in ("evening", "morning", "today") else [],
        )
    proposals = opportunities(rows, day, cfg)
    statuses = {
        r["topic"]: r["status"]
        for r in c.execute("SELECT topic,status FROM automation_opportunities")
    }
    for p in proposals:
        p["status"] = statuses.get(p["topic"], "IDENTIFIED")
        if save:
            c.execute(
                """INSERT INTO automation_opportunities(user_id,topic,details) VALUES(aurora_uid(),%s,%s)
            ON CONFLICT(user_id,topic) DO UPDATE SET details=excluded.details,updated_at=now()""",
                (p["topic"], Jsonb(p)),
            )
    return weekly(rows, day, cfg, proposals)


def event(c, aid, action, previous=None):
    c.execute(
        "INSERT INTO activity_events(user_id,activity_id,action,previous) VALUES(aurora_uid(),%s,%s,%s)",
        (aid, action, Jsonb(previous) if previous else None),
    )


def insert(c, a):
    values = a.model_dump(exclude={"id"})
    row = c.execute(
        sql.SQL("""INSERT INTO activities(user_id,{}) VALUES(aurora_uid(),{})
      ON CONFLICT(user_id,source_type,source_ref) DO NOTHING RETURNING id""").format(
            sql.SQL(",").join(map(sql.Identifier, values)),
            sql.SQL(",").join(sql.Placeholder() for _ in values),
        ),
        list(values.values()),
    ).fetchone()
    if not row:
        return None
    a.id = row["id"]
    if a.source_type != "calendar":
        event(c, a.id, "create")
    if a.kind == "commitment":
        due = (
            a.day
            if re.search(r"\b(today|tomorrow|\w+day|\d+/\d+)", a.title, re.IGNORECASE)
            else None
        )
        c.execute(
            "INSERT INTO commitments(user_id,activity_id,due) VALUES(aurora_uid(),%s,%s)",
            (a.id, due),
        )
    if a.kind == "note":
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
    previous = a.model_dump(mode="json", include=set(changes))
    if "category" in changes:
        old = c.execute(
            "SELECT value FROM user_preferences WHERE key=%s", (a.topic,)
        ).fetchone()
        previous["preference"] = old["value"] if old else None
        remember(c, a.topic, changes["category"])
    event(c, a.id, action, previous)
    update(c, a.id, changes)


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
    if e["action"] == "done":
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
    category = next((k for k in categories(cfg) if k.lower() in text), None)
    if text.startswith("/done"):
        if not c.execute(
            "UPDATE commitments SET done=true WHERE activity_id=%s AND NOT done",
            (a.id,),
        ).rowcount:
            return "No open promise there."
        event(c, a.id, "done")
    elif text.startswith("/skip"):
        change(c, a, "skip", cancelled=True)
    elif text.startswith("/confirm"):
        if a.all_day:
            return "All-day plan. Log actual minutes with /correct ID 30 minutes."
        change(c, a, "confirm", status="CONFIRMED")
    elif minutes is not None and minutes <= 525600:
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
        )
    elif category:
        change(c, a, "category", category=category)
    else:
        return "Which duration or category? Try /correct 42 30 minutes."
    return f"Updated #{a.id}. /undo to reverse."


HELP = """/log text · /idea text · /friction text
/today · /yesterday · /review · /week · /automate
/commitments · /done ID · /confirm ID · /skip ID
/correct ID 30 minutes · /category ID Administration · /undo
/settings · /status · /help"""


def handle(c, text, now, cfg, ref, source="text"):
    text = text.strip()
    s = text.lower()
    cmd, _, arg = s.partition(" ")
    day = now.astimezone(cfg.zone).date()
    if cmd in ("/help", "/start"):
        return HELP
    if cmd == "/settings":
        return (
            f"{cfg.timezone} · {cfg.morning} / {cfg.evening} / weekly {cfg.weekly}\n"
            + ", ".join(categories(cfg))
        )
    if cmd == "/status":
        row = c.execute("""SELECT (SELECT count(*) FROM interpretation_queue) AS waiting,
            (SELECT sum(estimated_usd) FROM ai_usage WHERE created_at>=date_trunc('day',now())) AS estimate,
            (SELECT coalesce(sum(reserved_usd),0) FROM ai_usage WHERE created_at>=date_trunc('day',now())) AS cost""").fetchone()
        return f"{cfg.transport} · {row['waiting']} awaiting interpretation · USD {row['cost']} reserved today (UTC) · priced requests estimate USD {row['estimate'] if row['estimate'] is not None else 'unknown'}"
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
        state = {"/accept": "APPROVED", "/dismiss": "DISMISSED", "/defer": "DEFERRED"}[
            cmd
        ]
        if c.execute(
            "UPDATE automation_opportunities SET status=%s,updated_at=now() WHERE topic=%s",
            (state, arg),
        ).rowcount:
            return state
        return "Unknown topic. Check /week."
    if cmd == "/commitments" or "what have i promised" in s:
        return "\n".join(describe(a) for a in promises(c)) or "No open promises."
    if cmd in ("/week", "/automate") or "what should i automate" in s:
        return report(c, day, cfg, "week", True)
    if cmd in ("/today", "/yesterday", "/review") or "what did i do" in s:
        yesterday = "yesterday" in s
        return report(
            c,
            day - timedelta(days=int(yesterday)),
            cfg,
            "yesterday" if yesterday else "evening" if cmd == "/review" else "today",
        )
    if s.startswith(("how much time", "what have i enjoyed", "what have i repeatedly")):
        rows = window(
            history(c, day, cfg),
            day - timedelta(days=day.weekday() if "this week" in s else 6),
            day,
            cfg.zone,
        )
        if s.startswith("how much"):
            from .review import totals

            category = next(
                (
                    k
                    for k in categories(cfg)
                    if k.lower() in s or (k == "Administration" and "admin" in s)
                ),
                None,
            )
            timed, loose = totals(
                rows,
                day - timedelta(days=day.weekday() if "this week" in s else 6),
                day,
                cfg.zone,
            )
            if category:
                timed, loose = {category: timed[category]}, {category: loose[category]}
            return f"{category or 'All recorded'} · timed {sum(timed.values())}m · unplaced {sum(loose.values())}m (may overlap)"
        matches = [
            a for a in rows if (a.enjoyment if "enjoyed" in s else a.frustration)
        ]
        return (
            "\n".join(
                describe(a)
                for a in matches[-10:]
                if "enjoyed" in s or sum(b.topic == a.topic for b in matches) > 1
            )
            or "No matching pattern yet."
        )
    if cmd == "/coach" and cfg.coaching and arg:
        a = Activity(
            title="/coach " + text[7:],
            day=day,
            kind="note",
            topic="coaching",
            status="OBSERVED",
            source_ref=str(ref),
            source_type=source,
        )
        insert(c, a)
        return "Coaching queued."
    if cmd.startswith("/") and cmd not in ("/log", "/idea", "/friction"):
        return HELP
    if cmd in ("/log", "/idea", "/friction"):
        text = text[len(cmd) :].strip()
        if not text:
            return "What would you like to record?"
    try:
        items = parse(text, now, cfg)
    except (ValueError, OverflowError):
        return "Stored the original. Please check the date or duration."
    ids = []
    for i, a in enumerate(items):
        a.source_type = source
        a.source_ref = f"{ref}:{i}"
        if cmd == "/log" and a.kind == "note":
            a.kind, a.status = "activity", "CONFIRMED"
        if cmd == "/idea":
            a.kind, a.status = "idea", "OBSERVED"
        if cmd == "/friction":
            a.kind, a.frustration = "friction", True
        pref = c.execute(
            "SELECT value FROM user_preferences WHERE key=%s", (a.topic,)
        ).fetchone()
        if pref:
            a.category = pref["value"]
        if a.kind == "finish":
            running = [
                Activity.model_validate(r)
                for r in c.execute(
                    "SELECT * FROM activities WHERE kind='running' AND NOT cancelled AND start_at<=%s ORDER BY start_at DESC",
                    (now,),
                )
            ]
            match = next(
                (
                    b
                    for b in running
                    if (a.project and a.project == b.project)
                    or (set(a.topic.split()) & set(b.topic.split()))
                ),
                None,
            )
            if match:
                change(
                    c,
                    match,
                    "finish",
                    kind="activity",
                    end_at=now,
                    minutes=int((now - match.start_at).total_seconds() / 60),
                    status="CONFIRMED",
                )
                ids.append(match.id)
                continue
        if insert(c, a):
            ids.append(a.id)
    if not ids:
        return "Try /log followed by your observation."
    return (
        "Saved "
        + ", ".join(f"#{i}" for i in ids)
        + (". Interpretation queued." if any(a.kind == "note" for a in items) else ".")
    )
