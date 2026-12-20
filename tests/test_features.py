import asyncio
import subprocess
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import httpx
import pytest

from app import ai, calendar_sync, jobs, telegram
from app.config import Settings
from app.main import app
from app.parsing import local_time, parse
from app.review import daily, opportunities, totals, weekly

cfg = Settings(telegram_user_id=1001)
now = datetime(2026, 6, 14, 17, tzinfo=UTC)
day = now.date()


@pytest.mark.parametrize(
    "text,field,value",
    [
        ("Just finished an hour of football training and loved it.", "minutes", 60),
        ("Spent the evening with my family. Best part of the day.", "minutes", None),
        ("Spent the evening with my family. Best part of the day.", "enjoyment", True),
        (
            "Spent 40 minutes chasing weekly reports.\nThis happens every Friday and is really frustrating.",
            "frustration",
            True,
        ),
        ("Yesterday between 2 and 4 I worked on a strategy document.", "minutes", 120),
        (
            "Yesterday between 2 and 4 I worked on a strategy document.",
            "start_at",
            None,
        ),
        ("Yesterday I worked on Aurora", "day", date(2026, 6, 13)),
        ("I worked on Aurora 01/05/2026", "day", date(2026, 5, 1)),
        (
            "Need to remember I promised to review the proposal on Thursday.",
            "day",
            date(2026, 6, 18),
        ),
        (
            "Could probably automate collecting football availability.",
            "automation",
            True,
        ),
        (
            "I've just wasted another 20 minutes finding information I know I've looked up before.",
            "topic",
            "finding information",
        ),
        ("Started working on Aurora.", "kind", "running"),
        ("I feel exhausted", "energy", "low"),
        ("Idea for tomorrow", "status", "PLANNED"),
        ("I could delegate this", "delegation", True),
        ("I completed a proposal", "kind", "achievement"),
        ("I realised I like conferences", "kind", "reflection"),
        ("Random thought", "status", "OBSERVED"),
    ],
)
def test_parse(text, field, value):
    (a,) = parse(text, now, cfg)
    assert getattr(a, field) == value


def test_multi_overlap():
    items = parse(
        "Worked from 09:00 to 10:00 on reports; Worked from 09:30 to 11:00 on strategy; Spent 20 minutes on email",
        now,
        cfg,
    )
    timed, loose = totals(items, day, day, cfg.zone)
    assert sum(timed.values()) == 120 and sum(loose.values()) == 20


@pytest.mark.parametrize(
    "d,minutes", [(date(2026, 3, 29), 60), (date(2026, 10, 25), 180)]
)
def test_dst(d, minutes):
    assert local_time(d, 1, 30, cfg.zone) is None
    assert (
        parse("Worked from 00:30 to 02:30", datetime.combine(d, now.timetz()), cfg)[
            0
        ].minutes
        == minutes
    )


def test_local_midnight():
    assert parse("Yesterday I went running", now.replace(hour=23), cfg)[0].day == day


def test_recurrence():
    items = calendar_sync.expand(
        Path("tests/week.ics").read_bytes(), "work", day - timedelta(days=7), day, cfg
    )
    assert len(items) == 3 and sum(a.cancelled for a in items) == 1
    assert "09:15" in daily(items, day, cfg)
    assert "Omitted" not in str(items) and "instructions" not in str(items)
    assert not totals(items, day, day, cfg.zone)[0]


def test_allday():
    items = calendar_sync.expand(
        "BEGIN:VCALENDAR\nBEGIN:VEVENT\nUID:1\nDTSTART;VALUE=DATE:20260614\nSUMMARY:Leave\nEND:VEVENT\nEND:VCALENDAR",
        "cal",
        day,
        day,
        cfg,
    )
    assert items[0].all_day and items[0].minutes is None


def test_evidence():
    items = parse(
        "Spent 40 minutes chasing reports; Spent 30 minutes gathering weekly figures; Spent an hour with family",
        now,
        cfg,
    )
    props = opportunities(items, day, cfg)
    assert props[0]["weekly"] == 10 and props[0]["annual"] == 520
    assert props[1]["action"] == "PROTECT"
    assert "Estimated" in weekly(items, day, cfg, props)


def test_job_grace():
    assert list(jobs.due(cfg, now.replace(hour=6))) == ["morning"]
    assert list(jobs.due(cfg, now.replace(hour=22))) == []
    assert list(jobs.due(Settings(telegram_user_id=1, weekly="off"), now)) == []


async def test_redact():
    def mock(req):
        return httpx.Response(
            200,
            json={
                "ok": True,
                "result": {
                    "url": "https://old.example.org/private/path",
                    "last_error_message": "private",
                },
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(mock)) as client:
        status = await telegram.Bot(
            Settings(telegram_user_id=1, telegram_bot_token="synthetic"), client
        ).status()
        assert (
            "old.example.org" in status
            and "private" not in status
            and "synthetic" not in status
        )


async def test_conversion():
    audio = await asyncio.to_thread(
        subprocess.check_output,
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "sine=duration=0.1",
            "-c:a",
            "libopus",
            "-f",
            "ogg",
            "pipe:1",
        ],
    )
    assert (await ai.convert(audio, 1)).startswith(b"RIFF")
    with pytest.raises(ValueError):
        await ai.convert(b"not audio", 1)


