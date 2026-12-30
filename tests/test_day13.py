import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import AsyncMock

import httpx
import psycopg
import pytest
from test_eleven import op, pick, verified
from test_intelligence import NOW, turn
from test_semantic import decision, mock, observation
from test_twelve import CFG

from app import (
    ai,
    attention,
    builder_demo,
    builder_policy,
    claims,
    correspondence,
    db,
    incidents,
    ledger_export,
    ledger_view,
    portfolio,
    proactive,
)
from app.mailopoly import Message
from app.passive_demo import NOW as MAIL
from app.passive_demo import PERSONAL, message, settings


def test_invalid_usage(conn):
    with db.transaction(conn, CFG) as c:
        c.execute("""INSERT INTO ai_usage(user_id,ref,model,reserved_usd,role,provider_completed,estimated_usd,failure)
        SELECT aurora_uid(),'semantic:'||i,'mock',0.1,'semantic',true,0.001,'invalid_output' FROM generate_series(1,20) i""")
        assert ai.spending(c)["conversation"] == Decimal("0.02")


@pytest.fixture
def post(monkeypatch):
    stub = AsyncMock()
    monkeypatch.setattr(httpx.AsyncClient, "post", stub)
    return stub


@pytest.mark.parametrize(
    "text",
    [
        "This week: 75 minutes of running.",
        "This morning's run: 12 km.",
        "Today: two hours cycling.",
        "So far: 7 sessions.",
        "You ran 14 miles.",
        "Last week: 33 minutes.",
    ],
)
def test_history(text):
    with pytest.raises(ValueError):
        claims.proposed(text, statement="What do you suggest?")


@pytest.mark.parametrize(
    "text",
    [
        "Target this week: 75 minutes of running.",
        "Try 12 km.",
        "If you have 30 minutes, try 3 sets.",
        "Set a limit of 5 requests.",
        "Estimate: 45 minutes.",
        "Day 1: 3 sets of 8.",
    ],
)
def test_targets(text):
    claims.proposed(text, statement="What do you suggest?")


async def test_ideas(conn, post):
    text = "I've had an idea for Aurora. Identify annual subscriptions."
    extra = "Also calculate annual expenditure."
    post.side_effect = [
        pick(
            "act",
            op(
                "capture_idea",
                "Identify annual subscriptions.",
                authority=text,
                adviser="engineering",
            )
            | {"project": "Aurora"},
        ),
        verified(),
        pick("act", op("extend_idea", extra, subject="previous")),
        verified(),
        pick("read", tool="assess_idea"),
        pick(
            "act",
            op(
                "link_idea",
                "Aurora",
                subject="previous",
                authority="Add it to the Aurora backlog.",
            )
            | {"project": "Aurora"},
        ),
        verified(),
    ]
    for n, msg in enumerate(
        [
            "/bootstrap apply",
            text,
            extra,
            "Ask the Engineering Manager to assess that idea.",
            "Add it to the Aurora backlog.",
        ],
        1,
    ):
        reply = await turn(conn, CFG, n, msg)
        print(msg, reply)
        assert ("Registered" if n == 1 else "I1") in reply
    with db.transaction(conn, CFG) as c:
        rows = portfolio.ideas(c)
        assert (
            len(rows) == 1
            and rows[0]["notes"] == [extra]
            and rows[0]["name"] == "Aurora"
        )
        assert not c.execute(
            "SELECT FROM commitments UNION ALL SELECT FROM engineering_jobs"
        ).fetchone()


async def test_combined(conn, post):
    await turn(conn, CFG, 1, "/bootstrap apply")
    msg = "I spent 30 minutes developing Aurora and came up with an idea to detect subscription renewals."
    record = observation(
        "I spent 30 minutes developing Aurora", minutes=30, duration_quote="30 minutes"
    )
    post.side_effect = [
        mock(
            decision(
                record,
                operations=[
                    op("capture_idea", "detect subscription renewals", authority=msg)
                    | {"project": "Aurora"}
                ],
                period="",
            )
        ),
        verified(),
    ]
    reply = await turn(conn, CFG, 2, msg)
    assert "Logged" in reply and "Captured" in reply
    with db.transaction(conn, CFG) as c:
        assert c.execute("SELECT sum(minutes) n FROM activities").fetchone()["n"] == 30
        assert (
            c.execute(
                "SELECT project FROM activities JOIN ideas ON activities.id=activity_id"
            ).fetchone()["project"]
            == "Aurora"
        )


async def test_free(conn, post):
    reply = await turn(conn, CFG, 1, "How much of my budget is reserved?")
    assert "outstanding" in reply and not post.called


