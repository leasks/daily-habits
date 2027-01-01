"""Owner feedback keeps a bounded label on the delivered turn, never its text."""

from typing import Literal, get_args

from . import buttons, portfolio

Label = Literal[
    "helpful",
    "intent",
    "command",
    "category",
    "memory",
    "association",
    "privacy",
    "response",
    "context",
    "capability",
    "execution",
    "missed opportunity",
    "interruption",
]
LABELS = get_args(Label)


def report(c):
    rows = c.execute(
        """SELECT subject->>'rating' label,count(*) n FROM conversation_turns WHERE subject ? 'rating' GROUP BY 1 ORDER BY 2 DESC"""
    )
    return "Recent owner feedback · retained conversations\n" + (
        "\n".join(f"{r['label']} · {r['n']}" for r in rows if r["label"] in LABELS)
        or "Reply /feedback to a response or tell me what went wrong."
    )


def target(c, now, reply):
    return c.execute(
        """SELECT ref,subject FROM conversation_turns
    WHERE occurred BETWEEN %s - interval '12 hours' AND %s AND cardinality(sent_ids)>0
    AND (%s::bigint IS NULL OR %s=ANY(sent_ids)) AND NOT subject ? 'rating_target'
    ORDER BY occurred DESC,serial DESC LIMIT 1 FOR UPDATE""",
        (now, now, reply, reply),
    ).fetchone()


def prompt(c, now, reply, state, label=None):
    row = target(c, now, reply)
    if not row:
        return "Reply to a recent delivered response with /feedback."
    state["rating_target"] = row["ref"]
    if label:
        return rate(c, state, row["ref"], label)
    buttons.add(
        state,
        ("Helpful", "rating helpful"),
        ("Incorrect", "rating intent"),
        ("Unrelated", "rating association"),
        ("Missing memory", "rating memory"),
    )
    return "How did that response work for you?"


def rate(c, state, ref, label):
    if label not in LABELS:
        return "Please select a feedback category."
    changed = c.execute(
        """UPDATE conversation_turns SET subject=jsonb_set(subject,'{rating}',to_jsonb(%s::text)) WHERE ref=%s AND cardinality(sent_ids)>0 RETURNING subject""",
        (label, ref),
    ).fetchone()
    if not changed:
        return "That response expired."
    state.update(rating_target=ref)
    if label == "helpful":
        return "Thanks, I’ve marked that as helpful."
    total = c.execute(
        "SELECT count(*) n FROM conversation_turns WHERE subject->>'rating'=%s",
        (label,),
    ).fetchone()["n"]
    receipt = f"Recorded feedback · {label} · {total} recent. "
    ids = changed["subject"].get("ids", [])
    if ids:
        receipt += f"To correct the record, use /correct {ids[0]} with the field and replacement. "
    project = portfolio.registered(c, "Aurora")
    if not project or project["state"] != "active":
        return receipt + "Use /feedback to review patterns."
    if c.execute(
        "SELECT 1 FROM ideas WHERE source_ref=%s", ("feedback:" + label,)
    ).fetchone():
        return receipt + "Already on the Aurora backlog."
    state["improvement"] = [ref, label, project["id"], project["revision"]]
    buttons.add(
        state, ("Save idea", "improvement save"), ("No thanks", "improvement cancel")
    )
    return receipt + "Save this general improvement to Aurora?\n" + example(label)


def example(label):
    return f"Review {label} feedback. Add a synthetic regression checking the selected operation, authorisation and verified receipt."


def capture(c, old, state, value):
    if value != "save":
        return "Kept the feedback local."
    ref, label, project, revision = old["improvement"]
    row = portfolio.registered(c, "Aurora")
    if (
        not row
        or row["state"] != "active"
        or [row["id"], row["revision"]] != [project, revision]
        or label not in LABELS
        or not c.execute(
            "SELECT 1 FROM conversation_turns WHERE ref=%s AND subject->>'rating'=%s",
            (ref, label),
        ).fetchone()
    ):
        return "Feedback or project changed. Check /feedback."
    return portfolio.capture(
        c, "feedback:" + label, "text", example(label), state, project
    )
