"""Supplemental acceptance for the pinned archive. Run only via scripts/disposable.sh."""

from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from test_dispatch import CFG, capture, choose
from test_dispatch import provider as provider  # noqa: PLC0414
from test_intelligence import DAY, NOW, turn
from test_patch151 import insert
from test_semantic import mock

from app import activities, checkin, cli, db, portfolio, telegram, worker


def scheduled_settings():
    return CFG.model_copy(
        update={
            "workday_days": "0,1,2,3,4,5,6",
            "morning": "off",
            "evening": "off",
            "weekly": "off",
            "workday_prompt": "off",
            "cos_proactive_ai_enabled": True,
            "cos_proactive_aggregates": True,
            "cos_proactive_ai_times": NOW.astimezone(CFG.zone).strftime("%H:%M"),
            "proactive_daily_cap": Decimal("0.10"),
            "daily_notification_limit": 8,
            "proactive_mode": "proactive",
            "portfolio_attention": True,
            "project_interruptions": True,
        }
    )


@pytest.mark.parametrize(
    "key,reply",
    [("ideas", "yes"), ("interruptions", "yes"), ("interruptions", "button")],
)
async def test_delivery_and_followup(conn, provider, key, reply):
    cfg = scheduled_settings()
    with db.transaction(conn, cfg) as c:
        if key == "ideas":
            portfolio.register(c, "Orchid", DAY, {})
            for i in (1, 2):
                portfolio.capture(c, i, "text", f"Redacted topic {i}", {}, 1)
        else:
            for i in (1, 2):
                insert(c, i, title=f"Redacted topic {i}")
                activities.remember(c, f":friction.{i}", "leave interrupted")
    provider.return_value = mock(
        {
            "references": [key],
            "decision": "ASK_QUESTION",
            "message": "Would you like to take a closer look?",
            "justification": "A review could connect related evidence.",
            "action": {"tool": "idea_permissions", "argument": "ideas"}
            if key == "ideas"
            else {"tool": "friction", "argument": "7"},
        }
    )
    await checkin.assess(conn, cfg, NOW)
    bot = SimpleNamespace(cfg=cfg, call=AsyncMock(return_value={"message_id": 99}))
    assert await worker.deliver(conn, bot)
    assert "Redacted topic" not in provider.await_args.kwargs["json"]["input"]
    if reply == "yes":
        msg = await turn(conn, cfg, 7, "Yes.")
    else:
        with db.transaction(conn, cfg) as c:
            s = c.execute("SELECT subject FROM conversation_turns").fetchone()[
                "subject"
            ]
            callback = {
                "id": "test",
                "message": {"message_id": 99, "chat": {"id": 1001, "type": "private"}},
                "from": {"id": 1001},
                "data": f"au:{s['ui']['nonce']}:2",
            }
            telegram.ingest(c, [{"update_id": 7, "callback_query": callback}], cfg)
        assert await worker.process(conn, bot)
        with db.transaction(conn, cfg) as c:
            msg = c.execute("SELECT body FROM outbox WHERE turn_ref='7'").fetchone()[
                "body"
            ]
    assert (
        "Engineering review" if key == "ideas" else "Friction and possible"
    ) in msg, msg
    assert provider.await_count == 1
    with db.transaction(conn, cfg) as c:
        assert not c.execute("SELECT 1 FROM engineering_jobs").fetchall()
        assert not c.execute("SELECT 1 FROM daily_plans").fetchall()


def test_optional_failure(conn, monkeypatch):
    from app import email_sync

    cfg = scheduled_settings().model_copy(
        update={"mailopoly_enabled": True, "mailopoly_scheduled": True}
    )
    sync = AsyncMock(return_value=None)
    fail = AsyncMock(side_effect=TimeoutError())
    monkeypatch.setattr(email_sync, "sync", sync)
    monkeypatch.setattr(checkin, "assess", fail)
    assert cli.scheduled(conn, cfg, NOW)
    sync.assert_awaited_once()
    fail.assert_awaited_once()


