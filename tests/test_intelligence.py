import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

from app import (
    activities,
    ai,
    db,
    intelligence,
    jobs,
    memory,
    reasoning,
    telegram,
    worker,
)
from app.config import Settings
from app.evaluation import CASES, assess

NOW = datetime.now(UTC).replace(microsecond=0)
DAY = NOW.astimezone(Settings(telegram_user_id=1001).zone).date()
ORIGINAL = "Compare the review effort with the preparation you could hand over."


def config(**changes):
    return Settings(
        **(
            {
                "telegram_user_id": 1001,
                "daily_budget": "2",
                "openai_api_key": "fixture",
                "ai_processing_mode": "smart",
                "conversation_daily_cap": "1.50",
                "reasoning_model": "deep-test",
                "input_usd_per_million": "1",
                "output_usd_per_million": "2",
            }
            | changes
        )
    )


def response(**override):
    answer = {
        "reply": ORIGINAL,
        "references": ["question"],
        "interpretation": "advice",
        "category": "",
    } | override
    return httpx.Response(
        200,
        request=httpx.Request("POST", "https://example.invalid"),
        json={
            "status": "completed",
            "output": [
                {"content": [{"type": "output_text", "text": json.dumps(answer)}]}
            ],
            "usage": {
                "input_tokens": 120,
                "output_tokens": 40,
                "input_tokens_details": {"cached_tokens": 10},
                "total_tokens": 160,
            },
        },
    )


@pytest.fixture()
def post(monkeypatch):
    mock = AsyncMock(return_value=response())
    monkeypatch.setattr(httpx.AsyncClient, "post", mock)
    return mock


async def turn(conn, cfg, n, text, deliver=True):
    bot = SimpleNamespace(cfg=cfg, call=AsyncMock(return_value={"message_id": n + 100}))
    msg = {
        "message_id": n,
        "chat": {"type": "private", "id": 1001},
        "from": {"id": 1001},
        "date": int(NOW.timestamp()),
        "text": text,
    }
    with db.transaction(conn, cfg) as c:
        telegram.ingest(c, [{"update_id": n, "message": msg}] * 2, cfg)
    assert await worker.process(conn, bot)
    assert not await worker.process(conn, bot)
    with db.transaction(conn, cfg) as c:
        row = c.execute(
            "SELECT body FROM outbox WHERE turn_ref=%s", (str(n),)
        ).fetchone()
    if deliver:
        assert await worker.deliver(conn, bot)
    return row["body"]


async def test_deep_context(conn, post):
    cfg = config()
    await turn(conn, cfg, 1, "/priorities Finish Aurora")
    await turn(conn, cfg, 2, "/share 1")
    await turn(conn, cfg, 3, "/log Spent 45 minutes coding Aurora")
    post.return_value = response(references=["activity1", "fact1"])
    msg = await turn(conn, cfg, 4, "/ask Where is my biggest opportunity?")
    assert ORIGINAL in msg and "activity #1" in msg
    body = post.call_args.kwargs["json"]
    assert "Finish Aurora" in body["input"] and "coding Aurora" in body["input"]
    assert body["model"] == "deep-test" and body["store"] is False
    assert body["text"]["format"]["strict"]
    post.return_value = response(references=["exchange0"])
    await turn(conn, cfg, 5, "Can you expand on that?")
    assert ORIGINAL in post.call_args.kwargs["json"]["input"]
    assert post.await_count == 2
    assert "1 exchange" in await turn(conn, cfg, 6, "/why")
    await turn(conn, cfg, 7, "/private 1")
    await turn(conn, cfg, 8, "A fresh angle please?")
    assert "Finish Aurora" not in post.call_args.kwargs["json"]["input"]
    assert ORIGINAL not in post.call_args.kwargs["json"]["input"]


@pytest.mark.parametrize(
    "mode,text,n",
    [
        ("local", "Anything else?", 0),
        ("smart", "Walked the dog for 45 minutes.", 0),
        ("smart", "Another frustrating day preparing reports.", 1),
        ("ai_first", "Walked the dog for 45 minutes.", 1),
        ("ai_first", "Thanks!", 0),
        ("ai_first", "/week", 0),
        ("ai_first", "Be candid about my choices", 1),
        ("ai_first", "Could the opposite be true?", 1),
        ("ai_first", "/coach leadership Tell me more", 0),
        ("ai_first", "/ask workday with confidential project", 0),
    ],
)
async def test_routing(conn, post, mode, text, n):
    cfg = config(ai_processing_mode=mode)
    if mode == "ai_first" and n:
        from test_semantic import decision, mock, observation

        post.return_value = mock(
            decision(
                observation(
                    text,
                    category="Health and energy",
                    sport="walk",
                    domains=["fitness"],
                )
            )
            if text.startswith("Walked")
            else decision(intent="advice", advisers=["strategy"])
        )
    msg = await turn(conn, cfg, 1, text)
    assert post.await_count == n
    if n:
        if mode == "ai_first":
            assert (
                "Logged" in msg or "Local review only" in msg
            ) and "pending" not in msg
        else:
            assert ORIGINAL in msg
        with db.transaction(conn, cfg) as c:
            assert not c.execute("SELECT * FROM interpretation_queue").fetchall()


