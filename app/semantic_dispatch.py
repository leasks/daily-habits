"""Finite dispatch for validated interpretations. Never route generated text as a command."""

import re
from dataclasses import replace
from datetime import timedelta

import psycopg

from . import (
    adviser_ai,
    assessment,
    authorisation,
    board,
    buttons,
    chief,
    memory,
    parsing,
    reasoning,
    reconcile,
    semantic,
    specialists,
    tools,
)


def resolve(c, ref):
    c.execute(
        "UPDATE conversation_turns SET subject=subject-'unresolved' WHERE ref=%s",
        (ref,),
    )


def save(c, cfg, ref, source, rows, state, private=False, items=None):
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
        if items and items[i].completion == "ongoing" and a.kind == "activity":
            c.execute("UPDATE activities SET ongoing_effort=true WHERE id=%s", (a.id,))
        if private:
            c.execute("UPDATE activities SET ai_excluded=true WHERE id=%s", (a.id,))
            c.execute("DELETE FROM interpretation_queue WHERE activity_id=%s", (a.id,))
        ids.append(a.id)
        buttons.watch(c, state, a.id)
        length = f" · {a.minutes} minutes" if a.minutes else ""
        detail = ""
        if a.project:
            detail += " · project " + a.project
        if a.participation not in (None, "none", "unknown"):
            detail += " · " + a.participation
        if memory.mode(c, cfg, a.day) != "quiet":
            detail += (
                (" · " + ", ".join(a.domains) if a.domains else "")
                + (" · enjoyed" if a.enjoyment else "")
                + (" · included" if a.relation == "inside" else "")
            )
        flag = ""
        if items:
            from . import friction

            flag = friction.annotate(c, a, items[i])
            detail += flag
            if items[i].signals:
                state["signals"] = list(items[i].signals)
        lines.append(
            f"#{a.id} · {a.category}{length}{detail} · {a.timing_precision or 'unknown'}"
            + (" · estimated" if a.confidence == "estimated" else "")
            + (" · planned" if a.status == "PLANNED" else "")
        )
    if (
        len(rows) == 1
        and a.kind == "activity"
        and a.minutes
        and not a.relation
        and not a.start_at
        and a.status == "CONFIRMED"
    ):
        subject = f"{a.project} ({a.category})" if a.project else a.category
        if a.participation not in (None, "none", "unknown"):
            subject += f" · {a.participation}"
        if a.perceived_value == "protected" or a.opportunity == "PROTECT":
            flag += " · protected time"
        lines = [
            f"{'about ' if a.confidence == 'estimated' else ''}{a.minutes} {'minute' if a.minutes == 1 else 'minutes'} on {subject}{flag}."
        ]
    state.update(ids=ids, logged=True)
    return (
        "Started tracking " if rows[0].kind == "running" else "Logged "
    ) + "\n".join(lines)


def owner_create(c, cfg, now, ref, state, operation):
    if operation.kind not in ("commitment", "goal") or operation.subject != "none":
        return "Nothing saved."
    out = semantic.Outcome(
        operation.authority,
        now,
        "text",
        decision=semantic.Decision.model_construct(operations=[operation], advisers=[]),
        permissions={operation.model_dump_json(): "allow"},
    )
    return chief.execute(c, cfg, now, out, ref, {}, state)


