import asyncio
import logging
import signal
from datetime import UTC, datetime, timedelta
from time import monotonic, time

import httpx

from . import (
    adviser_ai,
    ai,
    buttons,
    correspondence,
    council,
    db,
    diagnostic_capture,
    engineering,
    intelligence,
    job_health,
    jobs,
    memory,
    menus,
    polling,
    proactive,
    reasoning,
    telegram,
    timing,
    workday,
)
from .activities import handle

log = logging.getLogger("aurora")


async def receive(conn, bot, timeout=None, *, attempt=None, stats=None):
    cfg = bot.cfg
    attempt = attempt or polling.Attempt()
    with db.transaction(conn, cfg) as c:
        start = telegram.offset(c)
    attempt.stage = "request"
    sent = monotonic()
    try:
        batch = await bot.call(
            "getUpdates",
            offset=start,
            timeout=cfg.telegram_poll_timeout if timeout is None else timeout,
            allowed_updates=["message", "callback_query", "edited_message"],
        )
    finally:
        received = monotonic()
        attempt.elapsed = received - sent
    attempt.status = 200
    attempt.stage = "ingestion"
    wall = time()
    if not batch:
        return
    with db.transaction(conn, cfg) as c:
        inserted = telegram.ingest(c, batch, cfg)
    elapsed = monotonic() - received
    for stamp in inserted:
        lag = wall - stamp if stamp is not None else None
        if stats:
            stats.last_receipt = wall
            if lag is not None:
                stats.receipts += 1
                stats.receipt_sum += lag
        if cfg.telegram_poll_diagnostics:
            log.info(
                "Telegram receipt external_lag_seconds=%s ingest_seconds=%.3f",
                "-" if lag is None else f"{lag:.2f}",
                elapsed,
            )


async def poll(conn, cfg, stats):
    async with polling.client(cfg) as client:
        bot = telegram.Bot(cfg, client)
        stats.save(conn, cfg)
        while True:
            attempt = polling.Attempt()
            try:
                await receive(conn, bot, attempt=attempt, stats=stats)
            except Exception as exc:
                stats.record(cfg, attempt, exc)
                # Exit this session on database/programming faults. The session
                # lock must be reacquired before another getUpdates.
                if not isinstance(exc, (httpx.HTTPError, ValueError, KeyError)):
                    raise
            else:
                stats.record(cfg, attempt)
            stats.save(conn, cfg)
            if stats.retry:
                await asyncio.sleep(stats.retry)


def finish_message(c, ref, reply, cfg):
    from psycopg.types.json import Jsonb

    if mailboxes := correspondence.mailboxes(cfg):
        c.execute(
            "UPDATE conversation_turns SET subject=subject||%s WHERE ref=%s",
            (Jsonb({"accounts": reasoning.digest(mailboxes)}), str(ref)),
        )
    if reply != "Coaching queued.":
        turn = c.execute(
            "SELECT subject FROM conversation_turns WHERE ref=%s", (str(ref),)
        ).fetchone()
        db.queue(
            c,
            reply,
            turn_ref=str(ref),
            keyboard=turn["subject"].get("keyboard") if turn else None,
        )
    c.execute("UPDATE personal_logs SET processed=true WHERE update_id=%s", (ref,))