async def test_persistent_preferences(conn, post):
    cfg = config(ai_processing_mode="legacy", coaching=True)
    await turn(conn, cfg, 1, "/ai local")
    await turn(conn, cfg, 2, "/mode chief")
    await turn(conn, cfg, 3, "/coach leadership Can you help?")
    await turn(conn, cfg, 4, "Unusual note")
    await ai.interpret(conn, cfg)
    assert not post.called
    assert "CHIEF" in await turn(conn, cfg, 5, "/ai first")
    await turn(conn, cfg, 6, "Where am I losing focus?")
    assert "Unusual note" not in post.call_args.kwargs["json"]["input"]
    assert "chief" in post.call_args.kwargs["json"]["input"]


@pytest.mark.parametrize(
    "bad",
    [
        {"references": ["activity999"]},
        {"reply": "You've saved 42 hours"},
        {"action": "delete"},
        {"references": []},
        {"reply": "You usually struggle"},
    ],
)
async def test_reject_ungrounded(conn, post, bad):
    cfg = config()
    post.return_value = response(**bad)
    assert "fallback" in await turn(conn, cfg, 1, "What am I avoiding?")
    with db.transaction(conn, cfg) as c:
        u = c.execute("SELECT * FROM ai_usage").fetchone()
        assert u["provider_completed"] and not u["validated"] and not u["result"]
        assert ai.spending(c)["today"] == u["estimated_usd"] == Decimal(".0002")
        assert "invalid_output" in intelligence.explain(c)
        assert "delivered AI 0" in intelligence.report(c, cfg, NOW)


@pytest.mark.parametrize(
    "error",
    [httpx.ReadTimeout("private"), httpx.ConnectError("private"), TimeoutError()],
)
async def test_fallback(conn, post, error):
    cfg = config(daily_budget=".05")
    post.side_effect = error
    msg = await turn(conn, cfg, 1, "Any alternatives?")
    assert "fallback" in msg and "private" not in msg
    assert "budget" in await turn(conn, cfg, 2, "Another possibility?")
    assert post.await_count == 1
    assert "budget" in await turn(conn, cfg, 3, "/why")


async def test_metrics_delivery_and_reconciliation(conn, post):
    cfg = config(daily_budget=".051")
    await turn(conn, cfg, 1, "Any alternatives?", False)
    with db.transaction(conn, cfg) as c:
        assert "delivered AI 0" in intelligence.report(c, cfg, NOW)
        assert ai.spending(c)["today"] == Decimal(".0002")
    bot = SimpleNamespace(cfg=cfg, call=AsyncMock(return_value={"message_id": 888}))
    await worker.deliver(conn, bot)
    await turn(conn, cfg, 2, "What are the costs?")
    assert post.await_count == 2
    for i, p in enumerate(("week", "month", "today"), 3):
        text = await turn(conn, cfg, i, "/intelligence " + p)
        assert "delivered AI 2" in text and "cached 20" in text and "0.0004" in text
    assert post.await_count == 2


async def test_cache_and_transaction(conn, post):
    cfg = config()

    async def ok(*args, **kwargs):
        assert conn.info.transaction_status.name == "IDLE"
        return response()

    post.side_effect = ok
    for _ in range(2):
        result = await ai.request(
            conn,
            cfg,
            "chat:9",
            text="Anything?",
            coach="coach",
            contract=reasoning.Answer,
        )
        assert result["reply"] == ORIGINAL
    assert post.await_count == 1


async def test_work_boundary(conn, post):
    cfg = config(workday_enabled=True)
    await turn(conn, cfg, 1, "/workday 45 minutes reporting SecretCodename")
    assert "work_private" in await turn(conn, cfg, 2, "/why")
    assert not post.called
    await turn(conn, cfg, 3, "/ask Should I delegate more?")
    assert "SecretCodename" not in post.call_args.kwargs["json"]["input"]
    assert "aggregates" not in post.call_args.kwargs["json"]["input"]
    cfg.workday_ai_enabled = True
    await turn(conn, cfg, 4, "How much time on reporting for SecretCodename?")
    data = json.loads(post.call_args.kwargs["json"]["input"])
    assert "SecretCodename" not in str(data) and set(data["evidence"]) == {
        "question",
        "aggregates",
    }


