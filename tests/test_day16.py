import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from test_dispatch import CFG, choose
from test_eleven import verified
from test_intelligence import turn

from app import db, telegram, worker


@pytest.fixture
def provider(monkeypatch):
    post = AsyncMock()
    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    return post


async def press(conn, n, index=0, cfg=CFG, owner=1001):
    with db.transaction(conn, cfg) as c:
        ui = c.execute(
            "SELECT subject FROM conversation_turns WHERE ref=%s", (str(n),)
        ).fetchone()["subject"]["ui"]
        cb = {
            "id": "approval",
            "message": {"message_id": 100 + n, "chat": {"type": "private", "id": 1001}},
            "from": {"id": owner},
            "data": f"au:{ui['nonce']}:{index}",
        }
        telegram.ingest(
            c,
            [{"update_id": k, "callback_query": cb} for k in (n + 1, n + 1, n + 2)],
            cfg,
        )
    bot = SimpleNamespace(cfg=cfg, call=AsyncMock(return_value={"message_id": n + 101}))
    for _ in range(4):
        if not await worker.process(conn, bot):
            break
    with db.transaction(conn, cfg) as c:
        row = c.execute(
            "SELECT body FROM outbox WHERE turn_ref=%s", (str(n + 1),)
        ).fetchone()
    if row:
        assert await worker.deliver(conn, bot)
    return row and row["body"]


LEAVE = "Remind me on Monday to arrange leave at work"


@pytest.mark.parametrize(
    "case", ["trusted", "once", "expired", "edited", "wrong", "cancel"]
)
async def test_leave(conn, provider, case):
    cfg = CFG.model_copy(
        update={"privacy_mode": "trusted" if case == "trusted" else "strict"}
    )
    provider.side_effect = [
        choose(
            {
                "command": "commitment",
                "quote": "arrange leave at work",
                "adviser": None,
                "period": "Monday",
            }
        ),
        verified(),
    ]
    msg = await turn(conn, cfg, 1, LEAVE)
    if case != "trusted":
        assert "Kept local" in msg
        provider.assert_not_awaited()
        with db.transaction(conn, cfg) as c:
            if case == "expired":
                c.execute(
                    "UPDATE personal_logs SET received=received-interval '11 minutes'"
                )
            if case == "edited":
                telegram.ingest(
                    c,
                    [
                        {
                            "update_id": 999,
                            "edited_message": {
                                "message_id": 1,
                                "chat": {"type": "private", "id": 1001},
                                "from": {"id": 1001},
                                "text": "different",
                            },
                        }
                    ],
                    cfg,
                )
        msg = await press(
            conn, 1, int(case == "cancel"), cfg, 2002 if case == "wrong" else 1001
        )
    if case in ("once", "trusted"):
        assert "Commitment saved" in msg, msg
        assert provider.await_count == 2
        if case == "once":
            packet = json.loads(provider.await_args_list[0].kwargs["json"]["input"])
            assert packet["input"] == LEAVE and "projects" not in packet
    else:
        provider.assert_not_awaited()
    with db.transaction(conn, cfg) as c:
        assert len(c.execute("SELECT * FROM commitments").fetchall()) == int(
            case in ("once", "trusted")
        )


@pytest.mark.parametrize("match", ["empty", "invalid", "completion", "malformed"])
async def test_links(conn, provider, match):
    from test_dispatch import activity, log
    from test_intelligence import DAY
    from test_semantic import mock

    from app import activities
    from app.parsing import Activity

    with db.transaction(conn, CFG) as c:
        activities.insert(
            c,
            Activity(
                kind="commitment",
                day=DAY,
                title="Pay cleaner next Saturday",
                source_ref="pending",
            ),
            CFG,
        )
    assert "Pay cleaner" in await turn(conn, CFG, 1, "/privacy objectives")
    assert "updated" in await press(conn, 1)
    text = (
        "Spent 20 minutes paying the cleaner"
        if match == "completion"
        else "Spent 20 minutes researching rail fares for next summer"
    )
    item = {
        "reference": "R99" if match == "invalid" else "R1",
        "relationship": "possible_completion",
        "rationale": "same obligation",
        "confidence": "high",
        "confirm": True,
    }
    provider.return_value = mock(
        {
            "operations": [log(activity(text))],
            "relationships": []
            if match == "empty"
            else [None if match == "malformed" else item],
        }
    )
    answer = await turn(conn, CFG, 5, text)
    assert "Logged" in answer, answer
    assert ("Pay cleaner" in answer) == (match == "completion"), answer
    assert "Pay cleaner" in provider.await_args.kwargs["json"]["input"]
    with db.transaction(conn, CFG) as c:
        assert not c.execute("SELECT done FROM commitments").fetchone()["done"]
        assert len(c.execute("SELECT * FROM objective_links").fetchall()) == int(
            match == "completion"
        )