async def test_webhook(monkeypatch):
    monkeypatch.setattr(
        Settings,
        "load",
        lambda: Settings(
            telegram_user_id=1, transport="webhook", webhook_secret="fixture"
        ),
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://local"
    ) as client:
        assert (await client.get("/")).json() == {"status": "running"}
        assert (await client.post("/webhooks/telegram", json={})).status_code == 403


def test_voice_limit():
    msg = {
        "from": {"id": 1001},
        "chat": {"id": 1001, "type": "private"},
        "voice": {"duration": 200, "file_id": "id"},
    }
    assert telegram.allowed({"message": msg}, cfg) == {"unsupported": True}


@pytest.mark.parametrize(
    "name",
    [
        "setup_ubuntu",
        "deploy",
        "backup",
        "restore",
        "start",
        "stop",
        "restart",
        "status",
        "update",
        "install_systemd",
        "uninstall_systemd",
        "bind",
    ],
)
def test_dry_run(name):
    assert b"Plan:" in subprocess.check_output([f"scripts/{name}.sh", "--dry-run"])


def test_selected_caldav(monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import MagicMock

    import caldav

    work = MagicMock()
    work.get_display_name.return_value = "Work"
    work.id = "fixture-work"
    work.search.return_value = [
        SimpleNamespace(data=Path("tests/week.ics").read_bytes())
    ]
    excluded = MagicMock()
    excluded.get_display_name.return_value = "Other"
    client = MagicMock()
    client.return_value.__enter__.return_value.principal.return_value.calendars.return_value = [
        work,
        excluded,
    ]
    monkeypatch.setattr(caldav, "DAVClient", client)
    settings = Settings(
        telegram_user_id=1001,
        icloud_username="fixture",
        icloud_password="fixture",
        calendar_include="Work,Other",
        calendar_exclude="Other",
    )
    items = calendar_sync.icloud(settings, day - timedelta(days=7), day)
    assert len(items) == 3
    excluded.search.assert_not_called()
    work.search.assert_called_once()
    work.save.assert_not_called()


def test_negation_and_half_hour():
    (a,) = parse("Spent half an hour on reports. Not frustrating", now, cfg)
    assert a.minutes == 30 and a.frustration is None


@pytest.mark.parametrize(
    "body", ["a" * 4096, "a" * 4097, "⚽🎯" * 3000, "a" * 4095 + "🎯" + "b" * 5000]
)
def test_telegram_message_limit(body):
    parts = []
    remaining = body
    while remaining:
        part, remaining = telegram.next_message(remaining)
        assert 0 < len(part.encode("utf-16-le")) <= 8192
        parts.append(part)
    assert "".join(parts) == body
    if len(body) == 4096:
        assert parts == [body]


def test_message_prefers_paragraph_break():
    first = "a" * 3000 + "\n\n"
    rest = "two words " * 200
    assert telegram.next_message(first + rest) == (first, rest)


def test_calendar_config_change(monkeypatch, caplog):
    from unittest.mock import MagicMock

    import caldav

    settings = Settings(
        telegram_user_id=1001,
        icloud_username="fixture",
        icloud_password="fixture",
        calendar_include="Home",
        calendar_exclude="Private",
    )
    client = MagicMock()
    home, work, private = MagicMock(), MagicMock(), MagicMock()
    home.get_display_name.return_value = "Home"
    work.get_display_name.return_value = " Café "
    private.get_display_name.return_value = "Private"
    client.return_value.__enter__.return_value.principal.return_value.calendars.return_value = [
        home,
        work,
        private,
    ]
    monkeypatch.setattr(caldav, "DAVClient", client)
    calendar_sync.icloud(settings, day, day)
    work.search.assert_not_called()
    settings.calendar_include = "Home, Cafe\u0301, Private, Unknown"
    status = calendar_sync.calendar_status(settings)
    assert "SELECTED 'Café'" in status
    assert "EXCLUDED 'Private'" in status
    assert "NOT FOUND 'Unknown'" in status
    work.search.assert_not_called()
    home.search.assert_called_once()
    calendar_sync.icloud(settings, day, day)
    work.search.assert_called_once()
    private.search.assert_not_called()
    assert "1 of 3" in caplog.text and "Unknown" not in caplog.text


def test_direct_subscription(monkeypatch):
    from contextlib import contextmanager

    @contextmanager
    def feed(method, url, **kwargs):
        assert method == "GET" and url.scheme == "https"
        assert not kwargs["follow_redirects"]
        yield httpx.Response(
            200,
            request=httpx.Request(method, url),
            content=Path("tests/week.ics").read_bytes(),
        )

    monkeypatch.setattr(httpx, "stream", feed)
    settings = Settings(
        telegram_user_id=1001,
        ics_subscription_url="webcal://example.invalid/private-token",
    )
    items = calendar_sync.subscription(settings, day - timedelta(days=7), day)
    assert len(items) == 3 and "private-token" not in str(items)
    assert calendar_sync.subscription(cfg, day, day) == []
    with pytest.raises(ValueError):
        calendar_sync.subscription(
            Settings(
                telegram_user_id=1, ics_subscription_url="http://example.invalid/feed"
            ),
            day,
            day,
        )
