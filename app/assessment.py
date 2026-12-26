"""Explicit, bounded second opinions. Models can select only local experiments."""

import json
import re
from typing import Literal

import httpx
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict

from . import ai, db, email_report, intelligence, reasoning, signals

TRIALS = {
    "purpose": "Ask who still uses the output. Test skipping one unused section with their agreement.",
    "simplify": "Mark each repeated collection step next time. Try removing one duplicate.",
    "delegate": "Ask one willing person to try a small handover. Compare review time with doing it yourself.",
    "automate": "Only after removing duplication, test one repeatable step on dummy data. Include maintenance and review.",
    "investigate": "Time preparation and rework separately next time. Check whether both are necessary.",
    "protect": "Keep the next session free from interruptions. Check whether it still feels worthwhile.",
    "requests": "Check the open response list in /followups before reading routine updates.",
    "filter": "Review the bulk count against a small sample in the original mailbox before changing any rule.",
    "coverage": "Compare the last checkpoint with the native mailbox before relying on this index.",
}


class Choice(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    trial: Literal[
        "purpose",
        "simplify",
        "delegate",
        "automate",
        "investigate",
        "protect",
        "requests",
        "filter",
        "coverage",
    ]
    reference: str
    confidence: Literal["low", "medium"]


class Experiment(Choice):
    hypothesis: str
    comparison: str

    def detail(self):
        # No new action, numerical claim or provider text in a reusable packet.
        if not self.hypothesis.startswith(
            (
                "Repeated ",
                "Reported ",
                "Ongoing ",
                "Enjoyment ",
                "Preparation ",
                "Maintenance ",
            )
        ) or not self.comparison.startswith(
            ("Compare ", "Measure ", "Track ", "Count ")
        ):
            raise ValueError
        for phrase in (self.hypothesis, self.comparison):
            if not re.fullmatch(r"[A-Za-z ,’-]{8,140}\.?", phrase) or re.search(
                r"automat|delegat|software|scripts?|bots?|save|saving|hours?|minutes?|send|share|book|approv|commission|build|execut|replace|outsource|must|guarantee|will |always|never|\bAI\b",
                phrase,
                re.IGNORECASE,
            ):
                raise ValueError
        if not re.search(r"\b(may|might|could)\b", self.hypothesis):
            raise ValueError
        return (
            "\nPossible explanation · "
            + self.hypothesis
            + "\nTest · "
            + self.comparison
        )


def evidence(c, cfg, now, role):
    from .activities import history
    from .correspondence import mailboxes
    from .ledger_export import proposals

    day = now.astimezone(cfg.zone).date()
    if role == "email":
        if not mailboxes(cfg):
            return None
        n = email_report.totals(c, cfg, now, "7d")
        if not n["attempts"]:
            return None
        data = {k: n[k] for k in ("assessed", "background", "incomplete", "repeat")}
        choices = ["coverage"]
        if n["background"]:
            choices.append("filter")
        if n["REQUEST_RECEIVED"]:
            data["requests"] = n["REQUEST_RECEIVED"]
            choices.append("requests")
        local = f"Past seven days · {n['assessed']} newly assessed, {n['background']} bulk, {n['incomplete']} incomplete mailbox checks. Indexed results only."
        identity = mailboxes(cfg)
    else:
        rows = [
            r
            for r in history(c, day, cfg)
            if r.source_type in ("text", "voice") and r.day <= day
        ]
        ranked, _ = proposals(c, rows, day, cfg)
        excluded = {
            r["topic"]
            for r in c.execute(
                "SELECT topic FROM activities WHERE ai_excluded AND NOT cancelled"
            )
        }
        if not ranked:
            return None
        p = ranked[0]
        group = [a for a in rows if a.id in p["evidence"]]
        if not group:
            return None
        protected = p["action"] == "PROTECT"
        choices = ["protect"] if protected else ["investigate", "simplify", "purpose"]
        for k, v in [("automation", "automate"), ("delegation", "delegate")]:
            if not protected and signals.supported(group, k):
                choices.append(v)
        data = {
            k: p[k]
            for k in (
                "minutes",
                "friction",
                "confidence",
                "action",
                "build",
                "upkeep",
                "weekly",
            )
        }
        data.update(
            days=len({a.day for a in group}), enjoyed=any(a.enjoyment for a in group)
        )
        identity = [
            p["topic"],
            p["status"],
            p["evidence"],
            intelligence.mode(c, cfg),
            reasoning.shared_scope(c, cfg, day),
        ]
        effort = (
            f"{p['minutes']} conservative minutes"
            if p["minutes"]
            else "duration unknown"
        )
        scenario = (
            f" · 25% scenario {p['weekly']} min, unverified" if p["weekly"] else ""
        )
        local = (
            f"{p['topic'].capitalize()} · {data['days']} recorded days in the last week · {effort}{scenario}.\n"
            + (
                "This looks worth protecting."
                if protected
                else "Repeated effort or friction may warrant a small test. Check privacy, setup and ongoing review costs first."
            )
        )
        if p["topic"] in excluded or any(
            reasoning.PRIVATE.search(a.title) for a in group
        ):
            choices = []
    packet = {"summary": data, "allowed": choices}
    if role == "opportunity":
        packet["format"] = "experiment-v2"
    stamp = reasoning.digest([str(day), identity, packet, ai.model_for(cfg, role)])
    return local, packet, stamp, identity


def route(c, cfg, now, s, state):
    if s not in (
        "/assess",
        "should i change my biggest time commitment",
        "which routine should i simplify",
        "/emailinsight",
    ):
        return
    role = "email" if s == "/emailinsight" else "opportunity"
    result = evidence(c, cfg, now, role)
    if not result:
        return (
            "No eligible evidence yet. Try /emailreport."
            if role == "email"
            else "Which recurring activity should we review? I have no eligible pattern yet."
        )
    local, packet, stamp, identity = result
    if role == "opportunity":
        state["assessment_ids"] = identity[2][:50]
        state["assessment_basis"] = stamp
    enabled = cfg.email_ai_enabled if role == "email" else cfg.opportunity_ai_enabled
    if (
        enabled
        and packet["allowed"]
        and intelligence.mode(c, cfg) in ("smart", "ai_first")
    ):
        state.update(_role=role, assessment=stamp)
    else:
        state["_reason"] = "mail_private" if role == "email" else "deterministic"
    return local + (
        "\nLocal suggestion · " + TRIALS[packet["allowed"][0]]
        if packet["allowed"]
        else "\nKeep this review local. No verified saving."
    )


async def complete(conn, cfg, ref, now, local, role):
    def current(c):
        if intelligence.mode(c, cfg) not in ("smart", "ai_first") or not (
            cfg.email_ai_enabled if role == "email" else cfg.opportunity_ai_enabled
        ):
            return
        result = evidence(c, cfg, now, role)
        if (
            result
            and c.execute(
                "SELECT 1 FROM conversation_turns WHERE ref=%s AND subject->>'assessment'=%s",
                (str(ref), result[2]),
            ).fetchone()
        ):
            return result

    with db.transaction(conn, cfg) as c:
        result = current(c)
        if not result:
            return "Evidence changed. Please ask again.", "private", {}, None
        intro, packet, stamp, _ = result
        cache_key = role + ":" + stamp
        cached = c.execute(
            "SELECT 1 FROM ai_usage WHERE ref=%s AND validated AND result IS NOT NULL",
            (cache_key + "/0",),
        ).fetchone()
        c.execute(
            "UPDATE conversation_turns SET subject=subject||%s WHERE ref=%s",
            (
                Jsonb(
                    {
                        "scope": reasoning.shared_scope(
                            c, cfg, now.astimezone(cfg.zone).date()
                        )
                    }
                ),
                str(ref),
            ),
        )

    contract = Experiment if role == "opportunity" else Choice

    def validate(out):
        pick = contract.model_validate(out)
        if isinstance(pick, Experiment):
            pick.detail()
        if pick.reference != "summary" or pick.trial not in packet["allowed"]:
            raise ValueError

    try:
        out = await ai.request(
            conn,
            cfg,
            cache_key,
            text=json.dumps(packet),
            coach="Select the smallest useful allowed trial. Reference summary. Prefer simplification to software. Respect enjoyment, risk, uncertain evidence and maintenance. Weekly is only a scenario."
            + (
                " Write a cautious hypothesis starting Repeated, Reported, Ongoing, Enjoyment, Preparation or Maintenance with may, might or could. For the selected trial give a practical comparison starting Compare, Measure, Track or Count. Each is one plain English sentence under one hundred and forty letters. No numbers, promises, savings, tools, instructions to others or new actions."
                if role == "opportunity"
                else ""
            ),
            contract=contract,
            validate=validate,
            authorise=lambda c: bool(current(c)),
        )
        validate(out)
    except ai.Deferred as exc:
        return local, "budget" if str(exc) == "budget" else "disabled", {}, None
    except (
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        httpx.HTTPError,
        TimeoutError,
    ):
        return local, "provider_error", {}, None
    with db.transaction(conn, cfg) as c:
        if not current(c):
            return "Evidence changed. Please ask again.", "private", {}, None
    return (
        intro
        + "\nSuggested experiment · "
        + TRIALS[out["trial"]]
        + (Experiment.model_validate(out).detail() if role == "opportunity" else "")
        + "\nConfidence "
        + out["confidence"]
        + ". Outcome unknown.",
        "cache" if cached else "generated",
        {"summary": 1},
        None,
    )
