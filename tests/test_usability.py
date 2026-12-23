from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app import activities, buttons, capabilities, db, memory, menus, telegram
from app.config import Settings
from app.parsing import parse
from app.review import totals
from app.usability_demo import Chat

cfg = Settings(telegram_user_id=1001, projects="Aurora")
now = datetime(2026, 6, 14, 17, 3, tzinfo=UTC)


def talk(c):
    seq = iter(range(1, 100))
    return lambda text: activities.handle(c, text, now, cfg, next(seq))


def row(c, aid=1):
    return c.execute("SELECT * FROM activities WHERE id=%s", (aid,)).fetchone()


@pytest.mark.parametrize(
    "text,minutes,kind",
    [
        ("Spent 45 minutes walking the dog.", 45, None),
        ("Just finished a 45-minute walk.", 45, "relative"),
        ("Spent the last hour working on Aurora.", 60, "relative"),
        ("Spent the last 45 minutes walking the dog.", 45, "relative"),
        ("Worked from 23:30 to 00:15", 45, "explicit"),
        ("Spent 45 minutes reading this morning", 45, "window"),
        ("Walked about 14:00 to 14:45", 45, "estimated"),
    ],
)
def test_capture_evidence(text, minutes, kind):
    (a,) = parse(text, now, cfg)
    assert (a.minutes, a.timing_precision) == (minutes, kind)
    if kind == "relative":
        assert a.end_at == now and a.start_at == now - timedelta(minutes=minutes)
    if kind not in ("explicit", "relative"):
        assert a.start_at is a.end_at is None


def test_edit_id_undo_and_estimate(conn):
    with db.transaction(conn, cfg) as c:
        send = talk(c)
        send("Spent 45 minutes working on Aurora")
        original = row(c)
        assert "14:00–14:45" in send("/place 1 14:00")
        assert "new duration" in send("That was between 2pm and 3pm.")
        assert row(c)["minutes"] == 45
        send("yes")
        assert row(c)["minutes"] == 60
        assert "Undid timing" in send("Undo that.")
        assert row(c)["minutes"] == 45
        assert "13:15–14:00" in send("/place 1 end 14:00")
        assert "2026-06-13" in send("That was actually yesterday afternoon.")
        assert row(c)["start_at"] is None
        assert row(c)["time_window"] == "afternoon"
        send("/place 1 13/06/2026 07:00")
        send("/correct 1 50 minutes")
        for key in ("source_ref", "project", "id", "title", "source_type"):
            assert row(c)[key] == original[key]
        assert "07:00–07:50" in send("/timeline yesterday")
        assert c.execute("SELECT count(*) n FROM activities").fetchone()["n"] == 1


def test_followups_and_date(conn):
    with db.transaction(conn, cfg) as c:
        send = talk(c)
        send("Had a meeting for 30 minutes")
        assert "24-hour" in send("The meeting started at 10.")
        assert "24-hour" in send("Finished at half past eleven.")
        assert "11:00–11:30" in send("Finished at half past eleven am.")
        send("Started about an hour ago.")
        assert row(c)["estimate_start"] == now - timedelta(hours=1)
        assert row(c)["end_at"] is None
        assert "before lunch" in send("That happened before lunch.")
        send("I've been doing that for the past 30 minutes.")
        assert row(c)["end_at"] == now
        send("/place 1 23:45 00:15")
        recorded = activities.history(c, now.date(), cfg)
        for d in [now.date(), now.date() + timedelta(days=1)]:
            assert sum(totals(recorded, d, d, cfg.zone)[0].values()) == 15


@pytest.mark.parametrize("date", ["2026-03-29", "2025-10-26"])
def test_gap_fold_no_guess(conn, date):
    with db.transaction(conn, cfg) as c:
        send = talk(c)
        send("Spent 30 minutes reading")
        assert "clocks change" in send(f"/place 1 {date} 01:30")
        assert row(c)["start_at"] is None
        assert "Check" in send("/place 1 25:00 25:15")


