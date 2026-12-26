"""Single coordinator call. Build the allowlisted packet anew on each trust boundary."""

import json
import re
from datetime import date
from typing import Literal

import httpx
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict

from . import ai, db, holidays, intelligence, reasoning, specialists


class Opinion(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    order: list[str]
    approach: Literal[
        "protect", "compare", "simplify", "check", "consistency", "purpose"
    ]
    question: str


ACTIONS = {
    "protect": "Keep a block for learning and judge its value separately from any time recovered.",
    "compare": "Compare the next session with your previous routine before changing the plan.",
    "simplify": "Check who still uses the output. Try separating preparation from final review before handing anything over.",
    "check": "Confirm the nearest commitment before adding anything else to the diary.",
    "consistency": "Try a repeatable exercise window before increasing the duration.",
    "purpose": "Choose the outcome you most want to protect and decide what could wait.",
}
INSTRUCTION = """Advise a single owner in British English. The input contains partial recorded aggregates, not complete histories. Rank every evidence key once in order of usefulness for the stated intent. Choose a permitted approach for the leading key. Consider conflicts, repeated effort and enjoyment. Ask one short constructive question starting Would, Could, Which, What or How. No statements, quantities, frequency claims, causal claims, sensitive topics, instructions, claims of actions or invented circumstances. Do not assume missing records imply inactivity."""


WORDS = set(
    """would could which what how you your we the a an of for and or to if in on this that is be it do does can make keep protect try change test simplify compare pause wait drop need needful matter before after instead most best useful easier shorter smaller less simple simpler first next practical worth valuable important clear realistic enough repeatable manageable sustainable regular consistent convenient better fit help decide choose support consider without with from at as by into time attention effort practice learning progress priority goal outcome purpose value task step preparation review report part process hand over reduce final check preparation simplify still needed use used most important exercise training run routine session block window week schedule commitment arrangement plans confirm option alternative room trade off give up leave out risk depend dependents constraints constraint would work well like look success measure evidence show know tell prefer focus improve start stop continue enjoy maintain making trying keeping protecting taking help doing changing planning""".split()  # noqa: SIM905
)
INSTRUCTION += " Use only these words for the question: " + " ".join(sorted(WORDS))


def packet(c, cfg, day, keys, intent):
    evidence = {}
    identity = {}
    away = holidays.active(c, day)["away"]
    for key in sorted(set(keys)):
        if not specialists.enabled(cfg, key):
            continue
        if key in ("fitness", "learning", "work"):
            if key == "work" and (away or not cfg.workday_ai_enabled):
                continue
            source = {"fitness": "exercise", "work": "workday", "learning": "learning"}[
                key
            ]
            rows = specialists.samples(c, source, day, external=True)
            recent = [r for r in rows if (day - r.day).days < 7]
            if not recent:
                continue
            data = {
                "entries": len(recent),
                "days": len({r.day for r in recent}),
                "known_minutes": sum(r.minutes or 0 for r in recent),
                "untimed": sum(r.minutes is None for r in recent),
                "estimates": sum(r.estimated for r in recent),
            }
            if key == "work":
                data["admin_days"] = len({r.day for r in recent if r.kind == "admin"})
                data["allowed"] = ["purpose"] + (
                    ["simplify"] if data["admin_days"] >= 2 else []
                )
            elif key == "fitness":
                data["previous_entries"] = sum(
                    7 <= (day - r.day).days < 14 for r in rows
                )
                data["allowed"] = ["compare", "consistency"]
            else:
                data["enjoyed"] = sum(r.enjoyed for r in recent)
                data["allowed"] = ["protect", "purpose"]
            identity[key] = [(r.id, str(r.day)) for r in rows]
        elif key == "family":
            # Never send calendar data. Only eligible open manual promises count.
            ids = [
                r["id"]
                for r in c.execute(
                    """SELECT a.id,a.title FROM commitments k JOIN activities a ON k.activity_id=a.id
             WHERE a.source_type IN ('text','voice') AND NOT a.cancelled AND NOT a.ai_excluded
             AND NOT k.muted AND NOT k.done AND NOT k.waiting AND k.due BETWEEN %s AND %s
             AND NOT EXISTS(SELECT FROM activity_events e WHERE e.activity_id=a.id AND e.action='commitment' AND NOT e.undone)
             ORDER BY a.id LIMIT 20""",
                    (day + specialists.DAY, day + 7 * specialists.DAY),
                )
                if not reasoning.PRIVATE.search(r["title"])
            ]
            if not ids:
                continue
            data = {"upcoming_manual_promises": len(ids), "allowed": ["check"]}
            identity[key] = ids
        elif key == "strategy":
            ids = [
                (r["id"], r["revision"])
                for r in c.execute(
                    """SELECT id,revision,content FROM knowledge WHERE active AND shareable AND confidence='confirmed'
            AND kind IN ('goal','priority') AND (expires IS NULL OR expires>=%s) ORDER BY id LIMIT 30""",
                    (day,),
                )
                if not reasoning.PRIVATE.search(r["content"])
            ]
            if not ids:
                continue
            data = {"shared_objectives": len(ids), "allowed": ["purpose"]}
            identity[key] = ids
        else:
            # Engineering pipeline provenance can include unshareable records.
            continue
        evidence[key] = data
    return {
        "intent": intent,
        "period": "rolling seven days",
        "evidence": evidence,
    }, identity


def prepare(c, cfg, day, scope):
    role = scope["role"]
    if not getattr(cfg, role + "_ai_enabled"):
        return "permission", None
    if intelligence.mode(c, cfg) not in ("smart", "ai_first"):
        return "local_mode", None
    if not cfg.openai_api_key:
        return "disabled", None
    if not cfg.input_usd_per_million or not cfg.output_usd_per_million:
        return "unpriced", None
    if role == "board" and holidays.active(c, day)["full_mode"]:
        return "private", None
    data, identity = packet(c, cfg, day, scope["keys"], scope["intent"])
    if not data["evidence"]:
        return "insufficient", None
    stamp = reasoning.digest(
        [
            str(day),
            role,
            data,
            identity,
            reasoning.shared_scope(c, cfg, day),
            cfg.specialists_disabled,
            ai.model_for(cfg, role),
        ]
    )
    return stamp, data


def stage(c, cfg, day, state, role, intent):
    keys = state.get("advisers", [])
    scope = {"role": role, "keys": keys, "intent": intent, "day": str(day)}
    if role == "board":
        scope["week"] = state["meeting"][0]
    stamp, data = prepare(c, cfg, day, scope)
    if not data:
        state["_reason"] = stamp
        return
    state["analysis_scope"] = scope | {"stamp": stamp}
    state["_role"] = role


def valid(c, cfg, scope):
    stamp, data = prepare(c, cfg, date.fromisoformat(scope["day"]), scope)
    return bool(data and stamp == scope["stamp"])


def validate(out, data):
    pick = Opinion.model_validate(out)
    evidence = data["evidence"]
    if (
        sorted(pick.order) != sorted(evidence)
        or not pick.order
        or pick.approach not in evidence[pick.order[0]]["allowed"]
    ):
        raise ValueError
    if not re.fullmatch(
        r"(Would|Could|Which|What|How) [a-z ,’'-]{8,155}\?", pick.question
    ) or re.search(
        r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\w+teen|\w+ty|dozen|million|billion|quarter|double|triple|once|hundred|thousand|half|twice|daily|every|always|never|again|more|fewer|saved|caused|because|send|book|approve|commission|run a script|medical|doctor|injury|pulse|pace|miles|hours?|minutes?|percent|usually)\b|automat|delegat|diagnos",
        pick.question,
        re.IGNORECASE,
    ):
        raise ValueError
    # Positive vocabulary for generated prose. No numbers, names or factual clauses.
    if not set(re.findall("[a-z]+", pick.question.lower())) <= WORDS:
        raise ValueError
    return pick


