"""Local owner controls and one-use interpretation of a single inbox item."""

import re
import secrets
from datetime import timedelta

from . import authorisation, buttons, intelligence, memory, reasoning

MODES = {
    "strict": "Conservative checks including work and family references",
    "balanced": "Routine family and at-work references",
    "trusted": "Also ordinary workplace and colleague references",
}
ROUTINE = re.compile(
    r"\b(?:at work|children|child|kids?|daughters?|sons?|my wife|my husband)\b",
    re.IGNORECASE,
)
BROADER = re.compile(r"\b(?:workplace|colleagues?)\b", re.IGNORECASE)
HARD = re.compile(
    r"\b(?:api[_ -]?keys?|passphrases?|passwords?|tokens?|credentials?|authentication|pin code|forwarded|imported|attachment|documents?|employer|internal only|client|confidential)\b",
    re.IGNORECASE,
)


def mode(c, cfg):
    return memory.pref(c, "privacy") or cfg.privacy_mode


def eligible(text, level="trusted"):
    from .semantic import restricted

    if level == "strict" or HARD.search(text) or len(text) > 450:
        return False
    screened = ROUTINE.sub(" personal ", text)
    if level == "trusted":
        screened = BROADER.sub(" personal ", screened)
    return screened != text and not restricted(screened)


def command(text):
    name = text.strip().casefold().rstrip(".?!")
    if name == "/privacy" or name.startswith("/privacy "):
        return name[8:].strip() or "show"
    return {
        "what are my privacy settings": "show",
        "what information are you sharing with ai": "show",
        "stop sharing my fitness information with ai": "fitness-off",
        "keep the next message private": "next",
        "keep this conversation local": "local",
        "allow that message just this once": "once",
        **{f"switch to {m} privacy mode": m for m in MODES},
    }.get(name)


def clear(c):
    c.execute("""UPDATE conversation_turns SET subject=subject-'ui'-'keyboard'-'privacy_offer'-'privacy_mode'-'profile_draft'-'idea_draft'-'draft_info'-'assessment_grants'
    WHERE subject ?| array['assessment_grants','privacy_offer','privacy_mode','profile_draft','idea_draft','link_choices','improvement','rating_target']""")
    c.execute(
        """UPDATE personal_logs SET payload=payload-'once' || '{"cancelled_once":true}' WHERE NOT processed AND payload ? 'once'"""
    )


def invalidate_matching(c):
    from .activities import remember

    remember(c, ":matching_epoch", secrets.token_hex(12))
    c.execute("DELETE FROM user_preferences WHERE key=':checkin.brief'")
    c.execute(
        "UPDATE conversation_turns SET subject=subject-'ui'-'keyboard'-'assessment_grants' WHERE subject ? 'assessment_grants'"
    )
    c.execute("UPDATE reply_metrics SET reusable=false WHERE reusable")
    c.execute("""UPDATE conversation_turns SET subject=subject-'ui'-'keyboard'-'link_choices'-'objective_pending'
      WHERE subject ? 'link_choices' OR (subject ? 'relationships' AND subject ? 'objective_pending')""")


