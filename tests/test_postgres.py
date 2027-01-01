import os
import subprocess
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import psycopg
import pytest

from app import activities, ai, calendar_sync, jobs, telegram, worker
from app.config import Settings
from app.db import transaction
from app.demo import fixture

cfg = Settings(telegram_user_id=1001)
now = datetime(2026, 6, 14, 17, tzinfo=UTC)
day = now.date()


def psql(*args):
    subprocess.run(["psql", "-Xq", "-v", "ON_ERROR_STOP=1", *args], check=True)


def test_history_and_rls(conn):
    assert not conn.execute("SELECT * FROM users").fetchall()
    with transaction(conn, cfg) as c:
        assert len(c.execute("SELECT * FROM users").fetchall()) == 1
        assert len(c.execute("SELECT * FROM daily_checkins").fetchall()) == 1
        assert len(c.execute("SELECT * FROM daily_reflections").fetchall()) == 1
        assert not c.execute("SELECT * FROM memories").fetchall()
    with (
        pytest.raises(psycopg.errors.InsufficientPrivilege),
        transaction(conn, cfg) as c,
    ):
        c.execute("INSERT INTO projects(user_id,name) VALUES(2,'invalid')")
    with (
        pytest.raises(PermissionError),
        transaction(conn, Settings(telegram_user_id=2002)),
    ):
        pass
    assert not conn.execute("SELECT * FROM users").fetchall()


def update(uid=77):
    return {
        "update_id": uid,
        "message": {
            "from": {"id": 1001},
            "chat": {"id": 1001, "type": "private"},
            "date": now.timestamp(),
            "text": "Spent 20 minutes on reports",
        },
    }


async def test_recovery(conn):
    batch = [update(), update()]
    bot = SimpleNamespace(cfg=cfg, call=AsyncMock(return_value=batch))
    await worker.receive(conn, bot)
    with fixture() as second:
        await worker.receive(second, bot)
        assert bot.call.call_args.kwargs["offset"] == 78
        assert await worker.process(second, bot)
        assert not await worker.process(second, bot)
        assert await worker.deliver(second, bot)
    with transaction(conn, cfg) as c:
        assert len(activities.history(c, day, cfg)) == 1


def test_rollback(conn):
    with pytest.raises(psycopg.OperationalError), transaction(conn, cfg) as c:
        telegram.ingest(c, [update()], cfg)
        raise psycopg.OperationalError()
    with transaction(conn, cfg) as c:
        assert telegram.offset(c) == 0


async def test_lock(conn):
    conn.execute("SELECT pg_advisory_lock(481053)")
    with fixture() as other, pytest.raises(RuntimeError, match="Another worker"):
        await worker.session(other, None, None)


@pytest.mark.parametrize(
    "key,value",
    [
        ("from", {"id": 99}),
        ("from", None),
        ("chat", {"id": 1001, "type": "group"}),
        ("chat", {"type": "private", "id": 0}),
    ],
)
def test_unauthorized(conn, key, value):
    msg = update()
    msg["message"][key] = value
    with transaction(conn, cfg) as c:
        telegram.ingest(c, [msg], cfg)
        assert not c.execute("SELECT * FROM personal_logs").fetchall()
        assert telegram.offset(c) == 78


def test_correct(conn):
    with transaction(conn, cfg) as c:

        def log(text, n):
            return activities.handle(c, text, now + timedelta(minutes=n), cfg, n)

        log("Started working on Aurora.", 0)
        log("Finished Aurora work now.", 45)
        assert activities.history(c, day, cfg)[0].minutes == 45
        log("Actually that only lasted 30 minutes.", 46)
        assert activities.history(c, day, cfg)[0].minutes == 30
        log("/undo", 47)
        assert activities.history(c, day, cfg)[0].minutes == 45
        log("/category 1 Administration", 48)
        assert activities.history(c, day, cfg)[0].category == "Administration"
        log("/undo", 49)
        assert activities.history(c, day, cfg)[0].category == "Software development"


def test_preferences_and_queries(conn):
    with transaction(conn, cfg) as c:
        for i, text in enumerate(
            [
                "Spent 20 minutes on reports",
                "/category 1 Strategic work",
                "Spent 20 minutes on weekly figures",
                "I promised to call on Thursday",
            ]
        ):
            activities.handle(c, text, now, cfg, i)
        assert activities.history(c, day, cfg)[1].category == "Strategic work"
        assert "Thursday" in activities.handle(
            c, "What have I promised people?", now, cfg, 5
        )
        assert "Estimated" in activities.handle(c, "/week", now, cfg, 6)
        assert activities.handle(c, "/dismiss reporting", now, cfg, 7) == "DISMISSED"
        assert "Estimated" not in activities.handle(c, "/week", now, cfg, 8)
        activities.handle(c, "/done 3", now, cfg, 9)
        assert not activities.promises(c)


