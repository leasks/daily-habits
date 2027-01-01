"""Offline Day 15.1 acceptance through the duplicate-ingesting Telegram worker."""

from datetime import datetime, timedelta
from unittest.mock import AsyncMock

import httpx
import pytest
from test_dispatch import CFG, activity, choose, log
from test_eleven import verified
from test_intelligence import DAY, turn
from test_objectives import create, proposal

from app import activities, db, memory, owner_controls
from app import objectives as o
from app.parsing import Activity


@pytest.fixture
def model(monkeypatch):
    post = AsyncMock()
    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    return post


def train(c, **updates):
    create(
        c,
        proposal(
            "Strength routine",
            "goal",
            adviser="fitness",
            evidence="strength",
            **({"measure": "frequency", "threshold": 2} | updates),
        ),
    )


def exercise(text, effort="strength", **changes):
    return choose(
        log(
            activity(
                text,
                **(
                    {
                        "duration": "25 minutes",
                        "minutes": 25,
                        "sport": "gym",
                        "domains": ["fitness"],
                        "category": "Health and energy",
                        "effort": effort,
                    }
                    | changes
                ),
            )
        )
    )


@pytest.mark.parametrize(
    "text,kind,expected",
    [
        ("I did about 25 minutes of strength training", "strength", 1),
        ("I did strength training with my coach", "strength", 1),
        ("I did 25 minutes of dumbbell presses", "strength", 1),
        ("I spent 25 minutes doing resistance band exercises", "strength", 1),
        ("I did 25 minutes of push-ups", "strength", 1),
        ("I did 25 minutes of bodyweight exercises", "strength", 1),
        ("I spent 20 minutes discussing strength training", "discussion", 0),
        ("I spent 25 minutes reading about strength training", "study", 0),
        ("I coached strength training for 25 minutes", "coaching", 0),
        ("I watched 25 minutes of strength training", "spectator", 0),
        ("I spent 25 minutes at strength training", "uncertain", 0),
        ("I did 25 minutes of strength training", "unsupported", 0),
        ("I did 25 minutes of strength training", "discussion", 0),
        ("I have been doing strength training for 25 minutes", "ongoing", 0),
    ],
)
async def test_effort(conn, model, text, kind, expected):
    with db.transaction(conn, CFG) as c:
        train(c)
    n = 20 if "20" in text else 25 if "25" in text else None
    model.return_value = exercise(
        text,
        kind,
        completion="ongoing" if kind == "ongoing" else "completed",
        basis="estimated" if "about 25" in text else "explicit" if n else "unknown",
        minutes=n,
        duration=f"{n} minutes" if n else None,
    )
    msg = await turn(conn, CFG, 1, text)
    assert "Logged" in msg, msg
    assert model.await_count == 1
    with db.transaction(conn, CFG) as c:
        rows = c.execute("SELECT * FROM activities").fetchall()
        assert len(rows) == 1 and rows[0]["effort_source"] == "dispatcher"
        assert rows[0]["effort_kind"] == (
            "uncertain" if kind == "unsupported" else kind
        )
        assert o.calculate(c, CFG, o.targets(c, CFG, DAY)[0], DAY).total == expected
        if expected:
            assert "1/2" in msg


@pytest.mark.parametrize(
    "kind", ["negated", "planned", "hypothetical", "ongoing", "uncertain", "study"]
)
def test_no_title_fallback(kind):
    a = {
        "kind": "activity",
        "title": "Strength training",
        "effort_kind": kind,
        "effort_source": "dispatcher",
        "participation": "gym",
        "mapping_source": "ai",
    }
    assert not o.qualifies(a, {"evidence": "strength"})
    assert not o.qualifies(a | {"effort_kind": None}, {"evidence": "strength"})


def insert(c, i, **kw):
    return activities.insert(
        c,
        Activity(
            **(
                {
                    "title": "Session",
                    "day": DAY,
                    "minutes": 30,
                    "source_ref": str(i),
                    "effort_kind": "strength",
                    "effort_source": "owner",
                }
                | kw
            )
        ),
        CFG,
    )


