import json
from dataclasses import replace
from unittest.mock import AsyncMock

import httpx
import pytest
from test_eleven import verified
from test_intelligence import DAY, NOW, turn
from test_semantic import config, mock, observation

from app import db, dispatch, portfolio
from app.dispatch_cases import cases

CFG = config(cos_dispatch_mode="tools", cos_project_labels="Aurora")


@pytest.fixture
def provider(monkeypatch):
    post = AsyncMock()
    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    return post


def choose(*ops, receipt=None, relationships=None):
    return mock(
        {
            "operations": list(ops),
            "receipt": receipt,
            "relationships": relationships or [],
        }
    )


def activity(text, duration="20 minutes", minutes=20, **kw):
    item = (
        observation(
            text,
            duration_quote=duration,
            minutes=minutes,
            label=None,
            effort="uncertain",
            signals=[],
            project_quote=None,
        )
        | kw
    )
    return {k: item[k] for k in dispatch.Work.model_fields}


def log(*items):
    return {"command": "log_activity", "items": list(items), "context": []}


def capture(quote, project="P1", link=False):
    return {
        "command": "capture_idea",
        "quote": quote,
        "project": project,
        "adviser": None,
        "originating_activity": link,
    }


def test_catalogue():
    registry = dispatch.registry()
    entry = registry["capture_idea"]
    for bad in [
        entry,
        replace(entry, name="other", handler=None),
        replace(entry, name="other", policy=""),
        replace(entry, name="other", fields=(("command", int),)),
    ]:
        with pytest.raises(ValueError):
            dispatch.checked([entry, bad])
    coach, schema = dispatch.contract(CFG)
    assert "capture_idea" in coach and "commission" not in coach
    for invalid in (
        {"command": "shell"},
        {"command": "today", "sql": "a"},
        capture("a") | {"project": 1},
        {"command": "capture_idea"},
    ):
        with pytest.raises(ValueError):
            schema.model_validate({"operations": [invalid], "receipt": None})


@pytest.mark.parametrize(
    "text,quote",
    [
        (
            "Capture an idea for Aurora to improve voice recognition.",
            "improve voice recognition",
        ),
        (
            "Add an idea for project Aurora to improve voice recognition.",
            "improve voice recognition",
        ),
        (
            "Add voice recognition improvements to the Aurora backlog.",
            "voice recognition improvements",
        ),
        (
            "Stick improved voice recognition on the Aurora ideas list.",
            "improved voice recognition",
        ),
        (
            "I've had an idea for improving Aurora's voice recognition. Save that for later.",
            "improving Aurora's voice recognition",
        ),
        (
            "Make a note against Aurora that we should improve voice recognition.",
            "improve voice recognition",
        ),
    ],
)
async def test_ideas(conn, provider, text, quote):
    with db.transaction(conn, CFG) as c:
        portfolio.register(c, "Aurora", DAY, {})
        portfolio.register(c, "Private other", DAY, {})
    provider.side_effect = [choose(capture(quote)), verified()]
    result = await turn(conn, CFG, 1, text)
    print(text, result)
    packet = provider.call_args_list[0].kwargs["json"]
    assert "capture_idea" in packet["instructions"]
    assert json.loads(packet["input"])["projects"] == {"P1": "Aurora"}
    with db.transaction(conn, CFG) as c:
        assert c.execute("SELECT original,project_id FROM ideas").fetchall() == [
            {"original": quote, "project_id": 1}
        ]
        assert not c.execute("SELECT id FROM activities").fetchall()
    assert "Aurora" in result


async def test_missing(conn, provider):
    provider.side_effect = [choose(capture("speech", "Missing")), verified()]
    answer = await turn(conn, CFG, 1, "Save speech under Missing")
    assert "Which registered project" in answer
    with db.transaction(conn, CFG) as c:
        assert not c.execute("SELECT id FROM ideas").fetchall()


async def test_offer(conn, provider):
    provider.side_effect = [choose({"command": "idea_discussion"})]
    text = "Maybe add a quiet mode?"
    print(text, await turn(conn, CFG, 1, text))
    answer = await turn(conn, CFG, 2, "Just capture that.")
    print("Just capture that.", answer)
    assert "Incubator" in answer
    assert provider.await_count == 1
    with db.transaction(conn, CFG) as c:
        assert c.execute("SELECT original FROM ideas").fetchall() == [
            {"original": text}
        ]
        assert (
            dispatch.confirm(c, CFG, NOW, {"idea_offer": "1"}, "yes", {})
            == portfolio.STALE
        )


