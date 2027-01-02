"""Local, expiring continuations for incomplete backlog capture."""

from datetime import timedelta

from . import authorisation, buttons, portfolio, privacy


def start(c, cfg, state, ref, out, call, project=None):
    quote = call["quote"].strip()
    if (
        not quote
        or len(quote) > 600
        or quote not in out.message
        or out.once
        or call.get("originating_activity")
    ):
        return "Please give the idea in your own words. You can choose the project afterwards."
    choices = c.execute(
        "SELECT id,revision,name FROM projects WHERE state='active' ORDER BY id LIMIT 16"
    ).fetchall()
    draft = [
        project["id"] if project else None,
        project["revision"] if project else None,
        quote,
        out.source,
        call["adviser"],
    ]
    meta = {
        "choices": [[p["id"], p["revision"]] for p in choices],
        "origin": str(ref),
        "mode": privacy.mode(c, cfg),
        "until": (authorisation.now() + timedelta(hours=2)).timestamp(),
    }
    return display(c, cfg, state, draft, meta)


def active(c, cfg, meta):
    if (
        not meta
        or meta["until"] <= authorisation.now().timestamp()
        or privacy.mode(c, cfg) != meta["mode"]
    ):
        return False
    row = c.execute(
        "SELECT payload FROM personal_logs WHERE update_id=%s FOR UPDATE",
        (int(meta["origin"]),),
    ).fetchone()
    return bool(row and row["payload"] and "edited" not in row["payload"])


def display(c, cfg, state, draft, meta):
    privacy.clear(c)
    if not active(c, cfg, meta):
        return "That draft expired or changed. Check /ideas."
    project, revision, quote, _, _ = draft
    rows = c.execute(
        "SELECT id,revision,name FROM projects WHERE state='active' ORDER BY id LIMIT 16 FOR UPDATE"
    ).fetchall()
    if meta["choices"] != [[p["id"], p["revision"]] for p in rows]:
        return "The project list changed. Check /projects before saving."
    state.update(idea_draft=draft, draft_info=meta)
    if project is None:
        lines = ["Which project would you like me to add this idea to?", quote]
        for i, row in enumerate(rows, 1):
            lines.append(f"{i}. {row['name']}")
            buttons.add(state, (row["name"], f"ideadraft {i}"))
        buttons.add(
            state,
            ("Incubator", "ideadraft incubator"),
            ("Edit", "ideadraft edit"),
            ("Cancel", "ideadraft cancel"),
        )
        return "\n".join(lines)
    name = (
        "Incubator"
        if not project
        else next(
            (
                r["name"]
                for r in rows
                if [r["id"], r["revision"]] == [project, revision]
            ),
            None,
        )
    )
    if not name:
        state.pop("idea_draft")
        return "That project changed. Check /projects."
    state["execution"] = "owner confirmation"
    buttons.add(
        state,
        ("Save idea", "ideadraft save"),
        ("Edit", "ideadraft edit"),
        ("Cancel", "ideadraft cancel"),
    )
    return f"Save this idea to {name}? {quote}"


def change(c, cfg, state, old, value, quote=""):
    meta = old.get("draft_info")
    if value == "cancel":
        privacy.clear(c)
        return "Discarded the draft."
    if not active(c, cfg, meta):
        return "Draft changed or expired. Check /ideas."
    draft = old["idea_draft"].copy()
    prefix = ""
    if value.isdecimal() and 1 <= int(value) <= len(meta["choices"]):
        draft[:2] = meta["choices"][int(value) - 1]
    elif value == "incubator":
        draft[:2] = [0, 0]
    elif value == "edit":
        prefix = "Reply with just the revised title.\n"
    elif value == "title" and 0 < len(quote.strip()) <= 600:
        draft[2] = quote.strip()
    else:
        prefix = "Choose a displayed project or edit the title.\n"
    return prefix + display(c, cfg, state, draft, meta)


def respond(c, cfg, old, state, call, text):
    if not old.get("idea_draft") or not old.get("draft_info"):
        return "Reply directly to the current idea draft or check /ideas."
    choice = call["choice"]
    value = str(call["ordinal"]) if choice == "project" else choice
    quote = call["quote"]
    return change(c, cfg, state, old, value, quote if quote in text else "")


def callback(c, cfg, state, old, ref, value):
    if value != "save":
        return change(c, cfg, state, old, value)
    project, revision, quote, source, adviser = old["idea_draft"]
    if not active(c, cfg, old.get("draft_info")) or project is None:
        return "Draft expired. Check /ideas."
    if (
        project
        and not c.execute(
            "SELECT 1 FROM projects WHERE id=%s AND revision=%s AND state='active' FOR UPDATE",
            (project, revision),
        ).fetchone()
    ):
        return "That project changed. Check /projects before saving."
    return portfolio.capture(c, ref, source, quote, state, project or None, adviser)