def test_calendar(conn):
    data = Path("tests/week.ics").read_bytes()
    with transaction(conn, cfg) as c:
        for _ in range(2):
            calendar_sync.store(
                c, calendar_sync.expand(data, "work", day - timedelta(days=7), day, cfg)
            )
        rows = activities.history(c, day, cfg)
        assert len(rows) == 2
        activities.handle(c, f"/confirm {rows[-1].id}", now, cfg, 1)
        assert "Timed" in activities.report(c, day, cfg, "today")


def test_jobs(conn):
    with transaction(conn, cfg) as c:
        for _ in range(2):
            jobs.tick(c, cfg, now)
        assert len(c.execute("SELECT * FROM outbox").fetchall()) == 1
        assert (
            c.execute("SELECT job FROM scheduled_job_runs").fetchone()["job"]
            == "weekly"
        )


async def test_outage(conn, monkeypatch):
    settings = Settings(telegram_user_id=1001, openai_api_key="fixture", daily_budget=1)
    with transaction(conn, cfg) as c:
        activities.handle(c, "Something unusual", now, cfg, 1)
    monkeypatch.setattr(
        httpx.AsyncClient, "post", AsyncMock(side_effect=httpx.ConnectError("offline"))
    )
    await ai.interpret(conn, settings)
    with transaction(conn, cfg) as c:
        assert (
            c.execute("SELECT attempts FROM interpretation_queue").fetchone()[
                "attempts"
            ]
            == 1
        )
        assert activities.history(c, day, cfg)[0].title == "Something unusual"


async def test_budget(conn, monkeypatch):
    settings = Settings(
        telegram_user_id=1001, openai_api_key="fixture", daily_budget=Decimal(".05")
    )
    response = httpx.Response(
        200,
        request=httpx.Request("POST", "https://example.invalid"),
        json={"text": "Spent 20 minutes working"},
    )
    mock = AsyncMock(return_value=response)
    monkeypatch.setattr(httpx.AsyncClient, "post", mock)
    for _ in range(2):
        await ai.request(conn, settings, "voice:1", audio=b"demo")
    with pytest.raises(ai.Deferred):
        await ai.request(conn, settings, "voice:2", audio=b"demo")
    assert mock.call_count == 1


async def test_voice_pipeline(conn):
    bot = SimpleNamespace(
        cfg=cfg, voice=AsyncMock(return_value="Spent 55 minutes on football")
    )
    msg = update()
    del msg["message"]["text"]
    msg["message"]["voice"] = {"file_id": "fixture", "duration": 1}
    with transaction(conn, cfg) as c:
        telegram.ingest(c, [msg], cfg)
    await worker.process(conn, bot)
    with transaction(conn, cfg) as c:
        assert activities.history(c, day, cfg)[0].minutes == 55


def test_backup_restore(conn, tmp_path):
    from app.correspondence import store
    from app.mailopoly import Message
    from app.passive_demo import NOW, inbox, settings

    with transaction(conn, cfg) as c:
        store(c, Message(**inbox().rows[0]), settings(), NOW)
        from app import portfolio

        portfolio.command(c, cfg, now, "/bootstrap apply backlog", {}, 1, "text")
        activities.handle(c, "/workday two hours strategy", now, settings(), 1)
        activities.handle(
            c, "/experiments start trial | reason | baseline | goal", now, settings(), 2
        )
        activities.handle(c, "My main priority today is Test", now, settings(), 3)
        activities.handle(c, "I will call today", now, settings(), 4)
        activities.handle(c, "I've decided to delegate reporting", now, settings(), 5)
        activities.handle(c, "yes", now, settings(), 6)
        c.execute(
            "INSERT INTO holidays(user_id,first_day,return_day,full_mode,release_hours,late,pause_builder) VALUES(aurora_uid(),current_date+365,current_date+366,false,false,false,false)"
        )
        c.execute(
            """INSERT INTO engineering_jobs(user_id,brief,policy,created_at) VALUES(aurora_uid(),'{}','{}',now())"""
        )
        jobs.tick(c, settings(), now)
    subprocess.run(["scripts/backup.sh", "--fixture"], check=True)
    backup = next(Path(os.environ["AURORA_FIXTURE"]).glob("aurora-*.dump"))
    assert backup.stat().st_mode & 0o077 == 0
    assert subprocess.run(["scripts/restore.sh", backup], check=False).returncode != 0
    output = subprocess.check_output(
        [
            "scripts/restore.sh",
            "--trust-dump",
            backup,
            "--export-data",
            tmp_path / "transfer.dump",
        ]
    )
    assert (
        b"experiments|1" in output
        and b"reply_metrics|6" in output
        and b"daily_plans|1" in output
        and b"decisions|1" in output
        and b"holidays|1" in output
        and b"engineering_jobs|1" in output
        and b"ideas|3" in output
        and b"attention|1" in output
        and b"proactive_runs|1" in output
        and b"follow_ups|1" in output
        and b"work_checkins|1" in output
        and b"checkins|2" in output
        and b"PASS" in output
    )