@pytest.mark.parametrize(
    "end", ["2026-12-31", "2026-03-28", "2026-10-24", "2026-01-31"]
)
def test_history(conn, end):
    from datetime import date, timedelta

    from test_objectives import create, proposal
    from test_patch151 import insert

    from app import objectives, owner_controls

    day = date.fromisoformat(end)
    with db.transaction(conn, CFG) as c:
        create(
            c,
            proposal(
                "Resistance",
                "goal",
                measure="frequency",
                threshold=2,
                evidence="strength",
                adviser="fitness",
            ),
            day,
        )
        for i in (1, 2):
            insert(c, i, day=day)
        owner_controls.goal(c, day, 1, None, "achieved", {})
        later = day + timedelta(days=4)
        msg = objectives.review(c, CFG, later)
        assert "2/2" in msg and "needs review" not in msg, msg
        c.execute("UPDATE activities SET cancelled=true WHERE id=2")
        assert "needs review" in objectives.review(c, CFG, later)


EQUIPMENT = "Home equipment: 2, 4, 6 and 9kg dumbbells and 4 resistance bands of 12, 24, 36 and 48 pounds"


async def test_adviser(conn, provider):
    from test_intelligence import DAY

    from app import adviser_ai, profile

    cfg = CFG.model_copy(
        update={
            "adviser_ai_enabled": True,
            "adviser_question_context": "screened_personal",
            "adviser_context_mode": "approved_personal",
        }
    )
    scope = {
        "role": "adviser",
        "intent": "advice",
        "keys": ["fitness"],
        "question": "Recommend a workout",
    }
    for n, action, quote in [
        (1, "replace", EQUIPMENT),
        (4, "append", "12kg dumbbell"),
        (7, "remove", "12kg dumbbell"),
    ]:
        provider.return_value = choose(
            {
                "command": "adviser_memory",
                "adviser": "fitness",
                "field": "equipment",
                "choice": action,
                "quote": quote,
            }
        )
        response = await turn(
            conn, cfg, n, f"Please {action} this for fitness: {quote}"
        )
        assert "Allow fitness" in response, response
        with db.transaction(conn, cfg) as c:
            assert len(c.execute("SELECT * FROM knowledge").fetchall()) == int(n > 1)
        assert "updated" in await press(conn, n, cfg=cfg)
        with db.transaction(conn, cfg) as c:
            _, packet = adviser_ai.prepare(c, cfg, DAY, scope)
            assert EQUIPMENT in str(packet), packet
            assert ("12kg" in str(packet)) == (action == "append")
            assert not profile.approved(c, DAY, ["strategy"])
    await turn(conn, cfg, 10, "/private 1")
    with db.transaction(conn, cfg) as c:
        assert EQUIPMENT not in str(adviser_ai.prepare(c, cfg, DAY, scope))


@pytest.mark.parametrize("action", ["button", "Go ahead.", "Forget it."])
async def test_idea(conn, provider, action):
    from test_dispatch import capture
    from test_intelligence import DAY
    from test_semantic import mock

    from app import portfolio, privacy

    with db.transaction(conn, CFG) as c:
        portfolio.register(c, "Aurora", DAY, {})
    idea = "a privacy switch for trusted mode"
    provider.side_effect = [choose(capture(idea)), mock({"verdicts": ["confirm"]})]
    assert idea in await turn(conn, CFG, 1, "Idea for Aurora: " + idea)
    with db.transaction(conn, CFG) as c:
        assert not c.execute("SELECT * FROM ideas").fetchall()
    if action == "button":
        await press(conn, 1)
    else:
        await turn(conn, CFG, 2, action)
    with db.transaction(conn, CFG) as c:
        assert privacy.mode(c, CFG) == "strict"
        if action == "Forget it.":
            assert not c.execute("SELECT * FROM ideas").fetchall()
            return
        assert c.execute("SELECT original,project_id FROM ideas").fetchall() == [
            {"original": idea, "project_id": 1}
        ]