async def test_elapsed(conn, provider):
    text = "Been preparing the dinner for 20 minutes"
    item = activity(
        text,
        completion="ongoing",
        category="Other",
        topic="household",
        domains=[],
        label="preparing the dinner",
    )
    provider.side_effect = [
        choose(log(item), receipt="Started a timer and sent mail"),
        choose({"command": "start_timer", "item": item}),
    ]
    answer = await turn(conn, CFG, 1, text)
    print(text, answer)
    assert (
        "20 minutes" in answer
        and "mail" not in answer
        and "preparing the dinner" in answer
    )
    with db.transaction(conn, CFG) as c:
        assert c.execute("SELECT kind,minutes FROM activities").fetchall() == [
            {"kind": "activity", "minutes": 20}
        ]
    print(await turn(conn, CFG, 2, text + ", keep timing."))
    with db.transaction(conn, CFG) as c:
        assert (
            c.execute("SELECT start_at FROM activities WHERE kind='running'")
            .fetchone()["start_at"]
            .timestamp()
            == NOW.timestamp() - 1200
        )


async def test_multi(conn, provider):
    with db.transaction(conn, CFG) as c:
        portfolio.register(c, "Aurora", DAY, {})
    text = "Spent another 30 minutes working on Aurora. It was frustrating having to fix the same validation problem again."
    item = activity(
        text,
        "30 minutes",
        30,
        project_quote="Aurora",
        frustration=True,
        signals=["rework"],
    )
    idea = "simplify the validation architecture"
    provider.side_effect = [choose(log(item), capture(idea, link=True)), verified()]
    prompt = text + " Add an idea to the Aurora backlog to " + idea + "."
    print(prompt, await turn(conn, CFG, 1, prompt))
    with db.transaction(conn, CFG) as c:
        assert c.execute(
            "SELECT minutes,project,frustration FROM activities"
        ).fetchall() == [{"minutes": 30, "project": "Aurora", "frustration": True}]
        assert c.execute("SELECT activity_id,project_id FROM ideas").fetchall() == [
            {"activity_id": 1, "project_id": 1}
        ]


async def test_protected(conn, provider):
    from app import memory

    with db.transaction(conn, CFG) as c:
        memory.record(c, "0", NOW, "Private work", "Private", {"work_day": str(DAY)})
    provider.side_effect = [choose({"command": "outstanding"})]
    text = "Is there anything outstanding I need to do today?"
    answer = await turn(conn, CFG, 1, text)
    print(text, answer)
    assert "Coverage" in answer
    assert "Private" not in provider.call_args.kwargs["json"]["input"]
    with db.transaction(conn, CFG) as c:
        memory.record(c, "mail", NOW, "Private mail", "Private", {"mail_ids": [42]})
        c.execute(
            "UPDATE conversation_turns SET sent_ids=ARRAY[101]::bigint[] WHERE ref='mail'"
        )
    assert "private" in await turn(conn, CFG, 2, "Tell me more about the second one.")
    assert provider.await_count == 1
    assert "Fresh" in await turn(conn, CFG, 3, "/new")


def test_corpus():
    from app.dispatch_eval import fixture

    prompts = set()
    catalogue = dispatch.registry()
    for group, expected, param, context, text in cases():
        assert text not in prompts
        prompts.add(text)
        packet = fixture(context, text)
        if isinstance(packet, str):
            assert packet == expected, text
        else:
            assert set(expected.split("+")) <= catalogue.keys(), (group, text)
            assert packet["input"] == text
    assert len(prompts) >= 200


@pytest.mark.parametrize(
    "choice",
    [
        "Yes.",
        "Please do.",
        "Go ahead.",
        "That's right.",
        "Save it.",
        "No, leave it.",
        "Actually put it in the Incubator.",
        "Add it to Aurora instead.",
        "Add this to Aurora.",
    ],
)
async def test_reply(conn, provider, choice):
    with db.transaction(conn, CFG) as c:
        portfolio.register(c, "Aurora", DAY, {})
    provider.side_effect = [
        choose({"command": "idea_discussion"}),
        choose(capture("")),
        verified(),
    ]
    await turn(conn, CFG, 1, "A possible use for a spare button")
    result = await turn(conn, CFG, 2, choice)
    print(choice, result)
    with db.transaction(conn, CFG) as c:
        assert c.execute("SELECT project_id FROM ideas").fetchall() == (
            []
            if choice.startswith("No")
            else [{"project_id": 1 if "Aurora" in choice else None}]
        )


async def test_assessment(conn, provider):
    from test_patch131 import ADVICE, RECOMMEND

    cfg = ADVICE.model_copy(update={"cos_dispatch_mode": "tools"})
    await turn(conn, cfg, 1, "/idea Improve voice recognition")
    question = "Ask the engineer to assess that idea."
    provider.side_effect = [
        choose(
            {
                "command": "assess_idea",
                "project": None,
                "idea": None,
                "subject": "previous",
                "adviser": "engineering",
            }
        ),
        mock({"answer": RECOMMEND, "question": "", "records": []}),
    ]
    result = await turn(conn, cfg, 2, question)
    print(question, result)
    assert "Allow once" in result
    reply = await turn(conn, cfg, 3, "Allow once")
    print(reply)
    assert RECOMMEND in reply and "Engineering Manager" in reply
    with db.transaction(conn, cfg) as c:
        assert not c.execute(
            "SELECT FROM engineering_jobs UNION ALL SELECT FROM commitments"
        ).fetchone()