@pytest.mark.parametrize(
    "policy,completed", [("exclude", False), ("include", False), ("automatic", True)]
)
def test_minutes(conn, policy, completed):
    with db.transaction(conn, CFG) as c:
        train(
            c,
            measure="cumulative",
            threshold=70,
            automatic=True,
            estimate_policy=policy,
        )
        stamp = datetime.combine(DAY, datetime.min.time(), CFG.zone) + timedelta(
            hours=12
        )
        insert(
            c,
            1,
            estimate_start=stamp,
            estimate_end=stamp + timedelta(minutes=30),
            timing_precision="estimated",
        )
        assert insert(c, 1) is None
        insert(
            c,
            2,
            start_at=stamp + timedelta(minutes=15),
            end_at=stamp + timedelta(minutes=45),
        )
        aid = insert(c, 3, confidence="estimated")
        t = o.targets(c, CFG, DAY)[0]
        reading = o.calculate(c, CFG, t, DAY)
        assert reading.reported == 45 and reading.overlap == 15
        assert (
            reading.estimated == reading.unplaced == (0 if policy == "exclude" else 30)
        )
        assert reading.total == reading.reported + reading.estimated
        state = {"ids": [aid]}
        o.analyse(c, CFG, DAY, state)
        assert bool(state.get("objective_pending")) == (policy == "include")
        assert (
            c.execute("SELECT active FROM knowledge").fetchone()["active"] != completed
        )


async def test_revise_policy(conn, model):
    with db.transaction(conn, CFG) as c:
        train(c, measure="minutes", threshold=30, estimate_policy="exclude")
        insert(c, 1, confidence="estimated")
        assert "0/30" in o.review(c, CFG, DAY)
    model.return_value = choose(
        {"command": "estimate_policy", "quote": "", "estimate": "include"}
    )
    assert "exclude → include" in await turn(conn, CFG, 1, "Include estimated time.")
    assert "Agreed" in await turn(conn, CFG, 2, "Yes.")
    with db.transaction(conn, CFG) as c:
        assert "30/30" in o.review(c, CFG, DAY)
        assert [
            v["estimate_policy"]
            for v in c.execute("SELECT * FROM objective_rules ORDER BY version")
        ] == ["exclude", "include"]


async def test_stale_prior_activity(conn, model):
    with db.transaction(conn, CFG) as c:
        train(c)
    text = "I did 25 minutes of dumbbell presses"
    model.return_value = exercise(text)
    await turn(conn, CFG, 1, text)
    assert "complete" in await turn(conn, CFG, 2, text)
    with db.transaction(conn, CFG) as c:
        activities.correct(c, "/skip 1", CFG)
    assert "1/2" in await turn(conn, CFG, 3, "Completed.")
    with db.transaction(conn, CFG) as c:
        assert c.execute("SELECT active FROM knowledge").fetchone()["active"]


FAMILY = "Activities that are fun for the family."


@pytest.mark.parametrize("similar", [True, False])
async def test_commitment(conn, model, similar):
    with db.transaction(conn, CFG) as c:
        activities.insert(
            c,
            Activity(kind="commitment", title=FAMILY, day=DAY, source_ref="existing"),
            CFG,
        )
        c.execute(
            "UPDATE commitments SET window_start=%s,due=%s",
            (o.week(CFG, DAY), o.week(CFG, DAY) + 6 * o.DAY),
        )
        if similar:
            create(c, proposal("Protect family time", "goal"))
    model.return_value = choose({"command": "complete_objective", "quote": "family"})
    msg = await turn(
        conn, CFG, 1, "I've completed the outcome for having fun with the family."
    )
    assert FAMILY in msg
    if similar:
        assert "Protect family time" in msg
        msg = await turn(
            conn, CFG, 2, "Actually that was the commitment, not the goal."
        )
        assert FAMILY in msg and "Protect" not in msg
    assert "Completed commitment" in await turn(conn, CFG, 3, "Completed.")
    assert FAMILY not in str(model.await_args_list)
    with db.transaction(conn, CFG) as c:
        assert c.execute("SELECT done FROM commitments").fetchone()["done"]
        assert not c.execute("SELECT 1 FROM weekly_outcomes").fetchone()
        assert not c.execute("SELECT 1 FROM knowledge WHERE NOT active").fetchone()
        activities.undo(c)
        assert not c.execute("SELECT done FROM commitments").fetchone()["done"]


async def test_priority_and_ordinal(conn, model):
    with db.transaction(conn, CFG) as c:
        for i in range(10):
            key = memory.store(c, "goal", f"Old goal {i}", DAY)
            owner_controls.goal(c, DAY, key, None, "achieved", {})
        create(c, proposal(FAMILY))
        create(c, proposal("Protect family time", "goal"))
    model.return_value = choose({"command": "objective_review"})
    msg = await turn(conn, CFG, 1, "Have I made progress towards my goals?")
    assert FAMILY in msg.splitlines()[0] and "/outcomes 2" in msg
    assert "Achieved" in await turn(conn, CFG, 2, "/outcomes 2")
    await turn(conn, CFG, 3, "/outcomes")
    model.return_value = choose(
        {"command": "focus_objective", "kind": "any", "ordinal": 1}
    )
    assert FAMILY in await turn(conn, CFG, 4, "Mark the first one done")
    assert "Achieved" in await turn(conn, CFG, 5, "Completed.")
    with db.transaction(conn, CFG) as c:
        assert (
            c.execute("SELECT content FROM knowledge WHERE active").fetchone()[
                "content"
            ]
            == "Protect family time"
        )


