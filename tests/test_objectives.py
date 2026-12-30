"""Day 15 synthetic worker journeys and independent evidence checks."""

from datetime import timedelta
from unittest.mock import AsyncMock

import httpx
import pytest
from test_dispatch import CFG, activity, choose, log
from test_intelligence import DAY, turn

from app import activities, db, memory, planning
from app import objectives as o
from app.parsing import Activity


@pytest.fixture
def model(monkeypatch):
    provider = AsyncMock()
    monkeypatch.setattr(httpx.AsyncClient, "post", provider)
    return provider


def proposal(title, scope="weekly", **changes):
    return o.Proposal.model_validate(
        {
            "scope": scope,
            "quote": title,
            "measure": "owner",
            "evidence": "owner",
            "adviser": "family",
            "threshold": None,
            "periods": None,
            "start": None,
            "end": None,
            "project_name": None,
            "trial_id": None,
            "parent": None,
            "automatic": False,
            "exclude_leave": False,
        }
        | changes
    )


def create(c, p, day=DAY):
    state = {}
    print(o.preview(c, CFG, day, state, p, {}))
    print(o.install(c, CFG, day, state["objective_pending"], []))


async def test_family(conn, model):
    title = "Activities that are fun for the family"
    with db.transaction(conn, CFG) as c:
        create(c, proposal(title))
        memory.store(c, "goal", "Learn Spanish", DAY)
        activities.insert(
            c,
            Activity(
                title="Take children swimming",
                day=DAY,
                kind="commitment",
                source_ref="promise",
            ),
            CFG,
        )
    msg = await turn(conn, CFG, 1, "Spent an hour playing Minecraft with the children")
    print(msg)
    assert title in msg
    print(await turn(conn, CFG, 2, "Yes, completed."))
    with db.transaction(conn, CFG) as c:
        assert (
            c.execute("SELECT status FROM weekly_outcomes").fetchone()["status"]
            == "done"
        )
        assert c.execute("SELECT active FROM knowledge").fetchone()["active"]
        assert not c.execute("SELECT done FROM commitments").fetchone()["done"]
    model.assert_not_awaited()


async def test_clarification(conn, model):
    with db.transaction(conn, CFG) as c:
        create(c, proposal("Activities that are fun for the family"))
        create(c, proposal("Finish a book", adviser="learning"))
    model.return_value = choose({"command": "clarify", "missing": "goal"})
    for i, text in enumerate(
        [
            "I've completed the outcome for having fun with the family.",
            "Activities that are fun for the family.",
            "Completed.",
        ],
        1,
    ):
        answer = await turn(conn, CFG, i, text)
        print(answer)
        assert "family" in answer
    assert "Achieved" in answer
    assert model.await_count == 1
    with db.transaction(conn, CFG) as c:
        assert [
            r["status"]
            for r in c.execute("SELECT status FROM weekly_outcomes ORDER BY id")
        ] == ["done", "open"]


async def test_strength(conn, model):
    name = "strength training"
    p = proposal(
        name,
        "goal",
        measure="consecutive",
        threshold=2,
        periods=8,
        evidence="strength",
        adviser="fitness",
    )
    text = "Track strength training twice weekly for eight consecutive weeks."
    model.return_value = choose(
        {"command": "define_objective", "proposal": p.model_dump()}
    )
    answer = await turn(conn, CFG, 1, text)
    print(answer)
    assert "8 consecutive" in answer
    assert "Agreed" in await turn(conn, CFG, 2, "Agree")
    with db.transaction(conn, CFG) as c:
        create(c, proposal("Upper body workout", "daily", adviser="fitness"))
        create(
            c,
            proposal(
                "Two strength sessions",
                measure="count",
                threshold=2,
                evidence="strength",
                adviser="fitness",
            ),
        )
    for i in range(1, 3):
        title = "I completed 25 minutes of dumbbell exercises"
        model.return_value = choose(
            log(
                activity(
                    title,
                    "25 minutes",
                    25,
                    sport="gym",
                    domains=["fitness"],
                    category="Health and energy",
                )
            )
        )
        result = await turn(conn, CFG, i * 2 + 1, title)
        print(result)
        assert f"{i}/2" in result
        if i == 1:
            assert "Achieved" in await turn(conn, CFG, 4, "Completed")
    assert "Achieved" in await turn(conn, CFG, 6, "Yes, completed")
    model.return_value = choose({"command": "objective_review"})
    answer = await turn(conn, CFG, 7, "Have I made any progress towards my goals?")
    print(answer)
    assert "1/8 consecutive" in answer and "Achieved" in answer
    with db.transaction(conn, CFG) as c:
        assert c.execute("SELECT sum(minutes) n FROM activities").fetchone()["n"] == 50
        assert (
            c.execute(
                "SELECT count(*) n FROM objective_links WHERE activity_id=1"
            ).fetchone()["n"]
            == 3
        )
        assert planning.get(c, DAY)["outcomes"][0]["status"] == "done"
        c.execute(
            "UPDATE activities SET participation='none',title='Reading about strength training' WHERE id=2"
        )
        after = o.review(c, CFG, DAY)
        print("Corrected", after)
        assert "1/2" in after and "evidence needs review" in after
        print("Next week", o.review(c, CFG, DAY + timedelta(days=7)))
        assert "0/2" in o.review(c, CFG, DAY + timedelta(days=7))


