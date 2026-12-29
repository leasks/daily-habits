"""Day 13.1 · synthetic worker and duplicate Telegram ingestion, no real providers."""

from unittest.mock import AsyncMock

import httpx
import pytest
from test_eleven import op, pick, verified
from test_intelligence import turn
from test_semantic import decision, mock, observation
from test_twelve import CFG

from app import db


@pytest.fixture
def post(monkeypatch):
    stub = AsyncMock()
    monkeypatch.setattr(httpx.AsyncClient, "post", stub)
    return stub


@pytest.mark.parametrize(
    "phrase,label,idea,expected",
    [
        ("I spent 30 minutes on Garden", "Garden", "Aurora", "Garden"),
        ("I spent 30 minutes developing Aurora", "Aurora", "Aurora", "Aurora"),
        ("I ran for 30 minutes", None, "Aurora", None),
        ("I spent 30 minutes on Garden", "Garden", None, "Garden"),
    ],
)
async def test_attribution(conn, post, phrase, label, idea, expected):
    await turn(conn, CFG, 1, "/project Garden")
    await turn(conn, CFG, 2, "/bootstrap apply")
    text = (
        phrase
        + " and had an idea "
        + ("for " + idea + " " if idea else "")
        + "to detect subscription renewals."
    )
    activity = observation(
        phrase, minutes=30, duration_quote="30 minutes", project_quote=label
    )
    if not label:
        activity.update(
            sport="run",
            category="Health and energy",
            domains=["fitness"],
            topic="exercise",
        )
    proposal = op("capture_idea", "detect subscription renewals", authority=text) | {
        "project": idea,
        "originating_activity": bool(label and label == idea),
    }
    post.side_effect = [
        mock(decision(activity, operations=[proposal], period="")),
        verified(),
    ]
    result = await turn(conn, CFG, 3, text)
    with db.transaction(conn, CFG) as c:
        rows = c.execute(
            """SELECT a.project,a.minutes,p.name,i.activity_id FROM activities a CROSS JOIN ideas i LEFT JOIN projects p ON p.id=i.project_id"""
        ).fetchall()
        print(text, result, rows)
        assert rows == [
            {
                "project": expected,
                "minutes": 30,
                "name": idea,
                "activity_id": 1 if expected == idea and idea else None,
            }
        ]
        assert "Logged" in result and "Captured" in result


async def test_conflict(conn, post):
    for n, msg in enumerate(
        [
            "/project Garden",
            "/project Aurora",
            "/idea Water plants",
            "/editidea 1 v1 link Garden",
        ],
        1,
    ):
        await turn(conn, CFG, n, msg)
    msg = "Extend the Aurora idea to include monthly expenditure"
    post.side_effect = [
        pick(
            "act",
            op("extend_idea", "monthly expenditure", subject="previous", authority=msg)
            | {"project": "Aurora"},
        ),
        verified(),
    ]
    result = await turn(conn, CFG, 5, msg)
    with db.transaction(conn, CFG) as c:
        assert c.execute("SELECT notes,revision FROM ideas").fetchone() == {
            "notes": [],
            "revision": 2,
        }
        assert "Nothing changed" in result


ADVICE = CFG.model_copy(
    update={"idea_advice_enabled": True, "adviser_context_mode": "approved_personal"}
)
RECOMMEND = "Start with a read-only prototype using synthetic renewal notices. Test duplicate detection and missing dates before estimating savings."
QUESTION = "Ask the Engineering Manager to assess that idea."


async def approve(conn, cfg=ADVICE):
    for n, msg in enumerate(
        [
            "/bootstrap apply",
            "/idea Detect subscription renewals",
            "/editidea 1 v1 link Aurora",
            "/editidea 1 v2 extend Compare annual totals",
            "/ideashare 1 v3 engineering",
        ],
        1,
    ):
        reply = await turn(conn, cfg, n, msg)
    assert "approved for engineering" in reply, reply


