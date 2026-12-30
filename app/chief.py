"""Bounded AI First dispatch. Only owner quotes, checked subjects and fixed operations."""

from calendar import day_name
from datetime import date, datetime

import psycopg

from . import (
    adviser_ai,
    board,
    buttons,
    capacity,
    correspondence,
    holidays,
    memory,
    planning,
    promises,
    reasoning,
    specialists,
    timing,
)
from .capacity import DAY
from .parsing import Activity

INDEX = {"first": 0, "second": 1, "third": 2}


def window(period, day, message=""):
    key = period.lower()
    monday = day - day.weekday() * DAY
    if key == "next week":
        return monday + 7 * DAY, monday + 13 * DAY
    if key == "this week":
        return day, monday + 6 * DAY
    if key == "coming week":
        return day, day + 6 * DAY
    if key == "weekend":
        return max(day, monday + 5 * DAY), monday + 6 * DAY
    if key in ("today", "tomorrow"):
        target = day + int(key == "tomorrow") * DAY
    elif key in (name.lower() for name in day_name):
        target = day + ((list(day_name).index(key.title()) - day.weekday()) % 7) * DAY
    elif period and period in message:
        target = (
            datetime.strptime(period, "%d/%m/%Y").date()
            if "/" in period
            else date.fromisoformat(period)
        )
    else:
        raise ValueError
    return target, target


def selection(cfg, label):
    source = (
        (
            cfg.calendar_include,
            cfg.calendar_exclude,
            cfg.icloud_username.get_secret_value(),
            cfg.timezone,
        )
        if label == "iCloud"
        else cfg.ics_subscription_url.get_secret_value()
    )
    return reasoning.digest(source)


def coverage(c, cfg, now, first, last):
    labels = []
    for label, on in (
        ("iCloud", cfg.calendar_include),
        ("Subscription", cfg.ics_subscription_url),
    ):
        if not on:
            continue
        row = c.execute(
            "SELECT * FROM integration_sync_state WHERE name=%s", ("calendar:" + label,)
        ).fetchone()
        status = "coverage unknown"
        if row and row["selection_hash"] == selection(cfg, label):
            status = "partial coverage"
            if (
                row["coverage_from"]
                and row["coverage_from"] <= first <= last <= row["coverage_until"]
            ):
                status = (
                    "recent sync"
                    if 0 <= (now - row["updated_at"]).total_seconds() <= 6 * 3600
                    else "stale sync"
                )
        labels.append(label + " " + status)
    return ", ".join(labels) or "calendar coverage unknown"


