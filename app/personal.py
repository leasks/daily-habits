"""Local interview, editable knowledge, evidence-led hypotheses and owner trials."""

import re
from collections import defaultdict
from datetime import timedelta

from . import measurement, memory

TOPICS = {
    "goal": "What would make this a successful week?",
    "responsibility": "Which responsibilities most need your judgement? Keep it general.",
    "ambition": "Where would you like your career or personal work to take you?",
    "project": "Which project deserves your next stretch of focused time?",
    "boundary": "What family time or personal commitment should stay protected?",
    "interest": "What gives you energy away from responsibilities?",
    "friction": "Which recurring task would you most like to hand over?",
    "constraint": "What makes handing it over difficult?",
    "value": "What principle should guide difficult decisions?",
    "preference": "How directly should I challenge your assumptions?",
    "privacy": "Which topics should you keep out of chat? Name only the broad boundary.",
}
KINDS = {
    "/people": "person",
    "/values": "value",
    "/preferences": "preference",
    "/ambitions": "ambition",
}
PRIVATE = {"person", "privacy", "relationship", "responsibility", "constraint"}


def interview(c, day, text, old, state):
    from .activities import remember

    action = text.lower().partition(" ")[2] if text.startswith("/") else None
    index = int(memory.pref(c, "topic", "0"))
    topics = list(TOPICS)
    prefix = ""
    active = memory.pref(c, "interview") == "active"
    if action == "pause":
        remember(c, ":interview", "paused")
        return "Paused. Use /onboard resume when ready."
    if action == "status":
        return f"Interview · {memory.pref(c, 'interview', 'not started')} · {min(index, len(topics))} of {len(topics)} topics reviewed."
    if action not in (None, "", "skip", "resume"):
        return "Use /onboard, resume, pause, skip or status."
    if action == "skip":
        index += 1
    if action is None:
        if not active or old.get("interview") != index or index >= len(topics):
            return "Use /onboard resume for the current question."
        if "draft" in old:
            if text.lower() in ("yes", "confirm"):
                state["fact"] = memory.store(c, topics[index], old["draft"], day)
                c.execute(
                    "UPDATE knowledge SET provenance='interview',shareable=false WHERE id=%s",
                    (state["fact"],),
                )
                prefix = (
                    f"Confirmed privately as #{state['fact']}. Review with /profile.\n"
                )
                index += 1
            elif text.lower() not in ("no", "cancel"):
                return "Draft discarded. Use /onboard resume to answer again."
        elif len(text) <= 450:
            state.update(interview=index, draft=text)
            return f"Save as {topics[index]} · “{text}”? Reply yes or no. This stays local."
        else:
            return "Keep it brief. Use /onboard resume to return."
    known = {r["kind"] for r in memory.facts(c, day)}
    while index < len(topics) and (
        topics[index] in known
        or (topics[index] == "constraint" and "friction" not in known)
    ):
        index += 1
    remember(c, ":topic", str(index))
    if index >= len(topics):
        remember(c, ":interview", "complete")
        return (
            prefix
            + "Interview complete. Use /profile to review or correct your answers."
        )
    remember(c, ":interview", "active")
    state["interview"] = index
    return (
        prefix
        + TOPICS[topics[index]]
        + "\n/onboard skip or /onboard pause. Omit names and sensitive details."
    )


def invalidate(c):
    c.execute("UPDATE reply_metrics SET reusable=false WHERE reusable")