async def test_assessment(conn, post):
    import json

    await approve(conn)
    post.side_effect = [
        pick("read", tool="assess_idea", advisers=["engineering"]),
        mock({"answer": RECOMMEND, "records": [], "question": ""}),
    ]
    reply = await turn(conn, ADVICE, 6, QUESTION)
    assert RECOMMEND in reply and "Engineering Manager" in reply
    body = post.call_args.kwargs["json"]
    packet = json.loads(body["input"])
    assert "Engineering Manager" in body["instructions"] and packet["roles"] == [
        "engineering"
    ]
    assert packet["evidence"] == {
        "engineering": {
            "allowed": [],
            "idea": {
                "original": "Detect subscription renewals",
                "project": "Aurora",
                "additions": ["Compare annual totals"],
            },
        }
    }
    print(QUESTION, reply, packet)
    assert "/keepassessment" in reply
    assert "retained" in await turn(conn, ADVICE, 7, "/keepassessment")
    assert RECOMMEND in await turn(conn, ADVICE, 8, "/assessments 1")
    assert "adviser attempts 1" in await turn(conn, ADVICE, 9, "/why")
    with db.transaction(conn, ADVICE) as c:
        assert c.execute("SELECT revision,assessment FROM ideas").fetchone() == {
            "revision": 3,
            "assessment": None,
        }
        assert not c.execute(
            "SELECT FROM engineering_jobs UNION ALL SELECT FROM commitments"
        ).fetchone()


async def test_withdraw(conn, post):
    await approve(conn)
    await turn(conn, ADVICE, 6, "/idearevoke 1")
    await turn(conn, ADVICE, 7, "/idea 1")
    post.return_value = pick("read", tool="assess_idea", advisers=["engineering"])
    assert "Local review only" in await turn(conn, ADVICE, 8, QUESTION)
    assert post.await_count == 1


async def test_estimate_and_stage(conn, post):
    await turn(conn, CFG, 1, "/idea Develop a prototype")
    text = "I think that would take an hour to implement and save me about 20 minutes a week. It's low risk and should be suitable for Codex."
    terms = {
        "effort": "an hour",
        "recurrence_quote": "a week",
        "risk_quote": "low risk",
        "route_quote": "Codex",
        "benefit": "20 minutes",
        "recurrence": "weekly",
        "risk": "low",
        "route": "codex",
    }
    msg = "Mark that idea as ready for development."
    post.side_effect = [
        pick(
            "act",
            op("estimate_idea", authority=text, subject="previous") | {"terms": terms},
        ),
        verified(),
        pick(
            "act",
            op("stage_idea", authority=msg, subject="previous") | {"stage": "ready"},
        ),
        verified(),
    ]
    result = await turn(conn, CFG, 2, text)
    assert "net 200" in result, result
    print(text, result)
    assert "ready" in await turn(conn, CFG, 3, msg)
    with db.transaction(conn, CFG) as c:
        r = c.execute("SELECT * FROM ideas").fetchone()
        assert (
            r["stage"] == "ready"
            and r["assessment"]["effort"] == 60
            and r["assessment"]["net"] == 200
        )


@pytest.mark.parametrize(
    "kind,quote,field",
    [
        ("project_milestone", "Subscription monitoring", "milestone"),
        ("project_blocker", "Unconfirmed coverage", "blocker"),
        ("project_priority", "3", "priority"),
    ],
)
async def test_project_edit(conn, post, kind, quote, field):
    await turn(conn, CFG, 1, "/bootstrap apply")
    msg = f"Set the Aurora {field} to {quote}"
    post.side_effect = [
        pick("act", op(kind, quote, authority=msg) | {"project": "Aurora"}),
        verified(),
    ]
    assert "updated" in await turn(conn, CFG, 2, msg)
    with db.transaction(conn, CFG) as c:
        assert str(c.execute("SELECT * FROM projects").fetchone()[field]) == quote


@pytest.mark.parametrize("stage", ["inference", "delivery", "project"])
async def test_withdraw_late(conn, post, stage):
    from types import SimpleNamespace

    from app import worker

    await approve(conn)

    def withdraw():
        with db.transaction(conn, ADVICE) as c:
            if stage == "project":
                c.execute("UPDATE projects SET revision=revision+1")
            else:
                c.execute("DELETE FROM user_preferences WHERE key=':idea_grant.1'")

    async def provider(*args, **kw):
        if post.await_count == 1:
            return pick("read", tool="assess_idea", advisers=["engineering"])
        if stage == "inference":
            withdraw()
        return mock({"answer": RECOMMEND, "records": [], "question": ""})

    post.side_effect = provider
    answer = await turn(conn, ADVICE, 6, QUESTION, deliver=False)
    assert post.await_count == 2
    if stage == "inference":
        assert RECOMMEND not in answer
    else:
        assert RECOMMEND in answer
        withdraw()
        bot = SimpleNamespace(cfg=ADVICE, call=AsyncMock())
        assert await worker.deliver(conn, bot)
        bot.call.assert_not_called()
    with db.transaction(conn, ADVICE) as c:
        assert not c.execute("SELECT FROM engineering_jobs").fetchone()


