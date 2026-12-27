"""Finite dispatch for validated interpretations. Never route generated text as a command."""

import re

from . import (
    adviser_ai,
    assessment,
    authorisation,
    board,
    buttons,
    memory,
    parsing,
    reasoning,
    reconcile,
    semantic,
    specialists,
    timing,
)


def resolve(c, ref):
    c.execute(
        "UPDATE conversation_turns SET subject=subject-'unresolved' WHERE ref=%s",
        (ref,),
    )


def save(c, cfg, ref, source, rows, state, private=False):
    from .activities import insert

    ids = []
    lines = []
    for i, a in enumerate(rows):
        a.source_type = source
        a.source_ref = f"{ref}:{i}"
        if a.relation:
            a.related_id = ids[-1]
        if not insert(c, a, cfg):
            raise ValueError("duplicate source")
        if private:
            c.execute("UPDATE activities SET ai_excluded=true WHERE id=%s", (a.id,))
            c.execute("DELETE FROM interpretation_queue WHERE activity_id=%s", (a.id,))
        ids.append(a.id)
        buttons.watch(c, state, a.id)
        length = f" · {a.minutes} minutes" if a.minutes else ""
        lines.append(
            f"#{a.id} · {a.category}{length} · {a.timing_precision or 'unknown'}"
            + (" · estimated" if a.confidence == "estimated" else "")
            + (" · planned" if a.status == "PLANNED" else "")
        )
    state.update(ids=ids, logged=True)
    return (
        "Started tracking " if rows[0].kind == "running" else "Logged "
    ) + "\n".join(lines)


def controls(c, cfg, text, old, state, day):
    if text == "/pending":
        rows = c.execute(
            """SELECT ref,subject FROM conversation_turns WHERE subject ? 'unresolved' ORDER BY serial LIMIT 20"""
        ).fetchall()
        return (
            "\n".join(
                [f"#{r['ref']} · {r['subject']['failure']}" for r in rows]
                + ["/interpret ID show · retry · local · category LABEL · dismiss"]
            )
            if rows
            else "No pending interpretations."
        )
    if text.startswith("/interpret"):
        m = re.fullmatch(
            r"/interpret (\d{1,18}) (show|local|dismiss|category (.+))", text
        )
        if not m or not (turn := semantic.pending(c, m[1])):
            return "Review /pending. Retry needs AI First and an eligible item."
        if m[2] == "show":
            if turn["subject"]["restricted"]:
                return "Private item. Review the original message in your chat. Only local, category or dismiss are available."
            return (
                f"Pending #{m[1]} · {turn['occurred'].astimezone(cfg.zone):%d %b %H:%M}\n"
                + turn["message"]
            )
        if m[2] == "dismiss":
            resolve(c, m[1])
            return "Dismissed."
        if m[3]:
            if m[3] not in parsing.categories(cfg):
                return "Choose exactly one of " + ", ".join(parsing.categories(cfg))
            rows = [
                parsing.Activity(
                    day=turn["occurred"].astimezone(cfg.zone).date(),
                    title=turn["message"],
                    category=m[3],
                    mapping_source="owner",
                    participation="unknown",
                    taxonomy=semantic.fingerprint(cfg),
                )
            ]
        else:
            try:
                rows = parsing.parse(turn["message"], turn["occurred"], cfg)
            except ValueError:
                rows = []
            if not rows or any(
                a.kind in ("finish", "commitment", "running", "question")
                or a.reminder_at
                for a in rows
            ):
                return "Choose a manual category or dismiss. No action taken."
        resolve(c, m[1])
        return save(c, cfg, m[1], turn["subject"]["source"], rows, state, True)
    if old.get("category_draft") and text.lower().strip(" .!") in (
        "yes",
        "no",
        "cancel",
    ):
        from .activities import change

        aid, label = old["category_draft"]
        if text.lower().strip(" .!") != "yes":
            return "Category unchanged."
        if (
            label not in parsing.categories(cfg)
            or not buttons.current(c, old)
            or not (a := reconcile.lookup(c, aid))
        ):
            return reconcile.STALE
        change(c, a, "category", category=label)
        state["ids"] = [a.id]
        buttons.watch(c, state, a.id)
        return f"Updated #{a.id} · {label}. /undo to reverse."
    if old.get("semantic_draft") and text.casefold().strip(" .!") in (
        "yes",
        "replace",
        "no",
        "cancel",
    ):
        kind, value, prior = old["semantic_draft"]
        if text.casefold().strip(" .!") in ("no", "cancel"):
            return "Profile unchanged."
        if prior and (
            text.casefold().strip(" .!") != "replace"
            or not c.execute(
                """UPDATE knowledge SET active=false,shareable=false,revision=revision+1 WHERE id=%s AND revision=%s AND active""",
                tuple(prior),
            ).rowcount
        ):
            return "Profile unchanged. Review /profile before replacing."
        state["fact"] = memory.store(c, kind, value, day)
        return f"Confirmed local {kind} #{state['fact']}. /profile review"