async def test_expired_briefing(conn):
    with transaction(conn, cfg) as c:
        jobs.tick(c, cfg, datetime(2020, 1, 1, 7, tzinfo=UTC))
        assert (
            c.execute("SELECT expires_at FROM outbox").fetchone()["expires_at"].hour
            == 8
        )
    bot = SimpleNamespace(cfg=cfg, call=AsyncMock())
    assert not await worker.deliver(conn, bot)
    bot.call.assert_not_called()


def test_partial_migration_safe(conn):
    assert (
        subprocess.run(
            ["psql", "-Xq", "-v", "owner_id=2002", "-f", "sql/bind.sql"], check=False
        ).returncode
        != 0
    )
    with transaction(conn, cfg) as c:
        assert c.execute("SELECT aurora_uid()").fetchone()["aurora_uid"] == 1


async def test_successful_interpretation(conn, monkeypatch):
    settings = Settings(telegram_user_id=1001, openai_api_key="fixture", daily_budget=1)
    with transaction(conn, cfg) as c:
        activities.handle(c, "New thought", now, cfg, 10)
    response = httpx.Response(
        200,
        request=httpx.Request("POST", "https://example.invalid"),
        json={
            "output": [
                {
                    "content": [
                        {
                            "type": "output_text",
                            "text": '{"kind":"idea","category":"Learning and creativity"}',
                        }
                    ]
                }
            ],
            "usage": {"total_tokens": 18},
        },
    )
    monkeypatch.setattr(httpx.AsyncClient, "post", AsyncMock(return_value=response))
    await ai.interpret(conn, settings)
    with transaction(conn, cfg) as c:
        a = activities.history(c, day, cfg)[0]
        assert a.kind == "idea" and a.status == "INFERRED" and a.minutes is None
        assert c.execute("SELECT tokens FROM ai_usage").fetchone()["tokens"] == 18


async def test_webhook_ingest(conn, monkeypatch):
    from app import db
    from app.main import app

    monkeypatch.setattr(
        Settings,
        "load",
        lambda: Settings(
            telegram_user_id=1001, transport="webhook", webhook_secret="fixture"
        ),
    )
    monkeypatch.setattr(db, "connect", fixture)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://local"
    ) as client:
        for _ in range(2):
            response = await client.post(
                "/webhooks/telegram",
                json=update(),
                headers={"X-Telegram-Bot-Api-Secret-Token": "fixture"},
            )
            assert response.status_code == 200
    with transaction(conn, cfg) as c:
        assert len(c.execute("SELECT * FROM personal_logs").fetchall()) == 1
        assert telegram.offset(c) == 0


def test_raw_retention(conn):
    with transaction(conn, cfg) as c:
        msg = update()
        msg["message"]["date"] = 1577836800
        telegram.ingest(c, [msg], cfg)
        jobs.tick(c, cfg, now)
        assert c.execute("SELECT payload FROM personal_logs").fetchone()["payload"]
        c.execute("UPDATE personal_logs SET processed=true")
        jobs.tick(c, cfg, now)
        assert (
            c.execute("SELECT payload FROM personal_logs").fetchone()["payload"] is None
        )


def test_backup_failure_keeps_previous(conn, tmp_path):
    subprocess.run(["scripts/backup.sh", "--fixture"], check=True)
    files = list(Path(os.environ["AURORA_FIXTURE"]).glob("aurora-*.dump"))
    fake = tmp_path / "pg_dump"
    fake.write_text("#!/bin/sh\nexit 1\n")
    fake.chmod(0o700)
    result = subprocess.run(
        ["scripts/backup.sh", "--fixture"],
        env={**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}"},
        check=False,
    )
    assert result.returncode != 0
    assert files and all(f.exists() for f in files)


async def test_estimated_cost_and_cap(conn, monkeypatch):
    settings = Settings(
        telegram_user_id=1001,
        openai_api_key="fixture",
        daily_budget=".10",
        input_usd_per_million="1",
        output_usd_per_million="2",
    )
    answer = '{"kind":"idea","category":"Other"}'
    response = httpx.Response(
        200,
        request=httpx.Request("POST", "https://example.invalid"),
        json={
            "output": [{"content": [{"type": "output_text", "text": answer}]}],
            "usage": {"input_tokens": 100, "output_tokens": 20, "total_tokens": 120},
        },
    )
    monkeypatch.setattr(httpx.AsyncClient, "post", AsyncMock(return_value=response))
    await ai.request(conn, settings, "note:10", text="An idea")
    with transaction(conn, cfg) as c:
        assert c.execute("SELECT estimated_usd FROM ai_usage").fetchone()[
            "estimated_usd"
        ] == Decimal(".00014")
    settings.input_usd_per_million = Decimal(1000)
    with pytest.raises(ai.Deferred):
        await ai.request(conn, settings, "note:11", text="Second idea")