@pytest.mark.parametrize(
    "decision",
    [
        "SILENT",
        "ASK_QUESTION",
        "NEXT_BRIEFING",
        "timeout",
        "invalid",
        "budget",
        "quiet",
    ],
)
async def test_checkin(conn, provider, decision):
    from datetime import UTC, datetime
    from decimal import Decimal

    from test_patch151 import insert
    from test_semantic import mock

    from app import activities, checkin, proactive

    now = datetime(2026, 12, 31, 11, 30, tzinfo=UTC)
    cfg = CFG.model_copy(
        update={
            "proactive_mode": "proactive",
            "cos_proactive_ai_enabled": True,
            "proactive_daily_cap": Decimal(
                "0.00001" if decision == "budget" else "0.10"
            ),
            "daily_notification_limit": 6,
        }
    )
    with db.transaction(conn, cfg) as c:
        for n in (1, 2):
            insert(c, n, day=now.date(), title="Synthetic private title")
            activities.remember(c, f":friction.{n}", "leave interrupted")
        if decision == "quiet":
            activities.remember(c, ":quiet_date", str(now.date()))
    if decision == "timeout":
        provider.side_effect = TimeoutError
    else:
        provider.return_value = mock(
            {
                "decision": decision,
                "message": ""
                if decision == "SILENT"
                else "Could we review the interruptions together?",
                "references": ["interruptions"],
                "justification": "Interruptions within seven days.",
                "action": None,
            }
        )
    for _ in range(2):
        await checkin.assess(conn, cfg, now)
    assert provider.await_count == int(decision not in ("budget", "quiet"))
    assert "Synthetic private" not in str(provider.await_args_list)
    with db.transaction(conn, cfg) as c:
        rows = c.execute("SELECT * FROM proactive_runs").fetchall()
        assert len(rows) == 1
        assert rows[0]["result"] == {
            "SILENT": "silent",
            "ASK_QUESTION": "queued",
            "NEXT_BRIEFING": "deferred",
            "budget": "budget",
            "quiet": "suppressed",
        }.get(decision, "unavailable")
        out = c.execute("SELECT * FROM outbox").fetchall()
        assert len(out) == int(decision == "ASK_QUESTION")
        if out:
            assert proactive.valid(c, cfg, out[0], now)
            activities.remember(c, ":quiet_date", str(now.date()))
            assert not proactive.valid(c, cfg, out[0], now)
        if decision == "NEXT_BRIEFING":
            assert "interruptions" in checkin.deferred(c, cfg, now.date())


async def test_rating(conn, provider):
    from test_intelligence import DAY

    from app import portfolio

    with db.transaction(conn, CFG) as c:
        portfolio.register(c, "Aurora", DAY, {})
    await turn(conn, CFG, 1, "/log Spent 20 minutes reading synthetic diary")
    provider.return_value = choose(
        {"command": "response_feedback", "choice": "association"}
    )
    msg = await turn(conn, CFG, 2, "That suggestion was unrelated")
    assert "Save this general improvement" in msg, msg
    await press(conn, 2)
    with db.transaction(conn, CFG) as c:
        rows = c.execute("SELECT original FROM ideas").fetchall()
        assert (
            len(rows) == 1 and "association" in str(rows) and "diary" not in str(rows)
        )
    assert "association" in await turn(conn, CFG, 5, "/feedback")


async def test_controls(conn, provider):
    from app import privacy

    await turn(conn, CFG, 1, "Switch to trusted privacy mode.")
    with db.transaction(conn, CFG) as c:
        assert privacy.mode(c, CFG) == "strict"
    assert "trusted" in await press(conn, 1)
    with db.transaction(conn, CFG) as c:
        assert privacy.mode(c, CFG) == "trusted"
    await turn(conn, CFG, 4, "Keep the next message private.")
    await turn(conn, CFG, 5, LEAVE)
    await turn(conn, CFG, 6, "My API key at work is abc")
    provider.assert_not_awaited()
    provider.return_value = choose({"command": "today"})
    await turn(conn, CFG, 7, "Show my schedule")
    assert provider.await_count == 1
    assert "abc" not in str(provider.await_args)


