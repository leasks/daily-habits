"""Interactive synthetic provider check. The only production writes are metering."""

import asyncio
import json
import os
import secrets
import sys
from datetime import datetime
from decimal import Decimal

from . import adviser_ai, ai, council, db, diagnostics, roles, semantic
from .config import Settings


def cases(name):
    if name in ("day12", "day12-smoke", "day121"):
        from .trial_packets import PACKETS, RELIABILITY

        packets = (
            PACKETS
            if name != "day121"
            else [PACKETS[7], PACKETS[11], PACKETS[12], *RELIABILITY]
        )
        for index, (expected, data) in enumerate(packets):
            if name == "day12-smoke" and index not in (0, 7, 11):
                continue
            if "effects" in data:
                yield (
                    "semantic",
                    data,
                    semantic.VERIFY,
                    semantic.AuthorityCheck,
                    expected,
                )
            elif expected:
                yield (
                    "semantic",
                    data,
                    semantic.PROMPT,
                    semantic.contract(
                        *semantic.options(Settings(telegram_user_id=1001))
                    ),
                    expected,
                )
            else:
                yield (
                    "adviser",
                    data,
                    roles.coach(data["roles"]) + "\n" + adviser_ai.DIRECT,
                    adviser_ai.direct_contract(data),
                    "direct",
                )
        return
    demo = {
        "coverage": "synthetic partial coverage",
        "local_time": "2030-01-06T18:00+00:00",
        "zone": "Europe/London",
        "period": ["2030-01-07", "2030-01-07"],
        "maximum_priorities": 3,
        "domains": ["fitness", "family"],
        "resolved": [],
        "windows": {"w0": ["2030-01-07 11:00", 45]},
        "evidence": {
            "day0": ["2030-01-07", True, False, 1],
            "busy1": ["2030-01-07", ["10:00", "11:00"], False],
            "busy2": ["2030-01-07", ["10:30", "11:00"], False],
            "goal0": ["fitness", "2030-02-03"],
            "promise1": ["family", "2030-01-07", "2030-01-13", "2030-01-13", False],
            "mail0": ["important follow-ups", 1],
            "progress_fitness": ["fitness", 2],
        },
        "approved": {},
    }
    question = "Ask the fitness coach for some exercises I can do for arms and chest body strength which would only use dumbbells and resistance bands or own body weight"
    scenarios = {
        "fitness": [question, "Can we make that home routine shorter?"],
        "commitments": [
            "For next week i want to make sure i do activities that are fun for my children as my wife is away. Mark that as a commitment to monitor",
            "Next week, please make a commitment to do something fun with the children.",
        ],
        "privacy": ["Plan a picnic with jamie and the children tomorrow"],
        "approval": [
            "Yes, let’s do that.",
            "Accept the first one.",
            "Agree the whole plan.",
        ],
        "planning": ["What's the plan for tomorrow?", "Keep tomorrow afternoon free."],
        "board": ["What does the whole board recommend?"],
    }
    for key, questions in scenarios.items():
        if name not in ("all", key) and not (name == "smoke" and key == "fitness"):
            continue
        for index, q in enumerate(questions):
            text = semantic.minimise(q)
            if semantic.restricted(text):
                raise ValueError("privacy")
            if key != "board":
                yield (
                    "semantic",
                    {
                        "input": text,
                        "local_time": "2030-01-06T18:00:00+00:00",
                        "timezone": "Europe/London",
                        "previous": {
                            "board": key == "approval",
                            "visible_count": 3 if key == "approval" else 0,
                            "displayed_numbers": [1, 2, 3] if key == "approval" else [],
                            "selected": None,
                            "recommendation": bool(index and key == "fitness"),
                            "advisers": ["fitness"] if key == "fitness" else [],
                        },
                    },
                    semantic.PROMPT,
                    semantic.contract(
                        *semantic.options(Settings(telegram_user_id=1001))
                    ),
                    key,
                )
            if name == "smoke":
                return
            if key == "fitness":
                yield (
                    "adviser",
                    {
                        "contract": "perspectives-v3",
                        "question": text,
                        "roles": ["fitness"],
                        "intent": "advice",
                        **(
                            {
                                "previous_recommendation": "Try two sets each of dumbbell presses, band rows and press-ups."
                            }
                            if index
                            else {}
                        ),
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
                        approved={
                            "planning": [["goal", "Improve upper body strength"]],
                            "promise1": "Protect family time",
                        }
                        if index or key == "board"
                        else {},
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


async def run(cfg, name, live):
    jobs = list(cases(name))
    if not jobs:
        raise SystemExit(
            "Choose day121, day12, day12-smoke, smoke, fitness, commitments, privacy, approval, planning, board or all."
        )
    cost = Decimal(0)
    maximum = len(jobs)
    if name.startswith("day12"):
        print(
            "Synthetic packet replay. No owner operations. Adviser enabled",
            cfg.adviser_ai_enabled,
            "question context",
            cfg.adviser_question_context,
            "professional",
            cfg.professional_questions,
            "diagnostics",
            cfg.engineering_diagnostics,
            "productivity",
            cfg.productivity_context,
        )
    for role, data, prompt, schema, key in jobs:
        expected = (
            key
            if isinstance(key, tuple)
            else {
                "allow": "Allow the explicit family commitment",
                "consult": "Reject persistence and consult Engineering",
                "direct": "Validated advice using the supplied synthetic evidence",
                "fitness": "Fitness advice, equipment and shorter follow-up",
                "privacy": "Only generic family ideas",
                "approval": "Clarify ambiguous consent, then first only, then whole",
                "planning": "Tomorrow clash, provisional windows only",
                "commitments": "Single family commitment for next week",
                "board": "Reconcile competing proposals",
            }[key]
        )
        print(key, role, ai.model_for(cfg, role), "· expect", expected)
        cost += ai.reservation(
            cfg, ai.payload(cfg, role, json.dumps(data), prompt, schema)
        )
        if key == "direct":
            maximum += 1
            cost += ai.reservation(
                cfg,
                ai.payload(cfg, role, json.dumps(data), prompt + "x" * 1024, schema),
            )
    priced = bool(cfg.input_usd_per_million and cfg.output_usd_per_million)
    print(
        "Synthetic only · maximum requests",
        maximum,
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
    if any(
        key == "direct"
        and (
            not cfg.adviser_ai_enabled
            or cfg.adviser_question_context != "screened_personal"
            or (
                "diagnostics" in data
                and not (
                    cfg.professional_questions
                    and cfg.engineering_diagnostics
                    and cfg.ai_diagnostics_enabled
                )
            )
            or ("productivity" in data and not cfg.productivity_context)
        )
        for _, data, _, _, key in jobs
    ):
        raise SystemExit("Adviser or tool permission disabled.")
    planning_ready = False
    with db.connect() as conn:
        for role, data, prompt, schema, key in jobs:
            if role == "planning" and not planning_ready:
                print("Skipped synthesis · planning intent or period not validated")
                continue
            if key == "planning" and role == "semantic":
                planning_ready = False
            ref = role + ":trial:" + secrets.token_hex(12)

            def check(raw, data=data, schema=schema):
                if schema is semantic.AuthorityCheck:
                    if len(schema.model_validate(raw).verdicts) != len(data["effects"]):
                        raise ValueError("conflicting_operations")
                elif schema is council.Plan:
                    council.verify(schema.model_validate(raw), data)
                elif issubclass(schema, adviser_ai.Opinion):
                    adviser_ai.validate(raw, data)
                else:
                    semantic.records(
                        schema.model_validate(raw),
                        data["input"],
                        datetime.fromisoformat(data["local_time"]),
                        Settings(telegram_user_id=1001),
                    )

            try:
                for attempt in range(2):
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
                        break
                    except ValueError as exc:
                        if key != "direct" or attempt:
                            raise
                        correction = diagnostics.repair_instruction(
                            exc, "adviser_validation"
                        )
                        print("First attempt rejected", correction)
                        if len(correction) > 1024:
                            raise
                        prompt += correction
                        ref += ":repair"
                if isinstance(key, tuple):
                    intent, tool, adviser = key
                    ops = answer["operations"]
                    print(
                        "Expected route",
                        answer["intent"] == intent and answer["tool"] == tool,
                        "adviser",
                        not adviser
                        or adviser in answer["advisers"]
                        or any(o["adviser"] == adviser for o in ops),
                        "write scope",
                        (
                            len(ops) == 1
                            and ops[0]["kind"] == "commitment"
                            and ops[0]["permission"] == "persist"
                            and bool(ops[0]["authority"])
                            and ops[0]["authority"] in data["input"]
                        )
                        if intent == "act"
                        else not ops,
                    )
                if schema is semantic.AuthorityCheck:
                    print("Independent permission matched", answer["verdicts"] == [key])
                elif key == "direct":
                    print(
                        "Validated repair" if attempt else "Validated first attempt",
                        data["roles"],
                    )
                elif role == "semantic":
                    if key == ("log", None, "fitness"):
                        print(
                            "Concurrent logs and both follow-ups",
                            [
                                (a["minutes"], a["relation"])
                                for a in answer["activities"]
                            ]
                            == [(40, None), (25, "inside")]
                            and {"progress", "consult"} <= set(answer["secondary"]),
                        )
                    if key == "planning":
                        planning_ready = (
                            answer["intent"] == "plan"
                            and answer["period"] == "tomorrow"
                        )
                    if key == "approval":
                        ops = answer["operations"]
                        print(
                            "Scope check",
                            (not ops and answer["intent"] == "clarify")
                            if data["input"].startswith("Yes")
                            else (
                                len(ops) == 1
                                and ops[0]["kind"] == "agree_board"
                                and (ops[0]["selection"] or [ops[0]["subject"]])
                                == (
                                    ["whole"]
                                    if data["input"].startswith("Agree")
                                    else ["first"]
                                )
                            ),
                        )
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
                    root = ref.removesuffix(":repair")
                    print(
                        c.execute(
                            "UPDATE ai_usage SET result=NULL WHERE ref=ANY(%s) RETURNING latency_ms,input_tokens,output_tokens,estimated_usd,coalesce(estimated_usd,reserved_usd) accounted_usd,failure,diagnostic->>'repair' repair,diagnostic->>'reason' reason",
                            ([root + "/0", root + ":repair/0"],),
                        ).fetchall()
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