def includes(sql):
    # A candidate workspace can contain spaces. Quote each psql filename.
    prefix = str(Path("sql").resolve()).replace("'", "''")
    return "\n".join(
        f"\\ir '{prefix}/{line[4:]}'" if line.startswith("\\ir ") else line
        for line in sql.split("\n")
    )


def create_database(request, name):
    subprocess.run(["createdb", name], check=True)
    request.addfinalizer(lambda: subprocess.run(["dropdb", name], check=True))


def test_legacy_transfer(conn, tmp_path, request):
    archive = tmp_path / "legacy.dump"
    create_database(request, "daily_habits_legacy")
    psql(
        "-d",
        "daily_habits_legacy",
        "-f",
        "sql/schema.sql",
        "-c",
        "INSERT INTO users(channel,channel_user_id) VALUES('telegram','1001')",
    )
    subprocess.run(["pg_dump", "-Fc", "-f", archive, "daily_habits_legacy"], check=True)
    transfer = tmp_path / "transfer.dump"
    output = subprocess.check_output(
        ["scripts/restore.sh", "--trust-dump", archive, "--export-data", transfer]
    )
    assert b"users|1" in output and b"rehearsed" in output
    toc = subprocess.check_output(["pg_restore", "-l", transfer])
    assert (
        b"SEQUENCE SET public users_id_seq" in toc
        and b"TABLE DATA public outbox" not in toc
    )


def test_offset_after_idle(conn):
    with transaction(conn, cfg) as c:
        telegram.ingest(c, [update(1000000)], cfg)
        c.execute(
            "UPDATE integration_sync_state SET updated_at=now()-interval '8 days'"
        )
        assert telegram.offset(c) == 0
        telegram.ingest(c, [update(3)], cfg)
        assert telegram.offset(c) == 4


async def test_long_coaching_delivery_resumes_after_failure(conn, monkeypatch):
    settings = Settings(
        telegram_user_id=1001, coaching=True, openai_api_key="fixture", daily_budget=1
    )
    answer = "First paragraph. " * 200 + "\n\n" + "Next steps. " * 500
    response = httpx.Response(
        200,
        request=httpx.Request("POST", "https://example.invalid"),
        json={"output": [{"content": [{"type": "output_text", "text": answer}]}]},
    )
    post = AsyncMock(return_value=response)
    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    with transaction(conn, settings) as c:
        activities.handle(
            c, "/coach leadership How should I delegate?", now, settings, 42
        )
    await ai.interpret(conn, settings)
    assert post.call_args.kwargs["json"]["max_output_tokens"] == 4096
    bot = SimpleNamespace(
        cfg=settings,
        call=AsyncMock(side_effect=[True, httpx.ConnectError("offline"), True, True]),
    )
    assert await worker.deliver(conn, bot)
    with fixture() as resumed:
        for _ in range(3):
            with transaction(resumed, settings) as c:
                c.execute("UPDATE outbox SET retry_at=now()")
            assert await worker.deliver(resumed, bot)
        assert not await worker.deliver(resumed, bot)
    chunks = [call.kwargs["text"] for call in bot.call.call_args_list]
    assert chunks[1] == chunks[2]
    assert chunks[0] + chunks[2] + chunks[3] == answer


