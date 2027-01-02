"""One keyboard per turn. Callback data contains no record or command text."""

import secrets
from datetime import timedelta

from . import memory


def preference(c):
    return memory.pref(c, "interaction", "balanced")


def add(state, *options):
    state.setdefault("_options", []).extend(options)


def revision(c, aid):
    row = c.execute(
        """SELECT xmin::text AS rev, (SELECT max(id) FROM activity_events WHERE activity_id=activities.id) AS event
        FROM activities WHERE id=%s AND NOT cancelled FOR UPDATE""",
        (aid,),
    ).fetchone()
    return [row["rev"], row["event"]] if row else None


def watch(c, state, aid):
    state.setdefault("versions", {})[str(aid)] = revision(c, aid)


def current(c, old):
    return all(
        value and revision(c, int(key)) == value
        for key, value in old.get("versions", {}).items()
    )


def latest(c):
    return c.execute("""SELECT id,activity_id FROM activity_events WHERE NOT undone
        AND action NOT IN ('undo','sync','interpret') ORDER BY id DESC LIMIT 1""").fetchone()


def offer_undo(c, state, aid=None):
    event = latest(c)
    if event and (aid is None or aid == event["activity_id"]):
        add(state, ("Undo #" + str(event["activity_id"]), f"undo {event['id']}"))


def build(state):
    options = state.pop("_options", [])
    if not options or state.get("keyboard"):
        return
    nonce = secrets.token_hex(12)
    buttons = [
        {"text": label[:55], "callback_data": f"au:{nonce}:{i}"}
        for i, (label, _) in enumerate(options[:96])
    ]
    state.update(
        ui={"nonce": nonce, "actions": [value for _, value in options[:96]]},
        keyboard={
            "inline_keyboard": [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
        },
    )


def consume(c, payload, now):
    """Worker holds the same transaction lock as text and undo."""
    _, nonce, index = payload["callback"].split(":")
    row = c.execute(
        """SELECT ref,subject FROM conversation_turns WHERE subject->'ui'->>'nonce'=%s
          AND occurred BETWEEN %s AND %s AND %s=sent_ids[cardinality(sent_ids)] FOR UPDATE""",
        (nonce, now - timedelta(hours=2), now, payload["message_id"]),
    ).fetchone()
    if not row:
        return None
    state = row["subject"]
    actions = state.pop("ui")["actions"]
    if int(index) >= len(actions):
        return None
    c.execute(
        """UPDATE conversation_turns SET subject=subject-'profile_draft'-'idea_draft'-'draft_info'-'assessment_grants'-'privacy_offer'-'duration_for'-'ui'-'keyboard'-'proposal'-'placing'-'batch'-'decision_draft'-'leave'-'return_question' WHERE ref=%s""",
        (row["ref"],),
    )
    state.pop("keyboard", None)
    state.pop("edit_id", None)
    return actions[int(index)], state
