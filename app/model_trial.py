"""Interactive synthetic provider check. The only production writes are metering."""

import asyncio
import json
import os
import secrets
import sys
from decimal import Decimal

from . import adviser_ai, ai, council, db, roles, semantic
from .config import Settings


def cases(name):
    demo = {
        "coverage": "synthetic",
        "domains": ["fitness", "family"],
        "resolved": [],
        "windows": {"w0": ["2030-01-07 11:00", 45]},
        "evidence": {
            "busy0": ["2030-01-07", "10:00", "11:00"],
            "goal0": ["fitness", "strength"],
            "promise1": ["family", "outing"],
            "mail0": ["follow-up", "urgent"],
            "progress_fitness": ["fitness", 2],
        },
        "previous": "Prefer a short session.",
    }
    question = "Ask the fitness coach for some exercises I can do for arms and chest body strength which would only use dumbbells and resistance bands or own body weight"
    scenarios = {
        "fitness": [question, "Can we make that home routine shorter?"],
        "commitments": [
            "For next week i want to make sure i do activities that are fun for my children as my wife is away. Mark that as a commitment to monitor",
            "Next week, please make a commitment to do something fun with the children.",
        ],
        "planning": ["What's the plan for tomorrow?", "Keep tomorrow afternoon free."],
        "board": ["What does the whole board recommend?"],
    }
    for key, questions in scenarios.items():
        if name not in ("all", key) and not (name == "smoke" and key == "fitness"):
            continue
        for q in questions:
            text = semantic.minimise(q)
            if semantic.restricted(text):
                raise ValueError("privacy")
            if key != "board":
                yield (
                    "semantic",
                    {
                        "input": text,
                        "local_time": "2030-01-06T18:00:00+00:00",
                        "previous": {
                            "advisers": ["fitness"] if key == "fitness" else []
                        },
                    },
                    semantic.PROMPT,
                    semantic.contract(
                        *semantic.options(Settings(telegram_user_id=1001))
                    ),
                    key,
                )
            if key == "fitness":
                yield (
                    "adviser",
                    {
                        "contract": "perspectives-v3",
                        "question": text,
                        "evidence": {"fitness": {"allowed": []}},
                    },
                    roles.coach(["fitness"])
                    + adviser_ai.INSTRUCTION
                    + " Use original and programme for proposed quantities.",
                    adviser_ai.Opinion,
                    key,
                )
            if key in ("planning", "board"):
                yield (
                    "chair" if key == "board" else "planning",
                    dict(
                        demo,
                        request=text,
                        contributions={
                            "fitness": {"recommendation": "Try a short session."},
                            "family": {"recommendation": "Leave the afternoon free."},
                        }
                        if key == "board"
                        else {},
                    ),
                    roles.CHIEF
                    + (roles.CHAIR if key == "board" else "")
                    + council.INSTRUCTION,
                    council.Plan,
                    key,
                )
            if name == "smoke":
                return


async def run(cfg, name, live):
    jobs = list(cases(name))
    if not jobs:
        raise SystemExit("Choose smoke, fitness, commitments, planning, board or all.")
    cost = Decimal(0)
    for role, data, prompt, schema, key in jobs:
        print(key, role, ai.model_for(cfg, role))
        cost += ai.reservation(
            cfg, ai.payload(cfg, role, json.dumps(data), prompt, schema)
        )
    priced = bool(cfg.input_usd_per_million and cfg.output_usd_per_million)
    print(
        "Synthetic only · maximum requests",
        len(jobs),
        "· reserved USD",
        cost if priced else "unpriced",
        "· cap",
        cfg.evaluation_max_usd,
    )
    if not live:
        return
    if (
        not priced
        or cost > cfg.evaluation_max_usd
        or not sys.stdin.isatty()
        or input("Type PAY FOR SYNTHETIC TEST to proceed: ") != "PAY FOR SYNTHETIC TEST"
    ):
        raise SystemExit("Disabled, over cap or cancelled.")
    with db.connect() as conn:
        for role, data, prompt, schema, key in jobs:
            ref = role + ":trial:" + secrets.token_hex(12)

            def check(raw, data=data, schema=schema):
                if schema is council.Plan:
                    council.verify(schema.model_validate(raw), data)
                elif schema is adviser_ai.Opinion:
                    adviser_ai.validate(raw, data)

            try:
                answer = await ai.request(
                    conn,
                    cfg,
                    ref,
                    text=json.dumps(data),
                    coach=prompt,
                    contract=schema,
                    validate=check,
                )
                if role == "semantic":
                    print(
                        "Intent",
                        answer["intent"],
                        "advisers",
                        answer["advisers"],
                        "operations",
                        [o["kind"] for o in answer["operations"]],
                    )
                    if key == "commitments":
                        print(
                            "Family operation",
                            any(
                                o["kind"] == "commitment"
                                and o["period"] == "next week"
                                and o["adviser"] == "family"
                                for o in answer["operations"]
                            ),
                        )
                elif role == "adviser":
                    print(
                        "Fitness programme",
                        answer["order"] == ["fitness"]
                        and any(x["kind"] == "programme" for x in answer["reasoning"]),
                    )
                else:
                    print("Validated references and windows", len(answer["priorities"]))
                print(
                    "Validated synthetic output for human assessment",
                    json.dumps(answer, ensure_ascii=False),
                )
            except Exception as exc:
                print("Rejected or unavailable", type(exc).__name__)
            finally:
                with db.transaction(conn, cfg) as c:
                    print(
                        c.execute(
                            "UPDATE ai_usage SET result=NULL WHERE ref=%s RETURNING latency_ms,input_tokens,output_tokens,estimated_usd,failure",
                            (ref + "/0",),
                        ).fetchone()
                    )


if __name__ == "__main__":
    asyncio.run(
        run(
            Settings.load()
            if sys.argv[1:] or os.path.exists("/etc/aurora/aurora.env")
            else Settings(telegram_user_id=1001),
            os.getenv("CASE") or "smoke",
            sys.argv[1:] == ["live"],
        )
    )