@pytest.mark.parametrize(
    "reply", ["Yes.", "Consecutive.", "Make them successive please."]
)
async def test_resume(conn, model, reply):
    start = DAY + o.DAY
    end = start + 90 * o.DAY
    p = proposal(
        "strength sessions",
        "goal",
        measure="unclear",
        adviser="fitness",
        threshold=2,
        periods=8,
        evidence="strength",
        start=str(start),
        end=str(end),
        exclude_leave=True,
        automatic=True,
    )
    model.return_value = choose(
        {"command": "define_objective", "proposal": p.model_dump()}
    )
    assert "consecutive" in await turn(
        conn,
        CFG,
        1,
        f"I want to complete two strength sessions every week for eight weeks from {start:%d %B %Y} to {end:%d %B %Y}. Exclude leave and mark it automatically.",
    )
    model.return_value = choose(
        {"command": "refine_objective", "field": "measure", "value": "consecutive"}
    )
    from app.demo import fixture

    with fixture() as restarted:
        msg = await turn(restarted, CFG, 2, reply)
        assert "2 sessions" in msg and "8 consecutive" in msg
        assert "Agreed" in await turn(restarted, CFG, 3, "Agree")
    with db.transaction(conn, CFG) as c:
        rule = o.targets(c, CFG, DAY)[0].rule
        assert rule["first_day"] == start and rule["last_day"] == end
        assert (
            rule["automatic"]
            and rule["exclude_leave"]
            and rule["periods"] == 8
            and rule["threshold"] == 2
        )


async def test_unrelated(conn, model):
    p = proposal(
        "strength",
        "goal",
        measure="unclear",
        evidence="strength",
        periods=8,
        threshold=2,
    )
    model.return_value = choose(
        {"command": "define_objective", "proposal": p.model_dump()}
    )
    await turn(conn, CFG, 1, "Track strength twice a week for eight weeks")
    text = "Spent 20 minutes reading"
    model.return_value = choose(log(activity(text)))
    assert "20 minutes" in await turn(conn, CFG, 2, text)
    await turn(conn, CFG, 3, "/new")
    with db.transaction(conn, CFG) as c:
        assert not c.execute(
            "SELECT 1 FROM conversation_turns WHERE subject ? 'objective_pending'"
        ).fetchone()
        assert not c.execute("SELECT 1 FROM objective_rules").fetchone()


async def test_quiet_and_suppression(conn, model):
    with db.transaction(conn, CFG) as c:
        train(c, threshold=1)
        c.execute(
            "INSERT INTO holidays(user_id,first_day,return_day,full_mode,release_hours,late,pause_builder) VALUES(aurora_uid(),%s,%s,true,false,false,true)",
            (DAY, DAY + o.DAY),
        )
    msg = "I did 25 minutes of dumbbell presses"
    model.return_value = exercise(msg)
    assert "complete your" not in await turn(conn, CFG, 1, msg)
    assert "Does the recorded progress" in await turn(conn, CFG, 2, "/outcomes")
    assert "stopped" in await turn(conn, CFG, 3, "Stop suggesting")
    with db.transaction(conn, CFG) as c:
        c.execute("UPDATE holidays SET full_mode=false")
    assert "complete your" not in await turn(conn, CFG, 4, msg)
    with db.transaction(conn, CFG) as c:
        assert "2/1" in o.review(c, CFG, DAY)
        assert (
            c.execute(
                "SELECT count(*) n FROM objective_links WHERE classification='measured'"
            ).fetchone()["n"]
            == 2
        )


@pytest.mark.parametrize(
    "message,kind",
    [
        ("I didn't do 25 minutes of strength training", "strength"),
        ("I did not do 25 minutes of strength training", "negated"),
        ("I plan to do 25 minutes of strength training", "planned"),
        ("If I did 25 minutes of strength training", "hypothetical"),
    ],
)
async def test_hostile_proposal(conn, model, message, kind):
    with db.transaction(conn, CFG) as c:
        train(c, threshold=1)
    model.return_value = exercise(message, kind)
    msg = await turn(conn, CFG, 1, message)
    assert "Logged" not in msg
    with db.transaction(conn, CFG) as c:
        assert not c.execute("SELECT 1 FROM activities").fetchone()
        assert "0/1" in o.review(c, CFG, DAY)