def agenda(c, cfg, now, first, last, state, factual=False):
    lines = [
        f"{first:%a %d %b}"
        + (f" – {last:%a %d %b}" if first != last else "")
        + " · "
        + coverage(c, cfg, now, first, last)
    ]
    events = capacity.events(c, cfg, first, (last - first).days + 1)
    state["calendar_refs"] = [a.id for a in events[:12]]
    for a in events[:12]:
        when = (
            "all day"
            if a.all_day
            else a.start_at.astimezone(cfg.zone).strftime("%H:%M")
            + "–"
            + a.end_at.astimezone(cfg.zone).strftime("%H:%M")
        )
        lines.append(f"Diary · {a.day:%a} {when} · {a.title[:75]}")
    if len(events) > 12:
        lines.append(f"Plus {len(events) - 12} more entries.")
    if not events:
        lines.append("No visible appointments. Availability is unconfirmed.")
    from itertools import islice

    for a, b, kind in islice(capacity.clashes(events, cfg), 3):
        lines.append(f"{kind} · {a.title[:35]} / {b.title[:35]}")
    active = [
        r
        for r in promises.opened(c)
        if not r["muted"]
        and (not r["window_start"] or r["window_start"] <= last)
        and (not r["due"] or r["due"] <= last or r["window_start"])
    ]
    for r in active[:6]:
        status = (
            "Waiting"
            if r["waiting"]
            else "Overdue"
            if r["due"] and r["due"] < now.astimezone(cfg.zone).date()
            else "Commitment"
        )
        lines.append(
            f"{status} · "
            + promises.title(r)[:110]
            + (f" · by {r['due']:%a %d %b}" if r["due"] else " · flexible")
        )
    for m in board.history(c, 2):
        for p in m["choices"]:
            if (
                p["status"] in ("accepted", "in progress")
                and p["key"] in board.visible(c, cfg, first)
                and not p.get("link")
            ):
                lines.append("Agreed priority · " + p["text"][:110])
    if correspondence.mailboxes(cfg):
        mail = [
            r
            for r in correspondence.items(
                c, cfg, now.astimezone(cfg.zone).date(), "important"
            )
            if not r["due"] or r["due"] <= last
        ]
        if mail:
            lines.append(f"Important inbox follow-ups · {len(mail)} · /inbox")
    for n in range((last - first).days + 1):
        d = first + n * DAY
        if holidays.active(c, d)["away"]:
            lines.append(f"{d:%a} · away")
        elif capacity.working(c, cfg, d):
            lines.append(f"{d:%a} · protect work hours")
        if (plan := planning.get(c, d)) and plan["accepted"]:
            lines.extend(
                f"Agreed {d:%a} · " + v["title"][:90]
                for v in plan["outcomes"]
                if v["status"] in ("open", "partial")
            )
    if factual:
        lines.extend(
            "Goal · " + r["content"][:100]
            for r in memory.facts(c, first, ["goal"])[:3]
            if r["confidence"] == "confirmed"
        )
        return "\n".join(lines)
    goals = [
        r
        for r in memory.facts(c, first, ["goal", "priority"])
        if r["confidence"] == "confirmed"
    ]
    if goals:
        lines.append("Optional focus · " + goals[0]["content"][:120])
    if any(r["adviser"] == "family" for r in active) and any(
        g["adviser"] == "fitness" for g in goals
    ):
        lines.append(
            "Protect the family commitment first. Keep training optional if the diary is tight."
        )
    if first == last:
        lines.append(capacity.suggestion(c, cfg, first, now, 30))
        values, _, accepted, rev = planning.proposed(c, first)
        if (
            values
            and not accepted
            and first
            in (now.astimezone(cfg.zone).date(), now.astimezone(cfg.zone).date() + DAY)
        ):
            state.update(plan_day=str(first), plan_revision=rev, plan_values=values)
            lines.append(
                "Proposed outcomes · " + " / ".join(v["title"][:90] for v in values)
            )
            buttons.add(state, ("Accept outcomes", "plan accept"))
    lines.append(
        "Protect existing arrangements first. Leave a buffer and defer optional work if time is tight. Internal suggestions only."
    )
    return "\n".join(lines)


def bind(c, state, rows):
    state["targets"] = [
        [r["id"], r["rev"], buttons.revision(c, r["id"])] for r in rows[:3]
    ]


def summary(subject):
    # Safe to send after revocation. No derived text, personal data or provider content.
    if subject.get("logged") and subject.get("ids"):
        return "Activity recorded."
    return "\n".join(
        f"{item['kind'].replace('_', ' ').title()} · {item['outcome']}"
        for item in subject.get("operations", [])
    )