def panel(c, cfg, state, arg):
    from .activities import remember

    state.update(_reason="private")
    if arg == "assessment" or arg.startswith("assessment "):
        from . import checkin_context

        return checkin_context.panel(c, cfg, state, arg.partition(" ")[2])
    if arg == "unassess":
        from . import checkin_context

        checkin_context.reset(c)
        return "Revoked all scheduled wording. Aggregate settings remain unchanged. /proactive briefings_only stops discretionary check-ins."
    if arg == "audit":
        rows = c.execute("""SELECT day,activity_id FROM objective_links
          WHERE classification='friction' AND decision='progress' AND decided_at IS NULL
          ORDER BY day DESC,activity_id DESC LIMIT 20""").fetchall()
        return (
            "Historical automatic friction links ignored for progress (latest 20). No edits.\n"
            + (
                "\n".join(f"{r['day']} · activity #{r['activity_id']}" for r in rows)
                or "None found."
            )
        )
    if arg == "pause":
        clear(c)
        remember(c, ":ai_pause", "yes")
        return "Provider calls paused, including voice and scheduled AI. Local jobs continue. Use /privacy resume to review."
    if arg == "resume":
        clear(c)
        state["privacy_mode"] = ["resume", "resume"]
        buttons.add(
            state, ("Resume AI", "privacy confirm"), ("Cancel", "privacy cancel")
        )
        return "Resume provider calls under your existing voice, conversation and scheduled AI settings? Conversation holds stay in place."
    if arg == "fitness-off":
        from . import checkin_context

        checkin_context.reset(c)
        invalidate_matching(c)
        clear(c)
        remember(c, ":fitness_block", "yes")
        c.execute(
            "DELETE FROM user_preferences WHERE key LIKE ':context.%%' AND string_to_array(split_part(value,':',2),',') && ARRAY['fitness','board-fitness']"
        )
        c.execute(
            "DELETE FROM user_preferences WHERE key IN (SELECT ':context.'||id FROM knowledge WHERE adviser='fitness' OR kind LIKE 'profile.fitness.%%')"
        )
        c.execute("DELETE FROM user_preferences WHERE key LIKE ':link.%%'")
        c.execute(
            "UPDATE knowledge SET shareable=false WHERE adviser='fitness' OR kind LIKE 'profile.fitness.%%'"
        )
        c.execute("UPDATE reply_metrics SET reusable=false WHERE reusable")
        return "Stopped fitness adviser AI and strength check-ins. Cleared fitness grants, scheduled wording and all matching titles. New messages and general summaries still use your AI settings. Use /ai local to stop general AI processing."
    if arg == "fitness-on":
        clear(c)
        state["privacy_mode"] = ["fitness-on", "fitness"]
        buttons.add(
            state, ("Allow fitness", "privacy confirm"), ("Cancel", "privacy cancel")
        )
        return "Allow enabled fitness consultations and strength check-ins again? Previously removed grants stay revoked."
    if arg == "objectives":
        choices = candidates(c, cfg, all_items=True)
        state["link_choices"] = list(choices)
        lines = [
            "Allow a screened title in future AI tool requests for activity matching. A revision ends access. /privacy unlink revokes all."
        ]
        for i, (token, t) in enumerate(choices.items(), 1):
            action = "Revoke" if memory.pref(c, "link." + token) == "yes" else "Allow"
            buttons.add(state, (f"{action} {i}", f"privacy {action} {i}"))
            lines.append(f"{i}. {t.kind} · {t.title}")
        return "\n".join(lines)
    if arg == "unlink":
        invalidate_matching(c)
        c.execute("DELETE FROM user_preferences WHERE key LIKE ':link.%%'")
        c.execute(
            "UPDATE conversation_turns SET subject=subject-'ui'-'keyboard' WHERE subject ? 'link_choices'"
        )
        return "Revoked all title grants for activity matching. Scheduled objective wording requires fresh approval."
    if arg == "once":
        return "Use Allow once on the original message so I can verify exactly what you approved."
    if arg in ("next", "local"):
        clear(c)
        remember(c, ":privacy_hold", arg)
        return (
            "Local only for the next message. Scheduled AI is independent. /privacy pause stops provider calls."
            if arg == "next"
            else "Keeping messages local until /new. Scheduled AI is independent. /privacy pause stops provider calls."
        )
    if arg in (*MODES, "default"):
        clear(c)
        target = cfg.privacy_mode if arg == "default" else arg
        state["privacy_mode"] = [arg, target]
        buttons.add(
            state,
            ("Confirm " + target, "privacy confirm"),
            ("Cancel", "privacy cancel"),
        )
        return f"Use {target}? {MODES[target]}. Screened personal messages may go to your AI provider for interpretation. Imported content and adviser grants stay unchanged."
    current = mode(c, cfg)
    paused = bool(memory.pref(c, "ai_pause"))
    matching = len(candidates(c, cfg))
    from . import profile, specialists

    keys = list(specialists.REGISTRY)
    day = authorisation.today(cfg)
    specialist = sum(map(len, profile.approved(c, day, keys + ["planning"]).values()))
    board = sum(map(len, profile.approved(c, day, keys, board=True).values()))
    grants = c.execute(
        "SELECT count(*) n FROM user_preferences WHERE key LIKE ':context.%%'"
    ).fetchone()["n"]
    scheduled = c.execute(
        "SELECT count(*) n FROM user_preferences WHERE key LIKE ':assessment.%%'"
    ).fetchone()["n"]
    return (
        f"Privacy · {current} · {MODES[current]}\n"
        f"AI processing · {intelligence.mode(c, cfg)} · one-time overrides {'available' if not paused and cfg.privacy_allow_one_time_override and cfg.cos_dispatch_mode == 'tools' and intelligence.mode(c, cfg) == 'ai_first' and not memory.pref(c, 'privacy_hold') else 'off'} · hold {memory.pref(c, 'privacy_hold') or 'none'}\n"
        "Manual text and approved transcripts only. Credentials and sensitive records blocked. Imports require separate permission.\n"
        f"Advisers · {cfg.adviser_context_mode} · Board · {cfg.board_context_mode} · {grants} saved scope entries. Inspect /profile and revoke with /private ID.\n"
        f"Fitness block · {memory.pref(c, 'fitness_block') or 'off'} · /privacy fitness-off or /privacy fitness-on.\n"
        f"Provider calls · {'paused' if paused else 'subject to /ai settings'} · /privacy pause or resume. Holds affect conversation only.\n"
        f"Adviser & planning grants {specialist} (AI {cfg.adviser_ai_enabled}, planning {cfg.planning_ai_enabled}) · Board grants {board} (AI {cfg.board_ai_enabled}). /profile revoke ID scope.\n"
        f"Voice {cfg.voice_enabled} · scheduled assessments {cfg.cos_proactive_ai_enabled} · extended context {cfg.cos_proactive_aggregates}. /privacy audit checks old friction links.\n"
        f"Scheduled wording · {scheduled} saved approvals, rechecked each call. /privacy assessment or /privacy unassess.\n"
        f"Activity matching · {matching} approved · legacy titles off (COS_OBJECTIVE_CONTEXT={cfg.cos_objective_context}, aggregate strength only). /privacy objectives or /privacy unlink.\n/privacy strict, balanced, trusted or default · /privacy next or local · /new clears holds and pending approvals."
    )