async def process(conn, bot):
    cfg = bot.cfg
    with db.transaction(conn, cfg) as c:
        row = c.execute("""SELECT * FROM personal_logs WHERE NOT processed AND retry_at<=now()
          ORDER BY update_id LIMIT 1""").fetchone()
    if not row:
        return False
    started = monotonic()
    wait = time() - row["retry_at"].timestamp()
    ref = row["update_id"]
    payload = row["payload"]
    try:
        if "callback" in payload:
            with db.transaction(conn, cfg) as c:
                c.execute("SELECT pg_advisory_xact_lock(817361)")
                state = {}
                stamp = datetime.now(UTC).replace(microsecond=0)
                if payload["callback"].startswith("wd:"):
                    result = (
                        workday.callback(c, payload["callback"], stamp, cfg, ref, state)
                        if cfg.workday_enabled
                        else None
                    )
                else:
                    result = menus.callback(c, payload, stamp, cfg, ref, state)
                if once := state.pop("_once", None):
                    from psycopg.types.json import Jsonb as OncePayload

                    c.execute(
                        "UPDATE personal_logs SET payload=%s, received=(SELECT received FROM personal_logs WHERE update_id=%s) WHERE update_id=%s",
                        (OncePayload({"once": once}), once[0], ref),
                    )
                elif permit := state.pop("_permit", None):
                    c.execute(
                        """UPDATE personal_logs SET payload=jsonb_build_object('text',%s::text,'reply',%s::bigint),received=%s WHERE update_id=%s""",
                        (permit, payload["message_id"], stamp, ref),
                    )
                elif retry := state.pop("_retry", None):
                    # Consume the owner callback once. Reuse its update ID through the ordinary async worker.
                    c.execute(
                        "UPDATE personal_logs SET payload=jsonb_build_object('text',%s::text),received=%s WHERE update_id=%s",
                        (f"/interpret {retry} retry", stamp, ref),
                    )
                elif result:
                    buttons.build(state)
                    intelligence.mark(c, ref, stamp, "control", "deterministic")
                    memory.record(c, ref, stamp, "", result, state)
                    finish_message(c, ref, result, cfg)
                else:
                    c.execute(
                        "UPDATE personal_logs SET processed=true WHERE update_id=%s",
                        (ref,),
                    )
            try:
                await bot.call(
                    "answerCallbackQuery",
                    callback_query_id=payload["callback_id"],
                    **(
                        {}
                        if result
                        else {"text": "This button has expired. Open the menu again."}
                    ),
                )
            except Exception:
                log.warning("Button acknowledgement expired")
            return True
        text = payload.get("text")
        from . import memory as preferences
        from . import privacy

        with db.transaction(conn, cfg) as c:
            hold = preferences.pref(c, "privacy_hold")
            if payload.get("imported"):
                finish_message(
                    c,
                    ref,
                    "Forwarded content kept local. Send your own instruction separately.",
                    cfg,
                )
                return True
            if "once" in payload:
                text = privacy.original(c, cfg, payload["once"])
            if (
                payload.get("cancelled_once")
                or "once" in payload
                and (not text or hold or row["attempts"])
            ):
                finish_message(
                    c, ref, "Approval expired or changed. Kept private.", cfg
                )
                return True
            if "voice" in payload and preferences.pref(c, "ai_pause"):
                finish_message(
                    c,
                    ref,
                    "AI is paused. Voice kept local. Use /privacy resume to review.",
                    cfg,
                )
                return True
            if hold and "voice" in payload:
                if hold == "next":
                    c.execute("DELETE FROM user_preferences WHERE key=':privacy_hold'")
                finish_message(
                    c, ref, "Voice kept private. Send text or use /new.", cfg
                )
                return True
        if "voice" in payload:
            text = await bot.voice(conn, ref, payload["voice"])
        if (
            payload.get("missing_stamp")
            and text
            and (
                timing.RELATIVE.search(text.lower())
                or timing.RECENT.search(timing.spoken(text))
                or timing.START.match(timing.spoken(text))
                or timing.FINISH.match(timing.spoken(text))
                or " ago" in text.lower()
            )
        ):
            with db.transaction(conn, cfg) as c:
                finish_message(
                    c,
                    ref,
                    "The original message time is missing. Please resend with a duration or exact times.",
                    cfg,
                )
            return True
        from . import semantic

        interpretation = (
            await semantic.interpret(
                conn,
                cfg,
                text,
                row["received"],
                ref,
                "voice" if "voice" in payload else "text",
                payload.get("reply"),
                once=payload.get("once"),
                imported=bool(payload.get("imported")),
            )
            if text
            else None
        )
        with db.transaction(conn, cfg) as c:
            if "once" in payload:
                c.execute("SELECT pg_advisory_xact_lock(817361)")
                active = c.execute(
                    "SELECT payload FROM personal_logs WHERE update_id=%s AND NOT processed FOR UPDATE",
                    (ref,),
                ).fetchone()
                if not active:
                    return True
                if (
                    active["payload"] != payload
                    or not interpretation
                    or not interpretation.once
                    or privacy.original(c, cfg, payload["once"]) != text
                ):
                    finish_message(
                        c, ref, "Approval expired or changed. No action taken.", cfg
                    )
                    return True
            reply = (
                handle(
                    c,
                    text,
                    row["received"],
                    cfg,
                    ref,
                    "voice" if "voice" in payload else "text",
                    payload.get("incoming"),
                    payload.get("reply"),
                    interpretation=interpretation,
                )
                if text
                else "Send text or a shorter Telegram voice note."
            )
            metric = c.execute(
                "SELECT * FROM reply_metrics WHERE ref=%s", (str(ref),)
            ).fetchone()
            role = metric["route"] if metric else "local"
            if role not in (
                "chair",
                "planning",
                "adviser",
                "board",
                "chat",
                "ask",
                "work",
                "advice",
                "email",
                "opportunity",
            ):
                if not metric:
                    intelligence.mark(c, ref, row["received"], "local", "deterministic")
                c.execute(
                    "UPDATE reply_metrics SET latency_ms=%s WHERE ref=%s",
                    (round(1000 * (monotonic() - started)), str(ref)),
                )
                if (
                    role != "semantic"
                    or cfg.cos_acknowledgement_mode == "local"
                    or not c.execute(
                        "SELECT 1 FROM conversation_turns WHERE ref=%s AND subject->>'ack'='eligible'",
                        (str(ref),),
                    ).fetchone()
                ):
                    finish_message(c, ref, reply, cfg)
                    return True
        if role == "semantic":
            from . import acknowledgements

            comment, outcome = await acknowledgements.compose(conn, cfg, ref)
            with db.transaction(conn, cfg) as c:
                if not c.execute(
                    "SELECT 1 FROM personal_logs WHERE update_id=%s AND NOT processed FOR UPDATE",
                    (ref,),
                ).fetchone():
                    return True
                if comment and not acknowledgements.packet(c, cfg, ref):
                    comment, outcome = "", "private"
                if comment:
                    reply += " " + comment
                c.execute(
                    "UPDATE conversation_turns SET response=%s,subject=jsonb_set(subject,'{ack}',to_jsonb(%s::text)) WHERE ref=%s",
                    (reply[:500], outcome, str(ref)),
                )
                finish_message(c, ref, reply, cfg)
            return True
        if role in ("chair", "planning"):
            reply, reason, counts, output = await council.complete(
                conn, cfg, ref, reply
            )
        elif role in ("adviser", "board"):
            reply, reason, counts, output = await adviser_ai.complete(
                conn, cfg, ref, reply
            )
        elif role in ("email", "opportunity"):
            from . import assessment

            reply, reason, counts, output = await assessment.complete(
                conn, cfg, ref, row["received"], reply, role
            )
        elif role == "advice":
            reply, fallback = await ai.advise(conn, cfg, ref, text, row["received"])
            reason = "provider_error" if fallback else "selection"
            counts, output = {}, None
        else:
            reply, reason, counts, output = await reasoning.complete(
                conn, cfg, ref, row["received"], text, reply, role, payload.get("reply")
            )
        with db.transaction(conn, cfg) as c:
            if (
                role in ("board", "opportunity")
                and reason not in ("generated", "cache")
                and intelligence.mode(c, cfg) == "ai_first"
            ):
                reply += "\nLocal review only · AI unavailable (" + reason + ")."
            if role == "adviser":
                local = c.execute(
                    "SELECT subject->>'local_productivity' note FROM conversation_turns WHERE ref=%s",
                    (str(ref),),
                ).fetchone()
                if local and local["note"]:
                    reply += "\n" + local["note"]
            reasoning.persist(
                c,
                ref,
                reply,
                reason,
                counts,
                role,
                round(1000 * (monotonic() - started)),
                output,
            )
            finish_message(c, ref, reply, cfg)
    except Exception as exc:
        log.warning("Inbound processing deferred (%s)", type(exc).__name__)
        with db.transaction(conn, cfg) as c:
            final = row["attempts"] >= 2
            c.execute(
                "UPDATE personal_logs SET attempts=attempts+1,processed=%s,retry_at=now()+%s*interval '1 second' WHERE update_id=%s",
                (final, 10 ** (1 + row["attempts"]), ref),
            )
            if final or not row["attempts"]:
                if final:
                    import psycopg

                    intelligence.mark(
                        c,
                        ref,
                        row["received"],
                        "local",
                        "database_error"
                        if isinstance(exc, psycopg.Error)
                        else "execution_error",
                    )
                db.queue(
                    c,
                    "Processing failed. Check /why and recent records before trying again."
                    if final
                    else "Saved for retry. You can continue logging.",
                )
    finally:
        if cfg.telegram_poll_diagnostics:
            log.info(
                "Telegram processing ready_wait_seconds=%.3f processing_seconds=%.3f",
                wait,
                monotonic() - started,
            )
    return True


