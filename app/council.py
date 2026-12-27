"""Bounded independent contributions and a single authorised synthesis."""

import json
import re
from datetime import date, datetime, time, timedelta

import httpx
from psycopg.types.json import Jsonb

from . import (
    ai,
    authorisation,
    board,
    buttons,
    capacity,
    chief,
    claims,
    correspondence,
    db,
    holidays,
    intelligence,
    memory,
    planning,
    profile,
    promises,
    reasoning,
    roles,
    semantic,
)
from .capacity import DAY


class Contribution(semantic.Strict):
    recommendation: str
    tradeoff: str
    question: str
    evidence: list[str]
    abstain: bool


class Priority(semantic.Strict):
    adviser: semantic.Domain
    outcome: str
    reason: str
    evidence: list[str]
    window: str
    minutes: int
    success: str


class Plan(semantic.Strict):
    judgement: str
    defer: str
    priorities: list[Priority]
    question: str
    domain: semantic.Domain | None


INSTRUCTION = """Choose zero to three original concrete outcomes. Reconcile conflicts, protect slack,
look back at progress and explain the most important trade-off. Suggest what can wait.
Day evidence is date, workday, away, clash count. Promise values are domain, start, due, review and waiting. Progress is seven-day logged activity count, never proof of completion. Windows are tentative even with recent sync. Respect maximum_priorities. Use evidence keys exactly. No identifiers, dates, measurements, claims of personal history,
execution or clocks in prose. Only suggest times through supplied window keys, once each,
with fitting minutes, or empty window and zero minutes. Use imperative actions with verifiable
success criteria. Never use a question or evidence gap as a priority. Ask at most one useful
objective question with domain, avoiding recently resolved topics. Otherwise empty question and null domain."""