def respond(c, cfg, day, text, old, state):
    s = text.casefold().replace("’", "'").strip(" .!")
    cmd, _, arg = s.partition(" ")
    if cmd == "/onboard" or ("interview" in old and not cmd.startswith("/")):
        state["_reason"] = "private"
        return interview(c, day, text, old, state)
    if cmd == "/insights":
        from .activities import remember

        if arg in ("dismiss diary", "reset diary", "incorrect diary"):
            remember(
                c, ":diary_pattern", "show" if arg.startswith("reset") else "dismiss"
            )
            return "Diary comparison preference saved."
        if arg == "feedback":
            return "\n".join(
                [
                    f"Diary comparison · {memory.pref(c, 'diary_pattern', 'show')} · /insights reset diary",
                    *[
                        f"#{r['id']} · {r['value']} · /insights reset {r['id']}"
                        for r in c.execute(
                            """SELECT max(a.id) id,p.value FROM activities a JOIN user_preferences p ON p.key=':pattern.'||a.topic WHERE NOT a.cancelled AND p.value IN ('dismiss','helpful') GROUP BY a.topic,p.value ORDER BY max(a.id) DESC LIMIT 20"""
                        )
                    ],
                ]
            )
        body = patterns(c, day, arg)
        if arg in ("", "month") and (comparison := diary_pattern(c, cfg, day)):
            return comparison + "\n" + body
        return body
    if cmd == "/experiments":
        return trials(c, day, text.partition(" ")[2])
    if s in ("what do you know about me?", "what do you know about me"):
        cmd = "/profile"
    if s in ("what are my longer-term ambitions?", "what are my ambitions?"):
        cmd, arg = "/ambitions", ""
    if s in (
        "what do you think my main priorities are?",
        "what are my main priorities?",
    ):
        return memory.manage(c, cfg, day, "/priorities", old, state)
    if cmd == "/profile":
        from . import profile

        return profile.respond(c, cfg, day, arg, state)
    if cmd in KINDS:
        if cmd in KINDS and arg:
            value = text.partition(" ")[2].strip()
            if len(value) > 450:
                return "Please shorten that fact."
            state["fact"] = memory.store(c, KINDS[cmd], value, day)
            return f"Saved privately as #{state['fact']}."
        rows = memory.facts(c, day, [KINDS[cmd]] if cmd in KINDS else None)
        if len(rows) == 1:
            state["fact"] = rows[0]["id"]
        return (
            "\n".join(
                f"#{r['id']} {r['kind']} · {r['content']} · {r['provenance']} v{r['revision']} · {r['confidence']} {(r['verified_at'] or r['created_at']):%d %b %Y} · {'shareable' if r['shareable'] else 'local'}"
                for r in rows
            )
            or "No current facts. Try /onboard."
        )
    if s == "forget that observation" and old.get("fact"):
        return memory.manage(c, cfg, day, f"/forget {old['fact']}", old, state)
    if s in (
        "i don't want you using that information in future advice",
        "don't use that again",
        "keep that private",
    ):
        cmd, arg = "/private", str(old.get("fact", ""))
    if cmd in ("/private", "/share"):
        if not re.fullmatch(r"\d{1,12}", arg):
            return "Choose a memory number from /profile."
        row = c.execute("SELECT * FROM knowledge WHERE id=%s", (int(arg),)).fetchone()
        from .profile import local_only

        if not row or (
            cmd == "/share" and (row["kind"] in PRIVATE or local_only(row["kind"]))
        ):
            return "Unknown or protected memory. Relationships and sensitive topics stay local."
        if cmd == "/private" and row["kind"] == "goal":
            from . import objectives, privacy, reasoning

            for t in objectives.targets(c, cfg, day):
                if t.key == f"goal:{row['id']}":
                    c.execute(
                        "DELETE FROM user_preferences WHERE key=%s",
                        (":link." + reasoning.digest([t.stamp, t.title]),),
                    )
            privacy.invalidate_matching(c)
        c.execute(
            "UPDATE knowledge SET shareable=%s WHERE id=%s", (cmd == "/share", int(arg))
        )
        if cmd == "/private":
            from . import profile

            profile.invalidate(c, row["id"])
            from . import checkin_context

            checkin_context.reset(c, checkin_context.reference("memory", row["id"]))
            c.execute(
                "DELETE FROM user_preferences WHERE key=%s", (f":context.{int(arg)}",)
            )
        invalidate(c)
        state["fact"] = int(arg)
        return (
            "Eligible for external AI when enabled."
            if cmd == "/share"
            else "Excluded from future AI context."
        )
    if s in (
        "i've decided to pause that project",
        "pause that project",
        "that priority is no longer relevant",
    ):
        kind = "project" if "project" in s else "priority"
        if c.execute(
            "UPDATE knowledge SET active=false WHERE id=%s AND kind=%s",
            (old.get("fact"), kind),
        ).rowcount:
            invalidate(c)
            return f"Paused that {kind}."
        return "Which one? Check /profile."
    return None