def offer(c, cfg, out, ref, state):
    if not (
        cfg.privacy_allow_one_time_override
        and not memory.pref(c, "ai_pause")
        and out.source == "text"
        and eligible(out.message)
    ):
        return None
    row = c.execute(
        "SELECT payload FROM personal_logs WHERE update_id=%s", (ref,)
    ).fetchone()
    if (
        not row
        or row["payload"].get("text") != out.message
        or not row["payload"].get("incoming")
        or any(k in row["payload"] for k in ("edited", "imported", "reply"))
    ):
        return None
    clear(c)
    state["privacy_offer"] = [
        ref,
        reasoning.digest(out.message),
        "interpret",
        mode(c, cfg),
    ]
    buttons.add(
        state,
        ("Allow once", "privacy allow"),
        ("Keep private", "privacy cancel"),
        ("Edit message", "privacy edit"),
        ("Privacy settings", "privacy settings"),
    )
    return f"Kept local because of a work or family reference. Share only this message with your AI provider for interpretation and permission checks? Normal action rules still apply. Expires in {cfg.privacy_override_timeout_minutes} minutes. Use /log for local capture.\n{out.message}"


def original(c, cfg, permit):
    if not cfg.privacy_allow_one_time_override or cfg.cos_dispatch_mode != "tools":
        return None
    if (
        len(permit) != 4
        or permit[2:] != ["interpret", mode(c, cfg)]
        or memory.pref(c, "privacy_hold")
        or memory.pref(c, "ai_pause")
        or intelligence.mode(c, cfg) != "ai_first"
    ):
        return None
    ref, digest = permit[:2]
    row = c.execute(
        "SELECT payload,received FROM personal_logs WHERE update_id=%s FOR UPDATE",
        (ref,),
    ).fetchone()
    if not row or not timedelta(0) <= authorisation.now() - row["received"] < timedelta(
        minutes=cfg.privacy_override_timeout_minutes
    ):
        return None
    data = row["payload"] or {}
    text = data.get("text", "")
    if (
        data
        and set(data) == {"text", "incoming"}
        and reasoning.digest(text) == digest
        and eligible(text)
    ):
        return text


