"""Telegram ingress and PostgreSQL with a synthetic Responses transport."""

from datetime import timedelta
from unittest.mock import AsyncMock

import httpx
import pytest
import test_intelligence
from test_semantic import (
    DAY,
    NOW,
    SOFT,
    TEXT,
    config,
    decision,
    mock,
    observation,
    turn,
)

from app import (
    activities,
    ai,
    board,
    buttons,
    db,
    ledger_export,
    menus,
    quantity,
    review,
    semantic,
    specialists,
)


@pytest.fixture
def post(monkeypatch):
    client = AsyncMock()
    monkeypatch.setattr(httpx.AsyncClient, "post", client)
    return client


@pytest.mark.parametrize(
    "phrase,n",
    [
        ("145 minutes", 145),
        ("1 hour 45 minutes", 105),
        ("1h 45m", 105),
        ("An hour and three quarters", 105),
        ("An hour and a half", 90),
        ("One and a half hours", 90),
        ("1.5 hours", 90),
        ("1.25 hours", 75),
        ("Half an hour", 30),
        ("Three quarters of an hour", 45),
        ("A couple of hours", 120),
        ("A full hour", 60),
    ],
)
def test_complete(phrase, n):
    assert quantity.EXPRESSION.fullmatch(phrase)
    assert quantity.quantity(phrase) == n


@pytest.mark.parametrize(
    "text,quote,n",
    [
        ("145 minutes", "45 minutes", 45),
        ("1 hour 45 minutes", "45 minutes", 45),
        ("1.5 hours", "5 hours", 300),
        ("1h 45m", "1h", 60),
        ("Between 30 and 45 minutes", "45 minutes", 45),
        ("Just under an hour", "an hour", 60),
    ],
)
def test_partial(text, quote, n):
    with pytest.raises(ValueError):
        semantic.records(
            semantic.Decision.model_validate(
                decision(observation(text, duration_quote=quote, minutes=n))
            ),
            text,
            NOW,
            config(),
        )


async def test_atomic(conn, post):
    cfg = config()
    a = "Spent 45 minutes running"
    b = "30 minutes gardening"
    text = a + " and " + b
    post.return_value = mock(decision(observation(a)))
    await turn(conn, cfg, 1, text)
    with db.transaction(conn, cfg) as c:
        assert semantic.pending(c, 1)["message"] == text and not activities.history(
            c, DAY, cfg
        )
    post.return_value = mock(
        decision(
            observation(a), observation(b, duration_quote="30 minutes", minutes=30)
        )
    )
    await turn(conn, cfg, 2, "/interpret 1 retry")
    with db.transaction(conn, cfg) as c:
        rows = activities.history(c, DAY, cfg)
        assert (
            len(rows) == 2 and review.account(rows, DAY, DAY, cfg.zone)["effort"] == 75
        )


@pytest.mark.parametrize(
    "intent,total",
    [("finish", 30), ("cancel_timer", 0), ("finish_ago", 20), ("finish_after", 10)],
)
async def test_timer(conn, post, monkeypatch, intent, total):
    cfg = config()
    start = "Starting my run now."
    post.return_value = mock(
        decision(
            observation(
                start,
                minutes=None,
                duration_quote=None,
                basis="unknown",
                sport="run",
                completion="ongoing",
                domains=["fitness"],
                category="Health and energy",
            ),
            intent="start",
        )
    )
    await turn(conn, cfg, 1, start)
    with db.transaction(conn, cfg) as c:
        assert not specialists.samples(c, "exercise", DAY)
        assert activities.history(c, DAY, cfg)[0].participation == "run"
    monkeypatch.setattr(test_intelligence, "NOW", NOW + timedelta(minutes=30))
    post.return_value = mock(
        decision(
            intent=intent,
            timer_quote="ten minutes"
            if "_" in intent and intent != "cancel_timer"
            else None,
        )
    )
    await turn(
        conn,
        cfg,
        2,
        {
            "finish": "Finished.",
            "finish_after": "Stopped after ten minutes",
            "finish_ago": "Finished ten minutes ago",
            "cancel_timer": "Cancel that timer.",
        }[intent],
    )
    with db.transaction(conn, cfg) as c:
        rows = activities.history(c, DAY, cfg)
        assert review.account(rows, DAY, DAY, cfg.zone)["effort"] == total
        assert len(specialists.samples(c, "exercise", DAY)) == bool(total)
        if total:
            assert rows[0].id == 1 and rows[0].participation == "run"
            assert board.create(c, cfg, DAY, True)["reports"]
    assert post.await_count == 2