def write(c, cfg, now, out, op, key, old, state):
    from . import activities

    day = now.astimezone(cfg.zone).date()
    title = op.quote.strip()
    kind = op.kind
    from .semantic import authorised_quote

    if not authorised_quote(op, out.message) or out.verdict(op) != "allow":
        raise ValueError
    if kind in ("undo_activity", "forget_preference"):
        if len(out.decision.operations) != 1 or title or op.period:
            raise ValueError
        if kind == "undo_activity":
            event = buttons.latest(c)
            if (
                op.subject != "previous"
                or not event
                or not old.get("versions")
                or old.get("ids") != [event["activity_id"]]
                or not buttons.current(c, old)
            ):
                raise ValueError
            line = activities.undo(c)
            if not c.execute(
                "SELECT 1 FROM activity_events WHERE id=%s AND undone", (event["id"],)
            ).fetchone():
                raise ValueError
            return event["activity_id"], line, "completed"
        targets = old.get("memory_targets", [])
        idx = INDEX.get(
            op.subject, 0 if op.subject == "previous" and len(targets) == 1 else -1
        )
        if not 0 <= idx < len(targets):
            raise ValueError
        ident, revision = targets[idx]
        if not c.execute(
            "SELECT 1 FROM knowledge WHERE id=%s AND revision=%s AND kind='preference'",
            (ident, revision),
        ).fetchone():
            raise ValueError
        return (
            ident,
            memory.manage(c, cfg, day, f"/forget {ident}", old, state),
            "pending",
        )
    if kind.startswith("progress_"):
        from . import followthrough

        line = followthrough.resolve(
            c, cfg, day, old, {}, kind.removeprefix("progress_")
        )
        return old["progress_offer"][1], line, "completed"
    if kind == "amend_goal":
        targets = old.get("goal_targets", [])
        idx = INDEX.get(
            op.subject, 0 if op.subject == "previous" and len(targets) == 1 else -1
        )
        if not title or op.period or not 0 <= idx < len(targets) or not targets[idx]:
            raise ValueError
        gid, rev = targets[idx]
        row = c.execute(
            """UPDATE knowledge SET content=%s,verified_at=now(),shareable=false,revision=revision+1
        WHERE id=%s AND revision=%s AND kind='goal' AND confidence='confirmed' AND active
        AND (expires IS NULL OR expires>=%s) RETURNING content,revision""",
            (title, gid, rev, day),
        ).fetchone()
        if not row or row["content"] != title:
            raise ValueError
        state["goal_targets"] = [[gid, row["revision"]]]
        return gid, "Goal revised · " + row["content"], "completed"
    if kind in (
        "resume_goal",
        "reopen_goal",
        "pause_goal",
        "achieve_goal",
        "abandon_goal",
    ):
        import re

        from . import owner_controls

        if op.period and op.period != "today":
            raise ValueError
        targets = old.get("goal_targets", [])
        idx = INDEX.get(
            op.subject, 0 if op.subject == "previous" and len(targets) == 1 else -1
        )
        target = targets[idx] if 0 <= idx < len(targets) else None
        explicit = re.findall(r"\bgoal\s+#?(\d{1,18})\b", out.message, re.IGNORECASE)
        if len(explicit) > 1 or (
            explicit
            and (
                explicit[0] not in op.authority
                or title
                and title not in (explicit[0], "goal " + explicit[0])
            )
        ):
            raise ValueError
        if explicit or title:
            label = explicit[0] if explicit else title
            if label.isdigit() and not explicit:
                raise ValueError
            rows = c.execute(
                """SELECT id,revision FROM knowledge WHERE kind='goal' AND CASE WHEN %s THEN id::text=%s ELSE strpos(lower(content),lower(%s))>0 END LIMIT 2""",
                (bool(explicit), label, label),
            ).fetchall()
            if len(rows) != 1:
                return (
                    None,
                    "Which goal? Check /goals and give the goal number.",
                    "clarify",
                )
            named = [rows[0]["id"], rows[0]["revision"]]
            if (op.subject != "none" and target != named) or any(
                t and t[0] == named[0] and t != named for t in targets
            ):
                raise ValueError
            target = named
        if not target:
            return None, "Which goal? Check /goals and give the goal number.", "clarify"
        action = {
            "achieve_goal": "achieved",
            "pause_goal": "paused",
            "abandon_goal": "abandoned",
        }.get(kind, "reopened")
        if (
            kind == "resume_goal"
            and not c.execute(
                "SELECT 1 FROM knowledge WHERE id=%s AND goal_outcome='paused'",
                (target[0],),
            ).fetchone()
        ):
            raise ValueError
        line = owner_controls.goal(c, day, *target, action, state)
        if kind == "resume_goal":
            line = line.replace("Goal reopened", "Goal resumed")
        return target[0], line, "completed" if state.get("goal_targets") else "clarify"
    if kind in ("commitment", "goal"):
        if op.subject != "none":
            scope = old.get("analysis_scope")
            if (
                op.subject != "previous"
                or not old.get("prior_action")
                or not scope
                or not adviser_ai.valid(c, cfg, scope)
            ):
                raise ValueError
            title = old["prior_action"]
            if len(title) > 450:
                raise ValueError
        if not title:
            raise ValueError
        inherited = old.get("advisers", []) if op.subject == "previous" else []
        domain = op.adviser or next(
            iter(out.decision.advisers or inherited), "strategy"
        )
        if not specialists.enabled(cfg, domain):
            raise ValueError
        start, end = window(op.period, day, out.message) if op.period else (day, None)
        review = end or day + 7 * DAY
        if end and end < day:
            raise ValueError
        if kind == "goal":
            prior = c.execute(
                "SELECT id FROM knowledge WHERE active AND kind='goal' AND content=%s AND confidence='confirmed' AND (expires IS NULL OR expires>=%s)",
                (title, day),
            ).fetchone()
            if prior:
                return prior["id"], "Already a goal · " + title, "already"
            aid = memory.store(c, "goal", title, day)
            c.execute(
                "UPDATE knowledge SET adviser=%s, review_on=%s, confidence='confirmed' WHERE id=%s",
                (domain, review, aid),
            )
            if not c.execute(
                "SELECT id FROM knowledge WHERE id=%s AND active AND content=%s AND adviser=%s AND review_on=%s AND confidence='confirmed'",
                (aid, title, domain, review),
            ).fetchone():
                raise ValueError
            state["fact"] = aid
            state["goal_targets"] = [
                [
                    aid,
                    c.execute(
                        "SELECT revision FROM knowledge WHERE id=%s", (aid,)
                    ).fetchone()["revision"],
                ]
            ]
            return (
                aid,
                f"Goal saved · {title} · {domain} review {review:%d %b}",
                "completed",
            )
        a = Activity(
            title=title,
            day=start,
            kind="commitment",
            status="PLANNED",
            source_type=out.source,
            source_ref=key,
            domains=[domain],
            mapping_source="ai",
            participation="none",
        )
        aid = activities.insert(c, a, cfg)
        c.execute(
            "UPDATE commitments SET window_start=%s,due=%s,due_at=NULL,review_on=%s,adviser=%s WHERE activity_id=%s",
            (start, end, review, domain, aid),
        )
        c.execute("UPDATE activities SET ai_excluded=true WHERE id=%s", (aid,))
        row = next((r for r in promises.opened(c) if r["id"] == aid), None)
        if not row or (
            row["title"],
            row["window_start"],
            row["due"],
            row["review_on"],
            row["adviser"],
        ) != (title, start, end, review, domain):
            raise ValueError
        span = f"{start:%d %b}–{end:%d %b}" if end else "flexible"
        if domain == "family":
            state["family_question"] = aid
        question = (
            " What would make that time together fun?" if domain == "family" else ""
        )
        return (
            aid,
            f"Commitment saved · {title} · {span}. {specialists.REGISTRY[domain].name} review {review:%d %b}. Check /commitments."
            + question,
            "completed",
        )
    if kind in ("complete", "cancel", "move", "remind", "rename"):
        targets = old.get("targets", [])
        idx = INDEX.get(
            op.subject, 0 if op.subject == "previous" and len(targets) == 1 else -1
        )
        if not 0 <= idx < len(targets):
            raise ValueError
        aid, rev, version = targets[idx]
        r = next((r for r in promises.opened(c) if r["id"] == aid), None)
        if not r or r["rev"] != rev or buttons.revision(c, aid) != version:
            raise ValueError
        if kind in ("rename", "remind"):
            a = Activity.model_validate(
                c.execute(
                    "SELECT * FROM activities WHERE id=%s FOR UPDATE", (aid,)
                ).fetchone()
            )
            if kind == "rename":
                if (
                    not title
                    or not c.execute(
                        "SELECT ai_excluded FROM activities WHERE id=%s", (aid,)
                    ).fetchone()["ai_excluded"]
                ):
                    raise ValueError
                activities.change(c, a, "rename", title=title)
                note = "Updated commitment · " + title
                field, expected = "title", title
            else:
                start, end = window(op.period, day, out.message)
                if (
                    not cfg.daily_notification_limit
                    or r["muted"]
                    or start != end
                    or len(title) != 5
                    or title[2] != ":"
                ):
                    raise ValueError
                when = timing.stamp(start, timing.clock(title), cfg.zone)
                if when <= now or r["reminder_at"]:
                    raise ValueError
                activities.change(c, a, "reminder", reminder_at=when)
                note = f"Reminder set for {start:%d %b} at {title}, subject to quiet hours and daily limits."
                field, expected = "reminder_at", when
            if not any(
                x["id"] == aid and x[field] == expected for x in promises.opened(c)
            ):
                raise ValueError
            return aid, note + " /undo to reverse.", "completed"
        if kind == "move":
            start, end = window(op.period, day, out.message)
            if end < day or r["reminder_at"] or r["due_at"]:
                raise ValueError
            activities.event(
                c,
                aid,
                "commitment",
                {
                    k: str(r[k])
                    if r[k] is not None and k in ("due", "review_on", "window_start")
                    else r[k]
                    for k in (
                        "waiting",
                        "muted",
                        "due",
                        "due_at",
                        "window_start",
                        "review_on",
                        "reminder_at",
                    )
                },
            )
            c.execute(
                "UPDATE commitments SET window_start=%s,due=%s,review_on=%s WHERE activity_id=%s",
                (start, end, end, aid),
            )
            if not any(
                x["id"] == aid and x["due"] == end and x["window_start"] == start
                for x in promises.opened(c)
            ):
                raise ValueError
            return (
                aid,
                f"Moved to {start:%d %b}–{end:%d %b}. /undo to reverse.",
                "completed",
            )
        activities.correct(
            c, ("/done " if kind == "complete" else "/skip ") + str(aid), cfg
        )
        if any(x["id"] == aid for x in promises.opened(c)):
            raise ValueError
        return (
            aid,
            ("Completed" if kind == "complete" else "Cancelled")
            + " · "
            + r["title"][:90]
            + ". /undo to reverse.",
            "completed",
        )
    if kind in ("agree_day", "reject_day") and old.get("day_offer"):
        if (
            op.selection
            or op.subject not in ("none", "previous")
            or (
                op.period
                and window(op.period, day, out.message)
                != (date.fromisoformat(old["plan_day"]),) * 2
            )
        ):
            raise ValueError
        return (
            old["plan_day"],
            planning.decide(c, cfg, now, old, state, kind == "agree_day"),
            "completed",
        )
    if kind == "reject_day":
        raise ValueError
    if kind == "agree_day":
        if (
            not old.get("plan_day")
            or not planning.check(c, old, day)
            or not old["plan_values"]
        ):
            raise ValueError
        target = date.fromisoformat(old["plan_day"])
        planning.respond(c, cfg, now, "accept plan", "accept plan", old, state)
        if (
            not (plan := planning.get(c, target))
            or not plan["accepted"]
            or plan["outcomes"] != old["plan_values"]
        ):
            raise ValueError
        return str(target), f"Agreed outcomes for {target:%d %b}.", "completed"
    return meeting(c, cfg, day, op, old, state, title)


