from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app import (
    attention,
    briefings,
    cli,
    db,
    email_alerts,
    email_sync,
    incidents,
    jobs,
    portfolio,
    proactive,
    worker,
)
from app import job_health as health
from app.config import Settings

NOW = datetime(2026, 12, 31, 8, 45, tzinfo=UTC)
CFG = Settings(
    telegram_user_id=1001,
    proactive_mode="proactive",
    proactive_cooldown_minutes=120,
    daily_notification_limit=8,
    portfolio_attention=True,
    engineering_monitoring=True,
    project_interruptions=True,
    incident_interruptions=True,
    personal_holiday_prompts=True,
    briefing_ai_enabled=True,
    board_enabled=True,
    email_alerts_enabled=True,
)


def test_captured_idea(conn):
    with db.transaction(conn, CFG) as c:
        portfolio.capture(c, "sample", "text", "Investigate reporting", {})
        c.execute("UPDATE ideas SET revision=7")
        jobs.tick(c, CFG, NOW)
        assert c.execute(
            "SELECT evidence FROM attention WHERE source='idea:1'"
        ).fetchone()["evidence"] == {"revision": 7}


MIN = timedelta(minutes=1)


def broken(*args, **kwargs):
    raise KeyError("synthetic private detail")


def add_reminder(c, now):
    c.execute(
        """INSERT INTO activities(user_id,source_type,source_ref,title,day,topic,status,kind,category,reminder_at)
        VALUES(aurora_uid(),'text','promise','Test appointment',%s,'appointment','PLANNED','commitment','Other',%s)""",
        (now.date(), now),
    )
    c.execute(
        "INSERT INTO commitments(user_id,activity_id,due) SELECT user_id,id,day FROM activities"
    )


def test_populated(conn):
    with db.transaction(conn, CFG) as c:
        portfolio.register(c, "Aurora", NOW.date(), {}, bootstrap=True)
        c.execute("UPDATE projects SET blocker='Dependency', revision=4")
        for i in range(3):
            portfolio.capture(c, str(i), "text", f"Sample {i}", {}, project=1)
        c.execute("UPDATE ideas SET stage='assessed' WHERE id=2")
        assert jobs.tick(c, CFG, NOW)
        rows = {r["source"]: r["evidence"] for r in attention.ranked(c)}
        assert rows.keys() >= {"idea:1", "idea:3", "project:1"}
        assert "idea:2" not in rows and rows["project:1"]["revision"] == 4
        assert "Scheduler healthy" in health.report(c, CFG, NOW)
        assert health.stamps(c)["jobs.proactive"] == NOW


@pytest.mark.parametrize(
    "component,method",
    [
        (proactive, "cycle"),
        (incidents, "observe"),
        (email_alerts, "cycle"),
        (email_sync, "prune"),
    ],
)
def test_stage_rollback_and_recovery(conn, monkeypatch, component, method):
    def abort(c, *args):
        db.queue(c, "partial")
        c.execute("SELECT 1/0")

    with db.transaction(conn, CFG) as c:
        add_reminder(c, NOW)
        with monkeypatch.context() as m:
            m.setattr(component, method, abort)
            for _ in range(2):
                assert jobs.tick(c, CFG, NOW)
            assert "Scheduler degraded" in health.report(c, CFG, NOW)
            assert health.stamps(c)["jobs"] == NOW
            (row,) = c.execute("SELECT * FROM outbox")
            assert proactive.valid(c, CFG, row, NOW) and row["turn_ref"].startswith(
                "job:remind:"
            )
        assert jobs.tick(c, CFG, NOW + MIN)
        assert "Scheduler healthy" in health.report(c, CFG, NOW + MIN)
        assert c.execute("SELECT count(*) n FROM outbox").fetchone()["n"] == 1


def test_malformed_item(conn, monkeypatch, caplog):
    with db.transaction(conn, CFG) as c:
        monkeypatch.setattr(
            portfolio,
            "ideas",
            lambda c: [
                {"stage": "captured", "id": 7},
                {"stage": "captured", "id": 8, "revision": 4},
            ],
        )
        jobs.tick(c, CFG, NOW)
        assert attention.ranked(c)[0]["source"] == "idea:8"
        assert health.read(c, "jobs.last.optional")["field"] == "revision"
        assert "revision" in caplog.text


@pytest.mark.parametrize(
    "name,hour,component,method",
    [
        ("morning", 7, incidents, "observe"),
        ("evening", 21, portfolio, "ideas"),
        ("morning", 7, portfolio, "projects"),
        ("evening", 21, attention, "refresh"),
    ],
)
def test_briefings(conn, monkeypatch, name, hour, component, method, caplog):
    when = NOW.replace(hour=hour, minute=0)
    with db.transaction(conn, CFG) as c:
        monkeypatch.setattr(component, method, broken)
        assert jobs.tick(c, CFG, when)
        assert jobs.tick(c, CFG, when)
        (row,) = c.execute(
            "SELECT * FROM outbox WHERE turn_ref LIKE %s", (f"job:{name}:%",)
        )
        assert proactive.valid(c, CFG, row, when)
        assert not proactive.valid(c, CFG, row, when + 120 * MIN)
        report = health.report(c, CFG, when)
        assert "degraded" in report and "generated → queued" in report
        assert "synthetic private" not in caplog.text + report
        assert "fingerprint" in report and "KeyError" in report
        jobs.tick(c, CFG, when + 121 * MIN)
        assert "expired" in health.report(c, CFG, when + 121 * MIN)


