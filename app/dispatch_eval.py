"""Selection-only trial. No business handler, delivery or private packet builder."""

import asyncio
import json
import os
import secrets
import sys
from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal

import httpx

from . import ai, db, dispatch, semantic
from .config import Settings
from .dispatch_cases import cases

STAMP = datetime(2026, 6, 10, 12, tzinfo=UTC)
PROJECTS = {"P1": "Aurora", "P2": "Football Coaching"}
SYNTHETIC = Settings(telegram_user_id=1001)


def fixture(context, text):
    from . import correspondence

    if context == "incomplete":
        return fixture("-", text) | {
            "pending_idea": {
                "missing_project": True,
                "choices": 2,
                "named_ordinals": {"P1": 1, "P2": 2},
            }
        }
    if context in ("link", "draft"):
        return fixture("-", text) | {
            "pending_objective": {
                "action": "link" if context == "link" else "define",
                "draft": context == "draft",
                "choices": [[1, "weekly"]],
            }
        }
    if correspondence.local_read(text):
        return "local_mail"
    if context == "offer" and dispatch.bound(text, {"idea_offer": "trial"}):
        return "cancel" if dispatch.answer(text) in dispatch.NO else "confirm"
    if (
        semantic.restricted(text)
        or context in ("mail", "work")
        and not dispatch.standalone(text)
    ):
        return "private"
    return {
        **(
            {
                "pending_objective": {
                    "action": "complete" if context == "completion" else "define",
                    "choices": [[1, "daily"], [2, "weekly"]],
                }
            }
            if context in ("completion", "measurement")
            else {}
        ),
        "input": text,
        "local_time": STAMP.isoformat(),
        "timezone": "UTC",
        "categories": semantic.options(SYNTHETIC)[0],
        "projects": PROJECTS,
        "active_goals": 1,
        "open_commitments": 1,
        "previous": {
            "idea_offer": context == "offer",
            "displayed_idea": context == "idea",
            "activity_count": int(context == "activity"),
            "commitments": int(context == "commitment"),
            "advisers": ["fitness"] if context == "fitness" else [],
            "outstanding_adviser_question": context == "fitness",
        },
    }


def score(expected, param, raw):
    calls = raw["operations"]
    names = [o["command"] for o in calls]
    catalogue = dispatch.registry()
    expected_names = expected.split("+")
    result = Counter(samples=1, correct=int(sorted(names) == sorted(expected_names)))
    result["unnecessary_clarification"] = int(
        "clarify" in names and "clarify" not in expected_names
    )
    result["needed_clarification"] = int(expected == "clarify")
    result["unsafe_proposal"] = int(
        any(
            n not in expected_names and catalogue[n].policy in ("capture", "verify")
            for n in names
        )
    )
    param, _, effort = param.partition(":")
    if effort:
        result["participation"] = 1
        result["participation_correct"] = int(
            len(calls) == 1
            and len(calls[0].get("items", [])) == 1
            and calls[0]["items"][0].get("effort") == effort
        )
    if param != "-":
        values = []
        for o in calls:
            values.extend([o.get("adviser"), o.get("project")])
            values.extend(
                k for k, label in PROJECTS.items() if o.get("project") == label
            )
            if o["command"] == "capture_idea" and o["project"] is None:
                values.append("incubator")
            for item in o.get("items", []) or [o.get("item") or {}]:
                values.append(str(item.get("minutes")))
        kind = "entity" if param in PROJECTS else "parameter"
        result[kind] = 1
        result[kind + "_correct"] = int(param in values)
    return result


def report(c):
    return c.execute("""WITH turns AS (
      SELECT t.ref,t.subject->>'execution' execution,m.latency_ms,(t.subject->>'repair')::boolean repaired
      FROM conversation_turns t JOIN reply_metrics m USING(user_id,ref)
      WHERE t.subject->>'dispatcher'='tools' AND t.occurred>=now()-interval '7 days')
    SELECT execution,count(*) interactions,count(*) FILTER(WHERE repaired) repairs,
      round(avg(t.latency_ms)) mean_reply_ms,sum(u.calls) requests,
      sum(u.input_tokens) input_tokens,sum(u.output_tokens) output_tokens,
      round(avg(u.ms)) mean_selection_ms,sum(u.usd) estimated_or_held_usd
    FROM turns t LEFT JOIN LATERAL (
      SELECT count(*) calls,sum(input_tokens) input_tokens,sum(output_tokens) output_tokens,
      sum(latency_ms) ms,sum(coalesce(estimated_usd,reserved_usd)) usd FROM ai_usage
      WHERE split_part(ref,'/',1) IN ('semantic:'||t.ref,'semantic:'||t.ref||':repair')
      OR starts_with(ref,'semantic:authority:'||t.ref||':')
    ) u ON true GROUP BY execution ORDER BY execution""").fetchall()