async def test_profile_sharing(conn, provider):
    from test_intelligence import DAY

    from app import profile

    op = {
        "command": "adviser_memory",
        "adviser": "fitness",
        "field": "equipment",
        "choice": "replace",
        "quote": EQUIPMENT,
    }
    provider.return_value = choose(op)
    await turn(conn, CFG, 1, "Remember " + EQUIPMENT)
    await press(conn, 1)
    await turn(conn, CFG, 4, "/profile also 1 strategy")
    with db.transaction(conn, CFG) as c:
        assert set(profile.approved(c, DAY, ["fitness", "strategy"])) == {
            "fitness",
            "strategy",
        }
    await turn(conn, CFG, 5, "/profile revoke 1 strategy")
    with db.transaction(conn, CFG) as c:
        assert set(profile.approved(c, DAY, ["fitness", "strategy"])) == {"fitness"}
    provider.return_value = choose(op | {"choice": "remove", "quote": "2kg dumbbells"})
    await turn(conn, CFG, 6, "Remove my 2kg dumbbells")
    msg = await press(conn, 6)
    assert "2, 4" not in msg and "4, 6" in msg, msg
    provider.return_value = choose(op | {"choice": "forget", "quote": ""})
    await turn(conn, CFG, 9, "Forget my home equipment list")
    await press(conn, 9)
    with db.transaction(conn, CFG) as c:
        assert not profile.approved(c, DAY, ["fitness", "strategy"])


async def test_friction(conn, provider):
    from test_dispatch import activity, log

    text = "My break was interrupted for another avoidable escalation about bad data"
    provider.return_value = choose(
        log(
            activity(
                text,
                duration=None,
                minutes=None,
                basis="unknown",
                frustration=True,
                signals=[
                    "leave interrupted",
                    "possible escalation",
                    "suspected data issue",
                ],
            )
        )
    )
    msg = await turn(conn, CFG, 1, text)
    assert "flagged" in msg, msg
    with db.transaction(conn, CFG) as c:
        assert c.execute("SELECT minutes,frustration FROM activities").fetchall() == [
            {"minutes": None, "frustration": True}
        ]
        assert not c.execute(
            "SELECT FROM automation_opportunities WHERE verified_minutes IS NOT NULL"
        ).fetchone()


async def test_approved_family(conn, provider):
    from test_dispatch import activity, log
    from test_intelligence import DAY
    from test_objectives import create, proposal
    from test_semantic import mock

    cfg = CFG.model_copy(update={"privacy_mode": "balanced"})
    with db.transaction(conn, cfg) as c:
        create(c, proposal("Enjoy family time outdoors"))
    await turn(conn, cfg, 1, "/privacy objectives")
    await press(conn, 1, cfg=cfg)
    text = "Spent 20 minutes cycling with the children"
    provider.return_value = mock(
        {
            "operations": [log(activity(text, domains=["family"], effort="other"))],
            "relationships": [
                {
                    "reference": "R1",
                    "relationship": "possible_completion",
                    "confidence": "high",
                    "rationale": "outdoor family activity",
                    "confirm": True,
                }
            ],
        }
    )
    msg = await turn(conn, cfg, 4, text)
    assert "Enjoy family" in msg, msg
    with db.transaction(conn, cfg) as c:
        assert (
            c.execute("SELECT status FROM weekly_outcomes").fetchone()["status"]
            == "open"
        )
        assert (
            c.execute(
                "SELECT effort_kind FROM activities WHERE day=%s", (DAY,)
            ).fetchone()["effort_kind"]
            == "other"
        )


async def test_forward(conn, provider):
    from test_intelligence import NOW

    with db.transaction(conn, CFG) as c:
        telegram.ingest(
            c,
            [
                {
                    "update_id": 1,
                    "message": {
                        "message_id": 1,
                        "from": {"id": 1001},
                        "chat": {"id": 1001, "type": "private"},
                        "forward_origin": {"type": "user"},
                        "text": LEAVE,
                        "date": int(NOW.timestamp()),
                    },
                }
            ],
            CFG,
        )
    assert await worker.process(conn, SimpleNamespace(cfg=CFG, call=AsyncMock()))
    provider.assert_not_awaited()
    with db.transaction(conn, CFG) as c:
        assert not c.execute("SELECT * FROM commitments").fetchall()
        assert not c.execute(
            "SELECT * FROM conversation_turns WHERE subject ? 'privacy_offer'"
        ).fetchall()


