"""One issue per stable source. Transient ranking changes never undo an owner decision."""

import re
from datetime import UTC, timedelta

from psycopg.types.json import Jsonb

from . import buttons, capacity, correspondence, memory, promises
from .capacity import DAY

BANDS = ("IMMEDIATE", "TODAY", "NEXT_BRIEFING", "WEEKLY_REVIEW", "BACKGROUND")
MODES = ("off", "briefings_only", "balanced", "proactive")


def mode(c, cfg):
    return memory.pref(c, "proactive", cfg.proactive_mode)


def candidates(c, cfg, now, errors=None):
    day = now.astimezone(cfg.zone).date()

    def issue(
        source,
        title,
        reason,
        action,
        evidence,
        band="NEXT_BRIEFING",
        deadline=None,
        at=None,
        expires=None,
        confidence="reported",
    ):
        return {
            "source": source,
            "title": title[:120],
            "reason": reason,
            "action": action,
            "band": band,
            "evidence": evidence,
            "deadline": deadline,
            "deadline_at": at,
            "expires": expires,
            "confidence": confidence,
        }

    if cfg.portfolio_attention:
        from . import board, followthrough, friction, portfolio

        for item in friction.rows(c, day - 6 * DAY, day):
            if "leave interrupted" in (item["signals"] or ""):
                yield issue(
                    f"friction:{item['id']}",
                    "Leave interruption",
                    "Reported interruption",
                    "Review /friction",
                    {"id": item["id"]},
                    "WEEKLY_REVIEW",
                )
        allowed = board.visible(c, cfg, day)
        progress = {
            token[1]
            for token, result, *_ in followthrough.pairs(c, cfg, day)
            if token[0] == "goal" and result in ("yes", "partial", "stop")
        }
        for g in memory.facts(c, day, ["goal"]):
            key = g["adviser"]
            if (
                key not in allowed
                or g["confidence"] != "confirmed"
                or not g["review_on"]
                or g["review_on"] > day + DAY
                or g["id"] in progress
            ):
                continue
            personal = key in ("fitness", "family", "learning")
            action = "Review /goals and /progress"
            if personal:
                action = (
                    {
                        "fitness": "Would a short session fit your programme and recovery?",
                        "family": "Would you like to plan some time together?",
                        "learning": "Would a short study session help?",
                    }[key]
                    + " /progress · "
                    + capacity.suggestion(
                        c,
                        cfg,
                        day,
                        now.replace(minute=0, second=0, microsecond=0)
                        + timedelta(hours=1),
                        30,
                    )
                )
            yield issue(
                f"{'personal' if personal else 'goal'}:{g['id']}",
                f"{key.title()} goal review",
                "No confirmed progress link found in 14 days",
                action,
                {"revision": g["revision"], "due": str(g["review_on"])},
                "TODAY" if personal else "NEXT_BRIEFING",
                g["review_on"],
            )
        for project in selected(
            c, lambda: portfolio.projects(c, day), errors, "projects"
        ):
            item = None
            try:
                if project["state"] != "active" or (
                    project["adviser"] and project["adviser"] not in allowed
                ):
                    continue
                if project["blocker"] or (
                    project["review_on"] and project["review_on"] <= day
                ):
                    item = issue(
                        f"project:{project['id']}",
                        f"Project P{project['id']}",
                        "Blocker recorded" if project["blocker"] else "Review due",
                        "Decide whether to unblock or pause · /portfolio"
                        if project["blocker"]
                        else "Review next step · /portfolio",
                        {"revision": project["revision"]},
                    )
            except (KeyError, TypeError, ValueError, AttributeError) as exc:
                if errors is None:
                    raise
                errors.setdefault("projects", exc)
            if item:
                yield item
        for r in c.execute(
            "SELECT id,status,revision,job_id,occurrences FROM incidents WHERE status='open' ORDER BY last_seen DESC LIMIT 3"
        ):
            if "engineering" in allowed and not memory.pref(
                c, f"incident_ack.{r['id']}"
            ):
                yield issue(
                    f"incident:{r['id']}",
                    f"Recurring AI issue R{r['id']}",
                    f"{r['occurrences']} observations · review investigation",
                    "Draft linked · /assignments"
                    if r["job_id"]
                    else f"Preview /brief {r['id']} v{r['revision']}",
                    {"id": r["id"], "revision": r["revision"]},
                    "WEEKLY_REVIEW",
                )
        for i in selected(c, lambda: portfolio.ideas(c)[:3], errors, "ideas"):
            item = None
            try:
                if i["stage"] == "captured":
                    item = issue(
                        f"idea:{i['id']}",
                        f"Idea I{i['id']}",
                        "Awaiting assessment",
                        "Review /ideas",
                        {"revision": i["revision"]},
                        "WEEKLY_REVIEW",
                    )
            except (KeyError, TypeError, ValueError, AttributeError) as exc:
                if errors is None:
                    raise
                errors.setdefault("ideas", exc)
            if item:
                yield item
    for r in promises.opened(c):
        d, t = r["due"], r["due_at"]
        if r["muted"] or not d or d > day + 2 * DAY:
            continue
        late = t < now if t else d < day
        soon = (
            t
            and now < t <= now + timedelta(minutes=90)
            and not r["waiting"]
            and not r["reminder_at"]
            and not c.execute(
                "SELECT 1 FROM scheduled_job_runs WHERE day=%s AND job LIKE %s",
                (day, f"remind-{r['id']}-%"),
            ).fetchone()
        )
        reason = "Waiting for someone" if r["waiting"] else "Overdue" if late else "Due"
        when = (
            t.astimezone(cfg.zone).strftime("%d %b %H:%M") if t else d.strftime("%d %b")
        )
        yield issue(
            f"promise:{r['id']}",
            f"#{r['id']} {promises.title(r)}",
            reason + " " + when,
            "Check progress" if r["waiting"] else "Complete or reschedule",
            {
                "id": r["id"],
                "due": str(d),
                "exact": str(t.astimezone(UTC)) if t else None,
                "waiting": r["waiting"],
            },
            "IMMEDIATE" if soon else "TODAY" if d <= day else "NEXT_BRIEFING",
            d,
            t,
        )
    items = [
        a
        for a in capacity.events(c, cfg, day, 3)
        if a.start_at > now and not a.all_day and a.status == "PLANNED"
    ]

    def evidence(a):
        return [a.id, a.start_at.isoformat(), a.end_at.isoformat(), a.title[:120]]

    for a, b, kind in capacity.clashes(items, cfg):
        ids = sorted([a.id, b.id])
        yield issue(
            f"clash:{ids[0]}:{ids[1]}",
            a.title[:50] + " / " + b.title[:50],
            f"{kind} · {b.start_at.astimezone(cfg.zone):%a %H:%M}",
            "Check both arrangements",
            {"events": [evidence(a), evidence(b)]},
            "TODAY" if a.day <= day else "NEXT_BRIEFING",
            a.day,
            a.start_at,
            a.start_at,
            "scheduled",
        )
    for a in items:
        local = a.start_at.astimezone(cfg.zone)
        early = local.hour < 7
        if (
            a.source_type != "calendar"
            or a.day > day + DAY
            or not (
                early
                or re.search(
                    r"appointment|football|family|flight|travel|milestone|renewal|interview|dentist|important",
                    a.title,
                    re.IGNORECASE,
                )
            )
        ):
            continue
        yield issue(
            f"prep:{a.id}",
            a.title,
            ("Early start" if early else "Scheduled") + f" · {local:%a %H:%M}",
            "Check arrangements",
            {"event": evidence(a)},
            "TODAY" if a.day == day else "NEXT_BRIEFING",
            a.day,
            a.start_at,
            a.start_at,
            "scheduled",
        )
    for r in c.execute(
        "SELECT * FROM decisions WHERE status='active' AND review_on<=%s", (day,)
    ):
        yield issue(
            f"decision:{r['id']}",
            r["decision"],
            "Review due",
            "Compare the outcome with your intention",
            {"id": r["id"], "review": str(r["review_on"])},
            deadline=r["review_on"],
        )
    if correspondence.mailboxes(cfg):
        for r in correspondence.items(c, cfg, day, "followups"):
            if r["status"] == "CONFIRMED" and r["due"] and r["due"] <= day + DAY:
                yield issue(
                    f"mail:{r['id']}",
                    f"Personal follow-up E{r['id']}",
                    "Confirmed · " + r["due"].strftime("%d %b"),
                    "Check /followups",
                    {"id": r["id"], "due": str(r["due"])},
                    deadline=r["due"],
                )
    rows = c.execute(
        """SELECT topic,array_agg(id ORDER BY id) ids FROM activities
       WHERE NOT cancelled AND source_type=ANY(%s) AND status IN ('OBSERVED','CONFIRMED')
       AND (frustration OR delegation) AND day BETWEEN %s AND %s
       GROUP BY topic HAVING count(DISTINCT day)>=2 ORDER BY topic LIMIT 5""",
        (
            ["text", "voice"] + (["workday"] if cfg.workday_enabled else []),
            day - 6 * DAY,
            day,
        ),
    )
    for r in rows:
        if memory.pref(c, "pattern." + r["topic"]) != "dismiss":
            yield issue(
                "pattern:" + r["topic"],
                r["topic"],
                "Repeated friction or delegation notes",
                "Consider a measured handover",
                {"ids": r["ids"]},
                "WEEKLY_REVIEW",
                confidence="hypothesis",
            )