async def test_brief(conn, post):
    await approve(conn)
    post.side_effect = [
        pick("read", tool="idea_brief"),
        mock({"answer": RECOMMEND, "records": [], "question": ""}),
    ]
    answer = await turn(conn, ADVICE, 6, "Prepare a development brief for that.")
    assert RECOMMEND in answer and "Proposed development brief" in answer
    assert "synthetic acceptance tests" in post.call_args.kwargs["json"]["instructions"]
    with db.transaction(conn, ADVICE) as c:
        assert not c.execute("SELECT FROM engineering_jobs").fetchone()


@pytest.mark.parametrize(
    "change", ["project", "idea", "not delivered", "wrong ID", "decline"]
)
async def test_stale_edit(conn, post, change):
    await approve(conn)
    with db.transaction(conn, ADVICE) as c:
        if change == "project":
            c.execute("UPDATE projects SET revision=revision+1")
        elif change == "idea":
            c.execute("UPDATE ideas SET revision=revision+1")
        elif change == "not delivered":
            c.execute("UPDATE conversation_turns SET sent_ids='{}' WHERE ref='5'")
    msg = "Park I2" if change == "wrong ID" else "Park that idea"
    post.side_effect = [
        pick("act", op("park_idea", subject="previous", authority=msg)),
        mock({"verdicts": ["decline"]}) if change == "decline" else verified(),
    ]
    reply = await turn(conn, ADVICE, 6, msg)
    assert "Nothing changed" in reply or "No portfolio change" in reply
    with db.transaction(conn, ADVICE) as c:
        assert c.execute("SELECT stage FROM ideas").fetchone()["stage"] == "captured"


def focus(**kw):
    return {"project": None, "idea": None, "duration": None, "filter": "all"} | kw


async def test_select(conn, post):
    for n, msg in enumerate(["/idea renewal notices", "/idea renewal prices"], 1):
        await turn(conn, CFG, n, msg)
    post.side_effect = [
        pick("read", tool="select_idea", focus=focus(idea="renewal")),
        pick("read", tool="select_idea", subject="second"),
        pick(
            "act",
            op(
                "park_idea",
                subject="previous",
                period="March",
                authority="Park it until March",
            ),
        ),
        verified(),
    ]
    reply = await turn(conn, CFG, 3, "Show my renewal idea")
    assert "Which idea" in reply
    ident = reply.splitlines()[2].split()[0]
    assert ident in await turn(conn, CFG, 4, "The second please")
    assert "parked" in await turn(conn, CFG, 5, "Park it until March")
    with db.transaction(conn, CFG) as c:
        rows = c.execute(
            "SELECT id,review_on FROM ideas WHERE stage='parked'"
        ).fetchall()
        assert (
            len(rows) == 1
            and rows[0]["id"] == int(ident[1:])
            and rows[0]["review_on"].month == 3
        )


def test_comparison(conn):
    from app import portfolio

    with db.transaction(conn, CFG) as c:
        for i in range(30):
            portfolio.capture(c, i, "text", f"Item {i}", {})
        for ident, effort in [(1, 40), (2, 125)]:
            portfolio.save_estimate(
                c, [ident, 1], {}, effort, 20, "weekly", "low", "codex"
            )
        reply = portfolio.compare(c, None, "codex", 60)
        print(reply)
        assert "I1 " in reply and "I2 " not in reply and "1 of 1" in reply
        assert "3 of 30" in portfolio.compare(c)
        portfolio.revise(
            c,
            [1, 2],
            {},
            "extend",
            note="Also compare prices",
            assessment={"reason": "Hypothesis"},
        )
        assert "No eligible" in portfolio.compare(c, None, "codex", 60)
        assert "Owner estimate" in portfolio.detail(c, 1, {})


