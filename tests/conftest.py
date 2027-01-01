import itertools
import os
import subprocess

import psycopg
import pytest

from app.demo import fixture

reset_number = itertools.count(1)


def psql(*args):
    subprocess.run(["psql", "-Xq", "-v", "ON_ERROR_STOP=1", *args], check=True)


@pytest.fixture(scope="session")
def setup():
    assert (
        os.environ.get("AURORA_FIXTURE")
        and os.environ.get("PGDATABASE") == "aurora_test"
        and os.environ["PGHOST"].startswith("/tmp/aurora-s-")
        and os.environ["PGPORT"] == "55741"
    )
    with psycopg.connect(autocommit=True) as check:
        assert (
            check.execute("SHOW data_directory").fetchone()[0]
            == os.environ["AURORA_FIXTURE"] + "/cluster"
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

    with psycopg.connect(autocommit=True) as admin:
        yield admin


@pytest.fixture()
def conn(setup):
    # Truncated relations leave zero-length files until checkpoint.
    if next(reset_number) % 32 == 0:
        setup.execute("CHECKPOINT")
    setup.execute(
        "TRUNCATE weekly_outcomes,objective_links,objective_rules,projects,ideas,incidents,email_seen,email_runs,engineering_jobs,holidays,attention,proactive_runs,daily_plans,decisions,reply_metrics,experiments,work_checkins,email_sources,email_progress,follow_ups,conversation_turns,knowledge,activities,personal_logs,outbox,scheduled_job_runs,ai_usage,automation_opportunities,integration_sync_state,user_preferences RESTART IDENTITY CASCADE",
    )
    with fixture() as connection:
        yield connection


@pytest.fixture
def socket_dir(tmp_path):
    # Keep AF_UNIX test endpoints short even under a deep custom test root.
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory(
        dir=os.environ.get("PGHOST", tmp_path)
        if os.environ.get("AURORA_FIXTURE")
        else tmp_path
    ) as socket_dir:
        yield Path(socket_dir)