def selected(c, query, errors, name):
    if errors is None:
        return query()
    try:
        with c.transaction():
            return query()
    except Exception as exc:
        errors.setdefault(name, exc)
        return ()


def refresh(c, cfg, now):
    c.execute("SELECT pg_advisory_xact_lock(817361)")
    seen = []
    from . import job_health

    errors = {}
    for item in candidates(c, cfg, now, errors):
        try:
            with c.transaction():
                store(c, item, now)
        except Exception as exc:
            errors.setdefault("record", exc)
        else:
            seen.append(item["source"])
    for group in ("projects", "ideas", "record"):
        stage = "attention." + group
        if group in errors:
            job_health.failure(c, now, stage, errors[group])
        else:
            job_health.recovered(c, stage)
    c.execute(
        """UPDATE attention SET status=CASE WHEN expires<=%s THEN 'EXPIRED' ELSE 'RESOLVED' END,
       updated_at=%s,revision=revision+1 WHERE source<>ALL(%s)
       AND (status='READY' OR (NOT %s AND status IN ('SURFACED','SNOOZED')))""",
        # An incomplete scan must hide stale READY rows, while preserving
        # delivery and snooze decisions until a clean scan confirms removal.
        (now, now, seen, bool(errors)),
    )


def store(c, item, now):
    key = item["source"]
    row = c.execute(
        "SELECT * FROM attention WHERE source=%s FOR UPDATE", (key,)
    ).fetchone()
    status = "READY"
    changed = (
        not row or row["evidence"] != item["evidence"] or row["title"] != item["title"]
    )
    if (
        row
        and key.startswith(("incident:", "project:"))
        and (
            row["status"] in ("DISMISSED", "SURFACED")
            or (row["status"] == "SNOOZED" and row["snooze_until"] > now)
        )
    ):
        # A higher occurrence count or unrelated project edit cannot undo feedback.
        changed = False
    if row and not changed:
        status = row["status"]
        if (
            status == "EXPIRED"
            or (status == "SNOOZED" and row["snooze_until"] <= now)
            or (status == "RESOLVED" and row["feedback"] != "prepared")
        ):
            status = "READY"
        if status == row["status"] and all(row[k] == v for k, v in item.items()):
            return
    item.update(
        now=now,
        status=status,
        evidence=Jsonb(item["evidence"]),
        reset=changed or status == "READY",
    )
    c.execute(
        """INSERT INTO attention(user_id,source,title,reason,action,band,evidence,deadline,deadline_at,expires,confidence,status,created_at,updated_at)
        VALUES(aurora_uid(),%(source)s,%(title)s,%(reason)s,%(action)s,%(band)s,%(evidence)s,%(deadline)s,%(deadline_at)s,%(expires)s,%(confidence)s,%(status)s,%(now)s,%(now)s)
        ON CONFLICT(user_id,source) DO UPDATE SET title=excluded.title,reason=excluded.reason,action=excluded.action,
        evidence=excluded.evidence,deadline=excluded.deadline,deadline_at=excluded.deadline_at,expires=excluded.expires,
        band=excluded.band,status=excluded.status,updated_at=excluded.updated_at,revision=attention.revision+1,
        snooze_until=CASE WHEN NOT %(reset)s THEN attention.snooze_until END,
        feedback=CASE WHEN NOT %(reset)s THEN attention.feedback END""",
        item,
    )