async def test_budget(conn, model):
    cfg = CFG.model_copy(update={"daily_budget": 0})
    response = await turn(conn, cfg, 1, "Spent 20 minutes walking")
    assert "20 minutes" in response
    model.assert_not_awaited()
    with db.transaction(conn, CFG) as c:
        assert c.execute("SELECT minutes FROM activities").fetchall() == [
            {"minutes": 20}
        ]


async def test_manual_evidence_and_reversal(conn, model):
    with db.transaction(conn, CFG) as c:
        train(c)
        insert(c, 1, effort_kind=None, effort_source=None)
    assert "unclassified" in await turn(conn, CFG, 1, "/evidence 1")
    assert "Recorded" in await turn(conn, CFG, 2, "Strength")
    assert "1/2" in await turn(conn, CFG, 3, "/outcomes")
    await turn(conn, CFG, 4, "/undo")
    assert "0/2" in await turn(conn, CFG, 5, "/outcomes")
    model.assert_not_awaited()


async def test_private_weekly_beats_broad_goal(conn, model):
    with db.transaction(conn, CFG) as c:
        train(c)
        create(c, proposal("Protect family time", "goal"))
        create(c, proposal("Enjoy time with the children"))
    answer = await turn(
        conn, CFG, 1, "Spent an hour playing football outside with the kids."
    )
    assert "weekly outcome" in answer and "Enjoy time" in answer
    assert "Achieved" in await turn(conn, CFG, 2, "Yes, completed.")
    with db.transaction(conn, CFG) as c:
        assert c.execute("SELECT sum(minutes) n FROM activities").fetchone()["n"] == 60
        assert (
            c.execute("SELECT count(*) n FROM knowledge WHERE active").fetchone()["n"]
            == 2
        )
        assert "0/2" in o.review(c, CFG, DAY)
    model.assert_not_awaited()


@pytest.mark.parametrize("month,day", [(3, 29), (10, 25)])
def test_week_boundary(conn, month, day):
    from datetime import UTC, date

    stamp = datetime(2026, month, day, tzinfo=CFG.zone)
    previous = date(2026, month, day) - o.DAY
    assert o.week(CFG, stamp.date()) == stamp.date()
    with db.transaction(conn, CFG) as c:
        for measure in ("frequency", "minutes"):
            create(
                c,
                proposal(
                    measure, "goal", measure=measure, evidence="strength", threshold=30
                ),
                previous,
            )
        insert(
            c,
            1,
            day=previous,
            start_at=(stamp - timedelta(minutes=15)).astimezone(UTC),
            end_at=(stamp + timedelta(minutes=15)).astimezone(UTC),
        )
        for date_, sessions in [(previous, 1), (stamp.date(), 0)]:
            results = {
                t.title: o.calculate(c, CFG, t, date_).total
                for t in o.targets(c, CFG, date_)
            }
            assert results == {"frequency": sessions, "minutes": 15}


async def test_association_correction(conn, model):
    with db.transaction(conn, CFG) as c:
        train(c)
    text = "I did 25 minutes of resistance band exercises"
    model.return_value = exercise(text)
    assert "1/2" in await turn(conn, CFG, 1, text)
    assert "Updated" in await turn(conn, CFG, 2, "/correct 1 sport none")
    assert "0/2" in await turn(conn, CFG, 3, "/outcomes")
    await turn(conn, CFG, 4, "/undo")
    assert "1/2" in await turn(conn, CFG, 5, "/outcomes")


async def test_stale_ordinal(conn, model):
    with db.transaction(conn, CFG) as c:
        create(c, proposal("Read"))
    await turn(conn, CFG, 1, "/outcomes")
    with db.transaction(conn, CFG) as c:
        c.execute("UPDATE weekly_outcomes SET revision=revision+1,title='Drink water'")
    model.return_value = choose(
        {"command": "focus_objective", "ordinal": 1, "kind": "any"}
    )
    assert "changed" in await turn(conn, CFG, 2, "Mark the first one done")
    with db.transaction(conn, CFG) as c:
        assert (
            c.execute("SELECT status FROM weekly_outcomes").fetchone()["status"]
            == "open"
        )