def patterns(c, day, arg):
    from .activities import remember

    if m := re.fullmatch(
        r"(accurate|inaccurate|useful|investigate|experiment) #?(\d{1,12})", arg
    ):
        record = c.execute(
            "SELECT topic FROM activities WHERE id=%s AND NOT cancelled AND source_type IN ('workday','text','voice')",
            (int(m[2]),),
        ).fetchone()
        if not record:
            return "Choose a current activity ID."
        topic = record["topic"]
        if m[1] == "investigate":
            return (
                "Compare the scope and effort of these recorded examples before drawing conclusions.\n"
                + "\n".join(
                    f"#{r['id']} · {r['day']:%d %b} · {r['minutes'] if r['minutes'] is not None else 'unknown'} min"
                    for r in c.execute(
                        "SELECT id,day,minutes FROM activities WHERE NOT cancelled AND topic=%s AND day<=%s AND source_type IN ('workday','text','voice') ORDER BY day DESC LIMIT 6",
                        (topic, day),
                    )
                )
            )
        if m[1] == "experiment":
            return trials(
                c,
                day,
                f"start Review {topic}".replace("|", " ")
                + " | Owner selected #"
                + m[2]
                + " | Compare prior runs | Test whether the effort falls",
            )
        arg = ("dismiss" if m[1] == "inaccurate" else "helpful") + " " + m[2]
    if m := re.fullmatch(r"(helpful|dismiss|reset) #?(\d{1,12})", arg):
        row = c.execute(
            "SELECT topic FROM activities WHERE id=%s AND NOT cancelled AND source_type IN ('text','voice','workday')",
            (int(m[2]),),
        ).fetchone()
        if not row:
            return "Choose a current activity ID."
        remember(c, ":pattern." + row["topic"], m[1])
        return "Feedback saved for that topic."
    if arg.startswith("dismiss deferral "):
        title = arg.removeprefix("dismiss deferral ")
        remember(c, ":defer." + title.casefold(), "dismiss")
        return "Deferral suggestion hidden."
    if arg not in ("", "week", "month"):
        return "Use /insights week or month, or /insights helpful|dismiss|reset ID."
    start = day - timedelta(days=29 if arg == "month" else 6)
    rows = c.execute(
        """SELECT id,topic,day,title,frustration,delegation,enjoyment,perceived_value,opportunity,taxonomy FROM activities
     WHERE source_type IN ('text','voice','workday') AND NOT cancelled AND status IN ('CONFIRMED','OBSERVED')
     AND day BETWEEN %s AND %s ORDER BY day DESC,id DESC LIMIT 500""",
        (start, day),
    ).fetchall()
    groups = defaultdict(list)
    for row in rows:
        groups[row["topic"]].append(row)
    suggestions = []
    for topic, items in groups.items():
        days = len({a["day"] for a in items})
        if days < 2:
            continue
        feedback = memory.pref(c, "pattern." + topic)
        if feedback == "dismiss":
            continue
        friction = sum(bool(a["frustration"]) for a in items)
        mapped = [a for a in items if a["taxonomy"]]
        if not any(
            a["delegation"] is False
            or a["enjoyment"]
            or a["perceived_value"] == "protected"
            or a["opportunity"] == "PROTECT"
            for a in items
        ) and (
            (mapped[0]["opportunity"] == "DELEGATE" and mapped[0]["delegation"])
            if mapped
            else any(a["delegation"] for a in items)
            or topic == "reporting"
            or friction >= 2
        ):
            thought = "Perhaps preparation can be shared. Trial a handover and measure review effort."
        elif sum(bool(a["enjoyment"]) for a in items) >= 2:
            thought = (
                "This may be worth protecting. Reserve a slot and check how it felt."
            )
        else:
            continue
        refs = ", ".join("#" + str(a["id"]) for a in items[:4])
        suggestions.append(
            (
                int(feedback == "helpful"),
                days,
                f"{topic} · {days} recorded days ({refs}). {thought}",
            )
        )
    for f in memory.facts(c, day, ["priority", "goal"])[:1]:
        words = set(re.findall(r"\b\w{5,}\b", f["content"].casefold())) - {
            "spend",
            "hours",
            "finish",
            "complete",
            "project",
            "working",
        }
        matches = [
            r
            for r in rows
            if words.intersection(
                re.findall(
                    r"\b\w{5,}\b",
                    (r["topic"] if r["taxonomy"] else r["title"]).casefold(),
                )
            )
        ]
        if words and len({a["day"] for a in rows}) >= 2:
            detail = (
                "Possible links " + ", ".join(f"#{a['id']}" for a in matches[:3])
                if matches
                else "No clear word match"
            )
            suggestions.append(
                (
                    0,
                    1,
                    f"Goal #{f['id']} · {detail}. Check the next milestone before taking on more. Missing logs cannot establish progress.",
                )
            )
    # A deferral is explicit evidence. Silence about an outcome never counts.
    for row in c.execute(
        """SELECT value->>'title' title,count(DISTINCT day) n FROM daily_plans,
      jsonb_array_elements(outcomes) value WHERE accepted AND day BETWEEN %s AND %s
      AND value->>'status'='deferred' GROUP BY value->>'title' HAVING count(DISTINCT day)>=2""",
        (start, day),
    ):
        if memory.pref(c, "defer." + row["title"].casefold()) != "dismiss":
            suggestions.append(
                (
                    0,
                    row["n"],
                    f"{row['title'][:65]} · explicitly deferred on {row['n']} days. Would a smaller next step help?",
                )
            )
    return (
        "\n".join(x[2] for x in sorted(suggestions, reverse=True)[:3])
        + "\nPartial evidence · /insights helpful ID or /insights dismiss ID for a repeated topic."
        if suggestions
        else "Too little repeated evidence for a useful hypothesis."
    )