async def synthesise(conn, cfg, row):
    ref = row["turn_ref"]
    name = ref.split(":")[1]
    if ref.startswith("job:attention:checkin:"):
        return
    if name == "board":
        with db.transaction(conn, cfg) as c:
            turn = c.execute(
                "SELECT occurred,subject FROM conversation_turns WHERE ref=%s", (ref,)
            ).fetchone()
            if (
                not turn
                or not turn["subject"].get("analysis_scope")
                or c.execute(
                    "SELECT 1 FROM reply_metrics WHERE ref=%s", (ref,)
                ).fetchone()
            ):
                return
            intelligence.mark(c, ref, turn["occurred"], "board", "pending", True)
        start = monotonic()
        body, reason, counts, _ = await adviser_ai.complete(conn, cfg, ref, row["body"])
        with db.transaction(conn, cfg) as c:
            reasoning.persist(
                c,
                ref,
                body,
                reason,
                counts,
                "board",
                round(1000 * (monotonic() - start)),
                None,
            )
            c.execute("UPDATE outbox SET body=%s WHERE id=%s", (body, row["id"]))
        row["body"] = body
        return True
    role = "proactive" if name == "attention" else "review"
    if role == "proactive" and not cfg.proactive_daily_cap:
        return
    if not cfg.briefing_ai_enabled or name not in (
        "morning",
        "evening",
        "weekly",
        "attention",
    ):
        return
    now = datetime.now(UTC)
    with db.transaction(conn, cfg) as c:
        from . import holidays

        if c.execute(
            "SELECT 1 FROM conversation_turns WHERE ref=%s AND subject ? 'reduced'",
            (ref,),
        ).fetchone():
            return
        if (
            role == "proactive"
            and c.execute(
                """SELECT 1 FROM conversation_turns t WHERE t.ref=%s AND (t.subject ? 'discretionary' OR EXISTS (
                SELECT FROM attention a WHERE t.subject->'surface' @> jsonb_build_array(jsonb_build_array(a.id,a.revision)) AND a.source LIKE 'personal:%%'))""",
                (ref,),
            ).fetchone()
        ):
            return
        if holidays.active(c, now.astimezone(cfg.zone).date())["full_mode"]:
            return
        if intelligence.mode(c, cfg) not in ("smart", "ai_first"):
            return
        if c.execute("SELECT 1 FROM reply_metrics WHERE ref=%s", (ref,)).fetchone():
            return
        intelligence.mark(c, ref, now, role, "pending", True)
    start = monotonic()
    # Never send the local digest, which may contain email or calendar material.
    with db.transaction(conn, cfg) as c:
        state = {}
        day = now.astimezone(cfg.zone).date()
        rich = name in ("morning", "evening") and council.stage(
            c,
            cfg,
            now,
            state,
            day,
            day + timedelta(days=int(name == "evening")),
            name + " briefing",
        )
        if rich:
            from psycopg.types.json import Jsonb

            c.execute(
                "UPDATE conversation_turns SET subject=subject||%s WHERE ref=%s",
                (Jsonb({"brief": state["brief"]}), ref),
            )
    if rich:
        body, reason, counts, output = await council.complete(
            conn, cfg, ref, row["body"]
        )
    else:
        body, reason, counts, output = await reasoning.complete(
            conn, cfg, ref, now, name + " briefing", row["body"], role
        )
    with db.transaction(conn, cfg) as c:
        reasoning.persist(
            c,
            ref,
            body,
            reason,
            counts,
            role,
            round(1000 * (monotonic() - start)),
            output,
        )
        c.execute("UPDATE outbox SET body=%s WHERE id=%s", (body, row["id"]))
    row["body"] = body
    return True