@pytest.mark.parametrize(
    "message,expected",
    [
        ("Just spent 45 minutes walking the dog.", "45 minutes"),
        (
            "Spent an hour preparing tomorrow's leadership meeting.",
            "meeting preparation",
        ),
        (
            "Spent two hours watching my daughter play football. Really enjoyed it.",
            "family",
        ),
        ("Started working on Aurora.", "tracking"),
        ("Spent 20 minutes on email; Spent 35 minutes running", "35 minutes"),
        ("I promised to call on Thursday", "promise"),
        ("Could we use AI to compare two specifications?", "idea"),
        ("I feel exhausted", "low"),
        ("I completed a proposal", "achievement"),
        ("Another 40 minutes chasing people for updates.", "updates"),
        ("Could delegate scheduling to Alex", "handover"),
        ("I want to protect Saturday mornings for family.", "protected"),
        ("I want to spend less time on administration.", "goal"),
        ("My main priority this week is Aurora.", "priority"),
        ("My long-term ambition is building a company.", "ambition"),
        ("Put Football Team Planner on hold.", "paused"),
        ("Be a bit less chatty.", "quiet"),
        ("Challenge me more.", "chief"),
        ("Don't ask so many questions.", "quiet"),
        ("Be more proactive about suggesting automations.", "chief"),
        ("Just log things for the rest of today.", "midnight"),
        ("Remember that I prefer early meetings.", "remember"),
        ("What have I done today?", "nothing"),
        ("How much time have I spent working on Aurora?", "timed"),
        ("What did I do last Thursday?", "nothing"),
        ("What is frustrating me most?", "evidence"),
        ("How many hours have I spent in meetings this week?", "excluded"),
        ("What should I delegate?", "opportunity"),
        ("What work am I repeating?", "evidence"),
        ("Where am I wasting time?", "evidence"),
        ("How does this week compare with last week?", "week"),
        ("What have I committed to?", "promises"),
        ("What am I neglecting?", "priorities"),
        ("What should I focus on tomorrow?", "morning"),
        ("Have I made progress against my priorities?", "priorities"),
        ("What could I automate to save five hours a week?", "verified"),
        ("What have I enjoyed most recently?", "evidence"),
        ("Yes.", "which"),
        ("No.", "which"),
        ("The second one.", "which"),
        ("Actually yesterday.", "which"),
        ("Can you expand on that?", "which"),
        ("/version", "0.16.0"),
        ("/mode", "balanced"),
        ("/status", "configured" if cfg.daily_budget else "disabled"),
    ],
)
def test_conversation_quality(conn, message, expected):
    with transaction(conn, cfg) as c:
        response = activities.handle(c, message, now, cfg, 1)
        assert (
            expected in response.lower()
            and "Saved #" not in response
            and len(response) < 500
        )
        if message.endswith("?") and not message.startswith("Could we"):
            assert not activities.history(c, day, cfg)


def test_followup_after_restart(conn):
    with transaction(conn, cfg) as c:
        assert "gather" in activities.handle(
            c, "Spent an hour preparing the weekly report.", now, cfg, 1, incoming=61
        )
    with fixture() as fresh, transaction(fresh, cfg) as c:
        response = activities.handle(c, "Gathering it. About 80%.", now, cfg, 2)
        assert "48" in response and "12" in response
        assert len(activities.history(c, day, cfg)) == 1
        activities.handle(c, "Spent 20 minutes walking the dog", now, cfg, 3)
        assert "Which" in activities.handle(
            c, "Actually the report was 30 minutes", now, cfg, 4
        )
        activities.handle(c, "It was 45 minutes.", now, cfg, 5, reply=61)
        assert [a.minutes for a in activities.history(c, day, cfg)] == [45, 20]
        activities.handle(
            c, "Actually it was 5 minutes", now + timedelta(hours=3), cfg, 6
        )
        assert [a.minutes for a in activities.history(c, day, cfg)] == [45, 20]


def test_strategy_modes_and_memory(conn):
    with transaction(conn, cfg) as c:
        activities.handle(c, "/mode chief", now, cfg, 1)
        activities.handle(c, "Just log things for the rest of today.", now, cfg, 2)
    with fixture() as fresh, transaction(fresh, cfg) as c:
        assert "Quiet" in activities.handle(c, "/mode", now, cfg, 3)
        later = now + timedelta(days=1)
        assert "Chief" in activities.handle(c, "/mode", later, cfg, 4)
        activities.handle(c, "My main priority this week is Aurora", later, cfg, 5)
        assert "Aurora" in activities.handle(c, "Another app idea", later, cfg, 6)
        activities.handle(c, "/remember Like tea", later, cfg, 7)
        assert "Remove" in activities.handle(c, "/forget Like tea", later, cfg, 8)
        activities.handle(c, "Yes", later, cfg, 9)
        assert "tea" not in activities.handle(c, "/memory", later, cfg, 10)
        activities.handle(c, "I want to spend less time on admin", later, cfg, 11)
        activities.handle(c, "Pause that goal.", later, cfg, 12)
        assert "admin" not in activities.handle(c, "/goals", later, cfg, 13)


def test_rejection_and_interruption(conn):
    with transaction(conn, cfg) as c:

        def say(n, s):
            return activities.handle(c, s, now, cfg, n)

        assert "?" in say(1, "Another 40 minutes chasing weekly updates for reports")
        say(2, "By email")
        assert "investigation" in say(3, "Missing numbers")
        assert "won’t" in say(4, "Don't suggest that again.")
        assert "?" not in say(5, "Another 40 minutes chasing reports")
        assert (
            c.execute("SELECT count(*) AS n FROM automation_opportunities").fetchone()[
                "n"
            ]
            == 1
        )
        assert len(activities.history(c, day, cfg)) == 2