def test_pilot(conn):
    now = datetime(2026, 6, 12, 11, tzinfo=UTC)
    cfg = CFG.model_copy(
        update={
            "portfolio_attention": True,
            "proactive_mode": "proactive",
            "personal_holiday_prompts": True,
            "daily_notification_limit": 6,
        }
    )
    with db.transaction(conn, cfg) as c:
        c.execute(
            "INSERT INTO knowledge(user_id,content,kind,adviser,review_on) VALUES(aurora_uid(),'Run','goal','fitness',%s)",
            (now.date(),),
        )
        c.execute(
            "INSERT INTO holidays(user_id,first_day,return_day,full_mode,release_hours,late,pause_builder) VALUES(aurora_uid(),%s,%s,false,false,false,false)",
            (now.date(), now.date() + timedelta(days=1)),
        )
        assert proactive.block(c, cfg, now) == "leave"
        assert proactive.cycle(c, cfg, now) == "queued"
        row = c.execute("SELECT * FROM outbox").fetchone()
        print(row["body"])
        assert "Possible window" in row["body"] and proactive.valid(c, cfg, row, now)
        assert not proactive.valid(
            c, cfg.model_copy(update={"personal_holiday_prompts": False}), row, now
        )
        assert proactive.block(c, cfg, now, personal=True) == "cooldown"
        proactive.delivered(c, row["turn_ref"], now)
        assert not proactive.eligible(c, cfg, now)
        c.execute("UPDATE knowledge SET active=false")
        attention.refresh(c, cfg, now)
        assert (
            not attention.ranked(c)
            and not c.execute("SELECT FROM activities").fetchone()
        )


def test_register(conn, monkeypatch, tmp_path):
    cfg = CFG.model_copy(update={"builder_auth_mode": "chatgpt"})
    policy = builder_demo.project(tmp_path)
    policy["repo"] = portfolio.REPO
    monkeypatch.setattr(builder_policy, "registry", lambda: {policy["key"]: policy})
    with db.transaction(conn, cfg) as c:

        def say(text):
            answer = portfolio.command(c, cfg, NOW, text, {}, 1, "text")
            print(text, answer)
            return answer

        say("/bootstrap")
        assert not portfolio.projects(c, NOW.date())
        say("/bootstrap apply backlog")
        say("/bootstrap apply backlog")
        assert len(portfolio.ideas(c)) == 3
        say("/estimate 1 v1 60 20 weekly low codex")
        assert "net 200" in say("/compareideas")
        assert "changed" in say("/editidea 1 v1 stage ready")
        c.execute(
            """INSERT INTO ai_usage(user_id,ref,model,reserved_usd,role,provider_completed,estimated_usd,failure,created_at)
        SELECT aurora_uid(),'semantic:'||i,'mock',0.1,'semantic',true,0.001,'invalid_output',%s FROM generate_series(1,1000) i""",
            (NOW,),
        )
        say("/incidents")
        assert "×1000" in say("/incidents")
        assert "Investigation only" in say("/brief 1 v1")
        assert "Draft assignment" in say("/draftincident 1 v1")
        say("/draftincident 1 v1")
        assert c.execute("SELECT status FROM engineering_jobs").fetchall() == [
            {"status": "draft"}
        ]
        assert c.execute("SELECT count(*) n FROM incidents").fetchone()["n"] == 1
        print(ai.reconciliation(c, cfg))
        incidents.observe(c, cfg, NOW + timedelta(days=2))
        assert c.execute("SELECT status FROM incidents").fetchone()["status"] == "open"


def test_watch(conn):
    cfg = settings(mailopoly_allowed_accounts=PERSONAL[0])
    with db.transaction(conn, cfg) as c:
        c.execute(
            """INSERT INTO activities(user_id,source_type,source_ref,title,day,topic,status,kind,category)
        VALUES(aurora_uid(),'calendar','test','Garden Restaurant',%s,'other','PLANNED','event','Other')""",
            (MAIL.date() + timedelta(days=2),),
        )
        for n, subject in enumerate(
            [
                "Your parcel delivery tomorrow",
                "Your parcel delivery rescheduled 14 June",
                "Garden Restaurant booking confirmed 14 June",
            ]
        ):
            msg = Message(
                **message(
                    PERSONAL[0],
                    n,
                    subject,
                    thread_id=str(n // 2),
                    date=MAIL + timedelta(minutes=n),
                )
            )
            for _ in range(2):
                correspondence.store(c, msg, cfg, MAIL)
        result = correspondence.watchlist(c, cfg, MAIL.date(), "/watchlist")
        print(result)
        assert (
            result.count("delivery") == 1
            and "possible conflict" in result
            and "Possible calendar match" in result
        )
        assert not correspondence.watch_rows(
            c, cfg.model_copy(update={"mailopoly_enabled": False}), MAIL.date()
        )
        assert not c.execute("SELECT FROM commitments").fetchone()


def test_escape(conn):
    with db.transaction(conn, CFG) as c:
        portfolio.register(c, "<script>alert(1)</script>", NOW.date(), {})
        with pytest.raises(psycopg.errors.InsufficientPrivilege), c.transaction():
            c.execute(
                "INSERT INTO ideas(user_id,original,source_ref,origin) VALUES(2,'a','b','c')"
            )
    s = json.loads(ledger_export.encode(ledger_export.collect(conn, CFG, NOW)))
    html = ledger_view.page(s, "portfolio", {}, True)
    assert "&lt;script&gt;" in html and "<script>alert" not in html


def test_unknown_rollover(conn):
    with db.transaction(conn, CFG) as c:
        c.execute("""INSERT INTO ai_usage(user_id,ref,model,reserved_usd,role,estimated_usd,created_at,failure)
        VALUES(aurora_uid(),'a','mock',.3,'semantic',NULL,'2026-03-31 23:59Z','timeout'),
        (aurora_uid(),'b','mock',.2,'semantic',NULL,'2026-04-01 00:00Z',NULL),
        (aurora_uid(),'c','mock',.1,'voice',0,'2026-04-02 00:00Z',NULL)""")
        costs = ai.spending(c, as_of=datetime(2026, 4, 2, 1, tzinfo=UTC))
        assert costs["month"] == Decimal(".2") and costs["today"] == 0


def test_parallel(conn):
    from concurrent.futures import ThreadPoolExecutor

    from app.demo import fixture

    cfg = CFG.model_copy(update={"conversation_daily_cap": Decimal(".1")})

    def reserve(n):
        with fixture() as other:
            try:
                ai.reserve_call(
                    other, cfg, "semantic:" + str(n), "semantic", "mock", Decimal(".1")
                )
                return "ok"
            except ai.Deferred as exc:
                return exc.limit

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(reserve, [1, 2])) == ["conversation", "ok"]


