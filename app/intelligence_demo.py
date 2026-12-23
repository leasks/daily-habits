"""Run the real inbox, router, Responses decoder and delivery with synthetic transports."""

import asyncio
import json
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import httpx

from . import db, telegram, worker
from .config import Settings
from .demo import fixture

DIALOGUE = [
    ("/ai first", None),
    ("/mode chief", None),
    ("/priorities Ship the Aurora prototype", None),
    ("/share 1", None),
    ("Spent 45 minutes walking the dog.", ("Enjoy the breathing space.", "question")),
    (
        "Another hour preparing the weekly report. It's frustrating.",
        (
            "Separate collecting updates from the final judgement. Try handing over collection and keep editorial control.",
            "question",
        ),
    ),
    (
        "/ask Should I begin a new app this week?",
        (
            "Protect the Aurora prototype. Write down the new idea and set a decision point after the demo.",
            "fact1",
        ),
    ),
    (
        "What would change your mind?",
        (
            "If the other idea has a genuine deadline, compare the cost of delay with the prototype milestone.",
            "exchange0",
        ),
    ),
    ("/why", None),
    ("/workday 45 minutes reporting, 2 hours of meetings", None),
    ("/why", None),
    ("/intelligence today", None),
    ("/ai local", None),
    ("/today", None),
]


def comparison():
    for mode in ("local", "smart", "first"):
        yield "/ai " + mode, None
        yield (
            "Spent 20 minutes walking.",
            ("Keep that time protected.", "question") if mode == "first" else None,
        )
        yield (
            "How could I reduce reporting effort?",
            ("Separate collection from approval.", "question")
            if mode != "local"
            else None,
        )
        yield "What is my confidential password?", None
        yield "/intelligence today", None


async def demo():
    print(
        "OFFLINE • synthetic conversation • all model and Telegram responses are mocked • illustrative usage and rates • cumulative counts"
    )
    cfg = Settings(
        telegram_user_id=1001,
        openai_api_key="offline",
        daily_budget=1,
        input_usd_per_million=1,
        output_usd_per_million=2,
        workday_enabled=True,
    )
    bot = SimpleNamespace(cfg=cfg, call=AsyncMock())
    with fixture() as conn:
        for n, (text, expected) in enumerate([*DIALOGUE, *comparison()], 1):
            msg = {
                "message_id": n,
                "from": {"id": 1001},
                "chat": {"type": "private", "id": 1001},
                "date": int(datetime.now(UTC).timestamp()),
                "text": text,
            }
            with db.transaction(conn, cfg) as c:
                telegram.ingest(c, [{"update_id": n, "message": msg}], cfg)

            async def respond(*args, expected=expected, **kwargs):
                if expected is None:
                    raise AssertionError("Unexpected provider request")
                body, ref = expected
                assert ref in json.loads(kwargs["json"]["input"])["evidence"]
                answer = {
                    "interpretation": "reflection",
                    "category": "",
                    "references": [ref],
                    "reply": body,
                }
                return httpx.Response(
                    200,
                    request=httpx.Request("POST", "https://example.invalid"),
                    json={
                        "usage": {
                            "input_tokens": 120,
                            "output_tokens": 40,
                            "total_tokens": 160,
                        },
                        "output": [
                            {
                                "content": [
                                    {"type": "output_text", "text": json.dumps(answer)}
                                ]
                            }
                        ],
                    },
                )

            with patch.object(httpx.AsyncClient, "post", side_effect=respond):
                assert await worker.process(conn, bot)
                assert await worker.deliver(conn, bot)
            with db.transaction(conn, cfg) as c:
                m = c.execute(
                    "SELECT * FROM reply_metrics WHERE ref=%s", (str(n),)
                ).fetchone()
                assert m["delivered"] and m["generated"] == (expected is not None)
            print(
                f"\nOwner   {text}\nAurora  [{m['route']} · {m['reason']}] {bot.call.call_args.kwargs['text']}"
            )


if __name__ == "__main__":
    asyncio.run(demo())