async def test_late_result_and_monthly_budget(conn, monkeypatch):
    settings = Settings(
        telegram_user_id=1001,
        openai_api_key="fixture",
        daily_budget=1,
        monthly_budget=".05",
    )
    with transaction(conn, cfg) as c:
        activities.handle(c, "Unusual note", now, cfg, 1)

    async def delayed(*args, **kwargs):
        assert conn.info.transaction_status == psycopg.pq.TransactionStatus.IDLE
        with fixture() as other, transaction(other, cfg) as c:
            activities.handle(c, "/category 1 Administration", now, cfg, 2)
        return httpx.Response(
            200,
            request=httpx.Request("POST", "https://example.invalid"),
            json={
                "output": [
                    {
                        "content": [
                            {
                                "type": "output_text",
                                "text": '{"kind":"idea","category":"Other"}',
                            }
                        ]
                    }
                ]
            },
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", delayed)
    await ai.interpret(conn, settings)
    with transaction(conn, cfg) as c:
        assert activities.history(c, day, cfg)[0].category == "Administration"
    with pytest.raises(ai.Deferred):
        await ai.request(conn, settings, "other", text="test")


async def test_advice_contract(conn, monkeypatch):
    settings = Settings(
        telegram_user_id=1001, openai_api_key="fixture", daily_budget=1, coaching=True
    )
    msg = update()
    msg["message"]["text"] = "How should I organise client calls?"
    with transaction(conn, cfg) as c:
        telegram.ingest(c, [msg], settings)
    response = httpx.Response(
        200,
        request=httpx.Request("POST", "https://example.invalid"),
        json={
            "output": [
                {
                    "content": [
                        {
                            "type": "output_text",
                            "text": '{"intent":"delegate","confidence":"high","response_type":"suggestion","evidence":"question","next_step":"handover"}',
                        }
                    ]
                }
            ]
        },
    )
    monkeypatch.setattr(httpx.AsyncClient, "post", AsyncMock(return_value=response))
    await worker.process(conn, SimpleNamespace(cfg=settings))
    with transaction(conn, cfg) as c:
        replies = c.execute("SELECT body FROM outbox").fetchall()
        assert len(replies) == 1 and "delegate" in replies[0]["body"]
        assert not activities.history(c, day, cfg)


def test_week_one_upgrade(conn, tmp_path, request):
    create_database(request, "week_one")
    script = Path("sql/migrate.sql").read_text()
    previous = script.split(
        "SELECT NOT EXISTS (SELECT FROM aurora_versions WHERE version=8)"
    )[0]
    # Resolve the unchanged Week 1 includes relative to the fixture migration.
    file = tmp_path / "previous.sql"
    file.write_text(includes(previous) + "COMMIT;")
    psql(
        "-d",
        "week_one",
        "-f",
        str(file),
        "-v",
        "owner_id=1001",
        "-f",
        "sql/bind.sql",
        "-c",
        "INSERT INTO integration_sync_state(user_id,name,cursor_value) VALUES(1,'poll',98)",
    )
    for _ in range(2):
        psql("-d", "week_one", "-f", "sql/migrate.sql")
    assert (
        subprocess.check_output(
            [
                "psql",
                "-XAt",
                "-d",
                "week_one",
                "-c",
                "SELECT max(version),(SELECT cursor_value FROM integration_sync_state) FROM aurora_versions",
            ]
        ).strip()
        == b"22|98"
    )


def test_duplicate_concurrent_turn(conn):
    from concurrent.futures import ThreadPoolExecutor

    def deliver_once(_):
        with fixture() as fresh, transaction(fresh, cfg) as c:
            return activities.handle(c, "Spent 25 minutes on reports", now, cfg, 123)

    with ThreadPoolExecutor(max_workers=2) as pool:
        a, b = pool.map(deliver_once, range(2))
    assert a == b
    with transaction(conn, cfg) as c:
        assert len(activities.history(c, day, cfg)) == 1


def test_repeated_research_available_immediately(conn):
    with transaction(conn, cfg) as c:
        for ref in (101, 102):
            activities.handle(
                c, "Spent 20 minutes researching suppliers", now, cfg, ref
            )
        response = activities.handle(c, "/delegate", now, cfg, 103)
        assert "research" in response.lower()


def test_skip_repeated_empty_briefing(conn):
    morning = datetime(2026, 1, 1, 7, tzinfo=UTC)
    with transaction(conn, cfg) as c:
        jobs.tick(c, cfg, morning)
        jobs.tick(c, cfg, morning + timedelta(days=1))
        assert (
            c.execute("SELECT count(*) n FROM conversation_turns").fetchone()["n"] == 1
        )


def test_sync_and_replays_preserve_activity_numbers(conn):
    data = Path("tests/week.ics").read_bytes()
    items = calendar_sync.expand(data, "work", day - timedelta(days=7), day, cfg)
    with transaction(conn, cfg) as c:
        calendar_sync.store(c, items)
        # Count explicit cancellations as well as visible instances.
        before = c.execute("SELECT count(*) n FROM activities").fetchone()["n"]
        assert before == len(items)
        for _ in range(5):
            calendar_sync.store(c, items)
        moved = next(a for a in items if not a.cancelled)
        moved.title = "Rescheduled planning session"
        calendar_sync.store(c, [moved])
        assert (
            c.execute(
                "SELECT title FROM activities WHERE id=%s", (moved.id,)
            ).fetchone()["title"]
            == moved.title
        )
        activities.handle(c, "Spent 20 minutes writing", now, cfg, 101)
        # Simulate a replay after short-lived conversation history has expired.
        c.execute("DELETE FROM conversation_turns")
        activities.handle(c, "Spent 20 minutes writing", now, cfg, 101)
        activities.handle(c, "Spent 30 minutes reading", now, cfg, 102)
        assert [
            r["id"]
            for r in c.execute(
                "SELECT id FROM activities WHERE source_type='text' ORDER BY id"
            )
        ] == [before + 1, before + 2]


def test_concurrent_calendar_import_allocates_once(conn):
    from concurrent.futures import ThreadPoolExecutor

    data = Path("tests/week.ics").read_bytes()

    def sync(_):
        items = calendar_sync.expand(data, "work", day - timedelta(days=7), day, cfg)
        with fixture() as fresh, transaction(fresh, cfg) as c:
            calendar_sync.store(c, items)
        return len(items)

    with ThreadPoolExecutor(max_workers=2) as pool:
        count, _ = pool.map(sync, range(2))
    with transaction(conn, cfg) as c:
        activities.handle(c, "Spent 30 minutes reading", now, cfg, 103)
        assert (
            c.execute("SELECT id FROM activities WHERE source_type='text'").fetchone()[
                "id"
            ]
            == count + 1
        )


def test_day_two_upgrade(conn, tmp_path, request):
    create_database(request, "day_two")
    script = (
        Path("sql/migrate.sql")
        .read_text()
        .split("SELECT NOT EXISTS (SELECT FROM aurora_versions WHERE version=9)")[0]
    )
    previous = tmp_path / "daytwo.sql"
    previous.write_text(includes(script) + "COMMIT;")
    psql(
        "-d",
        "day_two",
        "-f",
        str(previous),
        "-v",
        "owner_id=1001",
        "-f",
        "sql/bind.sql",
        "-c",
        """
        INSERT INTO knowledge(user_id,kind,content) VALUES(1,'priority','Earlier');
        INSERT INTO activities(user_id,source_type,source_ref,title,day,category,status,kind,topic)
        VALUES (1,'text','old','Keep',current_date,'Other','CONFIRMED','commitment','old');
        INSERT INTO commitments(user_id,activity_id) VALUES (1,1);
        INSERT INTO integration_sync_state(user_id,name,cursor_value) VALUES (1,'poll',123);
        INSERT INTO outbox(user_id,body) VALUES (1,'Unsent');
        INSERT INTO conversation_turns(user_id,ref,occurred,subject) VALUES (1,'turn',now(),'{}');""",
    )
    for _ in range(2):
        psql("-d", "day_two", "-f", "sql/migrate.sql")
    assert (
        subprocess.check_output(
            [
                "psql",
                "-XAt",
                "-d",
                "day_two",
                "-c",
                """SELECT
        (SELECT max(version) FROM aurora_versions),telegram_id,title,done,content,ref,cursor_value,body,keyboard IS NULL,
        (SELECT count(*) FROM work_checkins),(SELECT count(*) FROM email_progress)
        FROM aurora_owner,activities,commitments,knowledge,conversation_turns,integration_sync_state,outbox""",
            ]
        ).strip()
        == b"22|1001|Keep|f|Earlier|turn|123|Unsent|t|0|0"
    )


@pytest.mark.parametrize(
    "table",
    [
        "attention",
        "ideas",
        "incidents",
        "weekly_outcomes",
        "objective_rules",
        "objective_links",
        "proactive_runs",
        "daily_plans",
        "decisions",
        "engineering_jobs",
        "holidays",
        "reply_metrics",
        "experiments",
        "work_checkins",
        "email_sources",
        "follow_ups",
        "email_progress",
        "email_runs",
        "email_seen",
    ],
)
def test_passive_rls(conn, table):
    with transaction(conn, cfg) as c:
        row = c.execute(
            "SELECT relrowsecurity,relforcerowsecurity FROM pg_class WHERE relname=%s",
            (table,),
        ).fetchone()
        assert all(row.values())
    with (
        pytest.raises(psycopg.errors.InsufficientPrivilege),
        transaction(conn, cfg) as c,
    ):
        c.execute(
            "INSERT INTO work_checkins(user_id,day,step,nonce) VALUES(2,current_date,'test','test')"
        )


@pytest.mark.parametrize(
    "db_name,version",
    [
        ("day_three", 10),
        ("day_four", 11),
        ("day_four_one", 12),
        ("day_five", 13),
        ("day_seven", 14),
        ("day_ten", 15),
        ("day_ten_one", 16),
        ("day_ten_two", 17),
        ("day_eleven", 18),
        ("day_eleven_two", 19),
        ("day_twelve_one", 20),
        ("diagnostics", 20),
        ("day_fourteen", 21),
        ("day_fifteen", 22),
    ],
)
def test_upgrade_to_day_five(conn, tmp_path, db_name, version, request):
    create_database(request, db_name)
    base = (
        Path("sql/migrate.sql")
        .read_text()
        .split(
            f"SELECT NOT EXISTS (SELECT FROM aurora_versions WHERE version={version})"
        )[0]
    )
    old = tmp_path / f"{db_name}.sql"
    old.write_text(includes(base) + "COMMIT;")
    psql(
        "-d",
        db_name,
        "-f",
        str(old),
        "-v",
        "owner_id=1001",
        "-f",
        "sql/bind.sql",
        "-c",
        """
    INSERT INTO activities(user_id,source_type,source_ref,title,day,topic,status,kind,category,minutes,project)
      VALUES(1,'text','123:0','Earlier',current_date,'walk','CONFIRMED','activity','Other',45,'Example');
    INSERT INTO activity_events(user_id,activity_id,action) VALUES(1,1,'create');
    INSERT INTO knowledge(user_id,kind,content) VALUES(1,'goal','Old');
    INSERT INTO work_checkins(user_id,day,step,nonce) VALUES(1,current_date,'complete','prior');
    INSERT INTO email_progress(user_id,mailbox,checkpoint,page_offset,outcome) VALUES(1,'hash',now(),17,'partial');
    INSERT INTO ai_usage(user_id,ref,model,reserved_usd) VALUES(1,'voice:9/0','old',.05);
    INSERT INTO integration_sync_state(user_id,name,cursor_value) VALUES(1,'poll',321);
    """,
    )
    if version >= 17:
        psql(
            "-d",
            db_name,
            "-c",
            """INSERT INTO commitments(user_id,activity_id,due) VALUES(1,1,current_date);
        INSERT INTO user_preferences(user_id,key,value) VALUES(1,':board:2026-12-20','{"revision": 2, "choices": []}');""",
        )
    if version == 22:
        psql(
            "-d",
            db_name,
            "-c",
            """INSERT INTO objective_rules(user_id,target,subject_revision,version,first_day,measure,evidence,threshold,automatic)
            VALUES(1,'goal:1','1',1,current_date,'cumulative','strength',90,true);
            INSERT INTO objective_links(user_id,target,target_revision,rule_version,activity_id,source_revision,day,classification,decision)
            VALUES(1,'goal:1','1',1,1,'1',current_date,'possible','reject');""",
        )
    for _ in range(2):
        psql("-d", db_name, "-f", "sql/migrate.sql")
    if version == 22:
        assert (
            subprocess.check_output(
                [
                    "psql",
                    "-XAt",
                    "-d",
                    db_name,
                    "-c",
                    "SELECT estimate_policy,automatic,threshold,decision,effort_source IS NULL FROM objective_rules,objective_links,activities",
                ]
            ).strip()
            == b"exclude|t|90|reject|t"
        )
    if version >= 17:
        assert (
            subprocess.check_output(
                [
                    "psql",
                    "-XAt",
                    "-d",
                    db_name,
                    "-c",
                    """SELECT activity_id,due=current_date,
            window_start IS NULL, review_on IS NULL, adviser IS NULL,
            (SELECT value::json->>'revision' FROM user_preferences WHERE key=':board:2026-12-20')
            FROM commitments""",
                ]
            ).strip()
            == b"1|t|t|t|t|2"
        )
    assert (
        subprocess.check_output(
            [
                "psql",
                "-XAt",
                "-d",
                db_name,
                "-c",
                """SELECT
    (SELECT max(version) FROM aurora_versions),telegram_id,content,shareable,nonce,page_offset,
    checkpoint IS NOT NULL,reserved_usd,cursor_value,
    (SELECT concat_ws('/',id,minutes,project,source_ref,timing_precision IS NULL) FROM activities),
    (SELECT action FROM activity_events) FROM aurora_owner,knowledge,work_checkins,
    email_progress,ai_usage,integration_sync_state""",
            ]
        ).strip()
        == b"22|1001|Old|f|prior|17|t|0.05|321|1/45/Example/123:0/t|create"
    )