@pytest.mark.parametrize(
    "text",
    [
        "Anything need my attention from email",
        "Have I got any important emails?",
        "Do I owe anyone a reply?",
        "Are there any deliveries coming?",
        "Show me my outstanding email follow-ups.",
    ],
)
async def test_mail(conn, model, text):
    await turn(conn, CFG, 1, "/new")
    result = await turn(conn, CFG, 2, text)
    print(result)
    assert "/new" not in result and "mail" in result.lower()
    model.assert_not_awaited()


@pytest.mark.parametrize(
    "title",
    [
        "Reading about strength training",
        "Watching my son's football match",
        "Planning a strength session tomorrow",
        "I did not complete a strength workout",
    ],
)
def test_negative(title):
    assert not o.qualifies(
        {"title": title, "kind": "activity", "participation": "gym"},
        {"evidence": "strength"},
    )


async def test_board_holiday_and_profile(conn, model):
    from app import board, portfolio, project_profile

    with db.transaction(conn, CFG) as c:
        create(c, proposal("Enjoyable family time"))
        portfolio.register(c, "Aurora", DAY, {}, bootstrap=True)
        c.execute(
            "INSERT INTO holidays(user_id,first_day,return_day,full_mode,release_hours,late,pause_builder) VALUES(aurora_uid(),%s,%s,false,true,false,true)",
            (DAY, DAY + timedelta(days=3)),
        )
        for i, title in enumerate(
            ["Reading for fun", "A strength session", "Development on Aurora"]
        ):
            activities.insert(
                c,
                Activity(day=DAY, title=title, source_ref=f"fixture:{i}", minutes=30),
                CFG,
            )
        meeting = board.create(c, CFG, DAY)
        print(board.render(c, CFG, DAY, meeting, {}))
        assert project_profile.approved(CFG, "engineering", "Aurora") is None
        cfg = CFG.model_copy(update={"engineering_profile_enabled": True})
        profile = project_profile.approved(cfg, "engineering", "Aurora")
        assert profile["deployed"] == "unverified"
        print(
            "Local engineering assessment", profile["architecture"], profile["limits"]
        )
        assert o.report(c)["failures"] == 0
    model.return_value = choose({"command": "productivity", "period": "today"})
    answer = await turn(conn, CFG, 1, "Was today productive?")
    print(answer)
    assert "On leave" in answer and "Enjoyable family time" in answer
    assert "Enjoyable family time" not in str(model.await_args_list)


async def test_rejected_link(conn, model):
    with db.transaction(conn, CFG) as c:
        create(c, proposal("Enjoyable family time"))
    assert "complete" in await turn(
        conn, CFG, 1, "/log Spent 45 minutes with my family"
    )
    assert "rejected" in await turn(conn, CFG, 2, "Unrelated")
    with db.transaction(conn, CFG) as c:
        state = {"ids": [1]}
        assert not o.analyse(c, CFG, DAY, state)
        assert state["suppressed"] and o.report(c)["rejected"] == 1


async def test_stale(conn, model):
    with db.transaction(conn, CFG) as c:
        create(c, proposal("Read a book"))
    model.return_value = choose({"command": "complete_objective", "quote": "book"})
    assert "Read a book" in await turn(conn, CFG, 1, "Mark the book outcome complete")
    with db.transaction(conn, CFG) as c:
        c.execute("UPDATE weekly_outcomes SET revision=revision+1")
    assert "changed" in await turn(conn, CFG, 2, "Completed")
    with db.transaction(conn, CFG) as c:
        assert (
            c.execute("SELECT status FROM weekly_outcomes").fetchone()["status"]
            == "open"
        )


def test_periods_and_estimates(conn):
    from app import portfolio

    with db.transaction(conn, CFG) as c:
        portfolio.register(c, "Aurora", DAY, {}, bootstrap=True)
        create(
            c,
            proposal(
                "Develop Aurora",
                "goal",
                measure="minutes",
                threshold=60,
                evidence="project",
                project_name="Aurora",
                adviser="engineering",
            ),
        )
        for key, confidence in enumerate(["estimated", "reported", "reported"]):
            activities.insert(
                c,
                Activity(
                    title="Fix voice",
                    project="Aurora",
                    day=DAY,
                    source_ref=f"time:{key}",
                    confidence=confidence,
                    minutes=30,
                ),
                CFG,
            )
        assert "60/60" in o.review(c, CFG, DAY)
        assert "0/60" in o.review(c, CFG, DAY + timedelta(days=7))
        t = o.targets(c, CFG, DAY)[0]
        state = {}
        p = proposal(
            t.title,
            "existing",
            measure="minutes",
            threshold=30,
            evidence="project",
            project_name="Aurora",
        )
        o.preview(c, CFG, DAY, state, p, {})
        o.install(c, CFG, DAY, state["objective_pending"], [t])
        assert "0/30" in o.review(c, CFG, DAY)
        assert c.execute("SELECT count(*) n FROM objective_rules").fetchone()["n"] == 2