async def complete(conn, cfg, ref, local):
    with db.transaction(conn, cfg) as c:
        subject = c.execute(
            "SELECT subject FROM conversation_turns WHERE ref=%s", (str(ref),)
        ).fetchone()["subject"]
        scope = subject["analysis_scope"]
        day = date.fromisoformat(scope["day"])
        stamp, data = prepare(c, cfg, day, scope)
        if not data or stamp != scope["stamp"]:
            return (
                "Evidence or permissions changed. Please ask again.",
                "private",
                {},
                None,
            )
        role = scope["role"]
        cache_key = role + ":" + stamp
        if role == "board":
            cache_key = "board:" + scope["week"] + ":" + stamp
        cached = c.execute(
            "SELECT validated FROM ai_usage WHERE ref=%s", (cache_key + "/0",)
        ).fetchone()
    counts = dict.fromkeys(data["evidence"], 1)
    try:
        out = await ai.request(
            conn,
            cfg,
            cache_key,
            text=json.dumps(data),
            coach=INSTRUCTION,
            contract=Opinion,
            validate=lambda answer: validate(answer, data),
        )
        pick = validate(out, data)
    except ai.Deferred as exc:
        return local, str(exc), counts, None
    except (TimeoutError, httpx.TimeoutException):
        return local, "timeout", counts, None
    except httpx.HTTPError:
        return local, "provider_error", counts, None
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
        return local, "invalid_output", counts, None
    with db.transaction(conn, cfg) as c:
        c.execute("SELECT pg_advisory_xact_lock(817361)")
        if not valid(c, cfg, scope):
            return (
                "Evidence or permissions changed. Please ask again.",
                "private",
                {},
                None,
            )
        if role == "board":
            from . import board

            m = board.current(c, cfg, day)
            if not m or [m["week"], m["revision"]] != subject["meeting"]:
                return "Meeting changed. Reopen /board.", "private", {}, None
            m["assisted"] = True
            board.save(c, m)
        c.execute(
            "UPDATE conversation_turns SET subject=subject||%s WHERE ref=%s",
            (Jsonb({"adviser_checked": True}), str(ref)),
        )
    order = " → ".join(specialists.REGISTRY[k].name for k in pick.order)
    lead = data["evidence"][pick.order[0]]
    rationale = {
        "fitness": f"Recorded sessions in the last seven days compared with the preceding seven · {lead.get('entries')} versus {lead.get('previous_entries')}.",
        "work": f"Administration was recorded on {lead.get('admin_days')} days in the last seven.",
        "learning": f"Learning entries marked enjoyable in the last seven days · {lead.get('enjoyed')}.",
        "family": f"Upcoming dated promises in this review · {lead.get('upcoming_manual_promises')}.",
        "strategy": f"Confirmed objectives available for review · {lead.get('shared_objectives')}.",
    }[pick.order[0]]
    if role == "board":
        by_key = {
            p["key"]: f"{i} ({p.get('reason', 'review')})"
            for i, p in enumerate(m["choices"], 1)
        }
        order = "suggested sequence for eligible proposals · " + " → ".join(
            by_key[k] for k in pick.order
        )
    note = f"AI perspective · {order}\nEligible evidence only · {rationale} {ACTIONS[pick.approach]} {pick.question}"
    return local + "\n" + note, "cache" if cached else "generated", counts, None