def callback(c, cfg, old, state, value):
    from .activities import remember

    if value.startswith("assessment "):
        from . import checkin_context

        return checkin_context.confirm(c, cfg, old, value.split()[1])
    if value.startswith(("Allow ", "Revoke ")):
        action, n = value.split()
        token = old["link_choices"][int(n) - 1]
        if token not in candidates(c, cfg, all_items=True):
            return "That objective changed. Reopen /privacy objectives."
        c.execute(
            "UPDATE conversation_turns SET subject=subject-'ui'-'keyboard' WHERE subject ? 'link_choices'"
        )
        invalidate_matching(c)
        remember(c, ":link." + token, "yes" if action == "Allow" else "")
        return "Activity matching permission updated. Reapprove scheduled objective wording separately."
    if value == "confirm" and old.get("privacy_mode"):
        arg, target = old["privacy_mode"]
        clear(c)
        if arg == "resume":
            remember(c, ":ai_pause", "")
            return panel(c, cfg, state, "show")
        if arg == "fitness-on":
            remember(c, ":fitness_block", "")
            return panel(c, cfg, state, "show")
        if arg != "default" or target == cfg.privacy_mode:
            remember(c, ":privacy", "" if arg == "default" else arg)
            return panel(c, cfg, state, "show")
    if value == "allow" and (permit := old.get("privacy_offer")):
        if original(c, cfg, permit) and not memory.pref(c, "privacy_hold"):
            state["_once"] = permit
            return "Checking your request."
        return "Approval expired or message changed. Kept private."
    if value == "settings":
        return panel(c, cfg, state, "show")
    return (
        "Send the edited message as a new request."
        if value == "edit"
        else "Kept your existing settings and message private."
    )


def candidates(c, cfg, *, all_items=False):
    from . import objectives, semantic

    if (
        not all_items
        and not c.execute(
            "SELECT 1 FROM user_preferences WHERE key LIKE ':link.%%' LIMIT 1"
        ).fetchone()
    ):
        return {}
    result = {}
    for target in objectives.targets(c, cfg, authorisation.today(cfg)):
        if (
            target.muted
            or (target.adviser == "fitness" and memory.pref(c, "fitness_block"))
            or target.adviser in ("engineering", "work")
            or len(target.title) > 150
            or HARD.search(target.title)
            or semantic.restricted(target.title)
        ):
            continue
        if (
            target.kind == "commitment"
            and not c.execute(
                "SELECT 1 FROM activities WHERE id=%s AND NOT ai_excluded",
                (int(target.key.split(":")[1]),),
            ).fetchone()
        ):
            continue
        if (
            target.kind == "goal"
            and not c.execute(
                "SELECT 1 FROM knowledge WHERE id=%s AND shareable",
                (int(target.key.split(":")[1]),),
            ).fetchone()
        ):
            continue
        token = reasoning.digest([target.stamp, target.title])
        if all_items or memory.pref(c, "link." + token) == "yes":
            result[token] = target
        if len(result) >= 12:
            break
    return result
