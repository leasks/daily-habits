"""Local owner controls and one-use interpretation of a single inbox item."""

import re
from datetime import timedelta

from . import authorisation, buttons, intelligence, memory, reasoning

MODES = {
    "strict": "Conservative checks including work and family references",
    "balanced": "Routine family and at-work references",
    "trusted": "Also ordinary workplace and colleague references",
}
ROUTINE = re.compile(
    r"\b(?:at work|children|child|kids?|daughters?|sons?|my wife|my husband)\b", re.IGNORECASE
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
        "keep the next message private": "next",
        "keep this conversation local": "local",
        "allow that message just this once": "once",
        **{f"switch to {m} privacy mode": m for m in MODES},
    }.get(name)


def clear(c):
    c.execute("""UPDATE conversation_turns SET subject=subject-'ui'-'keyboard'-'privacy_offer'-'privacy_mode'-'profile_draft'-'idea_draft'
    WHERE subject ?| array['privacy_offer','privacy_mode','profile_draft','idea_draft']""")
    c.execute(
        """UPDATE personal_logs SET payload=payload-'once' || '{"cancelled_once":true}' WHERE NOT processed AND payload ? 'once'"""
    )


def panel(c, cfg, state, arg):
    from .activities import remember

    state.update(_reason="private")
    if arg == "once":
        return "Use Allow once on the original message so I can verify exactly what you approved."
    if arg in ("next", "local"):
        clear(c)
        remember(c, ":privacy_hold", arg)
        return (
            "Local only for the next message."
            if arg == "next"
            else "Keeping messages local until /new."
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
    grants = c.execute(
        "SELECT count(*) n FROM user_preferences WHERE key LIKE ':context.%%'"
    ).fetchone()["n"]
    return (
        f"Privacy · {current} · {MODES[current]}\n"
        f"AI processing · {intelligence.mode(c, cfg)} · one-time overrides {'available' if cfg.privacy_allow_one_time_override and cfg.cos_dispatch_mode == 'tools' else 'off'} · hold {memory.pref(c, 'privacy_hold') or 'none'}\n"
        "Manual text and approved transcripts only. Credentials and sensitive records blocked. Imports require separate permission.\n"
        f"Advisers · {cfg.adviser_context_mode} · Board · {cfg.board_context_mode} · {grants} saved scope entries. Inspect /profile and revoke with /private ID.\n"
        "/privacy strict, balanced, trusted or default · /privacy next or local · /new clears holds and pending approvals."
    )


def offer(c, cfg, out, ref, state):
    if not (
        cfg.privacy_allow_one_time_override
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
    state["privacy_offer"] = [ref, reasoning.digest(out.message)]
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
    ref, digest = permit
    row = c.execute(
        "SELECT payload,received FROM personal_logs WHERE update_id=%s FOR UPDATE",
        (ref,),
    ).fetchone()
    if not row or not timedelta(0) <= authorisation.now() - row["received"] < timedelta(
        minutes=cfg.privacy_override_timeout_minutes
    ):
        return None
    data = row["payload"]
    text = data.get("text", "")
    if (
        set(data) == {"text", "incoming"}
        and reasoning.digest(text) == digest
        and eligible(text)
    ):
        return text


def callback(c, cfg, old, state, value):
    from .activities import remember

    if value == "confirm" and old.get("privacy_mode"):
        arg, target = old["privacy_mode"]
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