def execute(c, cfg, now, out, ref, old, state):
    lines = []
    ids = []
    state["operations"] = []
    if len(out.decision.operations) > 1 and any(
        op.kind.endswith(("_board", "_day")) for op in out.decision.operations
    ):
        return "No changes. Select the exact priorities in /board first."
    for i, op in enumerate(out.decision.operations):
        key = f"{ref}:chief:{i}"
        draft = {}
        verdict = out.verdict(op)
        if verdict in ("consult", "confirm"):
            state["operations"].append(
                {
                    "request": str(ref),
                    "key": key,
                    "kind": op.kind,
                    "outcome": verdict,
                    "record": None,
                }
            )
            if (
                verdict == "confirm"
                and len(out.decision.operations) == 1
                and op.subject == "none"
                and op.kind in ("goal", "commitment")
                and op.quote.strip()
            ):
                state["write_offer"] = [
                    str(ref),
                    str(now.astimezone(cfg.zone).date()),
                    op.model_dump()
                    | {
                        "adviser": op.adviser
                        or next(iter(out.decision.advisers), "strategy")
                    },
                ]
                lines.append(
                    f"Would you also like to save “{op.quote}” as a {op.kind}"
                    + (f" for {op.period}" if op.period else "")
                    + "? Reply yes or no."
                )
            elif verdict == "confirm":
                lines.append(
                    "Nothing changed. Please specify the exact change you want."
                )
            continue
        try:
            with c.transaction():
                record, line, status = write(c, cfg, now, out, op, key, old, draft)
        except (ValueError, OverflowError, psycopg.IntegrityError) as exc:
            record = None
            status = "failed" if isinstance(exc, psycopg.IntegrityError) else "clarify"
            line = "Change not saved. Check /commitments, /goals, /plan or /board and specify the exact item and date."
        else:
            targets = state.get("goal_targets", []) + draft.get("goal_targets", [])
            state.update(draft)
            if targets:
                state["goal_targets"] = targets
            if op.kind in ("commitment", "move", "rename", "remind"):
                ids.append(record)
        lines.append(line)
        state["operations"].append(
            {
                "request": str(ref),
                "key": key,
                "kind": op.kind,
                "outcome": status,
                "record": record,
            }
        )
    if ids:
        bind(
            c,
            state,
            sorted(
                (r for r in promises.opened(c) if r["id"] in ids),
                key=lambda r: ids.index(r["id"]),
            ),
        )
    if not lines and state["operations"]:
        return ""
    return "\n".join(lines) or "Nothing saved. Please specify the action and date."