def test_link_and_timeline(conn):
    with db.transaction(conn, cfg) as c:
        send = talk(c)
        send("Had five hours of meetings")
        send("Spent 30 minutes reporting")
        assert "Choose" in send("That was included in the five hours of meetings.")
        send("inside #1")
        assert row(c, 2)["related_id"] == 1
        assert (
            sum(
                totals(
                    activities.history(c, now.date(), cfg),
                    now.date(),
                    now.date(),
                    cfg.zone,
                )[1].values()
            )
            == 300
        )
        send("/place 1 09:00")
        send("/place 2 10:30")
        send("Spent 20 minutes reading")
        send("Spent 40 minutes coding this morning")
        (a,) = parse("Worked from 15:00 to 16:00", now, cfg)
        a.source_type, a.source_ref, a.status = "calendar", "test", "PLANNED"
        activities.insert(c, a)
        view = send("/timeline today")
        assert view.index("09:00–14:00") < view.index("10:30–11:00")
        for word in (
            "300m",
            "Estimated activities",
            "Duration recorded",
            "awaiting confirmation",
            "Potential overlaps",
            "included in",
        ):
            assert word in view
        assert "Which activity" in send("/place 5 07:00")
        assert row(c, 5)["status"] == "PLANNED"
        send("Spent 15 minutes walking; spent 10 minutes reading")
        send("Those two activities happened at the same time.")
        assert row(c, 7)["relation"] == "overlap"
        send("/undo")
        assert row(c, 7)["relation"] is None


def test_voluntary_review(conn):
    with db.transaction(conn, cfg) as c:
        send = talk(c)
        send("Spent 45 minutes walking the dog.")
        assert "without confirmed" in send("What haven’t I assigned a time to?")
        send("Review activities")
        assert "17:18–18:03" in send("Just finished")
        assert row(c)["estimate_start"] is None
        send("yes")
        assert row(c)["estimate_end"] == now and row(c)["start_at"] is None
        send("/correct 1 35 minutes")
        assert row(c)["estimate_end"] == now - timedelta(minutes=10)
        send("/reconcile")
        send("review activities")
        assert "Left as recorded" in send("stop")
        assert row(c)["minutes"] == 35


@pytest.mark.parametrize(
    "phrase,command",
    [
        ("Show me my options.", "/menu"),
        ("What can you do?", "/menu"),
        ("Show me yesterday.", "/yesterday"),
        ("How’s my week looking?", "/week"),
        ("Let's review my working day.", "/workday"),
        ("What should I delegate?", "/delegate"),
        ("What have you learned about me?", "/profile"),
        ("What are my priorities?", "/priorities"),
        ("How much AI have I used?", "/intelligence"),
        ("Why did you say that?", "/why"),
        ("Change the previous activity.", "/edit"),
        ("Switch on Chief mode.", "/mode chief"),
        ("Be less chatty.", "/mode quiet"),
    ],
)
def test_natural(phrase, command):
    assert capabilities.route(phrase) == command


def test_registry_and_availability(conn):
    assert {r["command"] for r in capabilities.native_commands()} == {
        "menu",
        "today",
        "timeline",
        "log",
        "workday",
        "ask",
        "review",
        "week",
        "settings",
        "help",
    }
    for name, cap in capabilities.REGISTRY.items():
        assert cap.examples and cap.access and cap.confirmation and cap.description
        assert capabilities.route("/" + name) == cap.handler
        assert set(cap.location) <= capabilities.HOME.keys()
    with db.transaction(conn, cfg) as c:
        for section in capabilities.HOME:
            state = {}
            menus.navigate(c, cfg, state, section)
            buttons.build(state)
            assert state["ui"]["actions"][-2:] == ["page home", "page home"]
            if section == "mail":
                assert "run email" not in state["ui"]["actions"]
            for action in state["ui"]["actions"]:
                if action.startswith("run "):
                    cap = capabilities.REGISTRY[action.split()[1]]
                    assert cap.available(cfg)
                    response = activities.respond(
                        c, cap.handler, now, cfg, 999, "text", {}, None
                    )
                    assert response and (
                        cap.name == "help" or response != capabilities.help_text(cfg)
                    )


async def test_registration():
    bot = SimpleNamespace(
        cfg=cfg,
        call=AsyncMock(
            side_effect=[
                True,
                True,
                capabilities.native_commands(),
                {"type": "commands"},
            ]
        ),
    )
    assert "matches preview True" in await capabilities.manage_menu(bot, "install")
    calls = bot.call.call_args_list
    assert [call.args[0] for call in calls] == [
        "setMyCommands",
        "setChatMenuButton",
        "getMyCommands",
        "getChatMenuButton",
    ]
    assert calls[0].kwargs["scope"] == {"type": "chat", "chat_id": 1001}
    assert calls[1].kwargs == {"chat_id": 1001, "menu_button": {"type": "commands"}}


