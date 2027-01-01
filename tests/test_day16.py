import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from test_dispatch import CFG, choose
from test_eleven import verified
from test_intelligence import turn

from app import db, telegram, worker


@pytest.fixture
def provider(monkeypatch):
    post = AsyncMock()
    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    return post


async def press(conn, n, index=0, cfg=CFG, owner=1001):
    with db.transaction(conn, cfg) as c:
        ui = c.execute(
            "SELECT subject FROM conversation_turns WHERE ref=%s", (str(n),)
        ).fetchone()["subject"]["ui"]
        cb = {
            "id": "approval",
            "message": {"message_id": 100 + n, "chat": {"type": "private", "id": 1001}},
            "from": {"id": owner},
            "data": f"au:{ui['nonce']}:{index}",
        }
        telegram.ingest(
            c,
            [{"update_id": k, "callback_query": cb} for k in (n + 1, n + 1, n + 2)],
            cfg,
        )
    bot = SimpleNamespace(cfg=cfg, call=AsyncMock())
    for _ in range(4):
        if not await worker.process(conn, bot):
            break
    with db.transaction(conn, cfg) as c:
        row = c.execute(
            "SELECT body FROM outbox WHERE turn_ref=%s", (str(n + 1),)
        ).fetchone()
        return row and row["body"]


LEAVE = "Remind me on Monday to arrange leave at work"


@pytest.mark.parametrize(
    "case", ["trusted", "once", "expired", "edited", "wrong", "cancel"]
)
async def test_leave(conn, provider, case):
    cfg = CFG.model_copy(
        update={"privacy_mode": "trusted" if case == "trusted" else "strict"}
    )
    provider.side_effect = [
        choose(
            {
                "command": "commitment",
                "quote": "arrange leave at work",
                "adviser": None,
                "period": "Monday",
            }
        ),
        verified(),
    ]
    msg = await turn(conn, cfg, 1, LEAVE)
    if case != "trusted":
        assert "Kept local" in msg
        provider.assert_not_awaited()
        with db.transaction(conn, cfg) as c:
            if case == "expired":
                c.execute(
                    "UPDATE personal_logs SET received=received-interval '11 minutes'"
                )
            if case == "edited":
                telegram.ingest(
                    c,
                    [
                        {
                            "update_id": 999,
                            "edited_message": {
                                "message_id": 1,
                                "chat": {"type": "private", "id": 1001},
                                "from": {"id": 1001},
                                "text": "different",
                            },
                        }
                    ],
                    cfg,
                )
        msg = await press(
            conn, 1, int(case == "cancel"), cfg, 2002 if case == "wrong" else 1001
        )
    if case in ("once", "trusted"):
        assert "Commitment saved" in msg, msg
        assert provider.await_count == 2
        if case == "once":
            packet = json.loads(provider.await_args_list[0].kwargs["json"]["input"])
            assert packet["input"] == LEAVE and "projects" not in packet
    else:
        provider.assert_not_awaited()
    with db.transaction(conn, cfg) as c:
        assert len(c.execute("SELECT * FROM commitments").fetchall()) == int(
            case in ("once", "trusted")
        )
