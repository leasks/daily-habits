"""Synthetic conversations · real Telegram ingestion, PostgreSQL and mocked HTTP."""

from datetime import timedelta
from unittest.mock import AsyncMock

import httpx
import pytest
from test_eleven import op, pick, verified
from test_intelligence import DAY, NOW, turn
from test_semantic import decision, mock, observation
from test_twelve import CFG, response

from app import attention, db, incidents, menus, owner_controls, portfolio, quantity

REWORK = "Spent 45 minutes reworking the same script. Frustrating."


@pytest.fixture
def post(monkeypatch):
    fake = AsyncMock()
    monkeypatch.setattr(httpx.AsyncClient, "post", fake)
    return fake


async def say(conn, n, text, cfg=CFG):
    answer = await turn(conn, cfg, n, text)
    print("Owner", text, "\nAurora", answer)
    return answer


def seed(c):
    c.execute(
        """INSERT INTO activities(user_id,source_type,source_ref,title,day,start_at,topic,status,kind,category)
    VALUES(aurora_uid(),'text','old','Testing',%s,%s,'development','CONFIRMED','running','Software development')""",
        (DAY - timedelta(days=2), NOW - timedelta(days=2)),
    )
    c.execute(
        """INSERT INTO knowledge(user_id,id,kind,content,adviser) VALUES(aurora_uid(),8,'goal','Start an upper body strength routine','fitness')"""
    )


async def test_timer_and_goal(conn, post):
    with db.transaction(conn, CFG) as c:
        seed(c)
    await say(conn, 1, "/goals")
    text = "Ok I've started the upper body strength exercises so that goal is achieved"
    post.side_effect = [
        pick("act", op("achieve_goal", subject="previous", authority=text)),
        verified(),
    ]
    assert "achieved" in await say(conn, 2, text)
    assert "strength" in await say(conn, 3, "/achievements")
    assert "Testing" in await say(conn, 4, "What's running?")
    assert "unchanged" in await say(conn, 5, "/stop")
    assert "Discard" in await say(conn, 6, "/canceltimer")
    with db.transaction(conn, CFG) as c:
        assert c.execute(
            "SELECT kind,minutes,cancelled FROM activities"
        ).fetchall() == [{"kind": "running", "minutes": None, "cancelled": False}]
        ui = c.execute(
            "SELECT subject FROM conversation_turns WHERE ref='6'"
        ).fetchone()["subject"]["ui"]
        payload = {"callback": f"au:{ui['nonce']}:0", "message_id": 106}
        assert "Cancelled" in menus.callback(c, payload, NOW, CFG, 7, {})
        assert menus.callback(c, payload, NOW, CFG, 8, {}) is None
        assert c.execute("SELECT cancelled,minutes FROM activities").fetchone() == {
            "cancelled": True,
            "minutes": None,
        }
        print("DB · one cancelled timer, no workout or elapsed effort")
    assert post.await_count == 2


async def test_id(conn, post):
    with db.transaction(conn, CFG) as c:
        seed(c)
    text = "I've completed goal 8"
    post.side_effect = [
        pick("act", op("achieve_goal", "8", authority=text)),
        verified(),
    ]
    assert "achieved" in await say(conn, 1, text)
    assert "already" in await say(conn, 2, "/completegoal 8")
    assert "reopened" in await say(conn, 3, "/reopengoal 8")
    assert "achieved" in await say(conn, 4, "/complete goal 8")
    with db.transaction(conn, CFG) as c:
        assert len(owner_controls.achievements(c, DAY)) == 2
        assert c.execute("SELECT active,goal_outcome FROM knowledge").fetchone() == {
            "active": False,
            "goal_outcome": "achieved",
        }


@pytest.mark.parametrize(
    "text,n",
    [
        ("ten more minutes", 10),
        ("10 more minutes", 10),
        ("another 10 minutes", 10),
        ("a further fifteen minutes", 15),
        ("another quarter of an hour", 15),
        ("about ten more minutes", 10),
        ("an additional half an hour", 30),
        ("ten minutes more", 10),
        ("another hour and a half", 90),
    ],
)
def test_amount(text, n):
    assert [quantity.quantity(m[0]) for m in quantity.EXPRESSION.finditer(text)] == [n]


