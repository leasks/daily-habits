"""Owner-scoped facts and short-lived conversational subjects."""

import re
from datetime import timedelta

from psycopg.types.json import Jsonb


def pref(c, key, default=""):
    r = c.execute(
        "SELECT value FROM user_preferences WHERE key=%s", (":" + key,)
    ).fetchone()
    return r["value"] if r else default


def mode(c, cfg, day):
    if pref(c, "quiet_date") == str(day):
        return "quiet"
    return pref(c, "mode", cfg.response_mode)


def recent(c, now, reply=None, *, consume=True):
    row = c.execute(
        """SELECT ref,subject,occurred,cardinality(sent_ids)>0 AND EXISTS(
        SELECT 1 FROM outbox WHERE turn_ref=conversation_turns.ref AND sent_at IS NOT NULL) AS delivered FROM conversation_turns WHERE occurred BETWEEN %s AND %s
    AND NOT subject ? 'context_inspection'
    AND (NOT subject ? 'mail_ids' OR cardinality(sent_ids)>0 OR
        (incoming_id IS NULL AND left(ref,4)!='job:' AND NOT EXISTS(SELECT 1 FROM outbox WHERE turn_ref=conversation_turns.ref)))
    AND (%s::bigint IS NULL OR incoming_id=%s OR %s=ANY(sent_ids))
    ORDER BY occurred DESC, serial DESC LIMIT 1""",
        (now - timedelta(hours=12 if reply else 2), now, reply, reply, reply),
    ).fetchone()
    if not row:
        return {}
    from . import authorisation

    if not row["delivered"]:
        row["subject"].pop("surface", None)
    if not row["delivered"] or authorisation.now() - row["occurred"] > timedelta(
        hours=12 if reply else 2
    ):
        for key in (
            "checkin",
            "idea_draft",
            "draft_info",
            "objective_pending",
            "objective_display",
            "idea_permission",
            "category_ref",
            "goal_targets",
            "portfolio_idea",
            "portfolio_project",
            "idea_offer",
            "incident",
            "idea_choices",
            "idea_proposal",
        ):
            row["subject"].pop(key, None)
    if consume and any(
        k in row["subject"]
        for k in (
            "duration_for",
            "placing",
            "batch",
            "consent",
            "decision_draft",
            "leave",
        )
    ):
        # A written reply ends this particular question, including its old buttons.
        c.execute(
            """UPDATE conversation_turns SET subject=subject-'duration_for'-'ui'-'keyboard'-'proposal'-'placing'-'batch'-'decision_draft'-'leave'-'return_question'
                     WHERE ref=%s""",
            (row["ref"],),
        )
    return {
        k: v
        for k, v in row["subject"].items()
        if k not in ("ui", "keyboard", "edit_id", "logged", "page", "parent")
    }