def meeting(c, cfg, day, op, old, state, title):
    from .activities import remember

    m = board.current(c, cfg, day)
    if (
        not m
        or old.get("meeting") != [m["week"], m["revision"]]
        or old.get("review_week")
    ):
        raise ValueError
    allowed = board.visible(c, cfg, day)
    if op.kind in ("answer", "dismiss", "later"):
        domain = old.get("discovery")
        if domain not in allowed or domain != m.get("discovery") or m.get("resolved"):
            raise ValueError
        if op.kind == "answer":
            if not title:
                raise ValueError
            reply = board.proposal(c, domain, title, state)
            if "goal_draft" not in state:
                raise ValueError
        else:
            reply = "Question set aside."
        m["resolved"] = op.kind
        if op.kind != "later":
            remember(c, ":discovery:" + domain, op.kind)
    else:
        shown = board.display(m, allowed)
        if not shown or old.get("display") != shown:
            raise ValueError
        if op.selection and op.subject != "none" and op.selection != [op.subject]:
            raise ValueError
        requested = op.selection or [op.subject]
        if requested == ["whole"] and op.subject == "none":
            indices = [
                i for i, _ in shown if m["choices"][i - 1]["status"] == "proposed"
            ]
        elif requested == ["previous"]:
            indices = [
                old.get("selected") or (shown[0][0] if len(shown) == 1 else None)
            ]
        else:
            if any(k not in INDEX for k in requested):
                raise ValueError
            indices = [INDEX[k] + 1 for k in requested]
        if len(set(indices)) != len(indices) or any(
            i not in dict(shown) for i in indices
        ):
            raise ValueError
        selected = []
        for i in indices:
            p = m["choices"][i - 1]
            if p["status"] != "proposed" and not (
                op.kind == "defer_board" and p["status"] == "accepted"
            ):
                raise ValueError
            if op.kind == "amend_board":
                if not title or len(title) > 160 or op.subject not in INDEX:
                    raise ValueError
                for field in (
                    "link",
                    "review",
                    "notify",
                    "goal",
                    "success",
                    "reason",
                    "related_commitment",
                    "evidence",
                ):
                    p.pop(field, None)
                p["text"] = title
                p.setdefault("changes", []).append([str(day), title, None])
            elif op.kind == "agree_board":
                if not board.actionable(p):
                    raise ValueError
                p["status"] = "accepted"
                p["review"] = p.get("review") or str(day + 7 * DAY)
            elif op.kind == "defer_board":
                p["status"] = "deferred"
            else:
                raise ValueError
            p["events"].append([str(day), op.kind])
            selected.append(p["text"])
        if not selected:
            raise ValueError
        state["display"] = board.display(m, allowed)
        if len(indices) == 1:
            state["selected"] = indices[0]
        reply = (
            (
                "Deferred · "
                if op.kind == "defer_board"
                else "Agreed · "
                if op.kind == "agree_board"
                else "Revised proposal · "
            )
            + " / ".join(selected)
            + "\n"
            + "\n".join(board.decisions(m, allowed))
        )
    m["revision"] += 1
    board.save(c, m)
    if board.current(c, cfg, day) != m:
        raise ValueError
    state["meeting"] = [m["week"], m["revision"]]
    return m["week"], reply, "pending" if op.kind == "answer" else "completed"


def review(c, cfg, day):
    lines = []
    for r in promises.opened(c):
        if (
            r["review_on"]
            and not r["muted"]
            and (not r["window_start"] or r["window_start"] <= day + 7 * DAY)
            and r["adviser"] in board.visible(c, cfg, day)
        ):
            lines.append(
                f"{r['adviser'].title()} · {r['title'][:85]} · review {r['review_on']:%d %b}"
            )
    return lines[:3]
