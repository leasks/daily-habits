"""Private continuation of one family receipt. No model, sharing grant or new task."""

import json
import re

from . import buttons, memory, promises, reasoning

REMOVE = {"remove that note", "remove the note", "delete the note", "forget that note"}
EDIT = {"change that note", "edit the note", "change the note", "correct that note"}
STOP = {
    "no",
    "no thanks",
    "cancel",
    "skip",
    "stop",
    "no thank you",
    "never mind",
    "i don't want to share any further details",
}
YES = {"yes", "yes please", "save it", "save it privately"}


def control(text):
    return text.casefold().replace("’", "'").strip(" .!")


def handles(old, text, restricted):
    if text.startswith("/"):
        return False
    if old.get("family_offer") or old.get("family_edit"):
        return True
    if old.get("note_target") and control(text) in REMOVE | EDIT:
        return True
    if not old.get("family_question"):
        return False
    # Free-form answers are local by default. Leave explicit, screened task
    # controls to normal interpretation. This filter never authorises an action.
    return restricted(text) or not re.match(
        r"^(?:cancel that\b|remind me\b|move that\b|set .+ as a goal\b|what(?:'s| is) the plan\b|(?:i )?spent \d+\b)",
        text,
        re.IGNORECASE,
    )


def current(c, target):
    return any(
        row["id"] == target[0]
        and row["rev"] == target[1]
        and row["adviser"] == "family"
        and not row["muted"]
        and buttons.revision(c, row["id"]) == target[2]
        for row in promises.opened(c)
    )


def shown(c, row):
    value = memory.pref(c, f"family_note:{row['id']}")
    if not value.startswith("{"):
        return value  # 0.12.0 general notes
    saved = json.loads(value)
    if saved["target"] == [row["id"], row["rev"], buttons.revision(c, row["id"])]:
        return "Private note · " + saved["note"]
    return ""


def respond(c, old, text, ref, day, state):
    from .activities import remember

    state["_reason"] = "private"
    answer = control(text)
    offer = old.get("family_offer")
    if offer:
        if len(offer) != 4:
            return "That offer expired. Nothing saved."
        previous, target, date_key, stamp = offer
        turn = c.execute(
            """UPDATE conversation_turns SET subject=subject-'family_offer'
            WHERE ref=%s AND subject ? 'family_offer' AND cardinality(sent_ids)>0
            AND EXISTS (SELECT FROM reply_metrics m WHERE m.ref=conversation_turns.ref AND m.delivered IS NOT NULL)
            AND serial=(SELECT max(serial) FROM conversation_turns) RETURNING message""",
            (previous,),
        ).fetchone()
        if (
            not turn
            or date_key != str(day)
            or reasoning.digest(turn["message"].strip()) != stamp
        ):
            return "That offer expired. Nothing saved."
    elif old.get("family_edit") or old.get("note_target"):
        target = old.get("family_edit") or old["note_target"]
    else:
        targets = old.get("targets", [])
        if len(targets) != 1 or old.get("family_question") != targets[0][0]:
            return "Which family commitment? Please reopen /commitments. Nothing saved."
        target = targets[0]
    if answer in STOP:
        return "No new note saved."
    if not current(c, target):
        return "The commitment changed. Nothing saved."
    key = f"family_note:{target[0]}"
    if answer in REMOVE:
        c.execute("DELETE FROM user_preferences WHERE key=%s", (":" + key,))
        return "No private note remains for that commitment."
    if offer and answer in YES:
        value = json.dumps(
            {"note": turn["message"].strip(), "target": target}, ensure_ascii=False
        )
        remember(c, ":" + key, value)
        if memory.pref(c, key) != value:
            raise ValueError("verification")
        state["note_target"] = target
        return f"Saved privately with that family commitment. Say “change the note” or “remove the note”. /familyforget {target[0]} also removes it."
    if answer in EDIT | YES or not answer or len(text) > 450:
        state["family_edit"] = target
        return "What general wording should I attach privately? Please use up to 450 characters, without names, or say cancel."
    state["family_offer"] = [str(ref), target, str(day), reasoning.digest(text.strip())]
    return "Would you like me to attach your last message exactly as written to this family commitment privately? Reply yes to save, no to discard or send replacement wording."