def test_scheduled_mail_after_failure(conn, monkeypatch):
    cfg = CFG.model_copy(
        update={"mailopoly_enabled": True, "mailopoly_scheduled": True}
    )
    monkeypatch.setattr(proactive, "cycle", broken)
    sync = AsyncMock(return_value="")
    monkeypatch.setattr(email_sync, "sync", sync)
    assert cli.scheduled(conn, cfg, NOW)
    sync.assert_awaited_once_with(conn, cfg, NOW, scheduled=True)
    with db.transaction(conn, cfg) as c:
        assert health.stamps(c)["jobs"] == NOW


def test_heartbeat(conn, caplog):
    with db.transaction(conn, CFG) as c:
        jobs.heartbeat(c, "jobs", NOW)
        assert not health.stale(c, NOW + 9 * MIN)
        when = NOW + 45 * MIN
        for _ in range(3):
            health.watchdog(c, CFG, when)
        assert "Scheduler failed" in health.report(c, CFG, when)
        assert caplog.text.count("Scheduled processing stale") == 1
        (row,) = c.execute("SELECT * FROM outbox")
        assert proactive.valid(c, CFG, row, when)
        jobs.tick(c, CFG, when)
        assert not proactive.valid(c, CFG, row, when)


def test_generate_failure(conn, monkeypatch):
    when = NOW.replace(hour=7)
    with db.transaction(conn, CFG) as c:
        with monkeypatch.context() as m:
            m.setattr(briefings, "render", broken)
            m.setattr(briefings, "reduced", broken)
            assert not jobs.tick(c, CFG, when)
            assert "jobs" not in health.stamps(c)
            assert not c.execute("SELECT * FROM scheduled_job_runs").fetchall()
        assert jobs.tick(c, CFG, when + MIN)
        assert "failed → generated → queued" in health.report(c, CFG, when + MIN)


@pytest.mark.parametrize("fail", ["ai", "validation", "none"])
async def test_worker(conn, monkeypatch, fail):
    # Use a future synthetic date so the real SQL outbox expiry check is active.
    when = datetime.now(UTC).replace(hour=7, minute=5) + timedelta(days=1)

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return when

    monkeypatch.setattr(worker, "datetime", Clock)
    bot = SimpleNamespace(cfg=CFG, call=AsyncMock(return_value={"message_id": 123}))
    with db.transaction(conn, CFG) as c:
        jobs.tick(c, CFG, when)
        body = c.execute(
            "SELECT body FROM outbox WHERE turn_ref LIKE 'job:morning:%'"
        ).fetchone()["body"]
    if fail == "ai":
        monkeypatch.setattr(
            worker, "synthesise", AsyncMock(side_effect=RuntimeError("secret"))
        )
    if fail == "validation":
        monkeypatch.setattr(attention, "refresh", broken)
    assert await worker.deliver(conn, bot)
    with db.transaction(conn, CFG) as c:
        report = health.report(c, CFG, when)
        if fail == "validation":
            bot.call.assert_not_called()
            assert "rejected at validation" in report
        else:
            assert bot.call.await_args.kwargs["text"] == body
            assert "delivered" in report
        assert "secret" not in report


def test_cap(conn):
    with db.transaction(conn, CFG) as c:
        when = NOW.replace(hour=7)
        jobs.tick(c, CFG.model_copy(update={"daily_notification_limit": 0}), when)
        assert "suppressed" in health.report(c, CFG, when)
        assert not c.execute("SELECT * FROM outbox").fetchall()


def test_essential_failure_after_rollback(conn, monkeypatch):
    def abort(c, cfg, now):
        db.queue(c, "partial")
        raise ValueError("private")

    monkeypatch.setattr(jobs, "tick", abort)
    assert not cli.scheduled(conn, CFG, NOW)
    with db.transaction(conn, CFG) as c:
        assert not c.execute("SELECT 1 FROM outbox").fetchall()
        assert "private" not in health.report(c, CFG, NOW)
        assert health.read(c, "jobs.last.essential")["essential"] == "failed"


def test_quiet_window(conn):
    cfg = CFG.model_copy(update={"quiet_start": "06:00", "quiet_end": "08:00"})
    when = NOW.replace(hour=7, minute=0)
    with db.transaction(conn, cfg) as c:
        jobs.tick(c, cfg, when)
        assert "suppressed" in health.report(c, cfg, when)
        assert not c.execute("SELECT 1 FROM outbox").fetchall()
        jobs.tick(c, cfg, when + 60 * MIN)
        assert "suppressed → generated → queued" in health.report(
            c, cfg, when + 60 * MIN
        )


def test_failed_portfolio_scan_preserves_prior_delivery(conn, monkeypatch):
    with db.transaction(conn, CFG) as c:
        portfolio.register(c, "Synthetic", NOW.date(), {})
        c.execute("UPDATE projects SET blocker='Dependency'")
        jobs.tick(c, CFG, NOW)
        (row,) = c.execute("SELECT * FROM outbox WHERE turn_ref LIKE 'job:attention:%'")
        proactive.delivered(c, row["turn_ref"], NOW)
        with monkeypatch.context() as m:
            m.setattr(portfolio, "projects", broken)
            jobs.tick(c, CFG, NOW + 15 * MIN)
        jobs.tick(c, CFG, NOW + 150 * MIN)
        assert not attention.ranked(c, True)
        assert (
            c.execute(
                "SELECT count(*) n FROM outbox WHERE turn_ref LIKE 'job:attention:%' AND created_at IS NOT NULL"
            ).fetchone()["n"]
            == 0
        )
        assert (
            c.execute(
                "SELECT count(*) n FROM proactive_runs WHERE ref IS NOT NULL"
            ).fetchone()["n"]
            == 1
        )