def current_job(conn, cfg, row):
    with db.transaction(conn, cfg) as c:
        c.execute("SELECT pg_advisory_xact_lock(817361)")
        now = datetime.now(UTC)
        name = row["turn_ref"].split(":")[1]
        if name not in (
            *job_health.BRIEFS,
            "review",
            "remind",
            "mail",
            "health",
            "attention",
        ):
            name = "unknown"
        if job_health.attempt(
            c,
            now,
            "validate." + name,
            lambda: proactive.valid(c, cfg, row, now, rebuild=True),
        ):
            return True
        job_health.receipt(c, row["turn_ref"], "rejected at validation", now)
        if row["turn_ref"].startswith("job:board:") and not row["attempts"]:
            # First validation failed before any Telegram send. Keep the meeting
            # for manual review, but give back its daily allowance.
            c.execute(
                "DELETE FROM scheduled_job_runs WHERE job='weekly' AND day=%s",
                (row["turn_ref"].split(":")[2],),
            )
        if row["turn_ref"].startswith("job:mail:"):
            c.execute(
                "UPDATE email_seen SET alert='suppressed',detail='delivery policy or stale' WHERE ref=%s AND alert='queued'",
                (row["turn_ref"],),
            )
        c.execute("DELETE FROM outbox WHERE id=%s", (row["id"],))
        c.execute(
            "UPDATE proactive_runs SET result='stale' WHERE ref=%s", (row["turn_ref"],)
        )
        c.execute("DELETE FROM conversation_turns WHERE ref=%s", (row["turn_ref"],))
        return False


