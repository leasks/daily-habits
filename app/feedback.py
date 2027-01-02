"""Owner feedback keeps a bounded label on the delivered turn, never its text."""

from typing import Literal, get_args

from . import buttons, portfolio, reasoning
from .version import VERSION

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


Cause = Literal[
    "unspecified",
    "shared_date",
    "shared_topic",
    "obstacle_credit",
    "preparation_credit",
    "wrong_target",
    "stale_context",
    "missing_grant",
    "discarded_draft",
]
SCENARIOS = {
    "shared_date": "Log unrelated events sharing a date. Expect no completion prompt.",
    "shared_topic": "Log distinct tasks in one category. Keep the objectives separate.",
    "obstacle_credit": "Log a blocked session. Expect no progress or completion.",
    "preparation_credit": "Log research. Expect zero completed sessions.",
    "wrong_target": "Present two similar targets. Confirm only the selected revision.",
    "stale_context": "Change the selected record before applying a result. Reject the stale selection.",
    "missing_grant": "Revoke a grant after selection. Exclude private context.",
    "discarded_draft": "Resume an incomplete idea after restart. Keep its title.",
    "unspecified": "Replay a synthetic two-turn request. Verify intent, permission and receipt against the stored result.",
}


def report(c):
    rows = c.execute("""SELECT subject->>'rating' label,subject->>'issue_cause' cause,count(*) n
        FROM conversation_turns WHERE subject ? 'rating' AND occurred>=now()-interval '7 days'
        GROUP BY 1,2 ORDER BY 3 DESC LIMIT 12""").fetchall()
    lines = [
        f"{r['label']} · {r['n']} · {SCENARIOS.get(r['cause'], SCENARIOS['unspecified']) if r['label'] != 'helpful' else 'helpful'}"
        for r in rows
        if r["label"] in LABELS
    ]
    return "Engineering review · retained feedback in the last seven days\n" + (
        "\n".join(lines) or "Reply /feedback to a response or tell me what went wrong."
    )


def issue(subject, label, cause):
    from . import dispatch

    # Never interpolate a model string, exception, identifier or original text.
    selected = subject.get("selected_tools") or []
    tool = next(
        (v for v in selected if isinstance(v, str) and v in dispatch.registry()),
        "local",
    )
    outcome = subject.get("execution")
    if outcome not in (
        "recorded",
        "recorded locally",
        "authorisation required",
        "validation failed",
        "partial",
        "clarification",
        "local retrieval",
        "privacy block",
    ):
        outcome = "unclassified"
    stage = (
        "measurement"
        if subject.get("measured")
        else "relationship"
        if subject.get("matches")
        else "dispatch"
        if tool != "local"
        else "local response"
    )
    return [label, cause, tool, outcome, stage]


def example(details, count):
    label, cause, tool, outcome, stage = details
    return f"Aurora {VERSION} · {label} · {stage} · {count} recent. Selected {tool}, outcome {outcome}. Reported cause {cause}. Synthetic regression · {SCENARIOS[cause]}"


def target(c, now, reply):
    return c.execute(
        """SELECT ref,subject FROM conversation_turns
    WHERE occurred BETWEEN %s - interval '12 hours' AND %s AND cardinality(sent_ids)>0
    AND (%s::bigint IS NULL OR %s=ANY(sent_ids)) AND NOT subject ? 'rating_target'
    ORDER BY occurred DESC,serial DESC LIMIT 1 FOR UPDATE""",
        (now, now, reply, reply),
    ).fetchone()


def prompt(c, now, reply, state, label=None, cause="unspecified"):
    row = target(c, now, reply)
    if not row:
        return "Reply to a recent delivered response with /feedback."
    state["rating_target"] = row["ref"]
    if label:
        return rate(c, state, row["ref"], label, cause)
    buttons.add(
        state,
        ("Helpful", "rating helpful"),
        ("Incorrect", "rating intent"),
        ("Unrelated", "rating association"),
        ("Missing memory", "rating memory"),
    )
    return "How did that response work for you?"


def rate(c, state, ref, label, cause="unspecified"):
    if label not in LABELS or cause not in SCENARIOS:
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
    details = issue(changed["subject"], label, cause)
    key = reasoning.digest(details)[:24]
    c.execute(
        """UPDATE conversation_turns SET subject=subject||jsonb_build_object('issue_cause',%s::text,'issue_key',%s::text) WHERE ref=%s""",
        (cause, key, ref),
    )
    total = c.execute(
        "SELECT count(*) n FROM conversation_turns WHERE subject->>'issue_key'=%s",
        (key,),
    ).fetchone()["n"]
    receipt = f"Recorded feedback · {label} · {total} recent. "
    ids = changed["subject"].get("ids", [])
    if ids:
        receipt += f"To correct the record, use /correct {ids[0]} with the field and replacement. "
    project = portfolio.registered(c, "Aurora")
    if not project or project["state"] != "active":
        return receipt + "Use /feedback to review patterns."
    if c.execute(
        "SELECT 1 FROM ideas WHERE source_ref=%s", ("feedback:" + key,)
    ).fetchone():
        return receipt + "Already on the Aurora backlog."
    state["improvement"] = [ref, label, project["id"], project["revision"], key, total]
    buttons.add(
        state, ("Save idea", "improvement save"), ("No thanks", "improvement cancel")
    )
    return (
        receipt + "Save this general improvement to Aurora?\n" + example(details, total)
    )


def capture(c, old, state, value):
    if value != "save":
        return "Kept the feedback local."
    if len(old["improvement"]) != 6:
        return "Review this again with /feedback."
    ref, label, project, revision, key, count = old["improvement"]
    rated = c.execute(
        "SELECT subject FROM conversation_turns WHERE ref=%s AND subject->>'rating'=%s AND subject->>'issue_key'=%s",
        (ref, label, key),
    ).fetchone()
    row = portfolio.registered(c, "Aurora")
    if (
        not row
        or row["state"] != "active"
        or [row["id"], row["revision"]] != [project, revision]
        or label not in LABELS
        or not rated
        or rated["subject"].get("issue_cause") not in SCENARIOS
    ):
        return "Feedback or project changed. Check /feedback."
    details = issue(rated["subject"], label, rated["subject"]["issue_cause"])
    if reasoning.digest(details)[:24] != key:
        return "Feedback changed. Check /feedback."
    return portfolio.capture(
        c, "feedback:" + key, "text", example(details, count), state, project
    )
