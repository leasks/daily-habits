"""Local navigation and contextual actions. Menu data never dispatches provider text."""

from datetime import timedelta

from . import buttons, capabilities, intelligence, memory, workday
from .buttons import add
from .review import account, describe, window


def navigate(c, cfg, state, page="home"):
    state["page"] = page
    if page == "home":
        add(
            state, *[(label, "page " + key) for key, label in capabilities.HOME.items()]
        )
        return "Aurora · What would you like to do?\nTry /goals, /tomorrow or /board review."
    options = []
    for cap in capabilities.REGISTRY.values():
        if page in cap.location and cap.available(cfg):
            if cap.name == "undo":
                buttons.offer_undo(c, state)
            elif cap.name == "timeline":
                options.append(("Today", "run timeline"))
            else:
                options.append((cap.description, "run " + cap.name))
    add(state, *options, ("‹ Back", "page home"), ("⌂ Home", "page home"))
    if page == "mail" and not capabilities.REGISTRY["email"].available(cfg):
        return "Personal inbox · Configure and verify read-only Mailopoly access to see correspondence."
    if page == "work" and not cfg.workday_enabled:
        return "Workday capture is disabled. Enable WORKDAY_ENABLED in the operator settings."
    return capabilities.HOME[page] + " · Choose an option."


def footer(state, page):
    if "keyboard" not in state:
        state["parent"] = page
        add(state, ("‹ Back", "page " + page), ("⌂ Home", "page home"))