def ranked(c, ready=False, day=None):
    rows = c.execute(
        """SELECT * FROM attention WHERE status='READY' OR (NOT %s AND status='SURFACED')
    ORDER BY array_position(%s::text[],band),deadline,deadline_at,last_sent NULLS FIRST,id""",
        (ready, list(BANDS)),
    )
    result = rows.fetchall()
    if day and result:
        terms = {
            word
            for f in memory.facts(c, day, ["priority", "goal"])
            if f["confidence"] == "confirmed"
            for word in re.findall(r"\b\w{5,}\b", f["content"].casefold())
        }
        # Preserve the SQL order within equally actionable, equally urgent groups.
        result.sort(
            key=lambda r: (
                BANDS.index(r["band"]),
                r["deadline"] or day + timedelta(days=36500),
                r["deadline_at"] is None,
                r["confidence"] == "hypothesis",
                not bool(terms.intersection(r["title"].casefold().split())),
                r["feedback"] != "useful",
            )
        )
    return result


def line(r):
    return f"A{r['id']} · {r['reason']} · {r['title'][:70]} → {r['action']}"


def options(state, r):
    state["attention"] = [r["id"], r["revision"]]
    if r["source"].startswith("prep:"):
        buttons.add(
            state,
            ("Prepared", "issue prepared"),
            ("Already sorted", "issue prepared"),
            ("View related information", "issue related"),
            ("Not relevant", "issue dismiss"),
        )
    buttons.add(
        state,
        ("Remind later", "issue snooze"),
        ("Dismiss", "issue dismiss"),
        ("Useful", "issue useful"),
        ("Not useful", "issue not useful"),
        ("Incorrect", "issue incorrect"),
        ("Too frequent", "issue too frequent"),
    )


