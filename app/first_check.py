"""Read-only, free readiness snapshot. Never opens a provider transport."""

import json
import os

from . import ai, db, intelligence, semantic
from .config import Settings


def check(cfg, c=None):
    labels, projects = semantic.options(cfg)
    contract = semantic.contract(labels, projects)
    body = ai.payload(
        cfg,
        "semantic",
        json.dumps({"input": "Synthetic check"}),
        semantic.PROMPT,
        contract,
    )
    reserve = ai.reservation(cfg, body)
    print(
        "First · mode",
        intelligence.mode(c, cfg) if c else cfg.ai_processing_mode,
        "· classification",
        ai.model_for(cfg, "semantic"),
    )
    print(
        "Strict schema generated locally · categories",
        len(labels),
        "· projects",
        len(projects),
        "· cap",
        cfg.response_tokens,
    )
    print(
        "Screening",
        semantic.restricted("private password"),
        "· restricted taxonomy",
        any(map(semantic.restricted, labels)),
    )
    print(
        "Key present",
        bool(cfg.openai_api_key),
        "· priced",
        bool(cfg.input_usd_per_million and cfg.output_usd_per_million),
        "· sample reserve USD",
        reserve,
    )
    print(
        "Daily budget positive",
        cfg.daily_budget > 0,
        "· /pending · /interpret ID local · /ai local",
    )
    if c:
        costs = ai.spending(c)
        print(
            "Sample fits current limits",
            all(
                not cap or costs[key] + reserve <= cap
                for key, cap in (
                    ("month", cfg.monthly_budget),
                    ("conversation", cfg.conversation_daily_cap),
                )
            )
            and costs["today"] + reserve <= cfg.daily_budget,
        )
        print(
            "Pending turns",
            c.execute(
                "SELECT count(*) n FROM conversation_turns WHERE subject ? 'unresolved'"
            ).fetchone()["n"],
        )
    else:
        print("Source check only. Owner override, usage and queue not queried.")


if __name__ == "__main__":
    if os.environ.get("AURORA_CHECK_OWNER") == "1":
        with db.connect() as conn:
            cfg = Settings.load()
            with db.transaction(conn, cfg, readonly=True) as c:
                check(cfg, c)
    else:
        check(
            Settings(
                **{
                    k: os.environ[k.upper()]
                    for k in Settings.model_fields
                    if k.upper() in os.environ
                }
                | {"telegram_user_id": 1}
            )
        )