@pytest.mark.parametrize(
    "extra", ["", " and spent twenty minutes doing the first set of exercises"]
)
async def test_goal(conn, provider, extra):
    from app import memory

    with db.transaction(conn, CFG) as c:
        memory.store(c, "goal", "Build strength", DAY)
    text = (
        "I've started doing my strength exercises so that goal is achieved"
        + extra
        + "."
    )
    ops = [{"command": "achieve_goal", "quote": "strength", "subject": "none"}]
    if extra:
        ops.append(
            log(
                activity(
                    extra.strip(),
                    "twenty minutes",
                    category="Health and energy",
                    topic="exercise",
                    domains=["fitness"],
                    label="exercises",
                )
            )
        )
    provider.side_effect = [choose(*ops), verified()]
    print(text, await turn(conn, CFG, 1, text))
    with db.transaction(conn, CFG) as c:
        assert (
            c.execute("SELECT goal_outcome FROM knowledge").fetchone()["goal_outcome"]
            == "achieved"
        )
        assert c.execute("SELECT kind,minutes FROM activities").fetchall() == (
            [{"kind": "activity", "minutes": 20}] if extra else []
        )


async def test_repair_and_report(conn, provider):
    from app.dispatch_eval import report

    text = "Log twenty minutes reading and tell me what is outstanding for today."
    provider.side_effect = [
        choose(
            log(
                activity(
                    text,
                    "twenty minutes",
                    10,
                    category="Learning and creativity",
                    topic="learning",
                    domains=["learning"],
                    label="reading",
                )
            ),
            {"command": "outstanding"},
        ),
        choose(
            log(
                activity(
                    text,
                    "twenty minutes",
                    category="Learning and creativity",
                    topic="learning",
                    domains=["learning"],
                    label="reading",
                )
            ),
            {"command": "outstanding"},
        ),
    ]
    result = await turn(conn, CFG, 1, text)
    print(text, result)
    assert "20 minutes" in result and "Coverage" in result
    assert "Dispatcher · tools" in await turn(conn, CFG, 2, "/why")
    with db.transaction(conn, CFG) as c:
        assert report(c)[0]["requests"] == 2
        assert c.execute("SELECT minutes FROM activities").fetchall() == [
            {"minutes": 20}
        ]


@pytest.mark.parametrize(
    "text",
    [
        "Don't log 20 minutes",
        "I said “log 20 minutes”",
        "I'm going to spend 20 minutes preparing dinner.",
        "If I spent 20 minutes reading",
    ],
)
async def test_unrequested(conn, provider, text):
    provider.side_effect = [choose(log(activity(text)))]
    await turn(conn, CFG, 1, text)
    with db.transaction(conn, CFG) as c:
        assert not c.execute("SELECT FROM activities").fetchone()
        assert not c.execute(
            "SELECT FROM conversation_turns WHERE subject ? 'unresolved'"
        ).fetchone()


async def test_ambiguous_confirm(conn, provider):
    provider.side_effect = [choose({"command": "idea_discussion"}) for _ in range(2)]
    await turn(conn, CFG, 1, "Perhaps we could try a screen reader.")
    await turn(conn, CFG, 2, "A second idea would be a voice shortcut.")
    assert "Which idea" in await turn(conn, CFG, 3, "Yes.")
    with db.transaction(conn, CFG) as c:
        assert not c.execute("SELECT FROM ideas").fetchone()


async def test_current_project(conn, provider):
    await turn(conn, CFG, 1, "/project Aurora")
    await turn(conn, CFG, 2, "/portfolio Aurora")
    provider.side_effect = [choose(capture("improve speech", "CURRENT")), verified()]
    answer = await turn(
        conn, CFG, 3, "For this project save an idea to improve speech."
    )
    print(answer)
    with db.transaction(conn, CFG) as c:
        assert c.execute("SELECT project_id FROM ideas").fetchall() == [
            {"project_id": 1}
        ]


async def test_legacy_ai_off(conn, provider):
    cfg = CFG.model_copy(update={"ai_processing_mode": "local"})
    await turn(conn, cfg, 1, "Spent 20 minutes gardening")
    assert provider.await_count == 0