async def test_private_button_transport(conn):
    bot = Chat(conn)
    await bot.turn("/home")
    assert len(bot.options) == 12
    data = bot.options["🕓 Timeline"]
    assert len(data.encode()) <= 64
    for owner, chat, kind in [
        (1001, 2002, "private"),
        (2002, 1001, "private"),
        (1001, 1001, "group"),
    ]:
        assert (
            telegram.allowed(
                {
                    "callback_query": {
                        "id": "x",
                        "from": {"id": owner},
                        "message": {
                            "message_id": 1,
                            "chat": {"id": chat, "type": kind},
                        },
                        "data": data,
                    }
                },
                cfg,
            )
            is None
        )
    assert not await bot.turn(data=data, mid=99)
    assert "Choose" in await bot.turn(data=data)
    assert bot.calls[-1] == "editMessageText"
    assert not await bot.turn(data=data)
    await bot.turn(">Today")
    await bot.turn(">‹ Back")
    await bot.turn(">⌂ Home")
    assert len(bot.options) == 12
    await bot.turn("Spent 45 minutes walking the dog.")
    await bot.turn(">Set time #1")
    await bot.turn(">Just finished")
    approve = bot.options["Yes"]
    mid = bot.mid
    await bot.turn(">Yes")
    assert not await bot.turn(data=approve, mid=mid)
    with db.transaction(conn, cfg) as c:
        assert row(c)["estimate_start"]
        assert (
            c.execute(
                "SELECT count(*) n FROM activity_events WHERE action='timing'"
            ).fetchone()["n"]
            == 1
        )


async def test_stale_and_minimal(conn):
    bot = Chat(conn)
    await bot.turn("Spent 20 minutes reading")
    mid, data = bot.mid, bot.options["Undo #1"]
    await bot.turn("/correct 1 45 minutes")
    assert "changed" in await bot.turn(data=data, mid=mid)
    await bot.turn("/menu")
    with db.transaction(conn, cfg) as c:
        c.execute("UPDATE conversation_turns SET occurred=occurred-interval '3 hours'")
    assert not await bot.turn(">🕓 Timeline")
    await bot.turn("Use minimal buttons")
    await bot.turn("Spent 30 minutes reading")
    assert not bot.options
    with db.transaction(conn, cfg) as c:
        assert memory.pref(c, "interaction") == "minimal" and row(c)["minutes"] == 45


async def test_delayed_message(conn):
    bot = Chat(conn)
    await bot.turn("Spent the last 45 minutes walking the dog.", stamp=now)
    with db.transaction(conn, cfg) as c:
        assert row(c)["end_at"] == now


async def test_cancel_revokes_proposal(conn):
    bot = Chat(conn)
    await bot.turn("Spent 45 minutes reading")
    await bot.turn("/place 1 15:00 16:00")
    mid, data = bot.mid, bot.options["Yes"]
    assert "Left as recorded" in await bot.turn("stop")
    assert not await bot.turn(data=data, mid=mid)
    with db.transaction(conn, cfg) as c:
        assert row(c)["minutes"] == 45


async def test_finish_clock_buttons(conn):
    bot = Chat(conn)
    await bot.turn("Spent 30 minutes in a meeting")
    assert "24-hour" in await bot.turn("Finished at half past eleven.")
    assert "11:00–11:30" in await bot.turn(">11:30")


async def test_ai_menu_needs_consent(conn):
    bot = Chat(conn)
    await bot.turn("Menu")
    await bot.turn(">🔧 Settings")
    await bot.turn(">AI processing")
    assert "provider" in await bot.turn(">Smart")
    with db.transaction(conn, cfg) as c:
        assert not memory.pref(c, "ai")
    await bot.turn(">Confirm")
    with db.transaction(conn, cfg) as c:
        assert memory.pref(c, "ai") == "smart"


def test_local_routing_ai_first(conn):
    setting = cfg.model_copy(update={"ai_processing_mode": "ai_first"})
    with db.transaction(conn, setting) as c:
        for ref, phrase in enumerate(
            (
                "Show me my options",
                "Why did you say that?",
                "How much AI have I used?",
                "Use minimal buttons",
                "Show me yesterday.",
            )
        ):
            activities.handle(c, phrase, now, setting, ref)
        assert not c.execute(
            "SELECT 1 FROM reply_metrics WHERE route IN ('ask','chat') OR reusable"
        ).fetchone()
        assert not c.execute("SELECT 1 FROM activities").fetchone()