async def test_briefing_privacy(conn, post):
    cfg = config(
        briefing_ai_enabled=True,
        morning=NOW.astimezone(config().zone).strftime("%H:%M"),
        evening="off",
        weekly="off",
    )
    with db.transaction(conn, cfg) as c:
        activities.handle(c, "/people HiddenPerson", NOW, cfg, 8)
        activities.handle(c, "/log Spent 30 minutes drawing", NOW, cfg, 9)
        c.execute(
            """INSERT INTO activities(user_id,source_type,source_ref,title,day,topic,status,kind,category)
            VALUES(aurora_uid(),'email','a','HiddenMail',%s,'x','CONFIRMED','activity','Other'),
                  (aurora_uid(),'calendar','b','HiddenPlan',%s,'x','CONFIRMED','activity','Other')""",
            (DAY, DAY),
        )
        jobs.tick(c, cfg, NOW)
        c.execute("UPDATE outbox SET body='HiddenMail digest'")
    bot = SimpleNamespace(cfg=cfg, call=AsyncMock(return_value={"message_id": 1}))
    assert await worker.deliver(conn, bot)
    assert "Hidden" not in post.call_args.kwargs["json"]["input"]
    assert ORIGINAL in bot.call.call_args.kwargs["text"]


def test_interview(conn):
    cfg = config()
    with db.transaction(conn, cfg) as c:

        def say(n, msg):
            return activities.handle(c, msg, NOW + timedelta(days=n // 4), cfg, n)

        say(1, "/goals Use time well")
        assert "responsibilities" in say(2, "/onboard")
        say(3, "/onboard pause")
        assert "paused" in say(4, "/onboard status")
        assert "responsibilities" in say(5, "/onboard resume")
        assert "career" in say(6, "/onboard skip")
        assert "Save" in say(7, "Write a book")
        assert len(memory.facts(c, DAY)) == 1
        say(8, "/onboard resume")
        say(9, "Write a book")
        assert "Confirmed" in say(10, "yes")
        assert "Write a book" in say(11, "/ambitions")
        say(12, "/remember 2 Start a studio")
        assert "Start a studio" in say(13, "/profile")
        say(14, "/forget 2")
        say(15, "yes")
        assert "studio" not in say(16, "/profile")


def test_patterns_and_experiments(conn):
    cfg = config()
    with db.transaction(conn, cfg) as c:

        def say(n, msg):
            return activities.handle(c, msg, NOW, cfg, n)

        say(1, "/goals Complete Aurora")
        say(2, "/log Yesterday spent an hour reporting")
        say(3, "/log Another hour reporting")
        text = say(4, "/insights month")
        assert "handover" in text and "Goal #1" in text
        say(5, "/insights dismiss 1")
        assert "handover" not in say(6, "/insights")
        assert "Started" in say(
            7, "/experiments start delegate | friction | one hour | less prep"
        )
        assert "active" in say(8, "/experiments")
        say(9, "/experiments close 1 40 minutes | worth repeating")
        assert "closed" in say(10, "/experiments")


def test_work_correction(conn):
    cfg = config(workday_enabled=True)
    with db.transaction(conn, cfg) as c:
        activities.handle(
            c, "/workday yesterday 3 hours of meetings, 45 minutes admin", NOW, cfg, 1
        )
        activities.handle(
            c,
            "/workday correct yesterday 40 minutes of meetings were useful",
            NOW,
            cfg,
            2,
        )
        r = c.execute(
            "SELECT minutes,useful_minutes FROM activities WHERE work_format='Meeting'"
        ).fetchone()
        assert r == {"minutes": 180, "useful_minutes": 40}


@pytest.mark.parametrize("route,text,criterion", CASES)
async def test_synthetic_cases(conn, post, route, text, criterion):
    import re

    from app import semantic

    # Local aliases and the restricted professional fixture exercise Smart.
    # Eligible conversations exercise structured interpretation followed by prose.
    first = route == "chat" and not semantic.restricted(text)
    cfg = config(
        workday_enabled=True,
        ai_processing_mode="ai_first" if first or route == "control" else "smart",
    )
    if first:
        from test_semantic import decision, mock

        post.side_effect = [
            mock(decision(intent="chat")),
            mock({"reply": ORIGINAL, "references": ["question"]}),
        ]
    body = await turn(conn, cfg, 1, ("/ask " if route == "ask" else "") + text)
    with db.transaction(conn, cfg) as c:
        actual = c.execute("SELECT route FROM reply_metrics WHERE ref='1'").fetchone()[
            "route"
        ]
    assert actual == route
    if route in ("ask", "chat"):
        assert post.await_count == 1 + int(first) and ORIGINAL in body
        # Inspect the generated text separately from any deterministic time receipt.
        with db.transaction(conn, cfg) as c:
            result = c.execute(
                "SELECT result FROM ai_usage WHERE role IN ('chat','ask')"
            ).fetchone()["result"]
        report = assess(result["reply"], criterion, result["references"])
        if text.startswith("I worry"):
            assert "minute" not in body
        if text.startswith("Another hour"):
            assert "hour" in body or "60" in body
        assert all(
            report[k]
            for k in ("privacy", "brevity", "original wording", "no numerical claims")
        )
    else:
        assert not post.called and re.search(criterion, body, re.IGNORECASE)


async def test_unconfirmed_delivery(conn, post):
    cfg = config()
    await turn(conn, cfg, 1, "Consider another approach?", False)
    bot = SimpleNamespace(cfg=cfg, call=AsyncMock(side_effect=TimeoutError))
    await worker.deliver(conn, bot)
    with db.transaction(conn, cfg) as c:
        assert "delivered AI 0" in intelligence.report(c, cfg, NOW)
        assert (
            "exchange0"
            not in reasoning.packet(c, cfg, NOW, "other", "chat", 2)["evidence"]
        )


def test_expiry(conn):
    cfg = config()
    with db.transaction(conn, cfg) as c:
        activities.handle(c, "/priorities Near-term focus", NOW, cfg, 1)
        activities.handle(c, "/share 1", NOW, cfg, 2)
        assert (
            "fact1"
            not in reasoning.packet(c, cfg, NOW + timedelta(days=8), "focus", "ask", 3)[
                "evidence"
            ]
        )


async def test_duplicate_reservation(conn, post):
    cfg = config()
    ai.reserve_call(conn, cfg, "chat:4", "chat", "fixture", cfg.request_reserve)
    with pytest.raises(ai.Deferred, match="duplicate"):
        await ai.request(conn, cfg, "chat:4", text="Hi")
    assert not post.called


async def test_note_inference(conn, post):
    post.return_value = response(interpretation="reflection", category="Strategic work")
    cfg = config()
    await turn(
        conn, cfg, 1, "Thinking back to the product launch and feeling unsure about it"
    )
    with db.transaction(conn, cfg) as c:
        r = c.execute("SELECT kind,category,status,minutes FROM activities").fetchone()
        assert r == {
            "kind": "reflection",
            "category": "Strategic work",
            "status": "INFERRED",
            "minutes": None,
        }
        assert not c.execute("SELECT 1 FROM interpretation_queue").fetchone()


async def test_voice_off(conn, post):
    bot = telegram.Bot(
        config(voice_enabled=False, telegram_bot_token="fixture"), AsyncMock()
    )
    assert await bot.voice(conn, 1, "voice") is None
    assert not post.called and not bot.client.post.called


async def test_aggregate_does_not_recur(conn, post):
    cfg = config(workday_enabled=True, workday_ai_enabled=True)
    await turn(conn, cfg, 1, "/workday 45 minutes of reporting")
    assert "aggregates" in post.call_args.kwargs["json"]["input"]
    await turn(conn, cfg, 2, "/ask Would delegation help?")
    assert "aggregates" in post.call_args.kwargs["json"]["input"]
    cfg.workday_ai_enabled = False
    await turn(conn, cfg, 3, "What evidence exists?")
    assert "exchange0" not in post.call_args.kwargs["json"]["input"]
    assert "aggregates" not in post.call_args.kwargs["json"]["input"]


async def test_live_eval_declined(conn, post, monkeypatch):
    from app import intelligence_live_eval

    # No real credential can be requested when the quote exceeds the cap.
    seq = iter(["0.001", "", "2", "10"])
    monkeypatch.setattr("builtins.input", lambda _: next(seq))
    monkeypatch.setattr(
        intelligence_live_eval,
        "getpass",
        lambda _: pytest.fail("must not request a key"),
    )
    await intelligence_live_eval.run()
    assert not post.called


@pytest.mark.parametrize(
    "text,minutes",
    [
        ("I am thinking about strategy", None),
        ("Tomorrow at 9 am", None),
        ("another hour of reporting", 60),
        ("30m walk", 30),
        ("an hour", 60),
    ],
)
def test_duration_boundaries(text, minutes):
    from app.parsing import duration

    assert duration(text) == minutes


async def test_delayed_answer_after_withdrawal(conn, post):
    cfg = config()
    await turn(conn, cfg, 1, "/priorities PrivateAfterReview")
    await turn(conn, cfg, 2, "/share 1")
    await turn(conn, cfg, 3, "What should I avoid?", deliver=False)
    with db.transaction(conn, cfg) as c:
        activities.handle(c, "/private 1", NOW, cfg, 4)
    bot = SimpleNamespace(cfg=cfg, call=AsyncMock())
    assert await worker.deliver(conn, bot)
    assert not bot.call.called
    with db.transaction(conn, cfg) as c:
        assert not c.execute(
            "SELECT delivered FROM reply_metrics WHERE ref='3'"
        ).fetchone()["delivered"]


def choice(trial="simplify", reference="summary"):
    return httpx.Response(
        200,
        request=httpx.Request("POST", "https://example.invalid"),
        json={
            "output": [
                {
                    "content": [
                        {
                            "type": "output_text",
                            "text": json.dumps(
                                {
                                    "trial": trial,
                                    **(
                                        {
                                            "hypothesis": "Repeated effort may hide rework.",
                                            "comparison": "Compare preparation time before and after removing duplication.",
                                        }
                                        if trial != "requests"
                                        else {}
                                    ),
                                    "reference": reference,
                                    "confidence": "medium",
                                }
                            ),
                        }
                    ]
                }
            ],
            "usage": {"input_tokens": 120, "output_tokens": 40},
        },
    )


async def test_context_and_cost_controls(conn, post):
    cfg = config(ai_processing_mode="smart")
    await turn(
        conn, cfg, 1, "Spent another two hours working on Aurora. Really enjoyed it."
    )
    assert post.await_count == 0
    await turn(conn, cfg, 2, "I'm torn between quality and speed")
    assert post.await_count == 1
    await turn(conn, cfg, 3, "But what about the downside?")
    assert "exchange0" in post.await_args.kwargs["json"]["input"]
    assert "Routing" in await turn(conn, cfg, 4, "/aiusage")
    assert post.await_count == 2


async def test_assessment_expiry(conn, post):
    cfg = config(opportunity_ai_enabled=True)
    for i in (1, 2):
        await turn(conn, cfg, i, "/log 45 minutes reporting")
    post.return_value = choice()
    assert "Repeated effort may hide rework" in await turn(conn, cfg, 3, "/assess")
    assert "Suggested experiment" in await turn(conn, cfg, 4, "/assess")
    assert post.await_count == 1
    assert "reporting" not in post.await_args.kwargs["json"]["input"]
    with db.transaction(conn, cfg) as c:
        assert (
            c.execute("SELECT reason FROM reply_metrics WHERE ref='4'").fetchone()[
                "reason"
            ]
            == "cache"
        )
    await turn(conn, cfg, 5, "/log 90 minutes reporting")
    post.return_value = choice("automate", "fictional")
    assert "Local suggestion" in await turn(conn, cfg, 6, "/assess")
    assert post.await_count == 2
    await turn(conn, cfg, 7, "/dismiss reporting")
    await turn(conn, cfg, 8, "/assess")
    assert post.await_count == 2


async def test_mail_counts_consent(conn, post):
    from app import email_sync
    from app.passive_demo import PERSONAL, Index, message

    cfg = config(
        mailopoly_enabled=True,
        mailopoly_allowed_accounts=PERSONAL[0],
        mailopoly_search_verified=True,
        mailopoly_api_key="offline",
    )
    await email_sync.sync(
        conn,
        cfg,
        NOW,
        fixture=Index(
            [
                message(
                    PERSONAL[0],
                    1,
                    "Please reply about hiddenmango",
                    date=NOW.isoformat(),
                )
            ]
        ),
    )
    await turn(conn, cfg, 1, "/emailinsight")
    await turn(conn, cfg, 2, "/email E1")
    await turn(conn, cfg, 3, "Why was that marked important?")
    assert not post.await_count
    cfg = cfg.model_copy(update={"email_ai_enabled": True})
    post.return_value = choice("requests")
    assert "Suggested experiment" in await turn(conn, cfg, 4, "/emailinsight")
    assert post.await_count == 1
    body = post.await_args.kwargs["json"]["input"]
    assert "hiddenmango" not in body and PERSONAL[0] not in body and "requests" in body
    await turn(conn, cfg, 5, "/ai local")
    await turn(conn, cfg, 6, "/emailinsight")
    assert post.await_count == 1
