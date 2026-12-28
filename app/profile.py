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


def eligible(row):
    value = row["content"]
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
      WHERE k.active AND k.confidence='confirmed' AND (k.expires IS NULL OR k.expires>=%s) AND split_part(p.value,':',2)=ANY(%s)
      ORDER BY (k.kind IN ('goal','priority')) DESC,k.id DESC LIMIT 100""",
        (day, list(keys)),
    ):
        key = grant(c, row)
        if key in keys and len(result.get(key, [])) < 2:
            if revisions is not None:
                revisions.append((row["id"], row["revision"], key))
            result.setdefault(key, []).append([row["kind"], row["content"]])
    return result


def respond(c, cfg, day, arg, state):
    from .activities import remember
    from .specialists import REGISTRY

    state["_reason"] = "private"
    if m := re.fullmatch(r"(allow|until) #?(\d{1,12}) ([\w-]+)", arg):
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
            or m[3] not in (*REGISTRY, "planning")
            or m[3] in ("work", "engineering")
        ):
            return "Keep sensitive or identifying information local. Choose fitness, strategy, family, planning or learning and a short general objective or preference."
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
