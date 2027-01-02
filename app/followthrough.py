"""Owner-reviewed links. References and fingerprints only, never copied activity text."""

import json
import re

from . import board, buttons, memory, profile, promises, reasoning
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


def summaries(c):
    return json.loads(memory.pref(c, "planning_summaries", "{}"))


def weekly(c, cfg, day):
    grant = json.loads(memory.pref(c, "planning_weekly", "{}"))
    if not grant or grant["until"] < str(day):
        return
    meeting = board.current(c, cfg, day)
    if not meeting or grant["meeting"] != [meeting["week"], meeting["revision"]]:
        return
    index = grant["number"] - 1
    if not 0 <= index < len(meeting["choices"]):
        return
    p = meeting["choices"][index]
    if (
        p["key"] not in board.visible(c, cfg, day)
        or p["key"] in ("work", "engineering")
        or p["status"] not in ("accepted", "in progress")
        or grant["stamp"] != reasoning.digest(p)
    ):
        return
    if not profile.eligible(
        {"content": p["text"], "kind": "priority", "confidence": "confirmed"}
    ):
        return
    return p["text"]


def manage(c, cfg, day, text, old):
    if text == "/planning weekly off":
        remember(c, ":planning_weekly", "{}")
        return "Weekly planning wording revoked."
    if m := re.fullmatch(r"/planning weekly ([123])", text):
        meeting = board.current(c, cfg, day)
        n = int(m[1])
        if (
            not meeting
            or old.get("meeting") != [meeting["week"], meeting["revision"]]
            or old.get("display") != board.display(meeting, board.visible(c, cfg, day))
            or n > len(meeting["choices"])
        ):
            return "Open /board first and choose a current agreed outcome."
        p = meeting["choices"][n - 1]
        if (
            p["key"] not in board.visible(c, cfg, day)
            or p["key"] in ("work", "engineering")
            or p["status"] not in ("accepted", "in progress")
            or not profile.eligible(
                {"content": p["text"], "kind": "priority", "confidence": "confirmed"}
            )
        ):
            return "Choose an eligible agreed, non-sensitive outcome."
        remember(
            c,
            ":planning_weekly",
            json.dumps(
                {
                    "meeting": old["meeting"],
                    "number": n,
                    "stamp": reasoning.digest(p),
                    "until": str(day + 6 * DAY),
                }
            ),
        )
        return (
            "Approved only for planning until this meeting changes or expires · "
            + p["text"]
        )
    if text == "/planning":
        grants = [r["id"] for r in promises.opened(c) if approved(c, r, day)]
        return (
            "Weekly planning wording · "
            + (weekly(c, cfg, day) or "none")
            + "\nApproved commitment summaries · "
            + (", ".join(map(str, grants)) or "none")
            + ". /planning family ID approves only “Protect family time” for seven days. /planning revoke ID. See /profile for planning grants."
        )
    m = re.fullmatch(r"/planning (family|revoke) #?(\d{1,12})", text)
    if not m:
        return
    items = summaries(c)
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
    value = summaries(c).get(str(row["id"]))
    return bool(value and value[0] == target(row) and value[1] >= str(day))


def pairs(c, cfg, day, *, external=False):
    from . import intelligence

    scoped = (
        cfg.cos_dispatch_mode == "tools" and intelligence.mode(c, cfg) == "ai_first"
    )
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
    local = {
        (r["target"], r["activity_id"]): r["decision"]
        for r in c.execute(
            """SELECT target,activity_id,CASE WHEN classification='friction' OR contribution=0 THEN 'reject' ELSE decision END decision
            FROM objective_links l JOIN activities a ON a.id=l.activity_id WHERE activity_id=ANY(%s)
            AND (decision IS NOT NULL OR classification='friction' OR contribution=0) AND source_revision=a.xmin::text ORDER BY decided_at""",
            ([a["id"] for a in activities],),
        ).fetchall()
    }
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
            key = f"{'goal' if kind == 'goal' else 'commitment'}:{tid}"
            if local.get((key, a["id"])) == "reject":
                continue
            if (
                not result
                and kind == "goal"
                and (choice := local.get((f"goal:{tid}", a["id"])))
            ):
                if external or choice in ("reject", "stop", "undo"):
                    continue
                result = "yes" if choice == "progress" else None
            if scoped and not result:
                # A domain alone cannot recreate an unconfirmed semantic link.
                continue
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


def goal_status(c, cfg, day, domains, ids):
    """Read only. Don't create a second open approval alongside a consultation."""
    links = list(pairs(c, cfg, day))
    lines = []
    for domain in domains:
        goals = {
            t[1]: title
            for t, _, key, title, a in links
            if t[0] == "goal" and key == domain and a["id"] in ids
        }
        for gid, title in goals.items():
            prior = [
                r
                for t, r, _, _, _ in links
                if t[:2] == ["goal", gid] and r in ("yes", "partial")
            ]
            lines.append(
                f"{domain.title()} goal · {title[:90]}. Last 14 days · {prior.count('yes')} confirmed and {prior.count('partial')} partial links. The new activity may contribute. Progress needs your confirmation in /progress."
            )
    return (
        "\n".join(lines[:3])
        or "I couldn’t match the new records to an active goal. Progress remains unconfirmed."
    )