async def test_duration(conn, post):
    text = "Log ten more minutes working on Aurora developments."
    post.return_value = mock(
        decision(
            observation(
                text, minutes=10, project="Aurora", duration_quote="ten more minutes"
            )
        )
    )
    assert "10 minutes" in await say(conn, 1, text)
    with db.transaction(conn, CFG) as c:
        assert c.execute("SELECT project,minutes FROM activities").fetchall() == [
            {"project": "Aurora", "minutes": 10}
        ]
        assert not c.execute(
            "SELECT 1 FROM conversation_turns WHERE subject ? 'unresolved'"
        ).fetchone()
        print("DB · exactly 10 minutes, no pending entry")


async def test_friction(conn, post):
    text = "Had to spend 30 minutes on a work item. Frustrating as it wasn't something that could be resolved and seems to be a data error rather than something that needed my vacation to be interrupted"
    post.return_value = mock(
        decision(
            observation(
                text,
                category=None,
                minutes=30,
                duration_quote="30 minutes",
                domains=["work"],
                topic="administration",
                frustration=True,
                opportunity="INVESTIGATE",
                signals=["leave interrupted", "suspected data issue", "unresolved"],
            )
        )
    )
    result = await say(conn, 1, text)
    assert "category" in result and "vacation" not in result
    assert "flagged" in await say(conn, 2, "Career and Leadership.")
    assert "suspected data issue" in await say(conn, 3, "/friction")
    with db.transaction(conn, CFG) as c:
        assert c.execute(
            "SELECT minutes,frustration,category,opportunity,ai_excluded FROM activities"
        ).fetchall() == [
            {
                "minutes": 30,
                "frustration": True,
                "category": "Career and leadership",
                "opportunity": "INVESTIGATE",
                "ai_excluded": True,
            }
        ]
        assert not c.execute(
            "SELECT 1 FROM engineering_jobs UNION ALL SELECT 1 FROM commitments"
        ).fetchone()
        print("DB · 30 minutes, unresolved interruption, no automatic action")
    assert post.await_count == 1


@pytest.mark.parametrize("enabled", [False, True])
async def test_productivity(conn, post, enabled):
    cfg = CFG.model_copy(update={"productivity_context": enabled})
    text = "Have I been productive today? Anything I should be looking to automate or delegate?"
    post.side_effect = [
        mock(decision(observation(REWORK, frustration=True))),
        pick(
            "consult",
            tool="productivity",
            period="today",
            advisers=["strategy", "engineering"],
        ),
        response("Check the outcome before trying a small delegation experiment."),
    ]
    await say(conn, 1, REWORK, cfg)
    reply = await say(conn, 2, text, cfg)
    assert "45 recorded minutes" in reply and "frustration" in reply
    assert ("delegation experiment" if enabled else "PRODUCTIVITY_CONTEXT") in reply
    assert post.await_count == 2 + int(enabled)


async def test_clear(conn, post):
    await say(conn, 1, "/bootstrap apply")
    await say(conn, 2, "/editproject 1 v1 blocker Review")
    text = "The Aurora deployment blocker is resolved."
    post.side_effect = [
        pick("act", op("clear_blocker", authority=text) | {"project": "Aurora"}),
        verified(),
    ]
    assert "updated" in await say(conn, 3, text)
    with db.transaction(conn, CFG) as c:
        assert c.execute("SELECT blocker FROM projects").fetchone()["blocker"] is None
        portfolio.edit_project(c, 1, 3, "blocker", "New", {})
        attention.refresh(c, CFG.model_copy(update={"portfolio_attention": True}), NOW)
        assert any(r["source"] == "project:1" for r in attention.ranked(c, True))


def test_holds(conn):
    with db.transaction(conn, CFG) as c:
        portfolio.register(c, "Aurora", DAY, {}, bootstrap=True)
        c.execute(
            """INSERT INTO ai_usage(user_id,ref,model,reserved_usd,role,created_at) SELECT aurora_uid(),'x'||i,'model',0.1,'semantic',%s-interval '2 hours' FROM generate_series(1,6)i""",
            (NOW,),
        )
        incidents.observe(c, CFG, NOW)
        incidents.observe(c, CFG, NOW + timedelta(days=2))
        assert c.execute("SELECT status FROM incidents").fetchone()["status"] == "open"
        c.execute("UPDATE ai_usage SET estimated_usd=0.002,provider_completed=true")
        incidents.observe(c, CFG, NOW + timedelta(days=2))
        assert (
            c.execute("SELECT status FROM incidents").fetchone()["status"]
            == "recovering"
        )


