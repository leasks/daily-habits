"""Owner-reviewed links. References and fingerprints only, never copied activity text."""

import json
import re

from . import board, buttons, memory, promises, reasoning
from .activities import remember
from .capacity import DAY


def target(row):
    return reasoning.digest(
        [
            row["id"],
            row["adviser"],
            row["title"],
            str(row["window_start"]),
            str(row["due"]),
        ]
    )


def summaries(c, day):
    return json.loads(memory.pref(c, "planning_summaries", "{}"))


def manage(c, day, text):
    if text == "/planning":
        grants = [r["id"] for r in promises.opened(c) if approved(c, r, day)]
        return (
            "Approved commitment summaries · "
            + (", ".join(map(str, grants)) or "none")
            + ". /planning family ID approves only “Protect family time” for seven days. /planning revoke ID. See /profile for planning grants."
        )
    m = re.fullmatch(r"/planning (family|revoke) #?(\d{1,12})", text)
    if not m:
        return
    items = summaries(c, day)
    key = m[2]
    if m[1] == "family":
        row = next(
            (
                r
                for r in promises.opened(c)
                if str(r["id"]) == key and r["adviser"] == "family" and not r["muted"]
            ),
            None,
        )
        if not row:
            return "Choose an open family commitment in /commitments."
        items[key] = [target(row), str(day + 6 * DAY)]
    else:
        items.pop(key, None)
    remember(c, ":planning_summaries", json.dumps(items))
    return (
        "Approved only “Protect family time” for planning for seven days."
        if m[1] == "family"
        else "Planning summary revoked."
    )


def approved(c, row, day):
    value = summaries(c, day).get(str(row["id"]))
    return bool(value and value[0] == target(row) and value[1] >= str(day))


def pairs(c, cfg, day, *, external=False):
    allowed = board.visible(c, cfg, day)
    activities = c.execute(
        """SELECT id,title,day,domains,ai_excluded,xmin::text AS rev FROM activities
    WHERE day BETWEEN %s AND %s AND status='CONFIRMED' AND NOT cancelled
    AND source_type IN ('text','voice') AND kind='activity' AND cardinality(domains)>0
    ORDER BY day DESC,id DESC LIMIT 60""",
        (day - 13 * DAY, day),
    ).fetchall()
    links = json.loads(memory.pref(c, "progress_links", "[]"))
    targets = [
        (
            "promise",
            p["id"],
            p["adviser"],
            p["title"],
            target(p),
            p["window_start"],
            p["due"],
        )
        for p in promises.opened(c)
        if not p["muted"] and not p["waiting"]
    ]
    targets.extend(
        ("goal", g["id"], g["adviser"], g["content"], str(g["revision"]), None, None)
        for g in memory.facts(c, day, ["goal"])
        if g["confidence"] == "confirmed"
    )
    for kind, tid, domain, title, rev, first, last in targets:
        if domain not in allowed:
            continue
        for a in activities:
            if external and a["ai_excluded"]:
                continue
            if (
                domain not in a["domains"]
                or (first and first > a["day"])
                or (last and last < a["day"])
            ):
                continue
            token = [kind, tid, rev, a["id"], a["rev"]]
            result = next(
                (
                    x[-1]
                    for x in reversed(links)
                    if x[:-1] == token or (x[:3] == token[:3] and x[-1] == "stop")
                ),
                None,
            )
            yield token, result, domain, title, a


def candidates(c, cfg, day):
    from itertools import islice

    return islice(
        (
            (t, key)
            for t, result, key, *_ in pairs(c, cfg, day, external=True)
            if not result
        ),
        3,
    )


def evidence(c, cfg, day, *, external=False):
    return [
        (t, result, key)
        for t, result, key, _, _ in pairs(c, cfg, day, external=external)
        if result in ("yes", "partial")
    ]


def review(c, cfg, day, state):
    options = list(pairs(c, cfg, day))
    lines = [
        f"{key.title()} · {'Partial progress' if result == 'partial' else 'Progress confirmed'} · {title[:80]} · {a['day']:%d %b} (completion unconfirmed)"
        for _, result, key, title, a in options
        if result in ("yes", "partial")
    ]
    lines = lines[:4]
    pending = next((row for row in options if row[1] is None), None)
    if pending:
        token, _, key, title, a = pending
        state["progress_offer"] = token
        lines.append(
            f"Count “{a['title'][:100]}” on {a['day']:%d %b} towards the {key} {token[0]} “{title[:90]}”?"
        )
        buttons.add(
            state,
            ("Yes", "progress yes"),
            ("Partly", "progress partial"),
            ("No", "progress no"),
            ("Don’t ask again", "progress stop"),
        )
    return (
        "\n".join(lines)
        or "No current links to review. Missing records do not establish inactivity."
    )


def resolve(c, cfg, day, old, state, choice):
    token = old.get("progress_offer")
    if choice not in ("yes", "partial", "no", "stop") or not any(
        t == token and result is None for t, result, *_ in pairs(c, cfg, day)
    ):
        raise ValueError("stale_progress")
    items = json.loads(memory.pref(c, "progress_links", "[]"))
    items.append([*token, choice])
    remember(c, ":progress_links", json.dumps(items[-300:]))
    if json.loads(memory.pref(c, "progress_links"))[-1] != items[-1]:
        raise ValueError("unverified")
    state["operations"] = [
        {"kind": "progress", "outcome": "completed", "record": token[1]}
    ]
    return {
        "yes": "Progress recorded. Completion remains unconfirmed.",
        "partial": "Partial progress recorded. Still open.",
        "no": "Association dismissed.",
        "stop": "No more suggestions for this version.",
    }[choice]