def trials(c, day, arg):
    usage = "Use /experiments start change | reason | baseline | expected outcome or /experiments close ID measured outcome | assessment."
    if arg.startswith(("measure ", "verify ")):
        return measurement.measure(c, day, arg)
    if arg.startswith("start "):
        fields = [v.strip() for v in arg[6:].split("|")]
        if len(fields) != 4 or not all(0 < len(x) <= 300 for x in fields):
            return usage
        if fields[0].startswith("opportunity "):
            topic = fields[0][12:]
            if not c.execute(
                "SELECT 1 FROM automation_opportunities WHERE topic=%s", (topic,)
            ).fetchone():
                return "Choose a topic from /opportunities."
        r = c.execute(
            """INSERT INTO experiments(user_id,proposal,reason,baseline,expected,started,review_on)
            VALUES(aurora_uid(),%s,%s,%s,%s,%s,%s) RETURNING id""",
            (*fields, day, day + timedelta(days=7)),
        ).fetchone()
        return f"Started trial #{r['id']}. Review in a week. No saving assumed."
    if m := re.fullmatch(r"(close|stop) (\d{1,12}) ([^|]{1,300})\|(.{1,300})", arg):
        if c.execute(
            "UPDATE experiments SET status=%s,outcome=%s,assessment=%s WHERE id=%s AND status='active'",
            (
                "closed" if m[1] == "close" else "stopped",
                m[3].strip(),
                m[4].strip(),
                int(m[2]),
            ),
        ).rowcount:
            return "Recorded your assessment. No verified saving inferred."
        return "No matching active trial."
    if arg:
        return usage
    return (
        "\n".join(
            f"#{r['id']} {r['proposal']} · {r['status']} · review {r['review_on']} · baseline {r['baseline']} · aim {r['expected']} · {r['outcome'] or 'unmeasured'} · {r['assessment'] or 'pending'}"
            + measurement.current(c, r, day)
            for r in c.execute("SELECT * FROM experiments ORDER BY id DESC LIMIT 8")
        )
        or usage
    )