@pytest.mark.parametrize(
    "choice", ["Allow once", "Allow for this revision", "Keep local", "Cancel"]
)
async def test_permission(conn, post, choice):
    from test_patch131 import ADVICE, QUESTION, RECOMMEND

    await say(conn, 1, "/idea Detect subscription renewals", ADVICE)
    ask = pick("read", tool="assess_idea", advisers=["engineering"])
    recommendation = mock({"answer": RECOMMEND, "records": [], "question": ""})
    post.side_effect = [ask, recommendation, ask, recommendation]
    assert "Allow once" in await say(conn, 2, QUESTION, ADVICE)
    result = await say(conn, 3, choice, ADVICE)
    assert (RECOMMEND in result) == choice.startswith("Allow")
    assert post.await_count == 1 + int(choice.startswith("Allow"))
    if choice.startswith("Allow"):
        assert (RECOMMEND in await say(conn, 4, QUESTION, ADVICE)) == (
            choice == "Allow for this revision"
        )


def test_budget(conn):
    from app import ai

    with db.transaction(conn, CFG) as c:
        portfolio.register(c, "Aurora", DAY, {}, bootstrap=True)
        c.execute(
            """INSERT INTO reply_metrics(user_id,ref,route,reason,stamp)
        SELECT aurora_uid(),'b'||i,'semantic','budget',%s FROM generate_series(1,6)i""",
            (NOW,),
        )
        incidents.observe(c, CFG, NOW)

        def status(cfg=CFG):
            incidents.observe(c, cfg, NOW + timedelta(hours=28))
            return c.execute("SELECT status FROM incidents").fetchone()["status"]

        assert status() == "open"
        for role in ("adviser", "semantic"):
            c.execute(
                """INSERT INTO ai_usage(user_id,ref,model,reserved_usd,role,created_at,validated,estimated_usd,provider_completed)
            SELECT aurora_uid(),%s::text||i,%s,0.01,%s,%s+i*interval '15 minutes',true,0.001,true FROM generate_series(1,6)i""",
                (role, ai.model_for(CFG, role), role, NOW + timedelta(hours=25)),
            )
            assert status() == ("recovering" if role == "semantic" else "open")
        assert status(CFG.model_copy(update={"daily_budget": 0})) == "open"


@pytest.mark.parametrize("arg", ["35 minutes", "20 minutes ago", ""])
async def test_finish(conn, post, arg):
    with db.transaction(conn, CFG) as c:
        seed(c)
        c.execute(
            "UPDATE activities SET start_at=%s,day=%s", (NOW - timedelta(hours=1), DAY)
        )
    assert "Finished" in await say(conn, 1, ("/stop " + arg).strip())
    with db.transaction(conn, CFG) as c:
        row = c.execute("SELECT minutes,kind FROM activities").fetchone()
        assert (
            row["kind"] == "activity"
            and row["minutes"] == {"35 minutes": 35, "20 minutes ago": 40, "": 60}[arg]
        )
    assert not post.await_count


async def test_amount_confirmation(conn, post):
    text = "Log ten more minutes on Aurora"
    post.return_value = mock(
        decision(
            observation(
                text, minutes=10, duration_quote="ten minutes", project="Aurora"
            )
        )
    )
    assert "another 10 minutes" in await say(conn, 1, text)
    with db.transaction(conn, CFG) as c:
        assert not c.execute("SELECT id FROM activities").fetchone()
        ui = c.execute(
            "SELECT subject FROM conversation_turns WHERE ref='1'"
        ).fetchone()["subject"]["ui"]
        payload = {"callback": f"au:{ui['nonce']}:0", "message_id": 101}
        assert "Logged" in menus.callback(c, payload, NOW, CFG, 2, {})
        assert menus.callback(c, payload, NOW, CFG, 3, {}) is None
        assert c.execute("SELECT project,minutes FROM activities").fetchall() == [
            {"project": "Aurora", "minutes": 10}
        ]