def respond(c, cmd, arg, day, cfg, state):
    from .activities import history, remember

    if cmd == "/menu":
        return navigate(c, cfg, state)
    if cmd in ("/help", "/start"):
        add(state, ("Open menu", "page home"))
        return capabilities.help_text(cfg)
    if cmd == "/interaction":
        levels = ("minimal", "balanced", "interactive")
        if arg in levels:
            remember(c, ":interaction", arg)
        add(state, *[(v.title(), "setting interaction " + v) for v in levels])
        return (
            "Buttons · "
            + buttons.preference(c).title()
            + "\nMinimal keeps menus on request. Balanced offers common actions. Interactive adds shortcuts to reports."
        )
    if cmd in ("/mode", "/ai") and not arg:
        key = cmd[1:]
        values = (
            ("local", "smart", "first")
            if key == "ai"
            else ("quiet", "balanced", "chief")
        )
        add(state, *[(v.title(), "setting " + key + " " + v) for v in values])
    if cmd == "/settings":
        add(state, ("Preferences", "page settings"), ("Home", "page home"))
    if cmd in ("/quick", "/professional", "/workhistory"):
        if not cfg.workday_enabled:
            return "Workday capture is disabled."
        state["_reason"] = "work_private"
        if cmd == "/quick":
            if workday.entries(c, day, day):
                return workday.summary(workday.entries(c, day, day))
            return workday.buttons(c, day, "meetings", state, cfg)
        rows = workday.entries(c, day - timedelta(days=6), day)
        if cmd == "/professional":
            return (
                workday.summary(rows, True)
                or "No workdays reported in the last seven days."
            )
        return (
            "\n".join(
                f"{d:%a %d %b} · " + workday.summary([a for a in rows if a.day == d])
                for d in sorted({a.day for a in rows})
            )
            or "No recent workdays."
        )
    if cmd in ("/investigations", "/proposals", "/savings"):
        statuses = {
            "/investigations": ["INVESTIGATING"],
            "/proposals": ["IDENTIFIED", "APPROVED"],
            "/savings": ["VERIFIED"],
        }
        rows = c.execute(
            "SELECT topic,details FROM automation_opportunities WHERE status=ANY(%s) ORDER BY updated_at DESC LIMIT 20",
            (statuses[cmd],),
        )
        return (
            "\n".join(
                r["topic"]
                + (
                    " · " + r["details"].get("next", "")
                    if cmd != "/savings"
                    else " · verified"
                )
                for r in rows
            )
            or "No " + capabilities.REGISTRY[cmd[1:]].description.lower() + " recorded."
        )
    if cmd == "/ideas":
        return (
            "\n".join(
                describe(a) for a in reversed(history(c, day, cfg)) if a.kind == "idea"
            )[:3000]
            or "No recent ideas."
        )
    if cmd == "/protected":
        return (
            "\n".join(r["content"] for r in memory.facts(c, day, ["boundary"]))
            or "Try “I want to protect Saturday mornings for family.”"
        )
    if cmd in ("/breakdown", "/compare"):
        rows = [a for a in history(c, day, cfg) if a.source_type != "workday"]
        start = day - timedelta(days=day.weekday())
        if cmd == "/breakdown":
            admin = [
                a
                for a in window(rows, start, day, cfg.zone)
                if a.category == "Administration" and a.status == "CONFIRMED"
            ]
            return "Administration this week\n" + (
                "\n".join(map(describe, admin[:20])) or "No records."
            )

        def measured(offset):
            return account(
                rows,
                start - timedelta(days=offset),
                day - timedelta(days=offset),
                cfg.zone,
            )["effort"]

        return f"Recorded effort in minutes · this week {measured(0)} · same weekdays last week {measured(7)} · includes estimates"
    if cmd == "/calendarstatus":
        return (
            "Calendar · "
            + (
                "configured"
                if cfg.calendar_include or cfg.ics_subscription_url
                else "no external source configured"
            )
            + ". Scheduled events need attendance confirmation."
        )
    if cmd == "/privacy":
        return f"AI mode · {intelligence.mode(c, cfg)}. Voice transcription is external when enabled. Mail stays outside AI context. Use “Memories” to review facts and /private ID to restrict one."
    if cmd in ("/notifications", "/morning", "/evening", "/worksettings"):
        return {
            "/notifications": f"Quiet hours · {cfg.quiet_start} to {cfg.quiet_end} · weekly {cfg.weekly}",
            "/morning": f"Morning briefing · {cfg.morning}",
            "/evening": f"Evening review · {cfg.evening}",
            "/worksettings": f"Workday · {'enabled' if cfg.workday_enabled else 'disabled'} · prompt {cfg.workday_prompt}",
        }[cmd] + f" · {cfg.timezone}. Change schedules in the server settings."
    if cmd in ("/ask", "/log", "/idea", "/friction") and not arg:
        state["compose"] = cmd
        return (
            "Send your question next. AI policy and budgets apply."
            if cmd == "/ask"
            else "What would you like to record? Send the details next."
        ) + " Say “stop” to cancel."


def contextual(c, state, cmd, cfg, day):
    from .activities import promises

    level = buttons.preference(c)
    if level == "minimal" or state.get("keyboard") or state.get("_options"):
        return
    if cmd == "/commitments":
        for a in promises(c)[:4]:
            buttons.watch(c, state, a.id)
            add(state, (f"Complete #{a.id}", f"done {a.id}"))
            if cfg.daily_notification_limit:
                add(state, (f"Remind in 1h #{a.id}", f"remind {a.id}"))
    elif state.get("logged"):
        ids = state["ids"]
        for aid in ids[:3]:
            buttons.watch(c, state, aid)
            add(
                state,
                (f"Set time #{aid}", "focus " + str(aid)),
                (f"Edit #{aid}", "edit " + str(aid)),
            )
        if state.get("opportunity"):
            opp = c.execute(
                "SELECT xmin::text AS rev FROM automation_opportunities WHERE topic=%s",
                (state["opportunity"],),
            ).fetchone()
            state["opp_version"] = opp["rev"]
            add(
                state,
                ("Investigate", "opportunity investigate"),
                ("Prepare brief", "eng propose " + state["opportunity"]),
                ("Dismiss", "opportunity dismiss"),
            )
        buttons.offer_undo(c, state, ids[-1])
    elif state.get("admin"):
        add(
            state,
            ("Breakdown", "run breakdown"),
            ("Compare weeks", "run compare"),
            ("Find improvements", "run automate"),
        )
    elif cmd in ("/today", "/review") and promises(c):
        add(state, ("Review commitments", "run commitments"))
        if level == "interactive":
            add(
                state,
                ("Timeline", "run timeline"),
                ("Review activities", "run reconcile"),
            )
    elif level == "interactive" and cmd in ("/today", "/yesterday", "/review", "/week"):
        add(
            state,
            ("Timeline", "run previousday" if cmd == "/yesterday" else "run timeline"),
            ("Review activities", "run reconcile"),
            ("Home", "page home"),
        )


