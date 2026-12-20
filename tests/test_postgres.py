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


@pytest.fixture(scope="module", autouse=True)
def setup():
    assert (
        os.environ.get("AURORA_FIXTURE")
        and os.environ.get("PGDATABASE") == "aurora_test"
        and os.environ["AURORA_FIXTURE"] == os.environ["PGHOST"]
    )
    psql(
        "-f",
        "sql/schema.sql",
        "-c",
        """INSERT INTO users(channel,channel_user_id) VALUES('telegram','1001'),('telegram','2002');
    INSERT INTO daily_checkins(user_id,checkin_date) VALUES(1,current_date),(2,current_date);
    INSERT INTO memories(user_id,content) VALUES(2,'other');
    INSERT INTO daily_reflections(user_id,reflection_date) VALUES(1,current_date)""",
    )
    for _ in range(2):
        psql("-v", "owner_id=1001", "-f", "sql/migrate.sql", "-f", "sql/bind.sql")


@pytest.fixture()
def conn():
    psql(
        "-c",
        "TRUNCATE conversation_turns,knowledge,activities,personal_logs,outbox,scheduled_job_runs,ai_usage,automation_opportunities,integration_sync_state,user_preferences RESTART IDENTITY CASCADE",
    )
    with fixture() as connection:
        yield connection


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
    subprocess.run(["scripts/backup.sh", "--fixture"], check=True)
    backup = next(Path(os.environ["PGHOST"]).glob("aurora-*.dump"))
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
    assert b"checkins|2" in output and b"PASS" in output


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
    files = list(Path(os.environ["PGHOST"]).glob("aurora-*.dump"))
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


def test_legacy_transfer(conn, tmp_path):
    archive = tmp_path / "legacy.dump"
    subprocess.run(["createdb", "daily_habits_legacy"], check=True)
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