def controls(c, cfg, text, old, state, day, *, ref=None, now=None, confirmed=False):
    from . import attention, followthrough, owner_controls

    if now:
        from . import idea_review

        if choice := idea_review.answer(old, text):
            return idea_review.accept(c, cfg, old, state, ref, choice)
        if text.startswith("/ideaapproval "):
            tokens = text.split()
            return (
                idea_review.accept(c, cfg, old, state, ref, *tokens[1:])
                if len(tokens) == 3
                else "Request expired."
            )
        if result := owner_controls.command(c, cfg, now, text, state, old):
            state["_reason"] = "private"
            return result
        if label := semantic.category_reply(cfg, text, old):
            return controls(
                c,
                cfg,
                f"/interpret {old['category_ref']} category {label}",
                {},
                state,
                day,
            )
    if now and (action := attention.feedback(old, text)):
        state["_reason"] = "private"
        return attention.reply(c, cfg, now, old, state, action)
    if (
        text.lower().strip(" .!") in ("yes", "no", "cancel")
        and sum(
            bool(old.get(k))
            for k in (
                "progress_offer",
                "day_offer",
                "goal_draft",
                "semantic_draft",
                "meeting",
            )
        )
        > 1
        and (old.get("day_offer") or old.get("progress_offer"))
    ):
        return "Which decision do you mean? Reopen the day, goal or /board. Nothing changed."
    confirmation = text.casefold().strip(" .!")
    if old.get("write_offer") and confirmation in (
        "yes",
        "yes please",
        "save it",
        "no",
        "cancel",
    ):
        offer, date_key, raw = old["write_offer"]
        if (
            date_key != str(day)
            or not c.execute(
                """UPDATE conversation_turns SET subject=subject-'write_offer'
            WHERE ref=%s AND subject ? 'write_offer' AND cardinality(sent_ids)>0
            AND EXISTS (SELECT FROM reply_metrics m WHERE m.ref=conversation_turns.ref AND m.delivered IS NOT NULL)
            AND serial=(SELECT max(serial) FROM conversation_turns) RETURNING ref""",
                (offer,),
            ).fetchone()
        ):
            return "That suggestion has expired. Nothing saved."
        if confirmation in ("no", "cancel"):
            return "Nothing saved."
        if old.get("asked") and confirmation != "save it":
            return "I asked two questions. Please restate the change you want. Nothing saved."
        operation = semantic.Operation.model_validate(raw)
        return owner_create(c, cfg, now, ref, state, operation)
    if old.get("completion_ref") and text.lower().strip(" .!") in (
        "yes",
        "no",
        "cancel",
    ):
        target = old["completion_ref"]
        turn = semantic.pending(c, target, cfg)
        if not turn:
            return "Already resolved or expired."
        if text.lower().strip(" .!") != "yes":
            resolve(c, target)
            return "Nothing logged."
        item = turn["subject"]["category_data"]["activities"][0]
        return controls(
            c,
            cfg,
            f"/interpret {target} category {item['category']}",
            {},
            state,
            day,
            confirmed=True,
        )
    from . import family_notes

    if family_notes.handles(old, text, semantic.restricted):
        return family_notes.respond(c, old, text, ref, day, state)
    if m := re.fullmatch(r"/familyforget (\d{1,18})", text):
        c.execute(
            "DELETE FROM user_preferences WHERE key=%s", (":family_note:" + m[1],)
        )
        return "No private note remains for that commitment."
    if text == "/progress":
        return followthrough.review(c, cfg, day, state)
    if old.get("progress_offer") and text.lower().strip(" .!") in (
        "yes",
        "no",
        "partly",
        "cancel",
    ):
        try:
            return followthrough.resolve(
                c,
                cfg,
                day,
                old,
                state,
                {"partly": "partial", "cancel": "no"}.get(
                    text.lower().strip(" .!"), text.lower().strip(" .!")
                ),
            )
        except ValueError:
            return "That activity or objective changed. Reopen /progress."
    if text.startswith("/planning"):
        state["_reason"] = "private"
        return (
            followthrough.manage(c, cfg, day, text, old)
            or "Use /planning to review summary permissions."
        )
    if old.get("day_offer") and text.lower().strip(" .!") in ("yes", "no", "cancel"):
        from . import planning

        return planning.answer(
            c, cfg, now, old, state, text.lower().strip(" .!") == "yes"
        )
    if text == "/familycommit next week" and ref is not None:
        title = "Family time"
        operation = semantic.Operation(
            kind="commitment",
            permission="persist",
            authority=title,
            subject="none",
            quote=title,
            period="next week",
            adviser="family",
            selection=[],
        )
        return owner_create(c, cfg, now, ref, state, operation)
    if old.get("goal_draft") and text.lower().strip(" .!") in ("yes", "no", "cancel"):
        return (
            board.callback(c, cfg, day, old, state, "goal")
            if text.lower().strip(" .!") == "yes"
            else "No goal saved."
        )
    if m := re.fullmatch(
        r"/monitor (\d{1,18}) (stop|snooze|every)(?: ([1-9]\d?))?", text
    ):
        n = int(m[3] or 7)
        if (
            n <= 90
            and c.execute(
                "UPDATE commitments SET review_on=%s,review_interval=%s,last_review=NULL WHERE activity_id=%s AND NOT done RETURNING review_on",
                (
                    None if m[2] == "stop" else day + timedelta(days=n),
                    n if m[2] == "every" else None,
                    int(m[1]),
                ),
            ).fetchone()
        ):
            return "Review updated. Check /commitments."
        return "Check the commitment and use 1–90 days."
    if text == "/pending":
        rows = c.execute(
            """SELECT ref,subject,count(*) over() n FROM conversation_turns WHERE subject ? 'unresolved' AND occurred>%s ORDER BY serial LIMIT 20""",
            (authorisation.now() - timedelta(days=min(cfg.raw_days, 7)),),
        ).fetchall()
        for r in rows:
            buttons.add(state, ("Review #" + r["ref"], "pending " + r["ref"] + " menu"))
        return (
            f"{rows[0]['n']} pending · retained up to {min(cfg.raw_days, 7)} days\n"
            + "\n".join(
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
        if not m or not (turn := semantic.pending(c, m[1], cfg)):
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
            if draft := turn["subject"].get("category_data"):
                try:
                    pick = semantic.contract(*semantic.options(cfg)).model_validate(
                        draft
                    )
                except ValueError:
                    return "Your categories or projects changed. Please review the original observation."
                if pick.activities[0].completion == "unknown":
                    if not confirmed:
                        return "Please reply yes to the original completion question first."
                    pick.activities[0].completion = "completed"
                pick.activities[0].category = m[3]
                rows = semantic.records(pick, turn["message"], turn["occurred"], cfg)
                from . import portfolio

                item = pick.activities[0]
                if item.project_quote:
                    project = portfolio.registered(c, item.project_quote)
                    rows[0].project = (
                        project["name"]
                        if project and rows[0].project in (None, project["name"])
                        else None
                    )
                rows[0].mapping_source = "owner"
                resolve(c, m[1])
                return save(
                    c,
                    cfg,
                    m[1],
                    turn["subject"]["source"],
                    rows,
                    state,
                    True,
                    pick.activities,
                )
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
            state["manual_local"] = True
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
    if old.get("mapping_edit") and text.lower().strip(" .!") in ("yes", "no", "cancel"):
        from .activities import change

        if text.lower().strip(" .!") != "yes":
            return "Left unchanged."
        if not buttons.current(c, old) or not (a := reconcile.lookup(c, old["ids"][0])):
            return reconcile.STALE
        values = old["mapping_edit"]
        if "category" in values and values["category"] not in parsing.categories(cfg):
            return reconcile.STALE
        change(c, a, "mapping", **values)
        state["ids"] = [a.id]
        buttons.watch(c, state, a.id)
        return f"Updated #{a.id}. /undo to reverse."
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
        row = c.execute(
            "SELECT revision FROM knowledge WHERE id=%s AND kind=%s AND content=%s AND active AND NOT shareable",
            (state["fact"], kind, value),
        ).fetchone()
        if not row:
            raise ValueError("verification")
        state["memory_targets"] = [[state["fact"], row["revision"]]]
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
            state.update(meeting=old["meeting"], selected=i, display=old.get("display"))
            intro = f"Priority {i} · {item['text']} · {item['reason']}\n"
        elif (
            pick.subject in ("first", "second", "third")
            or len(old.get("advisers", [])) != 1
        ):
            return "Which recommendation do you mean? Reply to a single review."
        else:
            keys = keys or old["advisers"]
    if pick.tool == "productivity":
        from . import friction

        try:
            first, last = tools.dates(pick.period, day)
        except (ValueError, OverflowError):
            return "Which date or week should I review?"
        local_time = tools.time_evidence(c, cfg, first, last, False)
        minutes = local_time["recorded_effort"]
        review = (
            f"{minutes} recorded minutes. Coverage may be partial. Time alone cannot establish outcomes.\n"
            + friction.report(c, first, last, 3)
        )
        from . import holidays, objectives

        review += (
            "\nLocal priorities · model access may be limited. "
            + ("On leave. " if holidays.active(c, last)["away"] else "")
            + "Rest, family and learning can count too.\n"
            + objectives.review(c, cfg, last, limit=4)
        )
        if boundaries := memory.facts(c, last, ["boundary"]):
            review += "\nProtected time · " + " · ".join(
                f["content"][:80]
                for f in boundaries[:2]
                if f["confidence"] == "confirmed"
            )
        if achieved := [
            t.title[:80]
            for t in objectives.targets(c, cfg, last, True)
            if t.done and t.achieved and first <= t.achieved <= last
        ]:
            review += "\nAgreed results achieved · " + " · ".join(achieved[:2])
        state["tool"] = "productivity"
        if "strategy" not in keys or not specialists.enabled(cfg, "strategy"):
            return "This review needs the Strategy adviser.\n" + review
        if len(keys) > 1:
            if set(keys) & {"work", "engineering"} and not cfg.professional_questions:
                return "Professional question sharing is disabled.\n" + review
            keys = ["strategy"]
            review = "Strategy leads this combined review.\n" + review
        if not minutes:
            return (
                "An agreed result was achieved. Missing time records limit the rest of this assessment.\n"
                if achieved
                else "Insufficient recorded effort to assess productivity.\n"
            ) + review
        if (
            not cfg.productivity_context
            or cfg.adviser_question_context != "screened_personal"
            or not cfg.adviser_ai_enabled
        ):
            state["_reason"] = "permission"
            why = (
                "PRODUCTIVITY_CONTEXT is off. Enable it to share eligible time aggregates."
                if not cfg.productivity_context
                else "Screened adviser questions are disabled."
                if cfg.adviser_question_context != "screened_personal"
                else "Adviser AI is off."
            )
            return review + "\nLocal review. " + why
        state["local_productivity"] = review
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
    if pick.tool in ("productivity", "diagnostics"):
        state["tool"] = pick.tool
        if cfg.adviser_question_context != "screened_personal":
            state["_reason"] = "permission"
            return "Question sharing is off. Check ADVISER_QUESTION_CONTEXT."
        if pick.tool == "diagnostics":
            if keys != ["engineering"] or not cfg.professional_questions:
                state["_reason"] = "permission"
                return "Engineering diagnostics require Engineering alone and PROFESSIONAL_QUESTIONS."
            if not cfg.engineering_diagnostics or not cfg.ai_diagnostics_enabled:
                state["_reason"] = "permission"
                return "Diagnostic sharing is off. Check ENGINEERING_DIAGNOSTICS and AI_DIAGNOSTICS_ENABLED. General advice only. Compare first attempts and repairs on the same synthetic questions before changing models."
            if pick.period not in ("", "48 hours", "7 days"):
                return "Should I check 48 hours or 7 days?"
            state["tool_args"] = {
                "hours": 168 if pick.period == "7 days" else 48,
                "until": authorisation.now().isoformat(),
            }
        else:
            try:
                state["tool_args"] = {
                    "dates": list(map(str, tools.dates(pick.period, day)))
                }
            except (ValueError, OverflowError):
                return "Which date or week should I review?"
    if pick.intent == "statistics" and not state.get("tool_args"):
        return local
    if (
        set(keys) & {"engineering", "work"}
        and not cfg.professional_questions
        and cfg.adviser_question_context == "screened_personal"
    ):
        state["_reason"] = "permission"
        return "Professional advice unavailable. PROFESSIONAL_QUESTIONS is disabled."
    adviser_ai.stage(
        c,
        cfg,
        day,
        state,
        "adviser",
        pick.intent,
        question=out.message,
        old=old if pick.subject != "none" else None,
    )
    if state.get("_role"):
        return "Advice unavailable. Please retry or check /why."
    if cfg.adviser_question_context != "screened_personal" and cfg.adviser_ai_enabled:
        return "Question wording is withheld. Review ADVISER_QUESTION_CONTEXT=screened_personal for tailored advice."
    return "Local review only. Advice unavailable. Check adviser permissions and budget with /ai and /why."


def after_write(c, cfg, day, out, old, state, receipt):
    """One bounded follow-up. Isolate read failures from verified changes."""
    pick = out.decision
    pending = set(pick.secondary)
    if any(op.permission == "consult" for op in pick.operations):
        pending.add("consult")
    if not pending:
        return receipt
    draft = {}
    try:
        with c.transaction():
            if "progress" in pending and state.get("logged") and pick.advisers:
                from . import followthrough

                receipt += "\n" + followthrough.goal_status(
                    c, cfg, day, pick.advisers, state["ids"]
                )
                pending.remove("progress")
            if pick.tool == "domain_time" and "statistics" in pending:
                draft["tool"] = pick.tool
                receipt += "\n" + tools.domain_time(c, cfg, day, pick)
                pending.remove("statistics")
            if pending & {"consult", "advice", "statistics"} and pick.advisers:
                mode = "consult" if pending & {"consult", "advice"} else "statistics"
                follow = replace(
                    out,
                    decision=pick.model_copy(
                        update={"intent": mode, "subject": "none"}
                    ),
                )
                receipt += "\n" + advise(c, cfg, day, follow, old, draft)
                pending.difference_update(
                    {"consult", "advice"} if mode == "consult" else {"statistics"}
                )
    except (ValueError, OverflowError, psycopg.DataError):
        return (
            receipt
            + "\nI couldn’t complete the follow-up. Please ask for the review separately."
        )
    state.update(draft)
    if pending:
        receipt = (
            "Still outstanding · "
            + ", ".join(sorted(pending))
            + ". Please ask separately.\n"
            + receipt
        )
    return receipt


def apply(c, cfg, out, ref, now, reply, state):

    old, subject_hash = semantic.previous(c, cfg, now, reply)
    if out.retry and not semantic.pending(c, out.retry, cfg):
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
    if out.screen:
        state["screen"] = out.screen
    if out.plan is not None:
        from . import dispatch

        return dispatch.apply(c, cfg, out, ref, now, reply, state, old)
    if out.reason != "generated":
        if out.retry:
            c.execute(
                """UPDATE conversation_turns SET subject=jsonb_set(subject,'{failure}',to_jsonb(%s::text)) ||
                CASE WHEN %s THEN '{"restricted":true}'::jsonb ELSE '{}'::jsonb END WHERE ref=%s""",
                (out.reason, out.reason == "private", out.retry),
            )
        else:
            state.update(
                unresolved=True,
                restricted=out.reason == "private",
                source=out.source,
                failure=out.reason,
            )
        if out.reason == "insufficient" and out.category_draft and not out.retry:
            state.update(category_ref=str(ref), category_data=out.category_draft)
            item = out.category_draft["activities"][0]
            if out.amount_offer:
                buttons.add(
                    state,
                    ("Log this time", f"pending {ref} category {item['category']}"),
                    ("Dismiss", f"pending {ref} dismiss"),
                )
                return f"Did you mean another {item['minutes']} minutes for {item['project'] or item['category']}? Still pending."
            if item["completion"] == "unknown":
                state["completion_ref"] = state.pop("category_ref")
                return f"Was this activity completed? Reply yes to log it under {item['category']}, or no to discard."
            labels = parsing.categories(cfg)
            labels = sorted(
                labels, key=lambda v: v not in item.get("category_choices", [])
            )
            for label in labels[:3]:
                buttons.add(state, (label, f"pending {ref} category {label}"))
            buttons.add(state, ("More categories", f"pending {ref} categories"))
            amount = (
                f"{item['minutes']} minutes" if item["minutes"] else "this activity"
            )
            return f"Which category fits {amount}? It’s pending until you reply or choose below."
        info = pending_options(c, cfg, state, out.retry) if out.retry else ""
        if not out.retry:
            info = pending_options(
                c,
                cfg,
                state,
                str(ref),
                {"occurred": out.occurred, "subject": state, "message": out.message},
            )
        if out.retry:
            info = ""
        return (
            (
                f"Your {out.budget_limit} allowance cannot cover this request. Use local interpretation or retry later. /budget\n"
                if out.budget_limit
                else ""
            )
            + info
            + "\n"
            + (
                "To keep details private and save only Family time for next week, send /familycommit next week.\n"
                if out.reason == "private"
                else ""
            )
            + f"Observation pending #{out.retry or ref} · {out.reason.replace('_', ' ')}. No classification or advice applied. Nothing saved. /pending"
        )
    # Keep the crash-recovery result only until the owner's turn is committed.
    c.execute(
        "UPDATE ai_usage SET result=NULL WHERE role='semantic' AND split_part(ref,'/',1)=%s",
        ("semantic:" + str(ref),),
    )
    return execute(c, cfg, out, ref, now, reply, state, old)


def execute(c, cfg, out, ref, now, reply, state, old):
    from . import activities

    day = now.astimezone(cfg.zone).date()
    pick = out.decision
    state["secondary"] = pick.secondary
    intent = pick.intent
    from . import portfolio

    if intent == "idea_discussion" and not out.minimised and len(out.message) <= 450:
        state.update(idea_offer=str(ref), _reason="private")
        return "Keep this in the Incubator? Say ‘just capture that’ to save the whole message. No project or task created."
    if intent == "read" and pick.tool == "incident_brief":
        from . import incidents

        target = old.get("incident")
        if not target or any(
            int(n) != target[0]
            for n in re.findall(r"\bR(\d{1,18})\b", out.message, re.IGNORECASE)
        ):
            return incidents.STALE
        return incidents.command(
            c, cfg, now, "/brief", f"{target[0]} v{target[1]}", state
        )
    if intent == "read" and pick.tool in (
        "select_idea",
        "select_project",
        "assess_idea",
        "idea_brief",
        "priorities_review",
    ):
        from . import idea_review

        if out.minimised:
            return portfolio.STALE
        if (
            pick.focus
            and pick.focus.project
            and not portfolio.registered(c, pick.focus.project)
        ):
            return portfolio.STALE
        return idea_review.read(c, cfg, out, old, state, ref, day)
    if intent in ("act", "commitment") and any(
        op.kind in portfolio.KINDS for op in pick.operations
    ):
        state["_reason"] = "private"
        return portfolio.apply(c, out, ref, old, state, day)
    if intent == "read" and pick.tool == "friction":
        from . import friction

        return friction.query(
            c, day, pick.friction_filter or "all", pick.period, out.message
        )
    if intent == "read":
        if pick.tool not in tools.VIEWS:
            return "Which report would you like?"
        return tools.read(c, cfg, now, ref, reply, old, state, pick.tool)
    if intent == "statistics" and pick.tool == "domain_time":
        state["tool"] = pick.tool
        return tools.domain_time(c, cfg, day, pick)
    if intent == "categorise":
        target = old.get("category_ref")
        if (
            pick.subject != "previous"
            or not target
            or pick.pending_category not in parsing.categories(cfg)
        ):
            return "Which pending activity and category do you mean?"
        return controls(
            c,
            cfg,
            f"/interpret {target} category {pick.pending_category}",
            {},
            state,
            day,
        )
    if intent in ("act", "commitment"):
        if out.check_ref:
            state["calls"] = [out.check_ref]
        if out.check_failure:
            state["authority_failure"] = out.check_failure
        consult = [
            op for op in pick.operations if out.verdict(op) in ("consult", "confirm")
        ]
        # Keep the verified operation's original adviser and target intact.
        receipt = chief.execute(c, cfg, now, out, ref, old, state)
        if consult:
            keys = (
                list(dict.fromkeys(op.adviser for op in consult if op.adviser))
                or pick.advisers
                or ["strategy"]
            )
            out = replace(
                out,
                decision=pick.model_copy(
                    update={
                        "advisers": keys,
                        "secondary": list(dict.fromkeys([*pick.secondary, "consult"])),
                    }
                ),
            )
        if out.check_failure:
            receipt = (
                "Nothing saved. I couldn’t verify permission for the change ("
                + out.check_failure.replace("_", " ")
                + ")."
            )
        return after_write(c, cfg, day, out, old, state, receipt)
    if intent == "progress":
        from . import followthrough

        return followthrough.review(c, cfg, day, state)
    if intent == "reconsider":
        return board.respond(c, cfg, day, "/board reconsider", state)
    if intent == "agreed_plan":
        from . import planning

        try:
            first, last = chief.window(
                pick.period or old.get("plan_day", ""), day, out.message
            )
        except (ValueError, OverflowError):
            return "Which date should I check?"
        if first != last:
            return "Choose one day to check."
        existing = planning.get(c, first)
        if not existing or not existing["accepted"]:
            return "No agreed daily outcomes for that date."
        return planning.show(c, cfg, now, first, state, True)
    if intent == "plan":
        try:
            first, last = chief.window(pick.period, day, out.message)
        except (ValueError, OverflowError):
            return "Which day or week should I plan? Try /tomorrow."
        from . import council

        enabled = council.stage(c, cfg, now, state, first, last, out.message)
        if pick.period.lower() in ("weekend", "this week", "coming week", "next week"):
            state["range_only"] = True
        return (
            "" if enabled else "Local agenda · AI planning unavailable.\n"
        ) + chief.agenda(c, cfg, now, first, last, state, factual=True)
    if intent == "goals":
        return memory.manage(c, cfg, day, "/goals", old, state)
    if intent in ("log", "start"):
        if intent == "start" and not pick.timing_requested:
            return "Did you want to start a timer or update a goal? Nothing changed."
        if (
            intent == "start"
            and c.execute(
                "SELECT 1 FROM activities WHERE kind='running' AND NOT cancelled AND source_type IN ('text','voice')"
            ).fetchone()
        ):
            return "A timer is already running. Check /timer to finish or discard it."
        if out.retry:
            resolve(c, out.retry)
        unresolved_project = False
        for item, row in zip(pick.activities, out.rows, strict=True):
            if item.project_quote:
                project = portfolio.registered(c, item.project_quote)
                if project and (not row.project or row.project == project["name"]):
                    row.project = project["name"]
                elif not row.project or row.project != item.project_quote:
                    row.project = None
                    unresolved_project = True
            elif (
                not row.project
                and pick.operations
                and pick.operations[0].originating_activity is True
                and pick.operations[0].quote not in item.quote
            ):
                # For a proposed origin with no project field, resolve a unique
                # exact register label inside the separate activity span only.
                labels = c.execute(
                    """SELECT DISTINCT n FROM projects,unnest(aliases||ARRAY[name]) n
                    WHERE state IS NOT NULL AND strpos(%s,n)>0 LIMIT 8""",
                    (item.quote,),
                ).fetchall()
                found = [
                    r["n"]
                    for r in labels
                    if re.search(r"(?<!\w)" + re.escape(r["n"]) + r"(?!\w)", item.quote)
                ]
                if (
                    len(labels) < 8
                    and len(found) == 1
                    and (project := portfolio.registered(c, found[0]))
                ):
                    row.project = project["name"]
            if pick.operations and row.project:
                state["logged_project"] = row.project
        receipt = save(
            c, cfg, out.retry or ref, out.source, out.rows, state, items=pick.activities
        )
        if (
            cfg.cos_acknowledgement_mode != "local"
            and intent == "log"
            and len(out.rows) == 1
            and not (
                out.retry
                or out.minimised
                or pick.operations
                or pick.secondary
                or unresolved_project
            )
        ):
            state["ack"] = "eligible"
        if unresolved_project:
            receipt += "\nActivity project unclear or unregistered. Which project? Check /portfolio."

        if pick.operations:
            receipt += "\n" + portfolio.apply(c, out, ref, old, state, day)
        return after_write(c, cfg, day, out, old, state, receipt)
    if intent in ("today", "week", "yesterday"):
        return activities.report(
            c,
            day - timedelta(days=int(intent == "yesterday")),
            cfg,
            "today" if intent == "yesterday" else intent,
        )
    if intent == "meeting_review":
        return board.respond(c, cfg, day, "/board", state)
    if intent == "board":
        return (
            board.respond(c, cfg, day, "/board preview", state)
            + "\nUse /board to save."
        )
    if intent in (
        "consult",
        "statistics",
        "advice",
        "challenge",
        "alternative",
        "explain",
    ):
        return advise(c, cfg, day, out, old, state)
    if intent == "opportunity":
        return assessment.route(c, cfg, now, "/assess", state)
    if intent == "profile":
        prior = None
        value = out.message
        if pick.subject == "previous" and old.get("analysis_scope"):
            scope = old["analysis_scope"]
            if (
                scope.get("role") != "adviser"
                or not scope.get("question")
                or not adviser_ai.valid(c, cfg, scope)
                or len(scope["question"]) > 450
            ):
                return "Please restate the preference you want to keep privately."
            # The response to the coach's question can precede a refinement.
            context = scope.get("prior", {})
            if not context.get("asked") and context.get("scope", {}).get(
                "prior", {}
            ).get("asked"):
                scope = context["scope"]
                if not adviser_ai.valid(c, cfg, scope) or len(scope["question"]) > 450:
                    return "Please restate the preference you want to keep privately."
            value = scope["question"]
        elif pick.subject == "previous":
            row = c.execute(
                "SELECT id,revision,content FROM knowledge WHERE active AND id=%s AND kind=%s",
                (old.get("fact"), pick.profile),
            ).fetchone()
            if not row:
                return "Which fact? Use /remember ID replacement from /profile."
            prior = [row["id"], row["revision"]]
        state["semantic_draft"] = [pick.profile, value, prior]
        return (
            (
                f"Replace #{prior[0]} ({row['content']})"
                if prior
                else f"Save a local {pick.profile}"
            )
            + f" with “{value}”? Reply "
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
        if pick.edit and len(out.rows) == 1 and set(pick.edit) != {"minutes"}:
            changes = {}
            if "category" in pick.edit and row.category:
                changes["category"] = row.category
            if "domains" in pick.edit:
                changes["domains"] = row.domains
            if "sport" in pick.edit:
                changes["participation"] = row.participation
                if row.effort_kind:
                    changes.update(
                        effort_kind=row.effort_kind, effort_source=row.effort_source
                    )
                domains = [
                    k for k in changes.get("domains", a.domains) if k != "fitness"
                ]
                changes["domains"] = domains + (
                    [] if row.participation in ("none", "unknown") else ["fitness"]
                )
            if (
                "domains" in pick.edit
                and "sport" not in pick.edit
                and a.participation not in (None, "none", "unknown")
                and "fitness" not in changes["domains"]
            ):
                return "Confirm the sport as well before removing fitness."
            if "completion" in pick.edit:
                changes["status"] = row.status
                changes["ongoing_effort"] = pick.activities[0].completion == "ongoing"
            if "minutes" in pick.edit:
                if not row.minutes or a.start_at or a.estimate_start or a.relation:
                    return "Review linked or placed times with /edit."
                changes.update(minutes=row.minutes, confidence=row.confidence)
            if not changes or not reconcile.compatible(
                c, a.model_copy(update=changes), cfg.zone
            ):
                return "Review with /edit."
            detail = " · ".join(f"{k} {v}" for k, v in changes.items())
            state.update(mapping_edit=dict(changes, mapping_source="owner"), ids=[a.id])
            buttons.watch(c, state, a.id)
            return f"Change #{a.id} · {detail}? Reply yes or no."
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
    if intent in (
        "finish",
        "finish_ago",
        "finish_after",
        "cancel_timer",
        "change_timer",
    ):
        from . import owner_controls

        rows = c.execute(
            "SELECT * FROM activities WHERE kind='running' AND NOT cancelled AND source_type IN ('text','voice') FOR UPDATE"
        ).fetchall()
        if (
            len(rows) != 1
            or rows[0]["source_type"] not in ("voice", "text")
            or old.get("promise")
            or (old.get("ids") and old["ids"] != [rows[0]["id"]])
            or not buttons.current(c, old)
        ):
            return "Which timer? Check /timer."
        a = parsing.Activity.model_validate(rows[0])
        if intent == "cancel_timer":
            bound = old.get("ids") == [a.id] and str(a.id) in old.get("versions", {})
            return owner_controls.timers(
                c, cfg, now, state, "discard" if bound else "confirm", a.id
            )
        if intent == "change_timer":
            row = out.rows[0]
            if row.participation in ("none", "unknown"):
                return "Which sport? No change made."
            activities.change(
                c,
                a,
                "change sport",
                participation=row.participation,
                domains=list(dict.fromkeys([*a.domains, "fitness"])),
                mapping_source="owner",
            )
            state["ids"] = [a.id]
            buttons.watch(c, state, a.id)
            return f"Timer #{a.id} · {row.participation}. /undo to reverse."
        arg = (pick.timer_quote or "").lower() + (
            " ago" if intent == "finish_ago" else ""
        )
        return owner_controls.timers(c, cfg, now, state, "finish", a.id, arg)
    if intent == "commitments":
        return chief.promises.respond(c, cfg, now, "/commitments", old, state)
    if intent == "chat":
        if pick.secondary or out.minimised:
            return (
                "Nothing saved. Please specify one action or ask a separate question."
            )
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
        return "Which commitment and what time should I use? Please give the date and time with the commitment. Nothing scheduled."
    return "Please confirm the details with an explicit /log command. No commitment created."


def pending_options(c, cfg, state, ref, turn=None):
    from .intelligence import mode

    turn = turn or semantic.pending(c, ref, cfg)
    if not turn:
        return "Already resolved or expired."

    def add(label, action):
        buttons.add(state, (label, f"pending {ref} {action}"))

    if not turn["subject"]["restricted"]:
        if (
            not semantic.retry_limit(c, cfg, turn["message"], turn["occurred"])
            and mode(c, cfg) == "ai_first"
            and cfg.openai_api_key
            and cfg.daily_budget
            and cfg.input_usd_per_million
            and cfg.output_usd_per_million
        ):
            add("Retry AI · paid", "retry")
        add("Review original", "show")
    else:
        add("Record workout", "workout")
        if cfg.workday_enabled and specialists.enabled(cfg, "work"):
            add("Review Workday locally", "work")
    add("Choose category", "categories")
    add("Interpret locally", "local")
    add("Review later", "later")
    add("Dismiss", "dismiss")
    expiry = turn["occurred"] + timedelta(days=min(cfg.raw_days, 7))
    return f"#{ref} · {turn['subject']['failure']} · expires {expiry.astimezone(cfg.zone):%d %b %H:%M}"


def pending_action(c, cfg, state, value, now):
    ref, _, action = value.partition(" ")
    turn = semantic.pending(c, ref, cfg)
    if not turn:
        return "Already resolved or expired."
    day = now.astimezone(cfg.zone).date()
    if action == "menu":
        return pending_options(c, cfg, state, ref)
    if action == "later":
        return "Kept in /pending until expiry."
    if action == "retry":
        if turn["subject"]["restricted"]:
            return "Private item."
        state["_retry"] = ref
        return "Retry requested."
    if action == "work":
        if not (cfg.workday_enabled and specialists.enabled(cfg, "work")):
            return "Workday review unavailable."
        reports = specialists.consult(c, cfg, day, ["work"])
        if not reports:
            return "Workday review unavailable."
        resolve(c, ref)
        return reports[0].observation
    if action == "categories":
        for label in parsing.categories(cfg)[:90]:
            buttons.add(state, (label, f"pending {ref} category {label}"))
        return "Choose the primary category for one local observation."
    if action == "workout":
        for sport in ("run", "walk", "ride", "swim", "football", "gym"):
            buttons.add(state, (sport.title(), f"pending {ref} sport {sport}"))
        return "Choose the completed workout. No provider data will be fetched."
    if action.startswith("sport "):
        sport = action.split()[1]
        labels = parsing.categories(cfg)
        if "Health and energy" not in labels:
            return "Select your custom category first, then /correct ID sport " + sport
        row = parsing.Activity(
            day=turn["occurred"].astimezone(cfg.zone).date(),
            title="Manual " + sport,
            category="Health and energy",
            mapping_source="owner",
            participation=sport,
            domains=["fitness"],
            taxonomy=semantic.fingerprint(cfg),
        )
        resolve(c, ref)
        result = save(c, cfg, ref, turn["subject"]["source"], [row], state, True)
    else:
        result = controls(c, cfg, f"/interpret {ref} {action}", {}, state, day)
    if action == "show":
        pending_options(c, cfg, state, ref)
    if state.get("ids"):
        aid = state["ids"][0]
        if len(state["ids"]) == 1:
            row = reconcile.lookup(c, aid)
            if row and row.minutes is None and not row.start_at:
                buttons.add(state, ("Enter duration", f"ask_minutes {aid}"))
        buttons.add(state, ("Edit details", f"edit {aid}"))
        buttons.offer_undo(c, state, aid)
        if len(state["ids"]) == 1 and row and row.minutes is None:
            result += f"\nSet duration with /correct {aid} followed by minutes."
    return result