def test_recovery(conn):
    from datetime import timedelta

    from test_intelligence import NOW

    from app import incidents, portfolio

    with db.transaction(conn, CFG) as c:
        portfolio.register(c, "Aurora", NOW.date(), {}, bootstrap=True)

        def series(role, model, good, start):
            c.execute(
                """INSERT INTO ai_usage(user_id,ref,model,reserved_usd,role,provider_completed,estimated_usd,failure,validated,created_at)
            SELECT aurora_uid(),%s||i,%s,0.1,%s,true,0.001,%s,%s,%s+i*interval '20 min' FROM generate_series(1,5) i""",
                (
                    str(start) + role + model,
                    model,
                    role,
                    None if good else "invalid_output",
                    good,
                    start,
                ),
            )

        series("adviser", "a", False, NOW - timedelta(hours=2))
        incidents.observe(c, CFG, NOW)
        series("semantic", "a", True, NOW + timedelta(hours=25))
        series("adviser", "b", True, NOW + timedelta(hours=25))
        later = NOW + timedelta(hours=28)

        def status(t):
            incidents.observe(c, CFG, t)
            return c.execute("SELECT status FROM incidents").fetchall()

        assert status(later) == [{"status": "open"}]
        series("adviser", "a", True, NOW + timedelta(hours=25))
        assert status(later) == [{"status": "recovering"}]
        assert "Resolution recorded" in incidents.command(
            c, CFG, later, "/resolveincident", "1 v2", {}
        )
        series("adviser", "a", False, later)
        assert status(later + timedelta(hours=2)) == [{"status": "open"}]


def test_budget_monitor(conn):
    from test_intelligence import NOW

    from app import incidents, jobs, portfolio

    cfg = CFG.model_copy(
        update={
            "proactive_mode": "off",
            "engineering_monitoring": True,
            "portfolio_attention": False,
        }
    )
    with db.transaction(conn, cfg) as c:
        portfolio.register(c, "Aurora", NOW.date(), {}, bootstrap=True)
        c.execute(
            """INSERT INTO reply_metrics(user_id,ref,stamp,route,reason) SELECT aurora_uid(),'b'||i,%s,'semantic','budget' FROM generate_series(1,6)i""",
            (NOW,),
        )
        c.execute(
            """INSERT INTO ai_usage(user_id,ref,model,reserved_usd,role,created_at) SELECT aurora_uid(),'x'||i,'model',0.1,'semantic',%s-interval '2 hours' FROM generate_series(1,6)i""",
            (NOW,),
        )
        jobs.tick(c, cfg.model_copy(update={"engineering_monitoring": False}), NOW)
        assert not c.execute("SELECT FROM incidents").fetchone()
        jobs.tick(c, cfg, NOW)
        jobs.tick(c, cfg, NOW)
        rows = c.execute(
            "SELECT symptom,occurrences,revision FROM incidents"
        ).fetchall()
        print(rows)
        assert sorted(
            (r["symptom"], r["occurrences"], r["revision"]) for r in rows
        ) == [("aged_holds", 6, 1), ("budget_blocks", 6, 1)]
        assert not c.execute(
            "SELECT FROM engineering_jobs UNION ALL SELECT FROM proactive_runs"
        ).fetchone()
        print(incidents.command(c, cfg, NOW, "/incidents", "", {}))


@pytest.mark.parametrize(
    "phrase,status",
    [
        ("Already done.", "DISMISSED"),
        ("Later.", "SNOOZED"),
        ("Don't suggest that again this week.", "SNOOZED"),
        ("Remind me tomorrow.", "SNOOZED"),
        ("Stop interrupting me about this project.", "DISMISSED"),
    ],
)
def test_blocker_feedback(conn, phrase, status):
    from datetime import UTC, datetime

    from app import activities, attention, board, portfolio, proactive

    now = datetime(2026, 6, 12, 11, tzinfo=UTC)
    cfg = CFG.model_copy(
        update={
            "portfolio_attention": True,
            "proactive_mode": "proactive",
            "daily_notification_limit": 6,
        }
    )
    with db.transaction(conn, cfg) as c:
        portfolio.register(c, "Garden", now.date(), {})
        portfolio.edit_project(c, 1, 1, "blocker", "Private details", {})
        question = board.portfolio_questions(c, now.date(), set())[0]
        assert "pause" in question and "Private details" not in question
        attention.refresh(c, cfg, now)
        assert not proactive.eligible(c, cfg, now)
        cfg = cfg.model_copy(update={"project_interruptions": True})
        assert proactive.cycle(c, cfg, now) == "queued"
        row = c.execute("SELECT * FROM outbox").fetchone()
        assert "Private details" not in row["body"] and proactive.valid(
            c, cfg, row, now
        )
        assert not proactive.valid(
            c, cfg.model_copy(update={"project_interruptions": False}), row, now
        )
        proactive.delivered(c, row["turn_ref"], now)
        c.execute("UPDATE outbox SET sent_at=%s", (now,))
        c.execute("UPDATE conversation_turns SET sent_ids=ARRAY[77]::bigint[]")
        result = activities.handle(c, phrase, now, cfg, 22)
        print(question, row["body"], phrase, result)
        assert c.execute("SELECT status FROM attention").fetchone()["status"] == status
        assert not c.execute("SELECT FROM activities").fetchone()


