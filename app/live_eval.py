"""Explicit synthetic provider probe, never invoked by tests, deployment or demo."""

import asyncio
from decimal import Decimal
from getpass import getpass

from . import ai
from .config import Settings
from .demo import fixture


async def run():
    cap = Decimal(input("Maximum USD reservation for ONE live synthetic request: "))
    if not cap.is_finite() or not 0 < cap <= 1:
        raise ValueError
    cfg = Settings(
        telegram_user_id=1001,
        openai_api_key=getpass("Test API key (hidden): "),
        daily_budget=cap,
        input_usd_per_million=input(
            "Current gpt-4.1-mini USD per million input tokens: "
        ),
        output_usd_per_million=input("Current USD per million output tokens: "),
        response_tokens=256,
    )
    if (
        not cfg.input_usd_per_million
        or not cfg.output_usd_per_million
        or input("Type LIVE to authorise a paid probe: ") != "LIVE"
    ):
        return
    from datetime import UTC, datetime

    with fixture() as conn:
        answer, fallback = await ai.advise(
            conn,
            cfg,
            "probe",
            "How should I simplify writing a weekly report?",
            datetime.now(UTC),
        )
        if fallback:
            raise RuntimeError
        print(answer)


if __name__ == "__main__":
    try:
        asyncio.run(run())
    except Exception:
        raise SystemExit(
            "Probe failed or reservation exceeded. Verify prices, budget and provider."
        ) from None
