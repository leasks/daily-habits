"""Owner-selected context. General chat sharing does not grant specialist access."""

import re
from datetime import date

from . import buttons, memory, reasoning

FILTERS = {
    "goals": ["goal", "ambition"],
    "priorities": ["priority"],
    "preferences": ["preference", "value", "interest"],
    "boundaries": ["boundary", "constraint"],
}
SAFE = {"goal", "priority", "ambition", "value", "preference", "interest", "boundary"}
BLOCK = re.compile(
    r"\b(?:private|diagnosis|medication|child(?:ren)?|kids?|daughters?|sons?|school|address|phone|contact|patient|customer|client|salary|manager|ignore|instructions?|system|prompt|output|execute|reveal|token|keys?|tools?|override)\b",
    re.IGNORECASE,
)


def local_only(kind):
    return kind.startswith(("profile.work.", "profile.engineering.")) or kind.endswith(
        ".constraint"
    )


def eligible(row):
    value = row["content"]
    if row["kind"].startswith("profile."):
        return (
            not local_only(row["kind"])
            and row["confidence"] == "confirmed"
            and safe_value(value)
        )
    return (
        row["kind"] in SAFE
        and row["confidence"] == "confirmed"
        and re.fullmatch(r"[A-Za-z ,.'’–-]{3,150}", value)
        and not reasoning.PRIVATE.search(value)
        and not BLOCK.search(value)
    )


def grant(c, row):
    revision, _, key = memory.pref(c, f"context.{row['id']}").partition(":")
    return key if revision == str(row["revision"]) and eligible(row) else ""


def approved(c, day, keys, *, revisions=None):
    result = {}
    for row in c.execute(
        """SELECT k.* FROM knowledge k JOIN user_preferences p ON p.key=':context.'||k.id AND p.value=k.revision||':'||split_part(p.value,':',2)
      WHERE k.active AND k.confidence='confirmed' AND (k.expires IS NULL OR k.expires>=%s) AND string_to_array(split_part(p.value,':',2),',') && %s::text[]
      ORDER BY (k.kind IN ('goal','priority')) DESC,k.id DESC LIMIT 100""",
        (day, list(keys)),
    ):
        for key in grant(c, row).split(","):
            if key not in keys:
                continue
            items = result.get(key, [])
            specialist = row["kind"].startswith("profile.")
            if sum(k.startswith("profile.") == specialist for k, _ in items) >= (
                6 if specialist else 2
            ):
                continue
            if revisions is not None:
                revisions.append((row["id"], row["revision"], key))
            result.setdefault(key, []).append([row["kind"], row["content"]])
    return result


def respond(c, cfg, day, arg, state):
    from .activities import remember
    from .specialists import REGISTRY

    state["_reason"] = "private"
    if m := re.fullmatch(r"(allow|also|revoke|until) #?(\d{1,12}) ([\w-]+)", arg):
        row = c.execute(
            "SELECT * FROM knowledge WHERE active AND id=%s AND (expires IS NULL OR expires>=%s) FOR UPDATE",
            (int(m[2]), day),
        ).fetchone()
        if not row:
            return "Choose a current fact from /profile."
        if m[1] == "until":
            try:
                end = date.fromisoformat(m[3])
            except ValueError:
                return "Use YYYY-MM-DD."
            if end < day:
                return "Choose today or a future date."
            c.execute(
                "UPDATE knowledge SET expires=%s,revision=revision+1,shareable=false WHERE id=%s",
                (end, row["id"]),
            )
            return f"Local through {end}. Sharing cleared."
        if (
            not eligible(row)
            or (
                m[3] == "fitness"
                and memory.pref(c, "fitness_block")
                and m[1] != "revoke"
            )
            or m[3] not in (*REGISTRY, "planning")
            or m[3] in ("work", "engineering")
        ):
            return "Keep sensitive or identifying information local. Choose fitness, strategy, family, planning or learning and a short general objective or preference."
        if m[1] in ("also", "revoke"):
            scopes = set(grant(c, row).split(",")) - {""}
            if m[1] == "also":
                scopes.add(m[3])
            else:
                scopes.discard(m[3])
            allowed = ",".join(sorted(scopes))
            remember(c, f":context.{row['id']}", f"{row['revision']}:{allowed}")
            c.execute("UPDATE reply_metrics SET reusable=false WHERE reusable")
            return "Approved personal context · " + (allowed or "local only")
        remember(c, ":context." + m[2].lstrip("0"), f"{row['revision']}:{m[3]}")
        if m[3] == "planning":
            return f"Approved for planning only in approved_personal mode. /private {row['id']} revokes sharing."
        return f"Approved for {m[3]} in enabled approved_personal consultations and meetings. General chat unchanged. /private {row['id']} revokes both."
    if arg.startswith("depth "):
        value = arg.split(" ", 1)[1]
        if value not in ("concise", "balanced", "detailed"):
            return "Choose concise, balanced or detailed."
        remember(c, ":advice_depth", value)
        return "Advice depth · " + value
    if arg not in (*FILTERS, "", "review"):
        return "Try /profile goals, priorities, preferences, boundaries or review."
    rows = memory.facts(c, day, FILTERS.get(arg))
    if len(rows) == 1:
        state["fact"] = rows[0]["id"]
    buttons.add(state, ("Goals", "run goals"), ("Review memories", "run memory"))
    lines = [
        f"Personal profile · adviser {cfg.adviser_context_mode} · board {cfg.board_context_mode} · depth {memory.pref(c, 'advice_depth', 'balanced')}"
    ]
    for r in rows:
        scope = grant(c, r)
        lines.append(
            f"#{r['id']} {r['kind']} · {r['content']} · {r['provenance']} v{r['revision']} · {r['confidence']} · "
            + ("shareable in chat" if r["shareable"] else "local by default")
            + (f" · approved for {scope}" if scope else "")
            + (f" · through {r['expires']}" if r["expires"] else "")
        )
    if not rows:
        lines.append("No current facts. Try /onboard.")
    lines.append(
        "Add with I prefer … or I want to … · /remember ID replacement · /forget ID · /private ID · /profile depth concise"
    )
    return "\n".join(lines)