@pytest.mark.parametrize(
    "label,configured,idea,allow,expected",
    [
        ("Alpha", None, "Beta", True, "Project Alpha"),
        ("Other", None, "Beta", True, None),
        ("Shared", None, "Beta", True, None),
        (None, "Aurora", "Aurora", True, "Aurora"),
        ("Alpha", None, "Beta", False, "Project Alpha"),
        ("Alpha", "Aurora", "Beta", True, None),
    ],
)
async def test_separate_references(
    conn, post, label, configured, idea, allow, expected
):
    from test_intelligence import DAY

    from app import portfolio

    with db.transaction(conn, CFG) as c:
        for name in ["Project Alpha", "Beta", "Aurora"]:
            portfolio.register(c, name, DAY, {})
        c.execute("UPDATE projects SET aliases=ARRAY['Shared']")
        c.execute(
            "UPDATE projects SET aliases=array_append(aliases,'Alpha') WHERE id=1"
        )
    phrase = "I spent 20 minutes on " + (label or configured)
    msg = (
        phrase
        + " and want to capture an unrelated idea for "
        + idea
        + " to review renewals"
    )
    item = observation(
        phrase,
        minutes=20,
        duration_quote="20 minutes",
        project_quote=label,
        project=configured,
    )
    effect = op("capture_idea", "review renewals", authority=msg) | {
        "project": idea,
        "originating_activity": False,
    }
    post.side_effect = [
        mock(decision(item, operations=[effect], period="")),
        verified() if allow else mock({"verdicts": ["decline"]}),
    ]
    reply = await turn(conn, CFG, 1, msg)
    with db.transaction(conn, CFG) as c:
        assert "Logged" in reply, reply
        assert c.execute("SELECT project,minutes FROM activities").fetchall() == [
            {"project": expected, "minutes": 20}
        ]
        assert c.execute(
            "SELECT p.name,i.activity_id FROM ideas i JOIN projects p ON i.project_id=p.id"
        ).fetchall() == ([{"name": idea, "activity_id": None}] if allow else [])
        if expected:
            assert expected in reply
            assert (
                next(
                    p["minutes"]
                    for p in portfolio.projects(c, DAY)
                    if p["name"] == expected
                )
                == 20
            )
        else:
            assert "unclear" in reply


async def test_bad_quantity(conn, post):
    await turn(conn, CFG, 1, "/idea Check dates")
    msg = "It may take two hours and save me twenty minutes weekly. Low risk for Codex."
    terms = {
        "effort": "one hour",
        "benefit": "twenty minutes",
        "recurrence": "weekly",
        "recurrence_quote": "weekly",
        "risk": "low",
        "risk_quote": "Low risk",
        "route": "codex",
        "route_quote": "Codex",
    }
    post.side_effect = [
        pick(
            "act",
            op("estimate_idea", authority=msg, subject="previous") | {"terms": terms},
        ),
        verified(),
    ]
    assert "Nothing changed" in await turn(conn, CFG, 2, msg)
    with db.transaction(conn, CFG) as c:
        assert c.execute("SELECT revision,assessment FROM ideas").fetchone() == {
            "revision": 1,
            "assessment": None,
        }