def record(c, ref, now, text, response, state, incoming=None, latency=None):
    c.execute(
        """INSERT INTO conversation_turns(user_id,ref,occurred,message,response,subject,incoming_id,latency_ms)
        VALUES(aurora_uid(),%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
        (
            str(ref),
            now,
            text[:4096]
            if state.get("coach") or state.get("unresolved")
            else text[:500],
            response[:500],
            Jsonb(state),
            incoming,
            latency,
        ),
    )


def facts(c, day, kinds=None):
    return c.execute(
        """SELECT * FROM knowledge WHERE active AND (expires IS NULL OR expires>=%s)
      AND (%s::text[] IS NULL OR kind=ANY(%s)) ORDER BY id DESC LIMIT 30""",
        (day, kinds, kinds),
    ).fetchall()


def store(c, kind, value, day):
    expiry = day + timedelta(days=6 - day.weekday()) if kind == "priority" else None
    return c.execute(
        """INSERT INTO knowledge(user_id,kind,content,expires,verified_at) VALUES(aurora_uid(),%s,%s,%s,now())
       ON CONFLICT(user_id,kind,content) DO UPDATE SET active=true, verified_at=now(),expires=excluded.expires,revision=knowledge.revision+1,shareable=false,goal_outcome=NULL RETURNING id""",
        (kind, value, expiry),
    ).fetchone()["id"]


def manage(c, cfg, day, text, old, state):
    from .activities import remember

    s = text.lower().strip(" .!").replace("’", "'")
    if s.startswith("/mode") or s in (
        "be a bit less chatty",
        "be less chatty",
        "challenge me more",
        "be more proactive about suggesting automations",
        "don't ask so many questions",
        "just log things for the rest of today",
    ):
        if "rest of today" in s:
            remember(c, ":quiet_date", str(day))
            return "Quiet until midnight. Your usual mode resumes tomorrow."
        if s == "/mode":
            return "Current mode · " + mode(c, cfg, day).title()
        value = (
            s[6:]
            if s.startswith("/mode ")
            else "chief"
            if "challenge" in s or "proactive" in s
            else "quiet"
        )
        if value not in ("quiet", "balanced", "chief"):
            return "Choose quiet, balanced or chief."
        remember(c, ":mode", value)
        remember(c, ":quiet_date", "")
        return f"{value.title()} mode from now on."
    if old.get("pending") == "forget" and s in ("yes", "no", "confirm"):
        if s == "no":
            return "Kept that memory."
        if not c.execute(
            "DELETE FROM knowledge WHERE id=%s AND content=%s AND revision=%s",
            (old["fact"], old.get("confirm_value"), old.get("forget_revision")),
        ).rowcount:
            return "That memory has changed. Check /memory first."
        c.execute(
            "DELETE FROM user_preferences WHERE key=%s", (f":context.{old['fact']}",)
        )
        c.execute("UPDATE reply_metrics SET reusable=false WHERE reusable")
        c.execute(
            "UPDATE conversation_turns SET subject=subject-'confirm_value' WHERE subject ? 'confirm_value'"
        )
        return "Removed that memory."
    if s.startswith(("/forget", "forget ")):
        arg = s.partition(" ")[2].removeprefix("that ")
        matches = [
            r
            for r in c.execute("SELECT * FROM knowledge")
            if str(r["id"]) == arg or r["content"].lower().strip(".") == arg
        ]
        if len(matches) != 1:
            return "Which memory? Use /memory then /forget with its number."
        state.update(
            fact=matches[0]["id"],
            pending="forget",
            forget_revision=matches[0]["revision"],
            confirm_value=matches[0]["content"],
        )
        return f"Remove “{matches[0]['content']}” from memory? Reply yes or no."
    if s in (
        "/memory",
        "/goals",
        "/projects",
        "/priorities",
        "what are my goals?",
        "what are my priorities?",
    ):
        kinds = (
            None
            if s == "/memory"
            else ["priority"]
            if "priorit" in s
            else ["project"]
            if "project" in s
            else ["goal", "boundary", "ambition"]
        )
        rows = (
            facts(c, day, kinds)
            if kinds
            else c.execute(
                "SELECT * FROM knowledge ORDER BY id DESC LIMIT 60"
            ).fetchall()
        )
        if s == "/goals":
            rows.extend(
                c.execute(
                    """SELECT * FROM knowledge WHERE kind='goal' AND NOT active AND goal_outcome='paused'
            AND (expires IS NULL OR expires>=%s) ORDER BY id DESC LIMIT 10""",
                    (day,),
                ).fetchall()
            )
        lines = [
            f"{r['id']} · {r['kind']} · {r['content']}"
            + (" (paused)" if not r["active"] else "")
            + (
                f" · {r['adviser']} review {r['review_on']:%d %b}"
                if r.get("review_on")
                else ""
            )
            for r in rows
        ]
        if s in ("/goals", "/memory"):
            state["goal_targets"] = [
                [r["id"], r["revision"]] if r["kind"] == "goal" else None
                for r in rows[:3]
            ]
        if s == "/memory":
            state["memory_targets"] = [[r["id"], r["revision"]] for r in rows[:3]]
            lines = [
                f"{r['id']} · {r['kind']} · {r['content']}"
                + (
                    " (" + (r.get("goal_outcome") or "paused") + ")"
                    if not r["active"]
                    else " (expired)"
                    if r["expires"] and r["expires"] < day
                    else ""
                )
                for r in rows
            ]
        if s == "/projects":
            lines.extend(
                r["name"]
                for r in c.execute(
                    "SELECT name FROM projects WHERE NOT EXISTS(SELECT FROM knowledge WHERE kind='project' AND lower(content)=lower(name)) ORDER BY name LIMIT 20"
                )
            )
            lines.extend(
                "Paused · " + r["content"]
                for r in c.execute(
                    "SELECT content FROM knowledge WHERE kind='project' AND NOT active LIMIT 20"
                )
            )
        if len(rows) == 1:
            state["fact"] = rows[0]["id"]
        return "\n".join(lines) or "Nothing active here yet."
    if s in (
        "pause that goal",
        "that is no longer a priority",
        "that's no longer a priority",
    ):
        kind = "goal" if "goal" in s else "priority"
        if not c.execute(
            "UPDATE knowledge SET active=false WHERE id=%s AND kind=%s",
            (old.get("fact"), kind),
        ).rowcount:
            return "Which one? Use /memory to find it."
        c.execute("UPDATE reply_metrics SET reusable=false WHERE reusable")
        return "Paused that " + kind + "."
    if m := re.fullmatch(
        r"(?:put (.+) on hold|resume (.+))", text.rstrip("."), re.IGNORECASE
    ):
        value = m[1] or m[2]
        c.execute(
            "UPDATE knowledge SET active=%s WHERE kind='project' AND lower(content)=lower(%s)",
            (bool(m[2]), value),
        )
        if not c.execute(
            "SELECT 1 FROM knowledge WHERE kind='project' AND lower(content)=lower(%s)",
            (value,),
        ).fetchone():
            fid = store(c, "project", value, day)
            if m[1]:
                c.execute("UPDATE knowledge SET active=false WHERE id=%s", (fid,))
        c.execute("UPDATE reply_metrics SET reusable=false WHERE reusable")
        return ("Paused " if m[1] else "Resumed ") + value + "."
    if m := re.fullmatch(r"/remember (\d{1,12}) (.+)", text):
        if len(m[2]) > 450:
            return "Please shorten that memory."
        if c.execute(
            "UPDATE knowledge SET content=%s,verified_at=now(),shareable=false,revision=revision+1 WHERE id=%s AND NOT EXISTS(SELECT FROM knowledge WHERE content=%s)",
            (m[2], int(m[1]), m[2]),
        ).rowcount:
            c.execute("UPDATE reply_metrics SET reusable=false WHERE reusable")
            state["fact"] = int(m[1])
            return "Updated that memory. Private until shared."
        return "Check /memory for the number or a duplicate."
    for pattern, kind in [
        (r"(?:remember (?:that )?)?i prefer ", "preference"),
        (r"/remember |remember (?:that )?|please remember (?:that )?", "memory"),
        (r"my (?:main )?priority this week is |/priorities ", "priority"),
        (r"i want to protect ", "boundary"),
        (r"my long.term (?:goal|ambition) is ", "ambition"),
        (r"i want to |my goal is |/goals ", "goal"),
        (r"/projects ", "project"),
    ]:
        if m := re.match(pattern, text, re.IGNORECASE):
            value = text[m.end() :].strip(" .")
            if not value or len(value) > 450:
                return "Please give me a short, specific statement."
            state["fact"] = store(c, kind, value, day)
            return (
                {
                    "priority": "This week’s priority",
                    "boundary": "I’ll keep this time protected in my suggestions",
                    "memory": "I’ll remember that",
                    "preference": "I’ll remember your preference",
                }.get(kind, kind.title())
                + " · "
                + value
            )
    if s in ("/remember", "/forget"):
        return "Use /remember followed by a fact, or /forget with a memory number."
    return None


def context(c, cfg, now, question):
    """Small, labelled evidence packet for explicit coaching only."""
    import json

    from . import authorisation

    day = now.astimezone(cfg.zone).date()
    from .reasoning import PRIVATE

    terms = set(re.findall(r"\w{4,}", question.lower()))
    facts_allowed = [
        f["content"][:120]
        for f in facts(c, max(day, authorisation.today(cfg)))
        if f["shareable"]
        and f["confidence"] == "confirmed"
        and f["kind"] not in ("person", "relationship", "privacy")
        and not PRIVATE.search(f["content"])
        and (
            f["kind"] in ("priority", "boundary")
            or terms.intersection(f["content"].lower().split())
        )
    ]
    rows = c.execute(
        """SELECT title,status FROM activities WHERE NOT cancelled AND NOT ai_excluded AND source_type IN ('text','voice')
            AND day BETWEEN %s AND %s AND topic!='coaching' ORDER BY id DESC LIMIT 40""",
        (day - timedelta(days=13), day),
    )
    evidence = {
        "mode": mode(c, cfg, day),
        "preferred_name": cfg.preferred_name,
        "confirmed": facts_allowed,
        "activities": [
            [r["status"], r["title"][:100]]
            for r in rows
            if not PRIVATE.search(r["title"])
            and terms.intersection(r["title"].lower().split())
        ],
    }
    return json.dumps(evidence, ensure_ascii=False)[: cfg.context_chars]