async def deliver(conn, bot, stats=None):
    with db.transaction(conn, bot.cfg) as c:
        row = c.execute(
            "SELECT *, (SELECT subject->>'edit_id' FROM conversation_turns WHERE ref=outbox.turn_ref AND cardinality(sent_ids)=0) AS edit_id FROM outbox WHERE sent_at IS NULL AND (expires_at IS NULL OR expires_at>now()) AND attempts<5 AND retry_at<=now() AND (NOT %s OR turn_ref IS NULL OR left(turn_ref,4)!='job:') ORDER BY id LIMIT 1",
            (jobs.quiet(bot.cfg, datetime.now(UTC)),),
        ).fetchone()
        if not row:
            return False
        original = None
        if row["turn_ref"] and not row["turn_ref"].startswith("job:"):
            turn = c.execute(
                """SELECT subject,generated,
                (SELECT received FROM personal_logs
                 WHERE update_id=CASE WHEN ref ~ '^[0-9]{1,18}$' THEN ref::bigint END
                 AND NOT (payload ? 'missing_stamp')) AS original
                FROM conversation_turns LEFT JOIN reply_metrics USING(user_id,ref)
                WHERE ref=%s""",
                (row["turn_ref"],),
            ).fetchone()
            if turn:
                original = turn["original"]
                subject = turn["subject"]
                if (
                    (
                        subject.get("synthesis")
                        and not council.current(
                            c, bot.cfg, subject["brief"], subject["synthesis"]
                        )
                    )
                    or (subject.get("coach_checked") and not bot.cfg.coaching)
                    or (
                        subject.get("adviser_checked")
                        and (
                            subject["analysis_scope"]["day"]
                            != str(datetime.now(UTC).astimezone(bot.cfg.zone).date())
                            or not adviser_ai.valid(
                                c, bot.cfg, subject["analysis_scope"]
                            )
                        )
                    )
                    or (
                        "accounts" in subject
                        and subject["accounts"]
                        != reasoning.digest(correspondence.mailboxes(bot.cfg))
                    )
                    or (
                        (turn["generated"] or subject.get("coach_checked"))
                        and "scope" in subject
                        and subject["scope"]
                        != reasoning.shared_scope(
                            c,
                            bot.cfg,
                            datetime.now(UTC).astimezone(bot.cfg.zone).date(),
                        )
                    )
                ):
                    c.execute("DELETE FROM outbox WHERE id=%s", (row["id"],))
                    if subject.get("operations") or subject.get("logged"):
                        from .chief import summary

                        db.queue(
                            c,
                            summary(subject)
                            + "\nAdditional context withheld. Check /commitments, /goals or /board.",
                        )
                    c.execute(
                        "UPDATE reply_metrics SET reusable=false WHERE ref=%s",
                        (row["turn_ref"],),
                    )
                    return True
        c.execute(
            "UPDATE outbox SET attempts=attempts+1,retry_at=now()+%s*interval '1 second' WHERE id=%s",
            (45 * 2 ** row["attempts"], row["id"]),
        )
    if (row["turn_ref"] or "").startswith("job:"):
        if not current_job(conn, bot.cfg, row):
            return True
        if not row["attempts"]:
            try:
                enriched = await synthesise(conn, bot.cfg, row)
            except Exception as exc:
                with db.transaction(conn, bot.cfg) as c:
                    job_health.failure(c, datetime.now(UTC), "enrich-ai", exc)
                    # Re-read committed content. Never send partial model output.
                    stored = c.execute(
                        "SELECT body FROM outbox WHERE id=%s AND sent_at IS NULL",
                        (row["id"],),
                    ).fetchone()
                    if not stored:
                        return True
                    row["body"] = stored["body"]
            else:
                if enriched:
                    with db.transaction(conn, bot.cfg) as c:
                        job_health.recovered(c, "enrich-ai")
            if not current_job(conn, bot.cfg, row):
                return True
    part, remaining = telegram.next_message(row["body"])
    wait = time() - row["created_at"].timestamp()
    started = monotonic()
    try:
        kwargs = {"chat_id": bot.cfg.telegram_user_id, "text": part}
        if (
            not remaining
            and row["keyboard"]
            and (
                bot.cfg.workday_enabled
                or row["keyboard"]["inline_keyboard"][0][0]["callback_data"].startswith(
                    "au:"
                )
            )
        ):
            kwargs["reply_markup"] = row["keyboard"]
        if not remaining and row["edit_id"] and not row["attempts"]:
            try:
                sent = await bot.call(
                    "editMessageText", message_id=int(row["edit_id"]), **kwargs
                )
            except httpx.HTTPStatusError as error:
                if error.response.status_code != 400:
                    raise
                sent = await bot.call("sendMessage", **kwargs)
        else:
            sent = await bot.call("sendMessage", **kwargs)
    except Exception as exc:
        if row["attempts"] >= 4 and (row["turn_ref"] or "").startswith("job:"):
            with db.transaction(conn, bot.cfg) as c:
                job_health.receipt(
                    c, row["turn_ref"], "failed delivery", datetime.now(UTC)
                )
        log.warning(
            "Reply deferred (%s) delivery_seconds=%.3f",
            type(exc).__name__,
            monotonic() - started,
        )
    else:
        duration = monotonic() - started
        if stats:
            stats.last_delivery = time()
        if bot.cfg.telegram_poll_diagnostics:
            if original and not remaining.strip():
                log.info(
                    "Telegram reply external_total_seconds=%.2f",
                    time() - original.timestamp(),
                )
            log.info(
                "Telegram delivery outbox_age_seconds=%.3f delivery_seconds=%.3f final=%s",
                wait,
                duration,
                not remaining.strip(),
            )
        with db.transaction(conn, bot.cfg) as c:
            if isinstance(sent, dict) and sent.get("message_id") and row["turn_ref"]:
                c.execute(
                    "UPDATE conversation_turns SET sent_ids=array_append(sent_ids,%s) WHERE ref=%s",
                    (sent["message_id"], row["turn_ref"]),
                )
            # Keep the unsent suffix durable so retries cannot overtake earlier parts.
            if remaining.strip():
                c.execute(
                    """UPDATE outbox SET body=%s, attempts=0,
                    retry_at=now()+interval '1 second' WHERE id=%s""",
                    (remaining, row["id"]),
                )
            else:
                if (row["turn_ref"] or "").startswith("job:"):
                    proactive.delivered(c, row["turn_ref"], datetime.now(UTC))
                    job_health.receipt(
                        c, row["turn_ref"], "delivered", datetime.now(UTC)
                    )
                    turn = c.execute(
                        "SELECT subject FROM conversation_turns WHERE ref=%s",
                        (row["turn_ref"],),
                    ).fetchone()
                    for aid, due in turn["subject"].get("checks", []) if turn else []:
                        day = datetime.now(UTC).astimezone(bot.cfg.zone).date()
                        c.execute(
                            "UPDATE commitments SET last_review=%s,review_on=CASE WHEN review_interval IS NULL THEN review_on ELSE %s::date+review_interval END WHERE activity_id=%s AND review_on=%s AND NOT done",
                            (day, day, aid, due),
                        )
                c.execute(
                    "UPDATE reply_metrics SET delivered=now() WHERE ref=%s",
                    (row["turn_ref"],),
                )
                c.execute(
                    "UPDATE outbox SET sent_at=now(),body=NULL WHERE id=%s",
                    (row["id"],),
                )
    return True