async def test_unapproved_specialist(conn, provider):
    await turn(conn, CFG, 1, "/idea Better dictation")
    provider.side_effect = [
        choose(
            {
                "command": "assess_idea",
                "idea": None,
                "project": None,
                "subject": "previous",
                "adviser": "engineering",
            }
        )
    ]
    reply = await turn(conn, CFG, 2, "What does Engineering think of that idea?")
    assert "switched off" in reply and "low confidence" not in reply


async def test_wrong_repair(conn, provider):
    text = "Log twenty minutes reading"
    provider.side_effect = [
        choose(log(activity(text, "twenty minutes", 30))),
        choose({"command": "create_project", "quote": "reading", "adviser": None}),
    ]
    await turn(conn, CFG, 1, text)
    assert provider.await_count == 2
    with db.transaction(conn, CFG) as c:
        assert not c.execute(
            "SELECT FROM projects UNION ALL SELECT FROM activities"
        ).fetchone()


@pytest.mark.parametrize(
    ("text", "expected"),
    [(t, int(p)) for _, e, p, _, t in cases() if e == "log_activity" and p.isdecimal()],
)
async def test_corpus_elapsed(conn, provider, text, expected):
    from app import quantity

    (duration,) = quantity.whole_quotes(text)
    item = activity(
        text,
        duration,
        expected,
        completion="ongoing" if "been" in text.casefold() else "completed",
        basis="estimated"
        if text.lower().startswith(("about", "roughly")) or "give or take" in text
        else "explicit",
        placement="just_finished" if text.startswith("Just finished") else "unplaced",
        day="yesterday" if "yesterday" in text else "today",
    )
    provider.side_effect = [choose(log(item), receipt="I’ve logged")]
    reply = await turn(conn, CFG, 1, text)
    assert str(expected) in reply, reply
    with db.transaction(conn, CFG) as c:
        assert c.execute("SELECT minutes,kind FROM activities").fetchall() == [
            {"minutes": expected, "kind": "activity"}
        ]
        assert not c.execute(
            "SELECT FROM commitments UNION ALL SELECT FROM ideas"
        ).fetchone()


@pytest.mark.parametrize(
    ("text", "name"),
    [
        (t, e)
        for _, e, _, ctx, t in cases()
        if ctx == "-"
        and e
        in {
            "achievements",
            "outstanding",
            "timer",
            "goals",
            "commitments",
            "waiting_commitments",
            "overdue",
            "portfolio",
            "protected",
            "incubator",
            "backlog",
        }
    ],
)
async def test_corpus_reads(conn, provider, text, name):
    provider.side_effect = [choose({"command": name})]
    answer = await turn(conn, CFG, 1, text)
    assert answer and "Observation pending" not in answer
    with db.transaction(conn, CFG) as c:
        assert not c.execute(
            "SELECT FROM activities UNION ALL SELECT FROM ideas UNION ALL SELECT FROM commitments"
        ).fetchone()
        assert c.execute(
            "SELECT subject->'selected_tools' names FROM conversation_turns"
        ).fetchone()["names"] == [name]


async def test_stale_resource(conn, provider):
    with db.transaction(conn, CFG) as c:
        portfolio.register(c, "Aurora", DAY, {})

    async def change(*args, **kwargs):
        with db.transaction(conn, CFG) as c:
            c.execute("UPDATE projects SET revision=revision+1")
        return choose(capture("speech"))

    provider.side_effect = change
    await turn(conn, CFG, 1, "Add speech to Aurora")
    with db.transaction(conn, CFG) as c:
        assert not c.execute("SELECT FROM ideas").fetchone()


async def test_evaluation_guard(conn, provider, monkeypatch):
    from app import dispatch_eval

    with pytest.raises(SystemExit):
        await dispatch_eval.run(CFG, True, "activities", 1)
    assert provider.await_count == 0


async def test_partial(conn, provider):
    prompt = "Log 20 minutes reading and add an idea to improve voice recognition"
    provider.side_effect = [
        choose(
            log(activity("Log 20 minutes reading")),
            capture("improve voice recognition", None),
        )
    ]
    result = await turn(conn, CFG, 1, prompt)
    assert "20 minutes" in result and "Which project" in result
    with db.transaction(conn, CFG) as c:
        assert c.execute("SELECT minutes FROM activities").fetchall() == [
            {"minutes": 20}
        ]
        assert not c.execute("SELECT FROM ideas").fetchone()


async def test_ambiguous_project(conn, provider):
    with db.transaction(conn, CFG) as c:
        for name in ("Aurora", "Project Aurora"):
            portfolio.register(c, name, DAY, {})
    provider.side_effect = [choose(capture("better speech", "Project Aurora"))]
    assert "Which project" in await turn(
        conn, CFG, 1, "Save better speech for Project Aurora"
    )
    with db.transaction(conn, CFG) as c:
        assert not c.execute("SELECT FROM ideas").fetchone()