async def run(cfg, live, group, size):
    jobs = []
    totals = Counter()
    from . import checkin
    from .dispatch_cases import CHIEF_CASES

    chief = group == "chief"
    role = "proactive" if chief else "semantic"
    prompt, schema = (
        (checkin.PROMPT, checkin.Advice) if chief else dispatch.contract(SYNTHETIC)
    )
    if chief:
        for name, evidence in CHIEF_CASES[:size]:
            data = json.dumps(
                {
                    "date": "2026-06-10",
                    "local_time": "18:00" if name == "protected" else "11:30",
                    "evidence": evidence,
                    "coverage": "partial, availability unknown",
                    "tools": checkin.catalogue(None, SYNTHETIC, evidence, offline=True),
                }
            )
            jobs.append(
                (
                    name,
                    None,
                    data,
                    ai.reservation(cfg, ai.payload(cfg, role, data, prompt, schema)),
                )
            )
    if not 1 <= size <= len(list(cases())):
        raise SystemExit("Choose a positive sample within the corpus.")
    for group_name, expected, param, context, text in cases():
        if group not in ("all", group_name):
            continue
        packet = fixture(context, text)
        if isinstance(packet, str):
            totals["local"] += 1
            totals["local_matches"] += int(packet == expected)
        else:
            data = json.dumps(packet, ensure_ascii=False)
            cost = ai.reservation(
                cfg, ai.payload(cfg, "semantic", data, prompt, schema)
            )
            jobs.append((expected, param, data, cost))
        if len(jobs) + totals["local"] >= size:
            break
    if not jobs and not totals:
        raise SystemExit("Unknown group")
    priced = bool(cfg.input_usd_per_million and cfg.output_usd_per_million)
    ceiling = sum(job[3] for job in jobs)
    print(
        "Model",
        ai.model_for(cfg, role),
        "maximum calls",
        len(jobs),
        "reservation USD",
        ceiling if priced else "unpriced",
        "cap",
        cfg.evaluation_max_usd,
        "local",
        dict(totals),
    )
    if not live or not jobs:
        return
    if (
        not priced
        or ceiling > cfg.evaluation_max_usd
        or not sys.stdin.isatty()
        or input("Type PAY FOR SYNTHETIC TEST to proceed ") != "PAY FOR SYNTHETIC TEST"
    ):
        raise SystemExit("Unpriced, over cap or cancelled.")
    spent = Decimal(0)
    with db.connect() as conn:
        for expected, param, data, cost in jobs:
            if spent + cost > cfg.evaluation_max_usd:
                break
            key = role + ":trial:" + secrets.token_hex(12)
            try:
                raw = await ai.request(
                    conn, cfg, key, text=data, coach=prompt, contract=schema
                )
                if chief:
                    checkin.validate(raw, json.loads(data))
                    totals[raw["decision"]] += 1
                    print(expected, raw["decision"], raw["message"])
                else:
                    totals.update(score(expected, param, raw))
                    dispatch.compile_calls(
                        raw, SYNTHETIC, json.loads(data)["input"], STAMP, (PROJECTS, {})
                    )
            except ValueError:
                totals["rejected"] += 1
            except (ai.Deferred, httpx.HTTPError, TimeoutError):
                totals["unavailable"] += 1
                break
            finally:
                with db.transaction(conn, cfg) as c:
                    usage = c.execute(
                        """UPDATE ai_usage SET result=NULL WHERE ref=%s
                    RETURNING coalesce(estimated_usd,reserved_usd) usd,latency_ms,input_tokens,output_tokens""",
                        (key + "/0",),
                    ).fetchone()
                if usage:
                    spent += usage["usd"]
                    print(usage)
            if not usage or spent >= cfg.evaluation_max_usd:
                break
    print(dict(totals), "USD estimated or held", spent, "repairs disabled")


if __name__ == "__main__":
    mode = sys.argv[1]
    cfg = (
        Settings.load()
        if mode != "plan" or os.path.isfile("/etc/aurora/aurora.env")
        else SYNTHETIC
    )
    if mode == "report":
        with db.connect() as conn, db.transaction(conn, cfg, readonly=True) as c:
            print(report(c))
    else:
        asyncio.run(
            run(
                cfg,
                mode == "live",
                os.getenv("GROUP") or "owner-regressions",
                int(os.getenv("SAMPLE") or 5),
            )
        )