def respond(c, cfg, now, s, old, state):
    from .activities import remember

    cmd, _, arg = s.partition(" ")
    if cmd == "/proactive":
        if arg in MODES:
            remember(c, ":proactive", arg)
        buttons.add(
            state,
            *[(m.replace("_", " ").title(), "setting proactive " + m) for m in MODES],
        )
        return f"Proactive · {mode(c, cfg)} · shared limit {cfg.daily_notification_limit}/day. Briefings only adds no extra messages. Off keeps existing schedules."
    if cmd not in ("/attention", "/prepare"):
        return
    refresh(c, cfg, now)
    rows = ranked(c, day=now.astimezone(cfg.zone).date())
    if cmd == "/prepare":
        rows = [r for r in rows if r["source"].startswith("prep:")]
    if arg:
        m = re.fullmatch(r"a?(\d{1,18})(?: (.+))?", arg)
        if not m:
            return "Try /attention A1 or /attention A1 snooze."
        rows = [r for r in rows if r["id"] == int(m[1])]
        arg = m[2]
    if not rows:
        return "Nothing actionable here at present."
    r = rows[0]
    if arg and arg != "related":
        if arg not in (
            "snooze",
            "dismiss",
            "prepared",
            "useful",
            "not useful",
            "too frequent",
            "incorrect",
        ):
            return "Choose a feedback button or snooze."
        status = {
            "snooze": "SNOOZED",
            "prepared": "RESOLVED",
            "useful": "SURFACED",
        }.get(arg, "DISMISSED")
        if r["source"].startswith("pattern:") and arg != "snooze":
            remember(
                c,
                ":pattern." + r["source"][8:],
                "helpful" if arg == "useful" else "dismiss",
            )
        c.execute(
            """UPDATE attention SET status=%s,feedback=%s,snooze_until=%s,updated_at=%s,revision=revision+1 WHERE id=%s""",
            (
                status,
                arg,
                now + timedelta(hours=1) if arg == "snooze" else None,
                now,
                r["id"],
            ),
        )
        return f"A{r['id']} · {status.lower()}" + (
            " for an hour. Delivery limits still apply."
            if arg == "snooze"
            else ". Feedback saved."
        )
    options(state, r)
    lines = [line(x) for x in rows[:8]]
    if len(rows) > 8:
        lines.append(
            f"{len(rows) - 8} more. Check /commitments and /prepare for details."
        )
    if arg == "related" or cmd == "/prepare":
        if "football" in r["title"].lower():
            prior = c.execute(
                """SELECT id,minutes FROM activities WHERE NOT cancelled AND status='CONFIRMED'
            AND source_type IN ('text','voice') AND title ILIKE '%%football%%' AND title ILIKE '%%availability%%'
            AND day<%s ORDER BY day DESC,id DESC LIMIT 1""",
                (now.astimezone(cfg.zone).date(),),
            ).fetchone()
            if prior:
                lines.append(
                    f"Previous football availability · #{prior['id']} · "
                    + (
                        f"{prior['minutes']} min"
                        if prior["minutes"]
                        else "duration unknown"
                    )
                )
        lines.append("Source · " + r["source"] + " · " + r["confidence"])
    return (
        "\n".join(lines)
        + f"\nActions apply to A{r['id']}. Choose another with /attention A…"
    )