@pytest.mark.parametrize(
    "view,text",
    [
        ("today", "What's still outstanding today?"),
        ("week", "What's outstanding this week?"),
        ("achieved_week", "What have I achieved this week?"),
        ("behind", "Which goals are falling behind?"),
    ],
)
async def test_views(conn, model, view, text):
    with db.transaction(conn, CFG) as c:
        create(c, proposal("Today's book", "daily"))
        train(c)
        key = memory.store(c, "goal", "Closed task", DAY)
        owner_controls.goal(c, DAY, key, None, "achieved", {})
    model.return_value = choose({"command": "objective_view", "view": view})
    msg = await turn(conn, CFG, 1, text)
    assert ("Closed task" in msg) == (view == "achieved_week")
    assert ("Today's book" in msg) == (view in ("today", "week"))
    assert ("Strength routine" in msg) == (view in ("behind", "week"))


async def test_protected_rest_and_productivity(conn, model):
    with db.transaction(conn, CFG) as c:
        memory.store(c, "boundary", "Protect recovery on holiday", DAY)
        create(c, proposal("Family board games", "weekly"))
        o.complete(c, CFG, DAY, o.targets(c, CFG, DAY)[0], {})
    model.return_value = choose({"command": "productivity", "period": "today"})
    answer = await turn(conn, CFG, 1, "Was today productive?")
    assert (
        "Family board games" in answer
        and "Protect recovery" in answer
        and "achieved" in answer.lower()
    )
    assert "Family board games" not in str(
        model.call_args
    ) and "Protect recovery" not in str(model.call_args)


async def test_collision(conn, model):
    with db.transaction(conn, CFG) as c:
        for i in range(1, 9):
            memory.store(c, "goal", f"Read book {i}", DAY)
            activities.insert(
                c,
                Activity(
                    day=DAY, source_ref=str(i), kind="commitment", title=f"Buy book {i}"
                ),
                CFG,
            )
    model.side_effect = [
        choose({"command": "achieve_goal", "quote": "8", "subject": "none"}),
        verified(),
    ]
    result = await turn(conn, CFG, 1, "I've completed goal 8.")
    assert "achieved" in result.lower(), result
    with db.transaction(conn, CFG) as c:
        assert c.execute("SELECT id FROM knowledge WHERE NOT active").fetchall() == [
            {"id": 8}
        ]
        assert not c.execute("SELECT 1 FROM commitments WHERE done").fetchone()


async def test_rejection_with_new_policy(conn, model):
    with db.transaction(conn, CFG) as c:
        train(c, measure="minutes", threshold=25)
    text = "I did 25 minutes of dumbbell presses"
    model.return_value = exercise(text)
    await turn(conn, CFG, 1, text)
    assert "rejected" in await turn(conn, CFG, 2, "Unrelated")
    model.return_value = choose(
        {"command": "estimate_policy", "quote": "", "estimate": "exclude"}
    )
    await turn(conn, CFG, 3, "Please exclude estimated durations")
    assert "Agreed" in await turn(conn, CFG, 4, "Yes")
    assert "0/25" in await turn(conn, CFG, 5, "/outcomes")


async def test_prompt_withdrawal_and_manual_override(conn, model):
    with db.transaction(conn, CFG) as c:
        train(c)
    text = "I did 25 minutes of dumbbell presses"
    model.return_value = exercise(text)
    await turn(conn, CFG, 1, text)
    await turn(conn, CFG, 2, text)
    with db.transaction(conn, CFG) as c:
        activities.correct(c, "/skip 1", CFG)
    assert "changed" in await turn(conn, CFG, 3, "Completed")
    model.return_value = choose(
        {"command": "complete_objective", "quote": "Strength routine"}
    )
    await turn(conn, CFG, 4, "I have achieved the Strength routine outcome")
    assert "achieved" in await turn(conn, CFG, 5, "Completed")
    assert "evidence needs review" in await turn(conn, CFG, 6, "/outcomes")


@pytest.mark.parametrize("stale", [False, True])
async def test_evidence_menu(conn, model, stale):
    with db.transaction(conn, CFG) as c:
        insert(c, 1, title="Presses with a coach", effort_kind=None, effort_source=None)
        insert(c, 2, title="Still running", ongoing_effort=True)
    msg = await turn(conn, CFG, 1, "/evidence")
    assert "Presses with a coach" in msg and "Still running" not in msg
    if stale:
        with db.transaction(conn, CFG) as c:
            activities.correct(c, "/skip 1", CFG)
    answer = await turn(conn, CFG, 2, "1")
    assert ("changed" if stale else "personally complete") in answer
    model.assert_not_awaited()