async def test_bad_specialist_output(conn, post):
    await approve(conn)
    bad = mock(
        {"answer": "I have already completed the work.", "records": [], "question": ""}
    )
    post.side_effect = [
        pick("read", tool="assess_idea", advisers=["engineering"]),
        bad,
        bad,
    ]
    answer = await turn(conn, ADVICE, 6, QUESTION)
    assert "Advice unavailable" in answer and "/keepassessment" not in answer
    assert post.await_count == 3
    assert "adviser attempts 2" in await turn(conn, ADVICE, 7, "/why")
    with db.transaction(conn, ADVICE) as c:
        assert not c.execute("SELECT FROM engineering_jobs").fetchone()


async def test_conversational_review(conn, post):
    from datetime import timedelta

    from test_intelligence import DAY

    await turn(conn, CFG, 1, "/bootstrap apply")
    text = "Set the Aurora project review for next Sunday"
    post.side_effect = [
        pick("read", tool="select_project", focus=focus(project="Aurora")),
        pick(
            "act",
            op("project_review", period="next Sunday", authority=text)
            | {"project": "Aurora"},
        ),
        verified(),
    ]
    assert "Aurora" in await turn(conn, CFG, 2, "Open Aurora")
    assert "updated" in await turn(conn, CFG, 3, text)
    with db.transaction(conn, CFG) as c:
        assert c.execute("SELECT review_on FROM projects").fetchone()[
            "review_on"
        ] == DAY + timedelta(days=(6 - DAY.weekday()) % 7 or 7)


async def test_pending_combination(conn, post):
    await turn(conn, CFG, 1, "/project Garden")
    await turn(conn, CFG, 2, "/bootstrap apply")
    phrase = "I spent 30 minutes working on Garden"
    text = phrase + " and had an idea for Aurora to track renewals"
    item = observation(
        phrase, minutes=30, duration_quote="30 minutes", project_quote="Garden"
    )
    effect = op("capture_idea", "track renewals", authority=text) | {
        "project": "Aurora",
        "originating_activity": False,
    }
    post.side_effect = [
        httpx.ReadTimeout("offline"),
        mock(decision(item, operations=[effect], period="")),
        verified(),
    ]
    assert "pending" in await turn(conn, CFG, 3, text)
    assert "Captured" in await turn(conn, CFG, 4, "/interpret 3 retry")
    await turn(conn, CFG, 5, "/interpret 3 retry")
    with db.transaction(conn, CFG) as c:
        assert c.execute("SELECT project,minutes FROM activities").fetchall() == [
            {"project": "Garden", "minutes": 30}
        ]
        assert c.execute(
            "SELECT p.name,i.activity_id FROM ideas i JOIN projects p ON p.id=i.project_id"
        ).fetchall() == [{"name": "Aurora", "activity_id": None}]


@pytest.mark.parametrize("relationship", [{}, {"originating_activity": None}])
async def test_missing_relationship(conn, post, relationship):
    await turn(conn, CFG, 1, "/bootstrap apply")
    phrase = "I spent 30 minutes developing Aurora"
    text = phrase + " and separately had an unrelated Aurora idea to review prices"
    item = observation(
        phrase, minutes=30, duration_quote="30 minutes", project_quote="Aurora"
    )
    effect = (
        op("capture_idea", "review prices", authority=text)
        | {"project": "Aurora"}
        | relationship
    )
    post.side_effect = [
        mock(decision(item, operations=[effect], period="")),
        verified(),
    ]
    reply = await turn(conn, CFG, 2, text)
    assert "Logged" in reply and "Captured" in reply
    with db.transaction(conn, CFG) as c:
        assert c.execute(
            "SELECT a.project,i.project_id,i.activity_id FROM activities a CROSS JOIN ideas i"
        ).fetchall() == [{"project": "Aurora", "project_id": 1, "activity_id": None}]


async def test_filter_needs_whole_duration(conn, post):
    await turn(conn, CFG, 1, "/idea Develop a prototype")
    await turn(conn, CFG, 2, "/estimate 1 v1 20 45 weekly low codex")
    post.return_value = pick(
        "read", tool="priorities_review", focus=focus(duration="30 minutes")
    )
    assert "Nothing changed" in await turn(
        conn, CFG, 3, "What can I do in 130 minutes?"
    )
    assert "Top 1 of 1" in await turn(conn, CFG, 4, "What can I do in 30 minutes?")
