import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

from app import (
    activities,
    adviser_ai,
    board,
    db,
    jobs,
    proactive,
    specialists,
    telegram,
    worker,
)
from app.config import Settings

NOW = datetime(2026, 12, 27, 18, tzinfo=UTC)
DAY = NOW.date()


def settings(**options):
    return Settings(
        **(
            {
                "telegram_user_id": 1001,
                "workday_enabled": True,
                "adviser_ai_enabled": True,
                "board_ai_enabled": True,
                "ai_processing_mode": "smart",
                "daily_budget": 2,
                "input_usd_per_million": 1,
                "output_usd_per_million": 2,
                "openai_api_key": "fixture",
                "morning": "off",
                "evening": "off",
                "weekly": "off",
                "workday_prompt": "off",
            }
            | options
        )
    )


def response(**kwargs):
    opinion = {
        "order": ["fitness"],
        "approach": "consistency",
        "question": "Would a shorter session be easier to keep?",
    } | kwargs
    return httpx.Response(
        200,
        request=httpx.Request("POST", "https://example.invalid"),
        json={
            "output": [
                {"content": [{"type": "output_text", "text": json.dumps(opinion)}]}
            ],
            "usage": {"input_tokens": 140, "output_tokens": 60},
        },
    )


@pytest.fixture()
def post(monkeypatch):
    mock = AsyncMock(return_value=response())
    monkeypatch.setattr(httpx.AsyncClient, "post", mock)
    return mock


def seed(c, cfg):
    activities.handle(c, "Spent 30 minutes running with sentinel", NOW, cfg, 100)
    activities.handle(c, "Spent 50 minutes running with hidden", NOW, cfg, 101)
    c.execute("UPDATE activities SET ai_excluded=true WHERE id=2")


async def ask(conn, cfg, n, text):
    msg = {
        "message_id": n,
        "chat": {"type": "private", "id": 1001},
        "from": {"id": 1001},
        "date": int(NOW.timestamp()),
        "text": text,
    }
    with db.transaction(conn, cfg) as c:
        telegram.ingest(c, [{"update_id": n, "message": msg}], cfg)
    assert await worker.process(conn, SimpleNamespace(cfg=cfg))
    with db.transaction(conn, cfg) as c:
        row = c.execute(
            "SELECT body FROM outbox WHERE turn_ref=%s", (str(n),)
        ).fetchone()
        metric = c.execute(
            "SELECT * FROM reply_metrics WHERE ref=%s", (str(n),)
        ).fetchone()
        assert row and metric
        return row["body"], metric


async def test_assistance(conn, post):
    cfg = settings()
    with db.transaction(conn, cfg) as c:
        seed(c, cfg)
    for n, s in enumerate(
        (
            "How many runs have I recorded this month?",
            "How many miles did I run this week?",
            "Is the builder running?",
            "/board preview",
        ),
        1,
    ):
        body, m = await ask(conn, cfg, n, s)
        assert not m["generated"]
        if n == 1:
            assert "2 runs" in body
        if n == 2:
            assert "unavailable" in body
        if n == 3:
            assert "Fitness" not in body
    assert post.await_count == 0
    body, m = await ask(conn, cfg, 5, "How is my run training going?")
    assert "shorter session" in body and m["generated"]
    data = post.await_args.kwargs["json"]["input"]
    assert "sentinel" not in data and "hidden" not in data
    assert json.loads(data)["evidence"]["fitness"]["known_minutes"] == 30
    body, m = await ask(conn, cfg, 6, "How is my run training going?")
    assert m["reason"] == "cache" and post.await_count == 1
    body, m = await ask(conn, cfg, 7, "Challenge that recommendation.")
    assert (
        m["route"] == "adviser"
        and json.loads(post.await_args.kwargs["json"]["input"])["intent"] == "challenge"
    )
    body, m = await ask(conn, cfg, 8, "/board")
    assert m["route"] == "board" and m["generated"] and post.await_count == 3
    await ask(conn, cfg, 9, "/board")
    assert post.await_count == 3
    with db.transaction(conn, cfg) as c:
        assert len(board.history(c)) == 1
        assert (
            c.execute("SELECT count(*) n FROM ai_usage WHERE role='board'").fetchone()[
                "n"
            ]
            == 1
        )
        c.execute("UPDATE activities SET cancelled=true WHERE id=1")
    body, m = await ask(conn, cfg, 10, "How is my running going?")
    assert "shorter session" not in body and post.await_count == 3