async def monitor_loop():
    # Synchronous SQL, local processing and host suspension can delay both tasks.
    while True:
        start = monotonic()
        await asyncio.sleep(1)
        lag = monotonic() - start - 1
        if lag >= 1:
            log.warning("Worker event loop delayed lag_seconds=%.2f", lag)


async def session(conn, bot, stop):
    if not conn.execute("SELECT pg_try_advisory_lock(481053) AS ok").fetchone()["ok"]:
        raise RuntimeError("Another worker")

    stats = polling.Stats()

    async def drain():
        next_cleanup = 0
        while True:
            if monotonic() >= next_cleanup:
                diagnostic_capture.cleanup()
                try:
                    with db.transaction(conn, bot.cfg) as c:
                        job_health.watchdog(c, bot.cfg, datetime.now(UTC))
                except Exception:
                    log.warning("Scheduler heartbeat check unavailable")
                next_cleanup = monotonic() + 60
            busy = await process(conn, bot)
            await deliver(conn, bot, stats)
            if busy:
                # Processing a local backlog may otherwise never suspend.
                await asyncio.sleep(0)
            else:
                await ai.interpret(conn, bot.cfg)
                await asyncio.sleep(1)

    tasks = [asyncio.create_task(drain()), asyncio.create_task(stop.wait())]
    if bot.cfg.transport == "polling":
        tasks.append(asyncio.create_task(poll(conn, bot.cfg, stats)))
        if bot.cfg.telegram_poll_diagnostics:
            tasks.append(asyncio.create_task(monitor_loop()))
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


async def run(cfg):
    stop = asyncio.Event()
    for sig in [signal.SIGTERM, signal.SIGINT]:
        asyncio.get_running_loop().add_signal_handler(sig, stop.set)
    delay = 1
    async with httpx.AsyncClient() as client:
        bot = telegram.Bot(cfg, client)
        while not stop.is_set():
            try:
                with db.connect() as conn:
                    with db.transaction(conn, cfg) as c:
                        engineering.invalidate(c, cfg)
                    await session(conn, bot, stop)
            except Exception as exc:
                log.warning("Worker restarting (%s)", type(exc).__name__)
                try:
                    await asyncio.wait_for(stop.wait(), delay)
                except TimeoutError:
                    pass
                delay = min(60, delay * 2)