def feedback(old, text):
    if not old.get("discretionary") or len(old.get("surface", [])) != 1:
        return None
    return {
        "later": "snooze",
        "already done": "already done",
        "remind me tomorrow": "tomorrow",
        "don't suggest that again this week": "next week",
        "stop interrupting me about this project": "mute",
        "why did you suggest this": "reason",
    }.get(text.casefold().replace("’", "'").strip(" .!?"))


def reply(c, cfg, now, old, state, action):
    from .activities import remember

    refresh(c, cfg, now)
    ident, rev = old["surface"][0]
    row = c.execute(
        "SELECT * FROM attention WHERE id=%s AND revision=%s AND status='SURFACED' FOR UPDATE",
        (ident, rev),
    ).fetchone()
    if not row or not row["source"].startswith(("personal:", "project:", "incident:")):
        return "Suggestion changed. Check /attention."
    if action == "reason":
        state.update(discretionary=True, surface=old["surface"])
        return line(row) + " · based on current local records only."
    if action == "mute":
        if not row["source"].startswith("project:"):
            return "Select a project notification first."
        remember(c, ":mute." + row["source"], "yes")
    local = now.astimezone(cfg.zone)
    until = {
        "snooze": now + timedelta(hours=1),
        "tomorrow": local + DAY,
        "next week": local + DAY * (7 - local.weekday()),
    }.get(action)
    c.execute(
        """UPDATE attention SET feedback=%s,status=%s,snooze_until=%s,revision=revision+1,updated_at=%s WHERE id=%s AND revision=%s""",
        (action, "SNOOZED" if until else "DISMISSED", until, now, ident, rev),
    )
    if until:
        return f"A{ident} · snoozed until {until.astimezone(cfg.zone):%a %d %b %H:%M}. Delivery limits still apply."
    if action == "mute":
        return (
            "Project interruptions muted. Briefings may still include project updates. /unmuteproject "
            + row["source"].split(":")[1]
        )
    return (
        "Feedback recorded. Suggestion dismissed. No activity or completion recorded."
    )