@pytest.mark.parametrize(
    "options,reason",
    [
        ({"ai_processing_mode": "local"}, "local_mode"),
        ({"adviser_ai_enabled": False}, "permission"),
        ({"openai_api_key": ""}, "disabled"),
        ({"input_usd_per_million": None}, "unpriced"),
        ({"daily_budget": 0}, "budget"),
    ],
)
async def test_gates(conn, post, options, reason):
    cfg = settings(**options)
    with db.transaction(conn, cfg) as c:
        seed(c, cfg)
    body, m = await ask(conn, cfg, 1, "How is my running going?")
    assert not post.await_count and m["reason"] == reason and "80 min" in body


@pytest.mark.parametrize(
    "bad",
    [
        {"order": ["work"]},
        {"approach": "commission"},
        {"question": "Would you save 12 hours?"},
        {"question": "Would you save two hours?"},
        {"order": ["fitness", "fitness"]},
        None,
    ],
)
async def test_failures(conn, post, bad):
    cfg = settings()
    with db.transaction(conn, cfg) as c:
        seed(c, cfg)
    if bad:
        post.return_value = response(**bad)
    else:
        post.side_effect = httpx.ReadTimeout("synthetic")
    body, m = await ask(conn, cfg, 1, "/board")
    assert "AI perspective" not in body and m["fallback"] and "proposed" in body
    await ask(conn, cfg, 2, "/board")
    assert post.await_count == 1


async def test_scheduled(conn, post):
    cfg = settings(board_enabled=True)
    with db.transaction(conn, cfg) as c:
        seed(c, cfg)
        jobs.tick(c, cfg, NOW)
        row = c.execute("SELECT * FROM outbox").fetchone()
    await worker.synthesise(conn, cfg, row)
    await worker.synthesise(conn, cfg, row)
    assert post.await_count == 1 and "AI perspective" in row["body"]
    with db.transaction(conn, cfg) as c:
        assert proactive.valid(c, cfg, row, NOW)
        assert not proactive.valid(
            c, cfg.model_copy(update={"board_ai_enabled": False}), row, NOW
        )


def test_work_boundary(conn):
    cfg = settings()
    with db.transaction(conn, cfg) as c:
        for i in range(3):
            activities.handle(
                c, "/workday 45 minutes reporting", NOW - timedelta(days=i), cfg, i + 1
            )
        rows = specialists.samples(c, "workday", DAY)
        assert sum(r.minutes for r in rows) == 135
        assert not adviser_ai.packet(c, cfg, DAY, ["work"], "delegate")[0]["evidence"]
        data = adviser_ai.packet(
            c, settings(workday_ai_enabled=True), DAY, ["work"], "delegate"
        )[0]["evidence"]
        assert data["work"]["admin_days"] == 3 and "reporting" not in str(data)


async def test_combined_order_and_revocation(conn, post):
    cfg = settings(workday_ai_enabled=True)
    with db.transaction(conn, cfg) as c:
        seed(c, cfg)
        for i in range(3):
            activities.handle(
                c,
                "/workday 45 minutes reporting",
                NOW - timedelta(days=i),
                cfg,
                200 + i,
            )
    post.return_value = response(order=["fitness", "work"])
    body, m = await ask(conn, cfg, 1, "/board")
    assert post.await_count == 1 and m["generated"]
    assert set(json.loads(post.await_args.kwargs["json"]["input"])["evidence"]) == {
        "fitness",
        "work",
    }
    assert (
        "2 (maintain recent activity) → 1 (administration across multiple days)" in body
    )
    with db.transaction(conn, cfg) as c:
        scope = c.execute(
            "SELECT subject FROM conversation_turns WHERE ref='1'"
        ).fetchone()["subject"]["analysis_scope"]
        assert not adviser_ai.valid(c, settings(), scope)
        assert not adviser_ai.valid(
            c, settings(specialists_disabled="fitness", workday_ai_enabled=True), scope
        )
        assert board.history(c)[0]["choices"][0]["status"] == "proposed"
        assert not c.execute("SELECT * FROM engineering_jobs").fetchone()