def advise(c, cfg, day, out, old, state):
    pick = out.decision
    keys = pick.advisers
    intro = ""
    if pick.intent in ("challenge", "alternative", "explain") or pick.subject != "none":
        if old.get("analysis_scope") and not adviser_ai.valid(
            c, cfg, old["analysis_scope"]
        ):
            return "That evidence changed. Please open the current review."
        if old.get("meeting"):
            i = {"first": 1, "second": 2, "third": 3}.get(
                pick.subject, old.get("selected")
            )
            m = next(
                (
                    m
                    for m in board.history(c, 52)
                    if [m["week"], m["revision"]] == old["meeting"]
                ),
                None,
            )
            if not i or not m or i > len(m["choices"]):
                return "Which current priority? Open /board."
            item = m["choices"][i - 1]
            keys = [item["key"]]
            if keys[0] not in board.visible(c, cfg, day):
                return "This priority is unavailable."
            state.update(meeting=old["meeting"], selected=i)
            intro = f"Priority {i} · {item['text']} · {item['reason']}\n"
        elif (
            pick.subject in ("first", "second", "third")
            or len(old.get("advisers", [])) != 1
        ):
            return "Which recommendation do you mean? Reply to a single review."
        else:
            keys = old["advisers"]
    reports = specialists.consult(c, cfg, day, keys)
    if not reports:
        return "No eligible adviser evidence. Check /advisers."
    state["advisers"] = [r.specialist for r in reports]
    state["basis"] = {
        r.specialist: reasoning.digest(
            [r.references, r.metrics, r.suggestion, board.objective(c, r.specialist)]
        )
        for r in reports
    }
    if (
        pick.intent in ("challenge", "alternative", "explain")
        and old.get("basis")
        and any(old["basis"].get(k) != v for k, v in state["basis"].items())
    ):
        return "The evidence changed. Ask the adviser for a fresh review."
    if old.get("approach") and pick.subject != "none":
        state["previous_approach"] = old["approach"]
    local = intro + "\n".join(r.observation for r in reports)
    if pick.intent == "statistics":
        return local
    adviser_ai.stage(
        c, cfg, day, state, "adviser", pick.intent, question=out.message, old=old
    )
    return (
        local
        + "\n"
        + board.synthesis(reports)
        + ("" if state.get("_role") else "\nLocal review only · AI unavailable.")
    )


