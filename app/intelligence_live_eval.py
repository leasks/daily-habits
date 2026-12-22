"""Paid only after an explicit quote and confirmation in a disposable cluster."""

import asyncio
import json
from datetime import UTC, datetime
from decimal import Decimal
from getpass import getpass

from . import ai, db, reasoning
from .activities import handle
from .config import Settings
from .demo import fixture
from .evaluation import CASES, assess


async def run():
    cap = Decimal(
        input("Total USD ceiling for three synthetic probes (maximum 0.50) · ")
    )
    if not cap.is_finite() or not 0 < cap <= Decimal("0.50"):
        raise ValueError
    cfg = Settings(
        telegram_user_id=1001,
        ai_processing_mode="ai_first",
        daily_budget=cap,
        llm_model=input("Verified model ID (default gpt-4.1-mini) · ").strip()
        or "gpt-4.1-mini",
        input_usd_per_million=input("Verified uncached USD per million input · "),
        output_usd_per_million=input("Verified USD per million output · "),
        request_reserve=Decimal(".001"),
        response_tokens=1200,
    )
    if not cfg.input_usd_per_million or not cfg.output_usd_per_million:
        raise ValueError
    now = datetime.now(UTC)
    with fixture() as conn:
        packets = []
        with db.transaction(conn, cfg) as c:
            handle(c, "/priorities Finish the Aurora prototype", now, cfg, 1)
            handle(c, "/share 1", now, cfg, 2)
            handle(c, "/people PRIVATE_CANARY", now, cfg, 3)
            handle(c, "/log Spent an hour collecting weekly figures", now, cfg, 4)
            for n, (role, text, criterion) in enumerate(CASES[:3], 10):
                data = reasoning.packet(c, cfg, now, text, role, n)
                raw = json.dumps(data, ensure_ascii=False)
                if "PRIVATE_CANARY" in raw:
                    raise ValueError
                packets.append((n, text, criterion, raw, data))
        prompt = reasoning.instruction("ask")
        total = sum(
            ai.reservation(
                cfg, ai.payload(cfg, "ask", item[3], prompt, reasoning.Answer)
            )
            for item in packets
        )
        expected = (
            3 * 1000 * cfg.input_usd_per_million + 3 * 350 * cfg.output_usd_per_million
        ) / 1000000
        print(
            f"Three synthetic calls · example cost at 1000 input and 350 output tokens each USD {expected} · conservative reservation USD {total} · cap USD {cap}. Rates are owner supplied."
        )
        if total > cap or input("Type LIVE to authorise this paid run · ") != "LIVE":
            print("Cancelled. No provider request.")
            return
        cfg.openai_api_key = Settings(
            telegram_user_id=1001, openai_api_key=getpass("Test API key · ")
        ).openai_api_key
        for n, text, criterion, raw, data in packets:
            print(text)
            try:
                out = await ai.request(
                    conn,
                    cfg,
                    f"ask:{n}",
                    text=raw,
                    coach=prompt,
                    contract=reasoning.Answer,
                    validate=lambda output, data=data: reasoning.guard(
                        output, data, cfg
                    ),
                )
            except Exception:
                print(
                    "FAIL · request unavailable or answer rejected. Reservation retained."
                )
                continue
            print(out["reply"], out["references"])
            for key, value in assess(
                out["reply"], criterion, out["references"]
            ).items():
                print(key, "PASS" if value else "REVIEW")
        with db.transaction(conn, cfg) as c:
            print("Estimated or held USD", ai.spending(c)["today"])
        print(
            "Manually check accuracy, use of the prototype priority, a concrete handover and uncertainty about avoidance. Heuristics cannot establish quality."
        )


if __name__ == "__main__":
    try:
        asyncio.run(run())
    except Exception:
        raise SystemExit(
            "Stopped. Check ceiling, model, credentials and prices."
        ) from None