async def test_permission_callback(conn, post):
    from types import SimpleNamespace

    from test_patch131 import ADVICE, QUESTION, RECOMMEND

    from app import telegram, worker

    await say(conn, 1, "/idea Detect subscription renewals", ADVICE)
    post.side_effect = [
        pick("read", tool="assess_idea", advisers=["engineering"]),
        mock({"answer": RECOMMEND, "records": [], "question": ""}),
    ]
    await say(conn, 2, QUESTION, ADVICE)
    with db.transaction(conn, ADVICE) as c:
        ui = c.execute(
            "SELECT subject FROM conversation_turns WHERE ref='2'"
        ).fetchone()["subject"]["ui"]
        cb = {
            "id": "accept",
            "message": {"message_id": 102, "chat": {"type": "private", "id": 1001}},
            "from": {"id": 1001},
            "data": f"au:{ui['nonce']}:{ui['actions'].index('ideapermit once')}",
        }
        telegram.ingest(
            c, [{"update_id": n, "callback_query": cb} for n in [3, 3, 4]], ADVICE
        )
    bot = SimpleNamespace(cfg=ADVICE, call=AsyncMock())
    for _ in range(3):
        assert await worker.process(conn, bot)
    assert not await worker.process(conn, bot)
    with db.transaction(conn, ADVICE) as c:
        assert (
            RECOMMEND
            in c.execute("SELECT body FROM outbox WHERE turn_ref='3'").fetchone()[
                "body"
            ]
        )
    assert post.await_count == 2


async def test_collision(conn, post):
    with db.transaction(conn, CFG) as c:
        seed(c)
        c.execute("UPDATE knowledge SET id=1")
    assert "Which record" in await say(conn, 1, "/complete 1")
    with db.transaction(conn, CFG) as c:
        ui = c.execute(
            "SELECT subject FROM conversation_turns WHERE ref='1'"
        ).fetchone()["subject"]["ui"]
        c.execute("UPDATE knowledge SET revision=revision+1")
        assert "changed" in menus.callback(
            c, {"callback": f"au:{ui['nonce']}:0", "message_id": 101}, NOW, CFG, 2, {}
        )
        assert c.execute("SELECT active FROM knowledge").fetchone()["active"]


async def test_routine(conn, post):
    text = "I've started a new training routine."
    post.return_value = mock(
        decision(
            observation(
                text,
                minutes=None,
                duration_quote=None,
                basis="unknown",
                completion="ongoing",
            ),
            intent="start",
            timing_requested=False,
        )
    )
    assert "Nothing changed" in await say(conn, 1, text)
    with db.transaction(conn, CFG) as c:
        assert not c.execute("SELECT id FROM activities").fetchone()


async def test_opportunity_conversion(conn, post):
    post.return_value = mock(
        decision(observation(REWORK, frustration=True, signals=["rework"]))
    )
    await say(conn, 1, REWORK)
    assert "Captured" in await say(conn, 2, "/frictionidea 1")
    assert "Already processed" in await say(conn, 3, "/frictionidea 1")
    with db.transaction(conn, CFG) as c:
        assert c.execute("SELECT activity_id FROM ideas").fetchall() == [
            {"activity_id": 1}
        ]
        assert c.execute("SELECT sum(minutes) n FROM activities").fetchone()["n"] == 45


async def test_named(conn, post):
    with db.transaction(conn, CFG) as c:
        seed(c)
    text = "I've achieved my upper body strength goal."
    post.side_effect = [
        pick("act", op("achieve_goal", "upper body strength", authority=text)),
        verified(),
    ]
    assert "achieved" in await say(conn, 1, text)
    with db.transaction(conn, CFG) as c:
        assert (
            c.execute("SELECT goal_outcome FROM knowledge").fetchone()["goal_outcome"]
            == "achieved"
        )


@pytest.mark.parametrize("failure", ["empty", "provider", "unsupported"])
async def test_local_review(conn, post, failure):
    cfg = CFG.model_copy(update={"productivity_context": True})
    roles = ["fitness"] if failure == "unsupported" else ["strategy"]
    replies = [
        pick("consult", tool="productivity", period="today", advisers=roles),
        httpx.ReadTimeout("synthetic"),
    ]
    if failure != "empty":
        replies.insert(0, mock(decision(observation(REWORK))))
    post.side_effect = replies
    if failure != "empty":
        await say(conn, 1, REWORK, cfg)
    result = await say(conn, 2, "Have I been productive today?", cfg)
    assert "recorded minutes" in result
    if failure == "empty":
        assert "Insufficient" in result
    if failure == "unsupported":
        assert "Strategy adviser" in result and "PRODUCTIVITY_CONTEXT" not in result
    assert post.await_count == {"empty": 1, "provider": 3, "unsupported": 2}[failure]