def slots(c, cfg, d, now, events):
    def at(h):
        return datetime.combine(d, time(h), cfg.zone)

    busy = [
        (
            a.start_at - timedelta(minutes=cfg.preparation_minutes),
            a.end_at + timedelta(minutes=cfg.transition_minutes),
        )
        for a in events
    ]
    if capacity.working(c, cfg, d):
        if cfg.workday_start >= cfg.workday_end:
            return
        busy.append(
            tuple(
                datetime.combine(d, t, cfg.zone)
                for t in (cfg.workday_start, cfg.workday_end)
            )
        )
    busy.extend((at(x), at(min(y, 23))) for x, y in capacity.protected(c, d))
    cursor = max(at(8), now + timedelta(minutes=10))
    stop = at(21)
    for a, b in sorted(busy + [(stop, stop)]):
        size = int((min(a, stop) - cursor).total_seconds() // 60) - 15
        if size >= 10:
            yield [cursor.astimezone(cfg.zone).strftime("%Y-%m-%d %H:%M"), size]
        cursor = max(cursor, b)


def stage(c, cfg, now, state, first, last, question, meeting=False):
    day = now.astimezone(cfg.zone).date()
    if (
        intelligence.mode(c, cfg) != "ai_first"
        or not cfg.planning_ai_enabled
        or (
            meeting
            and not (
                cfg.council_ai_enabled
                and cfg.board_ai_enabled
                and cfg.adviser_ai_enabled
            )
        )
        or holidays.active(c, day)["full_mode"]
    ):
        return False
    if not cfg.openai_api_key or not cfg.daily_budget:
        return False
    if not cfg.input_usd_per_million or not cfg.output_usd_per_million:
        return False
    if semantic.restricted(question) or len(question) > 1800:
        return False
    state.update(
        _role="chair" if meeting else "planning",
        brief=[str(first), str(last), question, meeting, now.isoformat()],
    )
    return True


def context(c, cfg, brief):
    first, last, question, meeting, stamp = brief
    first, last, now = (
        date.fromisoformat(first),
        date.fromisoformat(last),
        datetime.fromisoformat(stamp),
    )
    day = now.astimezone(cfg.zone).date()
    if not stage(
        c, cfg, now, {}, first, last, question, meeting
    ) or day != authorisation.today(cfg):
        raise ValueError("permission")
    keys = sorted(
        board.visible(c, cfg, day) - ({"work"} if not cfg.workday_ai_enabled else set())
    )
    evidence = {}
    links = {}
    windows = {}
    identity = []
    for i in range((last - first).days + 1):
        d = first + i * DAY
        events = capacity.events(c, cfg, d)
        excluded = {
            r["id"]
            for r in c.execute(
                "SELECT id FROM activities WHERE ai_excluded AND id=ANY(%s)",
                ([e.id for e in events],),
            )
        }
        evidence[f"day{i}"] = [
            str(d),
            capacity.working(c, cfg, d),
            holidays.active(c, d)["away"],
            len(
                list(capacity.clashes([a for a in events if a.id not in excluded], cfg))
            ),
        ]
        for a in [event for event in events if event.id not in excluded][:15]:
            evidence[f"busy{len(evidence)}"] = [
                str(d),
                "all day"
                if a.all_day
                else [
                    t.astimezone(cfg.zone).strftime("%H:%M")
                    for t in (a.start_at, a.end_at)
                ],
                a.title.startswith("Tentative"),
            ]
            identity.append([a.id, a.title, str(a.modified)])
        if (p := planning.get(c, d)) and p["accepted"]:
            evidence[f"daily{i}"] = [v["status"] for v in p["outcomes"]]
            identity.append(p["revision"])
        if excluded:
            continue
        for w in slots(c, cfg, d, now, events):
            windows[f"w{len(windows)}"] = w
    for r in promises.opened(c)[:15]:
        if (
            r["muted"]
            or r["adviser"] not in keys
            or (r["window_start"] and r["window_start"] > last)
        ):
            continue
        k = f"promise{len(links)}"
        links[k] = r["id"]
        evidence[k] = [
            r["adviser"],
            str(r["window_start"]),
            str(r["due"]),
            str(r["review_on"]),
            r["waiting"],
        ]
        identity.append([r["rev"], r["title"]])
    for g in memory.facts(c, day, ["goal", "priority"]):
        if g["adviser"] in keys and g["confidence"] == "confirmed":
            k = f"goal{len(links)}"
            links[k] = g["id"]
            evidence[k] = [g["adviser"], str(g["review_on"])]
            identity.append([g["id"], g["revision"]])
    resolved = []
    for m in board.history(c, 5):
        if meeting and m["week"] == board.start(cfg, day):
            continue
        if (
            m.get("resolved")
            and m["resolved"] != "later"
            and date.fromisoformat(m["day"]) + 28 * DAY > day
        ):
            resolved.append(m.get("discovery"))
        for p in m["choices"]:
            if p["key"] in keys:
                evidence[f"decision{len(evidence)}"] = [
                    p["key"],
                    m["week"],
                    p["status"],
                    p.get("review"),
                ]
                identity.append(p)
    for key in keys:
        evidence["progress_" + key] = [
            key,
            c.execute(
                """SELECT count(*) n FROM activities WHERE %s=ANY(domains) AND day BETWEEN %s AND %s AND status='CONFIRMED' AND NOT cancelled AND NOT ai_excluded AND source_type IN ('text','voice')""",
                (key, day - 6 * DAY, day),
            ).fetchone()["n"],
        ]
    if cfg.email_ai_enabled and correspondence.mailboxes(cfg):
        evidence["inbox"] = [
            "important follow-ups",
            sum(
                1
                for r in correspondence.items(c, cfg, day, "important")
                if not r["due"] or r["due"] <= last
            ),
        ]
    prefs = {}
    if cfg.board_context_mode == "approved_personal" and meeting:
        prefs = profile.approved(c, day, keys, revisions=identity)
    data = {
        "maximum_priorities": cfg.board_max_priorities if meeting else 3,
        "request": question,
        "period": [str(first), str(last)],
        "zone": cfg.timezone,
        "local_time": now.astimezone(cfg.zone).isoformat(timespec="minutes"),
        "coverage": chief.coverage(c, cfg, now, first, last),
        "evidence": evidence,
        "windows": windows,
        "domains": keys,
        "resolved": resolved,
        "approved": prefs,
    }
    return (
        data,
        links,
        reasoning.digest(
            [
                data,
                identity,
                links,
                cfg.adviser_context_mode,
                cfg.board_context_mode,
                cfg.planning_ai_enabled,
                cfg.briefing_ai_enabled,
                roles.coach(keys, meeting),
                ai.model_for(cfg, "planning"),
                ai.model_for(cfg, "chair"),
                ai.model_for(cfg, "adviser"),
            ]
        ),
    )


def verify(obj, data):
    def prose(value):
        claims.proposed(value)
        if re.search(r"\b\d{1,2}(?::\d{2}|\s*(?:am|pm))\b", value, re.IGNORECASE):
            raise ValueError("invalid_window")
        if len(value) > 480:
            raise ValueError("output_too_long")

    def refs(values):
        if not set(values) <= data["evidence"].keys():
            raise ValueError("invalid_evidence")

    prose(obj.question)
    if isinstance(obj, Contribution):
        refs(obj.evidence)
        prose(obj.recommendation)
        prose(obj.tradeoff)
        return
    prose(obj.judgement)
    prose(obj.defer)
    if (
        len(obj.priorities) > data.get("maximum_priorities", 3)
        or not obj.judgement
        or (
            obj.question
            and (obj.domain not in data["domains"] or obj.domain in data["resolved"])
        )
    ):
        raise ValueError("invalid_context")
    occupied = set()
    for p in obj.priorities:
        refs(p.evidence)
        for v in (p.outcome, p.reason, p.success):
            prose(v)
        if (
            not p.success.strip()
            or not p.evidence
            or p.adviser not in data["domains"]
            or not board.actionable({"text": p.outcome})
        ):
            raise ValueError("invalid_action")
        if p.window:
            if (
                p.window in occupied
                or p.window not in data["windows"]
                or not 0 < p.minutes <= data["windows"][p.window][1]
            ):
                raise ValueError("invalid_window")
            occupied.add(p.window)
        elif p.minutes:
            raise ValueError("invalid_window")


def current(c, cfg, brief, stamp):
    try:
        return context(c, cfg, brief)[2] == stamp
    except ValueError:
        return False


async def complete(conn, cfg, ref, local):
    with db.transaction(conn, cfg) as c:
        subject = c.execute(
            "SELECT subject FROM conversation_turns WHERE ref=%s", (str(ref),)
        ).fetchone()["subject"]
        brief = subject["brief"]
        try:
            data, links, stamp = context(c, cfg, brief)
        except ValueError:
            return "Permissions or date changed. Please reopen.", "private", {}, None
    meeting = brief[3]
    day = datetime.fromisoformat(brief[4]).astimezone(cfg.zone).date()
    counts = {}
    calls = []

    async def call(role, packet, prompt, contract, tag):
        def validate(raw):
            verify(contract.model_validate(raw), packet)

        key = role + ":" + reasoning.digest([stamp, tag, packet, prompt])
        content = json.dumps(packet, ensure_ascii=False, separators=(",", ":"))
        if len(content) > 6144 + max(cfg.context_chars, cfg.reasoning_context_chars):
            raise ValueError("context_limit")
        calls.append(key)
        raw = await ai.request(
            conn,
            cfg,
            key,
            text=content,
            coach=prompt,
            contract=contract,
            validate=validate,
            authorise=lambda c: current(c, cfg, brief, stamp),
        )
        validate(raw)
        return contract.model_validate(raw)

    errors = (
        ValueError,
        ai.Deferred,
        httpx.HTTPError,
        TimeoutError,
        TypeError,
        KeyError,
    )
    if meeting:
        contributions = {}
        for key in data["domains"]:
            packet = {
                "domain": key,
                "period": data["period"],
                "evidence": {
                    k: v
                    for k, v in data["evidence"].items()
                    if v[0] == key or k.startswith("day")
                },
                "approved": data["approved"].get(key, [])
                if cfg.adviser_context_mode == "approved_personal"
                else [],
            }
            try:
                item = await call(
                    "adviser",
                    packet,
                    roles.coach([key])
                    + " Offer one experiment and conflict, or abstain. Cite exact evidence keys.",
                    Contribution,
                    key,
                )
                if not item.abstain:
                    contributions[key] = item.model_dump()
                    counts[key] = 1
            except errors:
                counts[key] = 0
        data["contributions"] = contributions
    role = "chair" if meeting else "planning"
    prompt = roles.CHIEF + (roles.CHAIR if meeting else "") + INSTRUCTION
    try:
        try:
            plan = await call(role, data, prompt, Plan, "first")
        except ValueError:
            plan = await call(
                role,
                data,
                prompt
                + " Return a corrected plan using only valid evidence and windows. Omit uncertain blocks.",
                Plan,
                "repair",
            )
    except errors as exc:
        return (
            ("AI synthesis unavailable. " + local),
            str(exc)
            if isinstance(exc, ai.Deferred)
            else "invalid_output"
            if isinstance(exc, ValueError)
            else "provider_error",
            counts,
            None,
        )
    with db.transaction(conn, cfg) as c:
        c.execute("SELECT pg_advisory_xact_lock(817361)")
        if not current(c, cfg, brief, stamp):
            return "Evidence changed. Please reopen.", "private", {}, None
        choices = []
        for p in plan.priorities:
            block = (
                " · possible " + data["windows"][p.window][0] + f" for {p.minutes} min"
                if p.window
                else ""
            )
            choice = {
                "key": p.adviser,
                "type": "action",
                "text": p.outcome + block,
                "status": "proposed",
                "reason": p.reason,
                "success": p.success,
                "events": [],
                "review": brief[1],
                "evidence": p.evidence,
                "action": reasoning.digest(p.model_dump()),
                "basis": stamp,
            }
            # A cited promise is supporting evidence, not permission to merge records.
            for prefix, field in (("goal", "goal"), ("promise", "related_commitment")):
                matches = [
                    links[k]
                    for k in p.evidence
                    if k.startswith(prefix) and data["evidence"][k][0] == p.adviser
                ]
                if len(matches) == 1:
                    choice[field] = matches[0]
            choices.append(choice)
        state = {
            "synthesis": stamp,
            "calls": calls,
            "contributors": [k for k, v in counts.items() if v],
        }
        if meeting:
            if board.current(c, cfg, day):
                return "Meeting exists. Reopen /board.", "saved", {}, None
            m = {
                "week": board.start(cfg, day),
                "day": str(day),
                "revision": 0,
                "choices": choices,
                "reports": [],
                "summary": plan.judgement + " " + plan.defer,
                "assisted": True,
                "council": True,
                "discovery": plan.domain if plan.question else None,
                "question": plan.question,
            }
            board.save(c, m)
            if board.current(c, cfg, day) != m:
                raise ValueError("meeting_changed")
            body = board.render(c, cfg, day, m, state)
            buttons.build(state)
        else:
            body = "\n".join(
                filter(
                    None,
                    [
                        plan.judgement,
                        *[p["text"] + " · " + p["reason"] for p in choices],
                        plan.defer,
                        plan.question,
                        local,
                    ],
                )
            )
        c.execute(
            "UPDATE conversation_turns SET subject=subject||%s WHERE ref=%s",
            (Jsonb(state), str(ref)),
        )
        return body, "generated", counts, None