def callback(c, payload, stamp, cfg, ref, state):
    from . import activities, reconcile

    pressed = buttons.consume(c, payload, stamp)
    if not pressed:
        return None
    action, old = pressed
    key, _, value = action.partition(" ")
    day = stamp.astimezone(cfg.zone).date()
    if key == "page":
        state["edit_id"] = payload["message_id"]
        return navigate(c, cfg, state, value)
    if not buttons.current(c, old):
        return reconcile.STALE
    if key in ("rating", "improvement"):
        from . import feedback

        if key == "rating":
            return feedback.rate(c, state, old["rating_target"], value)
        return feedback.capture(c, old, state, value)
    if key == "checkin":
        if value == "dismiss":
            activities.remember(c, ":dismiss." + old["checkin"], str(day))
        state.update(checkin_feedback=value)
        return "Thanks. I’ve recorded that feedback."
    if key == "profilechange":
        from . import profile

        return profile.confirm(c, day, old, state, value)
    if key == "ideadraft":
        from . import portfolio

        project, revision, quote, source, adviser = old["idea_draft"]
        if value == "cancel":
            return "Discarded the draft."
        if value == "edit":
            return "Send the revised idea with the project name."
        if not c.execute(
            "SELECT 1 FROM projects WHERE id=%s AND revision=%s AND state='active' FOR UPDATE",
            (project, revision),
        ).fetchone():
            return "That project changed. Check /projects before saving."
        return portfolio.capture(c, ref, source, quote, state, project, adviser)
    if key == "privacy":
        from . import privacy

        return privacy.callback(c, cfg, old, state, value)
    if key == "objective":
        from . import objectives

        return objectives.decide(c, cfg, day, old, state, value)
    if key == "fresh":
        from .dispatch import fresh

        return fresh(c, state)
    if key == "capture":
        from . import dispatch

        return dispatch.confirm(c, cfg, stamp, old, value, state, payload["message_id"])
    if key == "ideapermit" and old.get("idea_permission"):
        state["_permit"] = f"/ideaapproval {value} {old['idea_permission']['request']}"
        return "Checking approval."
    if key == "timer":
        from . import owner_controls

        action, ident = value.split()
        if action == "keep":
            return "Timer unchanged."
        if ident not in old.get("versions", {}):
            return reconcile.STALE
        return owner_controls.timers(c, cfg, stamp, state, action, ident)
    if key == "completegoal":
        from . import owner_controls

        ident, rev = map(int, value.split())
        return owner_controls.goal(c, day, ident, rev, "achieved", state)
    if key == "ask_minutes":
        from . import sessions

        row = reconcile.lookup(c, int(value))
        if (
            value not in old.get("versions", {})
            or not row
            or row.minutes is not None
            or row.start_at
        ):
            return reconcile.STALE
        sessions.ask(c, row, state)
        return "How long? Choose a duration or reply in minutes."
    if key == "pending":
        from .semantic_dispatch import pending_action

        return pending_action(c, cfg, state, value, stamp)
    if key == "included":
        aid, total, call = map(int, value.split())
        if str(aid) not in old.get("versions", {}) or not 0 < call < total <= 1440:
            return reconcile.STALE
        a = activities.Activity.model_validate(
            c.execute(
                "SELECT * FROM activities WHERE id=%s AND NOT cancelled", (aid,)
            ).fetchone()
        )
        activities.change(
            c,
            a,
            "duration",
            minutes=total,
            confidence="estimated",
            description=f"Includes a call in the final {call} minutes.",
        )
        state["ids"] = [aid]
        return f"Updated #{aid} to approximately {total} minutes including the call. /undo to reverse."
    if key == "progress":
        from . import followthrough

        try:
            return followthrough.resolve(c, cfg, day, old, state, value)
        except ValueError:
            return "That activity or objective changed. Reopen /progress."
    if key == "board":
        from . import board

        return board.callback(c, cfg, day, old, state, value)
    if key == "mail":
        from . import correspondence

        return (
            correspondence.respond(c, value, day, cfg, old, state, stamp)
            or "Refresh /inbox."
        )
    if key == "duration":
        from . import sessions

        return sessions.answer(c, old, state, value, cfg)
    if key == "eng":
        from . import commission

        try:
            return commission.action(c, cfg, stamp, old, state, value, button=True)
        except (ValueError, OverflowError):
            return "Review the schedule and project in /builder."
    if key == "leave":
        from . import holidays

        return holidays.choose(c, day, state, old, value)
    if key == "plan":
        from . import planning

        return planning.respond(c, cfg, stamp, "", "/plan " + value, old, state)
    if key == "choose_idea":
        from . import portfolio

        choices = old.get("idea_choices", [])
        if int(value) >= len(choices) or not portfolio.current(c, choices[int(value)]):
            return portfolio.STALE
        return portfolio.detail(c, choices[int(value)][0], state)
    if key == "issue":
        from . import attention

        attention.refresh(c, cfg, stamp)
        aid, revision = old["attention"]
        if not c.execute(
            "SELECT 1 FROM attention WHERE id=%s AND revision=%s", (aid, revision)
        ).fetchone():
            return reconcile.STALE
        return attention.respond(c, cfg, stamp, f"/attention {aid} {value}", old, state)
    if key == "journal":
        from . import journal

        return journal.respond(c, day, value, value, old, state)
    if key == "finish":
        return "Finished for today."
    if key == "undo":
        event = buttons.latest(c)
        return (
            activities.undo(c)
            if event and event["id"] == int(value)
            else reconcile.STALE
        )
    if key in ("focus", "edit"):
        return reconcile.focus(c, int(value), state, edit=key == "edit")
    if key in ("say", "review"):
        return reconcile.respond(
            c, value if key == "say" else "/reconcile " + value, stamp, cfg, old, state
        )
    if key == "remind":
        return activities.respond(
            c, "/remind " + value, stamp, cfg, ref, "text", state, None
        )
    if key in ("confirm", "done"):
        return activities.correct(c, f"/{key} {value}", cfg)
    if key == "opportunity":
        status = "INVESTIGATING" if value == "investigate" else "DISMISSED"
        changed = c.execute(
            """UPDATE automation_opportunities SET status=%s,updated_at=now()
          WHERE topic=%s AND xmin::text=%s AND status='IDENTIFIED'""",
            (status, old["opportunity"], old["opp_version"]),
        ).rowcount
        return (
            status.title() + " · " + old["opportunity"] if changed else reconcile.STALE
        )
    if key == "setting":
        if value in ("ai first", "ai smart"):
            state["consent"] = value
            add(state, ("Confirm", "consent " + value), ("Cancel", "page settings"))
            return "This allows eligible personal messages to go to the configured AI provider within your budget. Enable this mode?"
        command = "/" + value
    elif key == "consent" and value in ("ai first", "ai smart"):
        command = "/" + value
    elif key == "run":
        cap = capabilities.REGISTRY[value]
        if not cap.available(cfg):
            return "This feature is disabled in the server settings."
        command = cap.handler
    else:
        return None
    result = activities.respond(c, command, stamp, cfg, ref, "text", state, None)
    contextual(c, state, command.partition(" ")[0], cfg, day)
    if page := old.get("page") or old.get("parent"):
        state["edit_id"] = payload["message_id"]
        footer(state, page)
    return result