def test_reminders_respect_limits(conn):
    from app import jobs

    with db.transaction(conn, cfg) as c:
        send = talk(c)
        send("I promised to bring the notes tomorrow")
        assert "hour" in send("Remind me about #1")
        send("Undo that")
        assert row(c)["reminder_at"] is None
        send("/remind 1")
        due = now + timedelta(hours=1)
        settings = cfg.model_copy(
            update={"morning": "off", "evening": "off", "weekly": "off"}
        )
        jobs.tick(c, settings.model_copy(update={"daily_notification_limit": 0}), due)
        jobs.tick(
            c,
            settings.model_copy(update={"quiet_start": "18:00", "quiet_end": "21:00"}),
            due,
        )
        assert not c.execute("SELECT * FROM outbox").fetchall()
        jobs.tick(c, settings, due)
        jobs.tick(c, settings, due)
        assert (
            len(
                c.execute(
                    "SELECT * FROM outbox WHERE body LIKE 'Commitment%'"
                ).fetchall()
            )
            == 1
        )


async def test_commitment_actions(conn):
    bot = Chat(conn)
    await bot.turn("I promised to bring the notes tomorrow")
    await bot.turn("Show my commitments")
    assert "hour" in await bot.turn(">Remind in 1h #1")
    await bot.turn("Show my commitments")
    assert "Updated" in await bot.turn(">Complete #1")
    assert "No open" in await bot.turn("Show my commitments")


def test_confirmation_and_link_controls(conn):
    with db.transaction(conn, cfg) as c:
        send = talk(c)
        send("Had a meeting from 14:00 to 15:00")
        send("Spent 20 minutes reporting")
        assert "Choose" in send("After my afternoon meeting.")
        send("after #1")
        assert row(c, 2)["relation"] == "after"
        assert "conflicts" in send("/place 2 14:15")
        assert "Unlink" in send("/skip 1")
        send("/place 2 unlink")
        assert "14:15" in send("/place 2 14:15")
        send("/place 2 14:00 15:00")
        assert "Left" in send("No")
        assert row(c, 2)["minutes"] == 20
        send("/place 2 morning")
        send("/undo")
        assert row(c, 2)["start_at"] and not row(c, 2)["time_window"]


def test_estimated_correction_preserves_elapsed(conn):
    with db.transaction(conn, cfg) as c:
        send = talk(c)
        send("Spent 30 minutes reading")
        send("/place 1 around 12:00")
        assert row(c)["estimate_start"] is not None and row(c)["start_at"] is None
        send("/place 1 45 minutes")
        assert row(c)["estimate_end"] - row(c)["estimate_start"] == timedelta(
            minutes=45
        )
        send("/place 1 11:00")
        assert not row(c)["estimate_start"]
        assert "Check" in send("/place 1 2026-02-30 11:00")


@pytest.mark.parametrize(
    "stamp",
    [
        datetime(2026, 3, 29, 1, 15, tzinfo=UTC),
        datetime(2026, 10, 25, 1, 15, tzinfo=UTC),
        datetime(2026, 1, 2, 0, 10, tzinfo=UTC),
    ],
)
def test_relative_transitions(stamp):
    (a,) = parse("Spent the last 45 minutes walking", stamp, cfg)
    assert a.day == (stamp - timedelta(minutes=45)).astimezone(cfg.zone).date()
    assert a.end_at - a.start_at == timedelta(minutes=45)
    assert (
        sum(totals([a], a.day, stamp.astimezone(cfg.zone).date(), cfg.zone)[0].values())
        == 45
    )


async def test_context_investigation(conn):
    bot = Chat(conn)
    await bot.turn("Spent 30 minutes reporting")
    assert "Investigating" in await bot.turn(">Investigate")
    with db.transaction(conn, cfg) as c:
        assert (
            c.execute("SELECT status FROM automation_opportunities").fetchone()[
                "status"
            ]
            == "INVESTIGATING"
        )


async def test_registration_status_and_remove():
    bot = SimpleNamespace(
        cfg=cfg,
        call=AsyncMock(
            side_effect=[[], {"type": "default"}, True, True, [], {"type": "default"}]
        ),
    )
    await capabilities.manage_menu(bot, "status")
    await capabilities.manage_menu(bot, "remove")
    assert [a.args[0] for a in bot.call.call_args_list] == [
        "getMyCommands",
        "getChatMenuButton",
        "deleteMyCommands",
        "setChatMenuButton",
        "getMyCommands",
        "getChatMenuButton",
    ]


def test_unplaced_explicit_day_paging(conn):
    with db.transaction(conn, cfg) as c:
        send = talk(c)
        for _ in range(9):
            send("Spent 20 minutes reading yesterday")
        assert "No more" in send("/unplaced today")
        assert "#9 " in send("/unplaced yesterday")
        assert "#1 " in send("Next page")
        assert "Left as recorded" in send("Review later")
        assert not c.execute(
            "SELECT * FROM activities WHERE start_at IS NOT NULL"
        ).fetchall()