async def test_draft_direct_reply(conn, provider):
    with db.transaction(conn, CFG) as c:
        portfolio.register(c, "Orchid", DAY, {})
    provider.return_value = choose(capture("simpler choices", None))
    await turn(conn, CFG, 1, "Idea for simpler choices")
    await turn(conn, CFG, 2, "/version")
    provider.return_value = choose(
        {"command": "revise_idea", "choice": "incubator", "ordinal": 0, "quote": ""}
    )
    with db.transaction(conn, CFG) as c:
        msg = {
            "message_id": 3,
            "reply_to_message": {"message_id": 101},
            "chat": {"type": "private", "id": 1001},
            "from": {"id": 1001},
            "text": "Actually put it in the Incubator.",
            "date": int(NOW.timestamp()),
        }
        telegram.ingest(c, [{"update_id": 3, "message": msg}], CFG)
    bot = SimpleNamespace(cfg=CFG, call=AsyncMock(return_value={"message_id": 103}))
    assert await worker.process(conn, bot)
    assert await worker.deliver(conn, bot)
    await turn(conn, CFG, 4, "Go ahead.")
    with db.transaction(conn, CFG) as c:
        assert c.execute("SELECT original,project_id FROM ideas").fetchall() == [
            {"original": "simpler choices", "project_id": None}
        ]


def test_no_duplicate_after_reminder(conn):
    from app import jobs
    from app.parsing import Activity

    cfg = scheduled_settings()
    with db.transaction(conn, cfg) as c:
        activities.insert(
            c,
            Activity(
                kind="commitment",
                day=DAY,
                title="Check my workshop list",
                source_ref="pilot",
            ),
            cfg,
        )
        c.execute("UPDATE commitments SET due=%s", (DAY,))
        assert len(checkin.observations(c, cfg, DAY)) == 1
        c.execute("UPDATE activities SET reminder_at=%s", (NOW,))
        assert not checkin.observations(c, cfg, DAY)
        jobs.reminders(c, cfg, NOW, DAY)
        assert c.execute(
            "SELECT 1 FROM scheduled_job_runs WHERE job LIKE 'remind-%'"
        ).fetchone()
        assert not checkin.observations(c, cfg, DAY)


async def test_private_cancels_pending_widening(conn, provider):
    from test_day16 import press

    from app import memory, profile

    with db.transaction(conn, CFG) as c:
        memory.store(c, "profile.fitness.equipment", "Home weights", DAY)
        c.execute("UPDATE knowledge SET adviser='fitness'")
    provider.return_value = choose(
        {
            "command": "profile_access",
            "adviser": "fitness",
            "field": "equipment",
            "choice": "also",
            "value": "board",
        }
    )
    await turn(conn, CFG, 1, "Share my equipment with the Board")
    with db.transaction(conn, CFG) as c:
        assert c.execute(
            "SELECT subject ? 'ui' ready FROM conversation_turns WHERE ref='1'"
        ).fetchone()["ready"]
    await turn(conn, CFG, 2, "/private 1")
    with db.transaction(conn, CFG) as c:
        ready = c.execute(
            "SELECT subject ? 'ui' ready FROM conversation_turns WHERE ref='1'"
        ).fetchone()["ready"]
    if ready:
        await press(conn, 1)
    with db.transaction(conn, CFG) as c:
        assert not profile.approved(c, DAY, ["fitness"], board=True)
        assert not ready


async def test_pause_and_resume(conn, provider):
    from test_day16 import press
    from test_patch161 import TEXT, log_result

    from app import intelligence, memory

    provider.return_value = log_result(TEXT)
    await turn(conn, CFG, 1, "/privacy pause")
    await turn(conn, CFG, 2, "/new")
    await turn(conn, CFG, 3, TEXT)
    provider.assert_not_awaited()
    with db.transaction(conn, CFG) as c:
        assert memory.pref(c, "ai_pause") and intelligence.mode(c, CFG) == "ai_first"
    await turn(conn, CFG, 4, "/privacy resume")
    assert "Privacy" in await press(conn, 4)
    with db.transaction(conn, CFG) as c:
        assert not memory.pref(c, "ai_pause")