def due(c, day):
    rows = c.execute(
        "SELECT id FROM experiments WHERE status='active' AND review_on<=%s ORDER BY review_on LIMIT 3",
        (day,),
    ).fetchall()
    return (
        "\nTrial review due · /experiments · " + ", ".join(f"#{r['id']}" for r in rows)
        if rows
        else ""
    )


def diary_pattern(c, cfg, day):
    """Compare recorded exercise on active logging days, never assume attendance."""
    from . import specialists

    if (
        not all(specialists.enabled(cfg, k) for k in ("family", "fitness"))
        or memory.pref(c, "diary_pattern") == "dismiss"
    ):
        return ""
    first = day - timedelta(days=27)
    days = {
        r["day"]
        for r in c.execute(
            """SELECT DISTINCT day FROM activities
    WHERE day BETWEEN %s AND %s AND source_type IN ('text','voice') AND NOT cancelled
    AND status='CONFIRMED' AND kind IN ('activity','achievement','friction') AND NOT all_day
    AND work_band IS NULL AND work_subset IS NULL AND coalesce(relation,'') NOT IN ('inside','overlap')""",
            (first, day),
        )
    }
    late = {
        r["day"]
        for r in c.execute(
            """SELECT DISTINCT day FROM activities
    WHERE day BETWEEN %s AND %s AND source_type='calendar' AND NOT cancelled AND NOT all_day
    AND status='PLANNED' AND (start_at AT TIME ZONE %s)::time>='18:00'""",
            (first, day, cfg.timezone),
        )
    }
    a, b = days & late, days - late
    if min(len(a), len(b)) < 5:
        return ""
    sport = {r.day for r in specialists.samples(c, "exercise", day)} & days
    if len(sport) < 4 or abs(len(a & sport) / len(a) - len(b & sport) / len(b)) < 0.3:
        return ""
    return f"{first} – {day} · {len(days)}/28 days with confirmed logs. Exercise recorded on {len(a & sport)}/{len(a)} with a calendar start from 18:00 and {len(b & sport)}/{len(b)} without one. Plans may change. Recording gaps and other factors could explain the difference. Association only. /insights dismiss diary"


def reporting(c, cfg, day, text, old, state):
    from . import review, signals
    from .activities import history

    if text.lower().rstrip("?.") not in (
        "why am i still spending so much time doing this",
        "what could i actually delegate here",
        "how much time would that actually save",
    ):
        return
    ids = old.get("ids", [])
    if not ids and old.get("advisers"):
        return
    if len(ids) != 1:
        return "Which activity? Reply to a single reporting entry."
    first = day - timedelta(days=6)
    group = [
        a
        for a in history(c, day, cfg)
        if a.source_type in ("text", "voice")
        and first <= a.day <= day
        and a.topic == "reporting"
        and a.minutes
        and review.eligible(a)
    ]
    if not any(a.id == ids[0] for a in group):
        return "Which report? Reply to a current reporting entry."
    state.update(ids=ids, _reason="private")
    total = review.conservative(group, first, day, cfg.zone)
    result = f"Reporting · {total} conservative minutes across {len({a.day for a in group})} recorded days in the last week."
    if (
        any(signals.veto(a) for a in group)
        or memory.pref(c, "pattern.reporting") == "dismiss"
    ):
        return result + " Retain this work. No handover or saving assumed."
    return (
        result
        + f" A 25% reduction would be about {(total + 2) // 4} minutes for this period, illustrative and unverified. The cause is unclear. Check which sections are still read, then batch collection in a template. If appropriate, hand over non-sensitive preparation only. Keep judgement, approval and accountability. Measure setup and review time separately."
    )