def test_settings(monkeypatch):
    from app.config import Settings

    monkeypatch.setenv("PRIVACY_MODE", "trusted")
    monkeypatch.setenv("PRIVACY_ALLOW_ONE_TIME_OVERRIDE", "true")
    monkeypatch.setenv("PRIVACY_OVERRIDE_TIMEOUT_MINUTES", "10")
    monkeypatch.setenv("COS_PROACTIVE_AI_ENABLED", "false")
    monkeypatch.setenv("COS_PROACTIVE_AI_TIMES", "11:30,16:30")
    monkeypatch.setenv("TELEGRAM_USER_ID", "1001")
    monkeypatch.setattr("app.config.load_dotenv", lambda *a, **k: None)
    cfg = Settings.load()
    assert (
        cfg.privacy_mode == "trusted"
        and cfg.privacy_allow_one_time_override
        and cfg.privacy_override_timeout_minutes == 10
    )
    assert (
        not cfg.cos_proactive_ai_enabled and cfg.cos_proactive_ai_times == "11:30,16:30"
    )
    monkeypatch.setenv("COS_PROACTIVE_AI_TIMES", "09:00,12:00,16:00")
    with pytest.raises(ValueError):
        Settings.load()


@pytest.mark.parametrize(
    "case",
    ["strength", "ideas", "work leave", "full leave", "protected", "limit", "dismiss"],
)
async def test_assessment_matrix(conn, provider, case):
    from datetime import UTC, datetime, timedelta
    from decimal import Decimal

    from test_objectives import create, proposal
    from test_patch151 import insert
    from test_semantic import mock

    from app import activities, checkin, memory, portfolio
    from app.demo import fixture

    cfg = CFG.model_copy(
        update={
            "cos_proactive_ai_enabled": True,
            "proactive_daily_cap": Decimal("0.10"),
            "daily_notification_limit": 8,
            "proactive_mode": "proactive",
            "cos_objective_context": True,
            "portfolio_attention": True,
            "project_interruptions": True,
        }
    )
    now = datetime(2026, 12, 31, 11, 30, tzinfo=UTC)
    day = now.date()
    with db.transaction(conn, cfg) as c:
        if case == "ideas":
            portfolio.register(c, "Orchid", day, {})
            for n in (1, 2):
                portfolio.capture(c, n, "text", f"Hidden idea {n}", {}, 1)
        else:
            create(
                c,
                proposal(
                    "Private routine",
                    "goal",
                    measure="frequency",
                    threshold=2,
                    evidence="strength",
                    adviser="fitness",
                ),
                day,
            )
            c.execute("UPDATE knowledge SET shareable=true WHERE kind='goal'")
            insert(c, 1, day=day)
        if case.endswith("leave"):
            c.execute(
                "INSERT INTO holidays(user_id,first_day,return_day,full_mode,release_hours,late,pause_builder) VALUES(aurora_uid(),%s,%s,%s,true,false,true)",
                (day, day + timedelta(days=1), case == "full leave"),
            )
        if case == "protected":
            memory.store(c, "boundary", "Every day morning with family", day)
        if case == "limit":
            c.execute(
                "INSERT INTO scheduled_job_runs(user_id,job,day) VALUES(aurora_uid(),'job:attention:1',%s),(aurora_uid(),'job:attention:2',%s)",
                (day, day),
            )
        if case == "dismiss":
            activities.remember(c, ":dismiss.strength", str(day))
    provider.return_value = mock(
        {
            "decision": "PROPOSE_ADVISER_REVIEW"
            if case == "ideas"
            else "SUGGEST_ACTION",
            "message": "Would an Engineering review help?"
            if case == "ideas"
            else "{{strength.total}} of {{strength.target}} strength sessions. Could a short session fit tomorrow?",
            "references": ["ideas" if case == "ideas" else "strength"],
            "justification": "Open review opportunity.",
            "action": None,
        }
    )
    await checkin.assess(conn, cfg, now)
    with fixture() as restarted:
        await checkin.assess(restarted, cfg, now)
    with db.transaction(conn, cfg) as c:
        rows = c.execute("SELECT body FROM outbox").fetchall()
        if case not in ("strength", "ideas"):
            assert not rows
            provider.assert_not_awaited()
        else:
            assert len(rows) == 1 and provider.await_count == 1
            assert ("Engineering" if case == "ideas" else "1 of 2") in rows[0]["body"]
            assert not c.execute("SELECT 1 FROM engineering_jobs").fetchall()
            packet = provider.await_args.kwargs["json"]["input"]
            assert (
                "Orchid" not in packet
                and "Private routine" not in packet
                and "Hidden" not in packet
            )