async def test_engineering_packet(conn, model):
    import json

    from test_patch131 import ADVICE, QUESTION, RECOMMEND, approve, mock, pick

    cfg = ADVICE.model_copy(update={"engineering_profile_enabled": True})
    await approve(conn, cfg)
    model.side_effect = [
        pick("read", tool="assess_idea", advisers=["engineering"]),
        mock({"answer": RECOMMEND, "records": [], "question": ""}),
    ]
    reply = await turn(conn, cfg, 6, QUESTION)
    print(reply)
    packet = json.loads(model.call_args.kwargs["json"]["input"])
    assert packet["evidence"]["engineering"]["project_profile"]["schema"] == 21
    assert RECOMMEND in reply


async def test_legacy_measure_negotiation(conn, model):
    with db.transaction(conn, CFG) as c:
        memory.store(c, "goal", "Run regularly", DAY)
    assert "measure" in await turn(conn, CFG, 1, "/measures")
    p = proposal("", "existing", measure="frequency", evidence="run", threshold=3)
    model.return_value = choose(
        {"command": "define_objective", "proposal": p.model_dump()}
    )
    assert "3 sessions" in await turn(conn, CFG, 2, "Three runs a week")
    assert "Agreed" in await turn(conn, CFG, 3, "Agree")
    with db.transaction(conn, CFG) as c:
        assert "0/3" in o.review(c, CFG, DAY)
        assert (
            c.execute("SELECT content FROM knowledge").fetchone()["content"]
            == "Run regularly"
        )


async def test_assessment_failure_preserves_capture(conn, model, monkeypatch):
    def fail(c, *args):
        c.execute("SELECT 1/0")

    monkeypatch.setattr(o, "analyse", fail)
    msg = "Spent 20 minutes walking"
    model.return_value = choose(log(activity(msg)))
    assert "20 minutes" in await turn(conn, CFG, 1, msg)
    with db.transaction(conn, CFG) as c:
        assert c.execute("SELECT minutes FROM activities").fetchall() == [
            {"minutes": 20}
        ]
        assert o.report(c)["failures"] == 1


async def test_expiration_and_nonce(conn, model):
    from test_intelligence import NOW

    from app import authorisation, menus

    with db.transaction(conn, CFG) as c:
        create(c, proposal("Write a book"))
    model.return_value = choose({"command": "complete_objective", "quote": "book"})
    await turn(conn, CFG, 1, "Complete my book outcome")
    with db.transaction(conn, CFG) as c:
        state = c.execute(
            "SELECT subject FROM conversation_turns WHERE ref='1'"
        ).fetchone()["subject"]
        index = state["ui"]["actions"].index("objective choose 1")
        payload = {"message_id": 101, "callback": f"au:{state['ui']['nonce']}:{index}"}
        assert menus.callback(c, payload, NOW + timedelta(hours=3), CFG, 2, {}) is None
        assert "Achieved" in menus.callback(c, payload, authorisation.now(), CFG, 3, {})
        assert menus.callback(c, payload, authorisation.now(), CFG, 4, {}) is None


@pytest.mark.parametrize("month,day", [(3, 29), (10, 25)])
def test_london_transition_and_exclusions(conn, month, day):
    from datetime import UTC, datetime

    stamp = datetime(2026, month, day, 0, 30, tzinfo=UTC)
    date = stamp.astimezone(CFG.zone).date()
    with db.transaction(conn, CFG) as c:
        create(
            c,
            proposal(
                "Train",
                "goal",
                measure="count",
                evidence="strength",
                threshold=2,
                exclude_leave=True,
            ),
            date,
        )
        for i in range(2):
            activities.insert(
                c,
                Activity(
                    title="Strength session",
                    day=date,
                    source_ref=f"clock:{i}",
                    minutes=90,
                    start_at=stamp,
                    end_at=stamp + timedelta(minutes=90),
                ),
                CFG,
            )
        assert "1/2" in o.review(c, CFG, date)
        c.execute(
            "INSERT INTO holidays(user_id,first_day,return_day,full_mode,release_hours,late,pause_builder) VALUES(aurora_uid(),%s,%s,false,false,false,true)",
            (date, date + timedelta(days=1)),
        )
        assert "0/2" in o.review(c, CFG, date)