@pytest.mark.parametrize(
    "choice", ["NONE", "UNKNOWN", "STANDARDISE", "ELIMINATE", "AUTOMATE"]
)
async def test_choice(conn, post, choice):
    cfg = config()
    text = "Spent 45 minutes reviewing whether this report was unnecessary."
    post.return_value = mock(
        decision(
            observation(
                text,
                opportunity=choice,
                automation=False,
                topic="reporting",
                category="Administration",
            )
        )
    )
    await turn(conn, cfg, 1, text)
    await turn(conn, cfg, 2, "/ai local")
    with db.transaction(conn, cfg) as c:
        proposals = review.opportunities(activities.history(c, DAY, cfg), DAY, cfg)
        assert [p["action"] for p in proposals] == (
            [choice] if choice in ("STANDARDISE", "ELIMINATE") else []
        )
    assert all(
        p["action"] != "AUTOMATE"
        for p in ledger_export.collect(conn, cfg, NOW)["options"]
    )
    assert post.await_count == 1


async def test_mixed(conn, post):
    cfg = config()
    text = "Spent two hours developing Aurora and really enjoyed learning Python."
    post.return_value = mock(
        decision(
            observation(
                text,
                duration_quote="two hours",
                minutes=120,
                enjoyment=True,
                domains=["learning", "engineering"],
            )
        )
    )
    await turn(conn, cfg, 1, text)
    with db.transaction(conn, cfg) as c:
        rows = activities.history(c, DAY, cfg)
        assert (
            rows[0].minutes == 120
            and specialists.samples(c, "learning", DAY)[0].enjoyed
        )
        assert review.opportunities(rows, DAY, cfg)[0]["action"] == "PROTECT"


async def test_change(conn, post):
    cfg = config()
    post.return_value = mock(
        decision(
            observation(sport="run", domains=["fitness"], category="Health and energy")
        )
    )
    await turn(conn, cfg, 1, TEXT)
    change = "I was running tests."
    post.return_value = mock(
        decision(
            observation(change, minutes=None, basis="unknown", duration_quote=None),
            intent="correct",
            subject="previous",
            edit=["sport", "domains", "category"],
        )
    )
    await turn(conn, cfg, 2, change)
    await turn(conn, cfg, 3, "yes")
    with db.transaction(conn, cfg) as c:
        row = activities.history(c, DAY, cfg)[0]
        assert (row.participation, row.category, row.minutes, row.domains) == (
            "none",
            SOFT,
            45,
            ["engineering"],
        )
    await turn(conn, cfg, 4, "/undo")
    with db.transaction(conn, cfg) as c:
        row = activities.history(c, DAY, cfg)[0]
        assert (row.participation, row.domains, row.mapping_source) == (
            "run",
            ["fitness"],
            "ai",
        )


async def test_release_hold(conn, post):
    cfg = config()
    approvals = iter([True, False])
    with pytest.raises(ai.Deferred):
        await ai.request(
            conn,
            cfg,
            "semantic:1",
            text="synthetic",
            authorise=lambda c: next(approvals),
        )
    with db.transaction(conn, cfg) as c:
        assert not post.called and ai.spending(c)["today"] == 0
        assert not c.execute("SELECT 1 FROM ai_usage").fetchone()


