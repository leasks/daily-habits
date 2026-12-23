from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb


def connect():
    return psycopg.connect(
        host="/var/run/postgresql",
        user="aurora",
        dbname="aurora",
        port=5432,
        options="-c timezone=UTC -c statement_timeout=15000",
        connect_timeout=5,
        autocommit=True,
        row_factory=dict_row,
    )


@contextmanager
def transaction(conn, cfg, *, readonly=False):
    with conn.transaction():
        if readonly:
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        conn.execute(
            "SELECT set_config('aurora.telegram_id',%s,true)",
            (str(cfg.telegram_user_id),),
        )
        if not conn.execute("SELECT aurora_uid() AS uid").fetchone()["uid"]:
            raise PermissionError("No matching owner")
        yield conn


def queue(c, body, expires_at=None, turn_ref=None, keyboard=None):
    c.execute(
        "INSERT INTO outbox(user_id,body,expires_at,turn_ref,keyboard) VALUES(aurora_uid(),%s,%s,%s,%s)",
        (body, expires_at, turn_ref, Jsonb(keyboard) if keyboard else None),
    )