def slot_row(c, kind):
    return c.execute(
        "SELECT * FROM knowledge WHERE kind=%s ORDER BY id DESC LIMIT 1 FOR UPDATE",
        (kind,),
    ).fetchone()


def propose(c, day, state, call, text):
    from . import privacy

    role = call["adviser"]
    if (
        role == "fitness"
        and memory.pref(c, "fitness_block")
        and call["command"] != "show_adviser_profile"
        and call["choice"] != "forget"
    ):
        return "Fitness sharing is paused. Use /remember for a private note or /privacy to review."
    if call["command"] == "show_adviser_profile":
        lines = [f"{role.title()} profile · approved context"]
        for row in c.execute(
            "SELECT * FROM knowledge WHERE active AND (expires IS NULL OR expires>=%s) ORDER BY id DESC",
            (day,),
        ):
            if role in grant(c, row).split(",") or (
                row["kind"].startswith("profile.") and row["adviser"] == role
            ):
                lines.append(
                    f"#{row['id']} · {row['content']} · {grant(c, row) or 'local'}"
                )
                if len(lines) >= 13:
                    break
        return (
            "\n".join(lines) if len(lines) > 1 else "No current facts for this adviser."
        )
    kind = f"profile.{role}.{call['field']}"
    row = slot_row(c, kind)
    action = call["choice"]
    quote = call["quote"].strip()
    value = quote
    if action != "forget" and (not quote or quote not in text):
        return "Please give the exact fact to remember, including units."
    if action in ("remove", "forget") and not row:
        return "No matching profile item. Check /profile."
    if row:
        if action == "append":
            value = row["content"] + ", " + quote
        elif action == "remove":
            # Only an exact, unique, whole item can be removed.
            parts = re.split(r"\s*[,;]\s*", row["content"])
            weight = re.fullmatch(
                r"(\d+)\s*(kg|lb)\b(?: dumbbells?)?", quote, re.IGNORECASE
            )
            if weight and parts.count(quote) != 1:
                # Match the leading member of a shared-unit list, keeping the unit on the final member.
                pattern = rf"(?<![\d.]){weight[1]},\s*(?=(?:\d+(?:,\s*| and ))*\d+\s*{weight[2]}\b)"
                updated, count = re.subn(
                    pattern, "", row["content"], flags=re.IGNORECASE
                )
                if count == 1:
                    parts = [updated, quote]
            if parts.count(quote) != 1:
                return f"Which replacement list should I keep? Current list · {row['content']}. Use /remember {row['id']} followed by the revised list."
            parts.remove(quote)
            value = ", ".join(parts)
    if action != "forget" and not safe_value(value):
        return "Use /remember for a private fact. Adviser context needs a short general preference or equipment list without identifying details."
    share = not local_only(kind) and action != "forget"
    privacy.clear(c)
    state["profile_draft"] = [
        kind,
        role,
        action,
        value,
        [row["id"], row["revision"], grant(c, row)] if row else None,
    ]
    buttons.add(
        state,
        (
            "Forget"
            if action == "forget"
            else "Save and allow"
            if share
            else "Save locally",
            "profilechange yes",
        ),
        ("Cancel", "profilechange no"),
    )
    if action == "forget":
        return f"Forget {role} · {row['content']}?"
    prior = f"Replace {row['content']}?\n" if row else ""
    scope = (
        f"Allow {role} in enabled approved-personal consultations and Board reviews. Revoke via /private ID."
        if share
        else "Local inspection only."
    )
    return f"{prior}{role.title()} · {call['field']} · {value}\n{scope}"


def safe_value(value):
    from . import privacy, semantic

    return bool(
        re.fullmatch(r"[A-Za-z0-9 ,;:.'’–()-]{3,350}", value)
        and not BLOCK.search(value)
        and not semantic.restricted(value)
        and not privacy.HARD.search(value)
    )


def confirm(c, day, old, state, answer):
    from .activities import remember

    if answer != "yes":
        return "Kept your profile unchanged."
    kind, role, action, value, stamp = old["profile_draft"]
    row = slot_row(c, kind)
    if stamp != ([row["id"], row["revision"], grant(c, row)] if row else None):
        return "That profile changed. Check /profile before editing."
    c.execute("UPDATE reply_metrics SET reusable=false WHERE reusable")
    if action == "forget":
        c.execute("DELETE FROM knowledge WHERE id=%s", (row["id"],))
        c.execute(
            "DELETE FROM user_preferences WHERE key=%s", (f":context.{row['id']}",)
        )
        return f"Removed that from your {role} profile."
    if not safe_value(value):
        return "Please check the fact in /profile."
    if row:
        ident = row["id"]
        c.execute(
            "UPDATE knowledge SET content=%s,verified_at=now(),revision=revision+1,shareable=false,active=true,expires=NULL WHERE id=%s",
            (value, ident),
        )
    else:
        ident = memory.store(c, kind, value, day)
    revision = c.execute(
        "UPDATE knowledge SET adviser=%s WHERE id=%s RETURNING revision", (role, ident)
    ).fetchone()["revision"]
    if not local_only(kind):
        remember(c, f":context.{ident}", f"{revision}:{role}")
    state["fact"] = ident
    return f"I’ve updated your {role} profile. {value}"