async def test_private_menu(conn, post):
    cfg = config()
    await turn(conn, cfg, 1, "Just completed my Runna session.")
    with db.transaction(conn, cfg) as c:
        pending = semantic.pending(c, 1)
        assert "retry" not in str(pending["subject"]["ui"])

        def press(row, choice):
            ui = row["subject"]["ui"]
            return {
                "message_id": row["sent_ids"][-1],
                "callback": f"au:{ui['nonce']}:{ui['actions'].index('pending 1 ' + choice)}",
            }

        state = {}
        payload = press(pending, "workout")
        menus.callback(c, payload, NOW, cfg, 2, state)
        assert menus.callback(c, payload, NOW, cfg, 2, {}) is None
        buttons.build(state)
        from app import memory

        memory.record(c, 2, NOW, "", "", state)
        row = c.execute(
            "UPDATE conversation_turns SET sent_ids=ARRAY[102] WHERE ref='2' RETURNING *"
        ).fetchone()
        menus.callback(c, press(row, "sport run"), NOW, cfg, 3, {})
        assert not semantic.pending(c, 1) and not post.called
        assert specialists.samples(c, "exercise", DAY) and not specialists.samples(
            c, "exercise", DAY, external=True
        )


@pytest.mark.parametrize("projects", ["", "A", "A,B"])
def test_schema(projects):
    cfg = config(categories="Only", projects=projects)
    schema = semantic.contract(*semantic.options(cfg)).model_json_schema()
    for item in [schema, *schema["$defs"].values()]:
        assert item["additionalProperties"] is False and set(item["required"]) == set(
            item["properties"]
        )


async def test_callback_retry_once(conn, post):
    from types import SimpleNamespace

    from app import telegram, worker

    cfg = config()
    post.side_effect = [httpx.ReadTimeout("fixture"), mock(decision(observation()))]
    await turn(conn, cfg, 1, TEXT)
    with db.transaction(conn, cfg) as c:
        ui = semantic.pending(c, 1)["subject"]["ui"]
        cb = {
            "id": "retry",
            "message": {"message_id": 101, "chat": {"type": "private", "id": 1001}},
            "from": {"id": 1001},
            "data": f"au:{ui['nonce']}:{ui['actions'].index('pending 1 retry')}",
        }
        telegram.ingest(
            c, [{"update_id": i, "callback_query": cb} for i in [2, 2, 3]], cfg
        )
    bot = SimpleNamespace(cfg=cfg, call=AsyncMock())
    for _ in range(3):
        assert await worker.process(conn, bot)
    assert not await worker.process(conn, bot)
    with db.transaction(conn, cfg) as c:
        assert not semantic.pending(c, 1)
        assert len(activities.history(c, DAY, cfg)) == 1
        assert post.await_count == 2


async def test_included_and_context(conn, post):
    cfg = config()
    a = "Spent two hours working on the report"
    b = "including a 20-minute call"
    post.return_value = mock(
        decision(
            observation(a, minutes=120, duration_quote="two hours", topic="reporting"),
            observation(
                b,
                minutes=20,
                duration_quote="20-minute",
                topic="meeting",
                relation="inside",
            ),
        )
    )
    await turn(conn, cfg, 1, a + " " + b)
    with db.transaction(conn, cfg) as c:
        rows = activities.history(c, DAY, cfg)
        assert (
            len(rows) == 2 and review.account(rows, DAY, DAY, cfg.zone)["effort"] == 120
        )
    text = TEXT + " My target was an hour."
    post.return_value = mock(
        decision(observation(), context=[{"role": "target", "quote": "an hour"}])
    )
    await turn(conn, cfg, 2, text)
    with db.transaction(conn, cfg) as c:
        assert (
            review.account(activities.history(c, DAY, cfg), DAY, DAY, cfg.zone)[
                "effort"
            ]
            == 165
        )


async def test_veto(conn, post):
    cfg = config()
    text = "Spent another hour doing the report. It's repetitive, but I don't want it automated."
    post.return_value = mock(
        decision(
            observation(
                text,
                minutes=60,
                duration_quote="another hour",
                topic="reporting",
                automation=False,
                frustration=True,
                opportunity="INVESTIGATE",
            )
        )
    )
    await turn(conn, cfg, 1, text)
    with db.transaction(conn, cfg) as c:
        rows = activities.history(c, DAY, cfg)
        assert rows[0].automation is False and rows[0].frustration
        assert review.opportunities(rows, DAY, cfg)[0]["action"] == "INVESTIGATE"