async def test_fresh_process_profile(conn, provider):
    import asyncio
    import subprocess
    import sys

    provider.return_value = choose(
        {
            "command": "adviser_memory",
            "adviser": "fitness",
            "field": "equipment",
            "choice": "replace",
            "quote": EQUIPMENT,
        }
    )
    await turn(conn, CFG, 1, "Remember " + EQUIPMENT)
    await press(conn, 1)
    result = await asyncio.to_thread(
        subprocess.run,
        [
            sys.executable,
            "-c",
            """from app import db,profile
from app.demo import fixture
from app.config import Settings
from datetime import date
with fixture() as conn,db.transaction(conn,Settings(telegram_user_id=1001)) as c:
    print(profile.approved(c,date.today(),['fitness']))
""",
        ],
        check=True,
        text=True,
        capture_output=True,
    )
    assert EQUIPMENT in result.stdout
    await turn(conn, CFG, 5, "Stop sharing my fitness information with AI.")
    from test_intelligence import DAY

    from app import profile

    with db.transaction(conn, CFG) as c:
        assert not profile.approved(c, DAY, ["fitness"])


async def test_revoked_proposal(conn, provider):
    from test_intelligence import DAY

    from app import memory, profile

    provider.return_value = choose(
        {
            "command": "adviser_memory",
            "adviser": "fitness",
            "field": "equipment",
            "choice": "replace",
            "quote": EQUIPMENT,
        }
    )
    await turn(conn, CFG, 1, "Remember " + EQUIPMENT)
    with db.transaction(conn, CFG) as c:
        memory.store(c, "profile.fitness.equipment", "Changed list", DAY)
    assert "changed" in await press(conn, 1)
    with db.transaction(conn, CFG) as c:
        assert not profile.approved(c, DAY, ["fitness"])


async def test_cancel_override(conn, provider):
    await turn(conn, CFG, 1, LEAVE)
    with db.transaction(conn, CFG) as c:
        nonce = c.execute(
            "SELECT subject->'ui'->>'nonce' n FROM conversation_turns WHERE ref='1'"
        ).fetchone()["n"]
    await turn(conn, CFG, 2, "/new")
    with db.transaction(conn, CFG) as c:
        from app import authorisation, menus

        assert not menus.callback(
            c,
            {"callback": f"au:{nonce}:0", "message_id": 101},
            authorisation.now(),
            CFG,
            3,
            {},
        )
    provider.assert_not_awaited()


async def test_feedback_recurrence(conn, provider):
    from test_intelligence import DAY

    from app import portfolio

    with db.transaction(conn, CFG) as c:
        portfolio.register(c, "Aurora", DAY, {})
    for n in (1, 5):
        await turn(conn, CFG, n, "/log Spent 30 minutes gardening")
        provider.return_value = choose(
            {"command": "response_feedback", "choice": "category"}
        )
        response = await turn(conn, CFG, n + 1, "You selected the wrong category")
        if n == 1:
            assert "Captured" in await press(conn, 2)
        else:
            assert "2 recent" in response and "Already on" in response
    with db.transaction(conn, CFG) as c:
        assert len(c.execute("SELECT id FROM ideas").fetchall()) == 1


async def test_approval_cannot_execute_idea(conn, provider):
    from test_dispatch import capture
    from test_intelligence import DAY

    from app import portfolio

    with db.transaction(conn, CFG) as c:
        portfolio.register(c, "Aurora", DAY, {})
    msg = await turn(conn, CFG, 1, "Save an Aurora idea about leave at work")
    assert "Kept local" in msg
    provider.side_effect = [choose(capture("leave at work", "Aurora")), verified()]
    assert "separate instruction" in await press(conn, 1)
    assert provider.await_count == 1
    with db.transaction(conn, CFG) as c:
        assert not c.execute("SELECT 1 FROM ideas").fetchall()
        assert not c.execute("SELECT 1 FROM engineering_jobs").fetchall()


async def test_edit_during_selection(conn, provider):
    from test_dispatch import activity, log

    text = "Spent 20 minutes planning leave at work"

    async def edit(*args, **kwargs):
        with db.transaction(conn, CFG) as c:
            telegram.ingest(
                c,
                [
                    {
                        "update_id": 6,
                        "edited_message": {
                            "message_id": 1,
                            "chat": {"type": "private", "id": 1001},
                            "from": {"id": 1001},
                            "text": "Edited",
                        },
                    }
                ],
                CFG,
            )
        return choose(log(activity(text)))

    provider.side_effect = edit
    assert "Kept local" in await turn(conn, CFG, 1, text)
    assert "No action" in await press(conn, 1)
    with db.transaction(conn, CFG) as c:
        assert not c.execute("SELECT 1 FROM activities").fetchall()