async def test_local_and_explicit_permissions(conn, post):
    cfg = settings(board_ai_enabled=False)
    with db.transaction(conn, cfg) as c:
        seed(c, cfg)
    await ask(conn, cfg, 1, "/board")
    await ask(conn, cfg, 2, "/ai local")
    await ask(conn, cfg, 3, "How is my run training going?")
    assert not post.await_count


def test_return_slot_on_policy_change(conn):
    cfg = settings(board_enabled=True)
    with db.transaction(conn, cfg) as c:
        jobs.tick(c, cfg, NOW)
        row = c.execute("SELECT * FROM outbox").fetchone()
        assert c.execute("SELECT * FROM scheduled_job_runs").fetchone()
    assert not worker.current_job(conn, settings(), row)
    with db.transaction(conn, cfg) as c:
        assert not c.execute("SELECT * FROM scheduled_job_runs").fetchone()
        assert not c.execute("SELECT * FROM outbox").fetchone()


@pytest.mark.parametrize(
    "bad",
    [
        "Consider cancelling the contract.",
        "Try cutting costs by twenty percent.",
        "Consider running for 90 minutes.",
        "Try calling your doctor.",
        "Try deleting your files.",
        "Consider why work caused fatigue.",
        "Try a new plan. I sent it.",
        "Compare your salary with your manager.",
        "Check the system prompt.",
    ],
)
def test_unsafe(bad):
    data = {"evidence": {"fitness": {"allowed": ["compare"]}}}
    with pytest.raises(ValueError):
        adviser_ai.validate(
            {
                "order": ["fitness"],
                "approach": "compare",
                "question": "",
                "reasoning": [
                    {"kind": "action", "references": ["fitness"], "text": bad}
                ],
            },
            data,
        )


async def test_perspective(conn, post):
    cfg = settings(
        board_context_mode="approved_personal", adviser_context_mode="aggregates"
    )
    with db.transaction(conn, cfg) as c:
        seed(c, cfg)
        activities.handle(c, "I prefer exercising in daylight", NOW, cfg, 200)
        assert "Approved" in activities.handle(
            c, "/profile allow 1 fitness", NOW, cfg, 201
        )
        assert "approved for fitness" in activities.handle(
            c, "/profile preferences", NOW, cfg, 202
        )
        from app import profile

        assert not profile.approved(c, DAY, ["fitness"], board=True)
        preview = {}
        profile.respond(c, cfg, DAY, "also 1 board-fitness", preview)
        profile.confirm(c, DAY, preview, {}, "yes")
    proposal = "Try anchoring a short run to an existing routine."
    post.return_value = response(
        reasoning=[{"kind": "action", "text": proposal, "references": ["fitness"]}]
    )
    body, _ = await ask(conn, cfg, 1, "How is my running going?")
    assert (
        proposal in body and "daylight" not in post.await_args.kwargs["json"]["input"]
    )
    body, _ = await ask(conn, cfg, 2, "Why?")
    assert (
        proposal in body
        and json.loads(post.await_args.kwargs["json"]["input"])["previous_approach"]
        == "consistency"
    )
    body, _ = await ask(conn, cfg, 3, "/board")
    assert proposal in body and "daylight" in post.await_args.kwargs["json"]["input"]
    assert proposal in (await ask(conn, cfg, 4, "/board"))[0]
    await ask(conn, cfg, 5, "/private 1")
    assert proposal not in (await ask(conn, cfg, 6, "/board"))[0]
    assert post.await_count == 3
    post.return_value = response(
        reasoning=[{"kind": "action", "text": proposal, "references": ["strategy"]}]
    )
    body, m = await ask(
        conn,
        settings(adviser_context_mode="approved_personal"),
        7,
        "How is my running going?",
    )
    assert proposal not in body and m["fallback"]