def apply(c, cfg, out, ref, now, reply, state):
    from . import activities

    old, subject_hash = semantic.previous(c, cfg, now, reply)
    day = now.astimezone(cfg.zone).date()
    if out.retry and not semantic.pending(c, out.retry):
        return "Already resolved or expired."
    if out.scope and (
        subject_hash != out.subject_hash
        or out.scope != reasoning.shared_scope(c, cfg, authorisation.today(cfg))
    ):
        out.reason = "private"
    state.update(
        _reason=out.reason,
        semantic_intent=out.decision.intent if out.decision else "unknown",
    )
    if out.reason != "generated":
        if out.retry:
            c.execute(
                """UPDATE conversation_turns SET subject=jsonb_set(subject,'{failure}',to_jsonb(%s::text)) WHERE ref=%s""",
                (out.reason, out.retry),
            )
        else:
            state.update(
                unresolved=True,
                restricted=out.reason == "private",
                source=out.source,
                failure=out.reason,
            )
        return f"Observation pending #{out.retry or ref} · {out.reason.replace('_', ' ')}. No classification or advice applied. /pending"
    # Keep the crash-recovery result only until the owner's turn is committed.
    c.execute(
        "UPDATE ai_usage SET result=NULL WHERE role='semantic' AND split_part(ref,'/',1)=%s",
        ("semantic:" + str(ref),),
    )
    pick = out.decision
    state["secondary"] = pick.secondary
    intent = pick.intent
    if intent in ("log", "start"):
        if (
            intent == "start"
            and c.execute(
                "SELECT 1 FROM activities WHERE kind='running' AND NOT cancelled"
            ).fetchone()
        ):
            return "A timer is already running. Finish it first."
        if out.retry:
            resolve(c, out.retry)
        receipt = save(c, cfg, out.retry or ref, out.source, out.rows, state)
        if pick.secondary:
            receipt += (
                "\nAlso mentioned · "
                + ", ".join(pick.secondary)
                + ". No further action taken."
            )
        return receipt
    if intent in ("today", "week", "yesterday"):
        from datetime import timedelta

        return activities.report(
            c,
            day - timedelta(days=int(intent == "yesterday")),
            cfg,
            "today" if intent == "yesterday" else intent,
        )
    if intent == "board":
        return (
            board.respond(c, cfg, day, "/board preview", state)
            + "\nUse /board to save."
        )
    if intent in ("statistics", "advice", "challenge", "alternative", "explain"):
        return advise(c, cfg, day, out, old, state)
    if intent == "opportunity":
        return assessment.route(c, cfg, now, "/assess", state)
    if intent == "profile":
        prior = None
        if pick.subject == "previous":
            row = c.execute(
                "SELECT id,revision,content FROM knowledge WHERE active AND id=%s AND kind=%s",
                (old.get("fact"), pick.profile),
            ).fetchone()
            if not row:
                return "Which fact? Use /remember ID replacement from /profile."
            prior = [row["id"], row["revision"]]
        state["semantic_draft"] = [pick.profile, out.message, prior]
        return (
            (
                f"Replace #{prior[0]} ({row['content']})"
                if prior
                else f"Save a local {pick.profile}"
            )
            + f" with “{out.message}”? Reply "
            + ("replace" if prior else "yes")
            + " or no."
        )
    if intent == "correct":
        if (
            len(old.get("ids", [])) != 1
            or not old.get("versions")
            or not buttons.current(c, old)
            or not (a := reconcile.lookup(c, old["ids"][0]))
        ):
            return reconcile.UNKNOWN
        row = out.rows[0]
        if not row.minutes and row.category:
            state.update(ids=[a.id], category_draft=[a.id, row.category])
            buttons.watch(c, state, a.id)
            return f"Change #{a.id} to {row.category}? Reply yes or no."
        if len(out.rows) == 2 and not (a.start_at or a.estimate_start or a.related_id):
            call = out.rows[1].minutes
            buttons.watch(c, state, a.id)
            buttons.add(
                state,
                ("Confirm included call", f"included {a.id} {row.minutes} {call}"),
            )
            return f"Use approximately {row.minutes} minutes for #{a.id}, including the final {call} on a call? Confirm below."
        if (
            not row.minutes
            or row.start_at
            or row.estimate_start
            or a.start_at
            or a.estimate_start
        ):
            return f"Use /correct {a.id} followed by the duration or category, or /edit to review times."
        return reconcile.propose(
            c,
            a,
            {
                "minutes": row.minutes,
                "confidence": row.confidence,
                "timing_precision": "window" if a.time_window else "duration",
            },
            old,
            state,
            cfg,
            question=f"Change #{a.id} to {row.minutes} minutes?",
        )
    if intent == "finish":
        rows = c.execute(
            "SELECT * FROM activities WHERE kind='running' AND NOT cancelled AND source_type IN ('voice','text') FOR UPDATE"
        ).fetchall()
        if (
            len(rows) != 1
            or not rows[0]["start_at"]
            or not 60 <= (now - rows[0]["start_at"]).total_seconds() <= 43200
            or old.get("promise")
            or (old.get("ids") and old["ids"] != [rows[0]["id"]])
            or not buttons.current(c, old)
        ):
            return "Which timer? Check /today."
        a = parsing.Activity.model_validate(rows[0])
        span = timing.interval(a.start_at, now, cfg.zone, "relative")
        if not reconcile.compatible(c, a.model_copy(update=span)):
            return "Check the linked times first with /edit."
        activities.change(c, a, "finish", kind="activity", **span)
        state.update(ids=[a.id], logged=True)
        buttons.watch(c, state, a.id)
        return f"Finished #{a.id} · {span['minutes']} minutes. /undo to reverse."
    if intent == "commitments":
        return (
            "\n".join(f"#{a.id} · {a.title}" for a in activities.promises(c))
            or "No open commitments."
        )
    if intent == "chat":
        state["_role"] = "chat"
        return "I couldn't answer that here."
    if intent == "feedback":
        number = {"first": 1, "second": 2, "third": 3}.get(
            pick.subject, old.get("selected")
        )
        if (
            number
            and old.get("meeting")
            and pick.feedback in ("helpful", "obvious", "dismiss")
        ):
            return f"To confirm against the current meeting, check /board then use /board feedback {number} {pick.feedback}."
        return "Review /insights or /board and choose the item to confirm feedback."
    if intent == "reminder":
        return "Check /commitments and use /remind with the commitment number and time. Nothing scheduled."
    return "Please confirm the details with an explicit /log command. No commitment created."