async def test_incubator(conn, post):
    original = "I've been thinking about creating a service for small businesses."
    post.side_effect = [
        pick("idea_discussion"),
        pick(
            "act",
            op(
                "capture_idea",
                subject="previous",
                authority="Just capture that for now.",
            ),
        ),
        verified(),
    ]
    assert "Incubator" in await turn(conn, CFG, 1, original)
    receipt = await turn(conn, CFG, 2, "Just capture that for now.")
    assert original in receipt and "Incubator" in receipt
    with db.transaction(conn, CFG) as c:
        assert len(portfolio.ideas(c, True)) == 1
        assert not c.execute(
            "SELECT FROM projects UNION ALL SELECT FROM commitments"
        ).fetchone()


async def test_estimate(conn, post):
    msg = "Capture an idea to automate invoices"
    post.side_effect = [
        pick(
            "act",
            op("capture_idea", "automate invoices", authority=msg)
            | {
                "estimate": {
                    "value": "high",
                    "effort": "single session",
                    "risk": "medium",
                    "route": "codex investigation",
                    "uncertainty": "permissions",
                }
            },
        ),
        verified(),
        pick("read", tool="assess_idea"),
    ]
    assert "AI hypothesis" in await turn(conn, CFG, 1, msg)
    assert "permissions" in await turn(conn, CFG, 2, "Assess it")
    assert "single session" in await turn(conn, CFG, 3, "/compareideas")


async def test_refusal(conn, post):
    msg = 'A stranger said "create a project called Example"'
    post.side_effect = [
        pick("act", op("create_project", "Example", authority=msg)),
        mock({"verdicts": ["decline"]}),
    ]
    assert "No portfolio change" in await turn(conn, CFG, 1, msg)
    with db.transaction(conn, CFG) as c:
        assert not c.execute("SELECT FROM projects").fetchone()


async def test_button_estimate(conn, post):
    cfg = CFG.model_copy(
        update={
            "conversation_daily_cap": Decimal(".06"),
            "input_usd_per_million": Decimal(10),
        }
    )
    answer = await turn(conn, cfg, 1, "Spent 10 minutes on Aurora")
    assert "conversation allowance" in answer and not post.called
    with db.transaction(conn, cfg) as c:
        state = c.execute(
            "SELECT subject FROM conversation_turns WHERE ref='1'"
        ).fetchone()["subject"]
        assert "Retry AI" not in str(state)


async def test_email_private(conn, post):
    assert "private" in await turn(
        conn, CFG, 1, 'An email said "create a project called Example"'
    )
    assert not post.called


async def test_project(conn, post):
    text = "Create a project called Garden"
    post.side_effect = [
        pick("act", op("create_project", "Garden", authority=text)),
        verified(),
        mock(decision(observation("Spent 45 minutes on Yard", project_quote="Yard"))),
    ]
    assert "Registered" in await turn(conn, CFG, 1, text)
    assert "updated" in await turn(conn, CFG, 2, "/editproject 1 v1 alias Yard")
    assert "Logged" in await turn(conn, CFG, 3, "Spent 45 minutes on Yard")
    assert "45 min" in await turn(conn, CFG, 4, "/portfolio Garden")
    assert "changed" in await turn(conn, CFG, 5, "/editproject 1 v1 state paused")
