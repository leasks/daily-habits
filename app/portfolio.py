"""Local portfolio. Names are data, never builder keys or executable text."""

import re
from datetime import date

from psycopg.types.json import Jsonb

REPO = "leasks/daily-habits"
SEEDS = {
    "reminders": "Prototype an approved iPhone reminder bridge",
    "calendar": "Test an isolated calendar write adapter offline",
    "benefit": "Verify time returned against a manual baseline",
}
CLEAR = {"blocker", "next_action", "review_on", "milestone"}
KINDS = {
    "project_next_action",
    *("clear_" + k for k in CLEAR),
    "estimate_idea",
    "stage_idea",
    "correct_idea",
    "project_outcome",
    "project_milestone",
    "project_blocker",
    "project_priority",
    "project_review",
    "create_project",
    "capture_idea",
    "extend_idea",
    "link_idea",
    "park_idea",
    "pause_project",
    "resume_project",
}
STALE = "Target changed or unclear. Open /idea ID or /portfolio again. Nothing changed."


def matches(c, name):
    return c.execute(
        """SELECT * FROM projects WHERE lower(name)=lower(%s)
    OR EXISTS(SELECT FROM unnest(aliases) a WHERE lower(a)=lower(%s)) ORDER BY id LIMIT 2""",
        (name, name),
    ).fetchall()


def register(c, name, day, state, *, bootstrap=False, adviser=None, outcome=None):
    if not name.isprintable() or not 1 <= len(name) <= 90:
        return "Choose a short project name."
    found = matches(c, name)
    if found and (len(found) != 1 or found[0]["name"] != name):
        return "Similar label exists. Review /labels first."
    if found and found[0]["state"]:
        p = found[0]
        if bootstrap and p["repository"] != REPO:
            return "Existing project has different or missing repository metadata. No bootstrap applied."
        prefix = "Existing"
    else:
        p = c.execute(
            """INSERT INTO projects(user_id,name,state,registered_at,updated_at,repository,category,adviser,outcome)
        VALUES(aurora_uid(),%s,'active',now(),now(),%s,%s,%s,%s)
        ON CONFLICT(user_id,name) DO UPDATE SET state='active',registered_at=now(),updated_at=now(),
        repository=excluded.repository,category=excluded.category,adviser=excluded.adviser,outcome=excluded.outcome
        WHERE projects.state IS NULL RETURNING *""",
            (
                name,
                REPO if bootstrap else None,
                "software" if bootstrap else "general",
                adviser,
                outcome,
            ),
        ).fetchone()
        if not p:
            return STALE
        prefix = "Registered"
    state["portfolio_project"] = [p["id"], p["revision"]]
    return f"{prefix} P{p['id']} · {name} · {p['state']}"


def projects(c, day):
    return c.execute(
        """SELECT p.*,a.minutes,a.last_day,b.pending FROM (
    SELECT id,name,state,priority,review_on,revision,adviser,blocker,next_action
    FROM projects WHERE state IS NOT NULL ORDER BY (state='active') DESC,priority DESC,review_on,id LIMIT 30) p
    CROSS JOIN LATERAL (SELECT sum(minutes) FILTER(WHERE day>=%s) minutes,max(day) last_day
    FROM activities WHERE project=p.name AND NOT cancelled AND status IN ('CONFIRMED','OBSERVED')
    AND day<=%s AND source_type IN ('text','voice') AND relation IS DISTINCT FROM 'inside') a
    CROSS JOIN LATERAL (SELECT count(*) pending FROM ideas WHERE project_id=p.id AND stage NOT IN ('archived','delivered','parked')) b
    WHERE p.state IS NOT NULL ORDER BY (p.state='active') DESC,p.priority DESC,p.review_on,p.id LIMIT 30""",
        (day.replace(day=1), day),
    ).fetchall()


def listing(c, day):
    rows = projects(c, day)
    lines = ["Projects · monthly manual minutes (may overlap) · last recorded day"]
    for p in rows:
        lines.append(
            f"P{p['id']} v{p['revision']} {p['name']} · {p['state']} · {p['minutes'] if p['minutes'] is not None else 'unknown'} min · {p['last_day'] or 'unknown'} · {p['pending']} ideas · {p['blocker'] or p['next_action'] or 'next step unknown'}"
        )
    if sum(p["state"] == "active" for p in rows) > 3:
        lines.append("Consider pausing a lower priority project before starting more.")
    return (
        "\n".join(lines) if rows else "No registered projects. /project NAME or /labels"
    )


def ideas(c, incubator=False):
    return c.execute(
        """SELECT i.id,i.original,i.stage,i.assessment,i.notes,p.name FROM ideas i LEFT JOIN projects p ON p.id=i.project_id
    WHERE (NOT %s OR i.project_id IS NULL) AND i.stage!='archived'
    ORDER BY (i.stage='parked'),i.updated_at DESC,i.id DESC LIMIT 25""",
        (incubator,),
    ).fetchall()


def backlog(c, incubator=False):
    rows = ideas(c, incubator)
    lines = [
        f"I{i['id']} · {i['name'] or 'Incubator'} · {i['stage']} · {i['original'][:95]}"
        for i in rows
    ]
    if not incubator:
        lines.extend(
            f"P{r['project_id']} · incident R{r['id']} · {r['symptom']}"
            for r in c.execute(
                "SELECT * FROM incidents WHERE status!='resolved' ORDER BY last_seen DESC LIMIT 5"
            )
        )
    return "\n".join(lines) or "No matching ideas."


def detail(c, ident, state):
    i = c.execute(
        "SELECT i.*,p.name FROM ideas i LEFT JOIN projects p ON p.id=i.project_id WHERE i.id=%s",
        (ident,),
    ).fetchone()
    if not i:
        return STALE
    state["portfolio_idea"] = token(c, i)
    return (
        f"I{i['id']} v{i['revision']} · {i['name'] or 'Incubator'} · {i['stage']}\n"
        + "\n".join([i["original"], *i["notes"][-4:]])
        + (f"\nReview {i['review_on']}" if i["review_on"] else "")
        + ("\nEstimate · " + i["assessment"]["reason"] if i["assessment"] else "")
    )


def estimate_for(op):
    e = op.estimate
    if e is None:
        return None
    return {
        "reason": f"AI hypothesis from this message only · value {e.value}, effort {e.effort}, risk {e.risk}. Consider {e.route}. Check {e.uncertainty}. No verified savings.",
        "route": e.route,
        "risk": e.risk,
        "effort": e.effort,
    }


def capture(
    c,
    ref,
    source,
    quote,
    state,
    project=None,
    adviser=None,
    activity=None,
    assessment=None,
):
    if not quote.strip() or len(quote) > 600:
        return "Please give a short idea."
    row = c.execute(
        """INSERT INTO ideas(user_id,source_ref,origin,original,project_id,adviser,activity_id,assessment)
    VALUES(aurora_uid(),%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING id""",
        (
            str(ref),
            source,
            quote,
            project,
            adviser,
            activity,
            Jsonb(assessment) if assessment else None,
        ),
    ).fetchone()
    if not row:
        return "Already processed."
    return "Captured " + detail(c, row["id"], state)


def revise(
    c,
    target,
    state,
    action,
    *,
    note=None,
    project=None,
    stage=None,
    assessment=None,
    review_on=None,
):
    if not target:
        return STALE
    row = c.execute(
        """UPDATE ideas SET revision=revision+1,updated_at=now(),
    review_on=CASE WHEN %s::text IS NULL THEN review_on ELSE %s END,
    notes=notes||%s,project_id=coalesce(%s,project_id),stage=coalesce(%s,stage),
    history=history||jsonb_build_object('at',now(),'revision',revision,'action',%s::text,'project',project_id,'stage',stage,'estimate',assessment),
    assessment=CASE WHEN %s AND assessment ? 'net' THEN
    assessment||jsonb_build_object('stale',true,'reason','Stale · '||(assessment->>'reason'))
    WHEN %s THEN NULL ELSE coalesce(%s,assessment) END
    WHERE id=%s AND revision=%s AND (%s::int IS NULL OR project_id IS NULL OR project_id=%s) AND (NOT %s OR cardinality(notes)<50) RETURNING id""",
        (
            stage,
            review_on,
            [note] if note else [],
            project,
            stage,
            action,
            bool(note or project),
            bool(note and not assessment),
            Jsonb(assessment) if assessment else None,
            *target,
            project,
            project,
            bool(note),
        ),
    ).fetchone()
    return detail(c, row["id"], state) if row else STALE


def apply(c, out, ref, old, state, day):
    ops = out.decision.operations
    if len(ops) != 1 or out.verdict(ops[0]) != "allow" or out.minimised:
        return "No portfolio change authorised. Use /idea TEXT or /project NAME."
    op = ops[0]
    quote = op.quote.strip()
    if (
        (op.originating_activity and not state.get("logged"))
        or (op.period and op.kind not in ("park_idea", "project_review"))
        or op.selection
        or (op.project and op.project not in op.authority)
        or (op.idea and op.idea not in op.authority)
        or (op.terms and op.kind != "estimate_idea")
        or (op.stage and op.kind != "stage_idea")
    ):
        return "Please confirm the exact scope separately. Nothing changed."
    if op.kind == "create_project":
        if op.subject != "none" or not quote:
            return STALE
        return register(c, quote, day, state, adviser=op.adviser, outcome=op.authority)
    rows = matches(c, op.project) if op.project else []
    p = rows[0] if len(rows) == 1 and rows[0]["state"] else None
    if op.kind.startswith(("project_", "clear_")) or op.kind in (
        "pause_project",
        "resume_project",
    ):
        if op.subject not in ("none", "previous") or op.idea:
            return STALE
        if not op.project and op.subject == "previous" and old.get("portfolio_project"):
            p = c.execute(
                "SELECT * FROM projects WHERE id=%s", (old["portfolio_project"][0],)
            ).fetchone()

        if not p or old.get("portfolio_project") != [p["id"], p["revision"]]:
            return "Select the project with /project NAME first."
        if op.kind.startswith("clear_"):
            if quote or op.period:
                return STALE
            return edit_project(c, p["id"], p["revision"], op.kind[6:], None, state)
        if op.kind.startswith("project_"):
            key = op.kind.removeprefix("project_")
            if key == "review":
                key = "review_on"
                quote = review_date(op, day)
            if not quote or len(quote) > 160:
                return STALE
            return edit_project(c, p["id"], p["revision"], key, quote, state)
        return edit_project(
            c,
            p["id"],
            p["revision"],
            "state",
            "paused" if op.kind == "pause_project" else "active",
            state,
        )
    if op.kind == "capture_idea":
        if op.idea or (op.subject == "previous" and state.get("logged")):
            return STALE
        if op.subject == "previous":
            if quote or op.project or not old.get("idea_offer"):
                return STALE
            offer = c.execute(
                """UPDATE conversation_turns SET subject=subject-'idea_offer'
            WHERE ref=%s AND subject ? 'idea_offer' AND cardinality(sent_ids)>0 RETURNING message""",
                (old["idea_offer"],),
            ).fetchone()
            if not offer:
                return STALE
            return capture(
                c, "offer:" + old["idea_offer"], "discussion", offer["message"], state
            )
        if op.subject != "none":
            return STALE
        receipt = capture(
            c,
            ref,
            out.source,
            quote,
            state,
            p and p["id"],
            op.adviser,
            state["ids"][0]
            if p
            and op.originating_activity is True
            and state.get("logged_project") == p["name"]
            else None,
            estimate_for(op),
        )
        return receipt + (
            "\nProject unclear. Select the project before linking."
            if op.project and not p
            else ""
        )
    if op.kind == "link_idea" and op.project and not p:
        return STALE
    target = selected(
        c,
        old,
        op.subject,
        op.idea,
        None if op.kind == "link_idea" else op.project,
        out.message,
    )
    if not target:
        return STALE
    if op.kind in ("extend_idea", "correct_idea") and quote:
        if op.kind == "correct_idea":
            quote = "Correction · " + quote
        return revise(
            c,
            target,
            state,
            op.kind,
            note=quote,
            stage="captured",
            assessment=estimate_for(op),
        )
    if op.kind == "estimate_idea" and op.terms:
        return owner_estimate(c, target, state, op)
    if op.kind == "stage_idea" and op.stage:
        return revise(c, target, state, "stage", stage=op.stage)
    if op.kind == "park_idea":
        when = review_date(op, day) if op.period else None
        if op.period and not when:
            return STALE
        return revise(c, target, state, "park", stage="parked", review_on=when)
    if op.kind == "link_idea" and p:
        return revise(c, target, state, "link", project=p["id"])
    return STALE


def edit_project(c, ident, version, key, value, state):
    if (
        key
        not in {
            "state",
            "next_action",
            "blocker",
            "milestone",
            "outcome",
            "category",
            "repository",
            "priority",
            "review_on",
            "alias",
        }
        or (value is None and key not in CLEAR)
        or (value is not None and (not value.strip() or not value.isprintable()))
    ):
        return STALE
    if key == "state" and value not in {
        "proposed",
        "exploring",
        "active",
        "paused",
        "completed",
        "archived",
    }:
        return STALE
    if key == "repository" and not re.fullmatch(
        r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", value
    ):
        return "Use owner/repository metadata only."
    if key == "priority" and value not in list("12345"):
        return STALE
    if key == "review_on" and value is not None:
        try:
            value = date.fromisoformat(value)
        except ValueError:
            return STALE
    if key == "alias" and matches(c, value):
        return "Name already in use."
    assignment = "aliases=array_append(aliases,%s)" if key == "alias" else key + "=%s"
    p = c.execute(
        f"""UPDATE projects SET {assignment},updated_at=now(),revision=revision+1,
    history=history||jsonb_build_object('at',now(),'field',%s::text,'revision',revision,'value',%s::text)
    WHERE id=%s AND revision=%s AND state IS NOT NULL RETURNING *""",
        (value, key, str(value) if value is not None else None, ident, version),
    ).fetchone()
    if not p:
        return STALE
    if key in CLEAR and p[key] != value:
        raise ValueError
    if key == "blocker":
        c.execute(
            "UPDATE attention SET status='EXPIRED',revision=revision+1 WHERE source=%s",
            (f"project:{ident}",),
        )
    state["portfolio_project"] = [p["id"], p["revision"]]
    return f"P{ident} v{p['revision']} · {p['name']} · {key} updated"


def command(c, cfg, now, text, state, ref, source):
    day = now.astimezone(cfg.zone).date()
    cmd, _, arg = text.partition(" ")
    if cmd in ("/ideashare", "/idearevoke", "/keepassessment", "/assessments"):
        from . import idea_review

        return idea_review.command(c, cfg, now, text, state)
    if cmd == "/unmuteproject" and re.fullmatch(r"[1-9]\d{0,8}", arg):
        c.execute(
            "DELETE FROM user_preferences WHERE key=%s", (":mute.project:" + arg,)
        )
        return f"P{arg} · mute removed. Existing dismissals and notification limits still apply."
    if cmd == "/portfolio":
        if arg:
            return project_detail(c, arg, state, day)
        return listing(c, day)
    if cmd == "/labels":
        return (
            "Unregistered labels · adopt exact name with /project NAME\n"
            + "\n".join(
                r["name"]
                for r in c.execute(
                    "SELECT name FROM projects WHERE state IS NULL ORDER BY id LIMIT 30"
                )
            )
        )
    if cmd == "/bootstrap":
        if arg not in ("apply", "apply backlog"):
            return (
                "Preview · register or adopt exact label Aurora · "
                + REPO
                + " (metadata only)\nOptional proposals\n"
                + "\n".join(SEEDS.values())
            )
        result = register(
            c,
            "Aurora",
            day,
            state,
            bootstrap=True,
            adviser="engineering",
            outcome="Personal AI Chief of Staff",
        )
        if arg == "apply backlog" and state.get("portfolio_project"):
            for key, proposal in SEEDS.items():
                result += "\n" + capture(
                    c,
                    "seed:" + key,
                    "proposal",
                    proposal,
                    state,
                    state["portfolio_project"][0],
                    "engineering",
                )
            state.pop("portfolio_idea", None)
        return result
    if cmd == "/project":
        return register(c, arg.strip(), day, state)
    if cmd == "/clearproject":
        m = re.fullmatch(
            r"(\d{1,9}) v(\d{1,9}) (blocker|milestone|review_on|next_action)", arg
        )
        return edit_project(c, *m.groups(), None, state) if m else STALE
    if cmd == "/editproject":
        m = re.fullmatch(r"(\d{1,9}) v(\d{1,9}) (\w+) (.{1,160})", arg)
        return (
            edit_project(c, *m.groups(), state)
            if m
            else "/editproject ID vREV field value"
        )
    if cmd in ("/ideas", "/backlog", "/incubator"):
        return backlog(c, cmd == "/incubator")
    if cmd == "/idea":
        if re.fullmatch(r"\d{1,18}", arg):
            return detail(c, arg, state)
        return capture(c, ref, source, arg, state)
    if cmd == "/editidea":
        m = re.fullmatch(
            r"(\d{1,18}) v(\d{1,9}) (extend|link|stage|forget) (.{1,450})", arg
        )
        if not m:
            return "/editidea ID vREV extend TEXT | link NAME | stage ready | forget CONFIRM"
        ident, rev, action, value = m.groups()
        target = [ident, rev]
        if action == "forget" and value == "CONFIRM":
            return (
                "Idea deleted. Earlier messages and backups have separate retention."
                if c.execute(
                    "DELETE FROM ideas WHERE id=%s AND revision=%s", target
                ).rowcount
                else STALE
            )
        if action == "extend":
            return revise(c, target, state, action, note=value, stage="captured")
        if action == "stage" and value in (
            "captured",
            "exploring",
            "prioritised",
            "ready",
            "in progress",
            "in review",
            "parked",
            "archived",
        ):
            return revise(c, target, state, action, stage=value)
        if action == "link":
            rows = matches(c, value)
            if len(rows) == 1 and rows[0]["state"]:
                return revise(c, target, state, action, project=rows[0]["id"])
        return STALE
    if cmd == "/estimate":
        m = re.fullmatch(
            r"(\d{1,18}) v(\d{1,9}) (\d{1,5}) (\d{1,5}) (once|weekly|monthly) (low|medium|high) (owner|delegate|codex)",
            arg,
        )
        if not m:
            return "/estimate ID vREV effort_minutes benefit_minutes once|weekly|monthly low|medium|high owner|delegate|codex"
        ident, rev, effort, benefit, frequency, risk, route = m.groups()
        return save_estimate(
            c, [ident, rev], state, int(effort), int(benefit), frequency, risk, route
        )
    if cmd == "/assessment":
        from . import memory

        target = memory.recent(c, now, consume=False).get("portfolio_idea")
        if not target:
            return STALE
        return assess(c, target[:2], state) if current(c, target) else STALE
    if cmd == "/compareideas":
        return compare(c)
    if cmd in (
        "/ackincident",
        "/incidents",
        "/brief",
        "/draftincident",
        "/resolveincident",
    ):
        from . import incidents

        return incidents.command(c, cfg, now, cmd, arg, state)
    if cmd in ("/watchlist", "/mailvolume"):
        from . import correspondence, reasoning

        state["accounts"] = reasoning.digest(correspondence.mailboxes(cfg))
        return correspondence.watchlist(c, cfg, day, cmd)


def assess(c, target, state):
    row = c.execute(
        """SELECT i.*,p.repository,p.blocker,p.outcome FROM ideas i LEFT JOIN projects p ON p.id=i.project_id
    WHERE i.id=%s AND i.revision=%s""",
        target,
    ).fetchone()
    if not row:
        return STALE
    line = detail(c, target[0], state)
    if row["blocker"]:
        return line + "\nDecision needed · " + row["blocker"]
    if (
        row["assessment"]
        and "net" in row["assessment"]
        and not row["assessment"].get("stale")
    ):
        return (
            line
            + "\n"
            + (
                "Investigate with a small reversible trial."
                if row["assessment"]["net"] > 0 and row["assessment"]["risk"] == "low"
                else "Review risk and benefit before investing."
            )
        )
    return (
        line
        + "\nLocal assessment · low confidence. "
        + (
            "Scope a read-only investigation with synthetic acceptance tests. Repository access unverified."
            if row["repository"]
            else "Define an outcome and check dependencies first."
        )
        + " Measured benefit unknown. /estimate"
    )


def project_detail(c, name, state, day):
    rows = matches(c, name)
    if len(rows) != 1 or not rows[0]["state"]:
        return "Select one registered name from /portfolio."
    p = rows[0]
    state["portfolio_project"] = [p["id"], p["revision"]]
    lines = [f"P{p['id']} v{p['revision']} · {p['name']} · {p['state']}"]
    for key in (
        "outcome",
        "adviser",
        "milestone",
        "next_action",
        "blocker",
        "review_on",
        "repository",
    ):
        if p[key]:
            lines.append(f"{key.replace('_', ' ').title()} · {p[key]}")
    lines.extend(
        f"I{r['id']} · {r['stage']} · {r['original'][:80]}"
        for r in c.execute(
            "SELECT id,stage,original FROM ideas WHERE project_id=%s ORDER BY updated_at DESC LIMIT 10",
            (p["id"],),
        )
    )
    lines.extend(
        f"#{r['id']} · {r['day']} · {r['minutes'] or 'unknown'} min · {r['title'][:60]}"
        for r in c.execute(
            """SELECT id,day,minutes,title FROM activities WHERE project=%s AND NOT cancelled AND day<=%s AND source_type IN ('text','voice') AND status IN ('CONFIRMED','OBSERVED') ORDER BY day DESC,id DESC LIMIT 5""",
            (p["name"], day),
        )
    )
    return "\n".join(lines)


def registered(c, name):
    rows = matches(c, name) if name else []
    return rows[0] if len(rows) == 1 and rows[0]["state"] else None


def token(c, row):
    project = c.execute(
        "SELECT revision FROM projects WHERE id=%s", (row["project_id"],)
    ).fetchone()
    return [
        row["id"],
        row["revision"],
        row["project_id"],
        project and project["revision"],
    ]


def current(c, target):
    if not target or len(target) != 4:
        return None
    row = c.execute(
        """SELECT i.*,p.name,p.category,p.revision project_revision,p.adviser project_adviser
    FROM ideas i LEFT JOIN projects p ON p.id=i.project_id WHERE i.id=%s AND i.revision=%s""",
        target[:2],
    ).fetchone()
    if row and [row["project_id"], row["project_revision"]] == target[2:]:
        return row


def candidates(c, idea, project):
    p = registered(c, project)
    if project and not p:
        return []
    ident = re.fullmatch(r"I(\d{1,18})", idea or "", re.IGNORECASE)
    return c.execute(
        """SELECT * FROM ideas WHERE (%s::int IS NULL OR project_id=%s)
    AND CASE WHEN %s::bigint IS NULL THEN strpos(lower(original),lower(%s))>0 ELSE id=%s END
    ORDER BY updated_at DESC,id LIMIT 4""",
        (
            p and p["id"],
            p and p["id"],
            ident and ident[1],
            idea or "",
            ident and ident[1],
        ),
    ).fetchall()


def selected(c, old, subject, idea, project, message):
    from .chief import INDEX

    if subject in INDEX:
        choices = old.get("idea_choices", [])
        if INDEX[subject] >= len(choices):
            return None
        target = choices[INDEX[subject]]
    elif subject == "previous":
        target = old.get("portfolio_idea")
    else:
        return None
    row = current(c, target)
    if not row:
        return None
    if project:
        p = registered(c, project)
        if not p or row["project_id"] != p["id"]:
            return None
    if any(
        int(n) != row["id"]
        for n in re.findall(r"\bI(\d{1,18})\b", message, re.IGNORECASE)
    ):
        return None
    if idea:
        rows = candidates(c, idea, project)
        if len(rows) != 1 or rows[0]["id"] != row["id"]:
            return None
    return target[:2]


def review_date(op, day):
    from calendar import day_name, month_name
    from datetime import timedelta

    from .chief import window

    if not op.period or op.period not in op.authority:
        return None
    key = op.period.casefold()
    for i, name in enumerate(day_name):
        if key == "next " + name.lower():
            return (day + timedelta(days=(i - day.weekday()) % 7 or 7)).isoformat()
    for i, name in enumerate(month_name):
        if i and key == name.lower():
            return date(day.year + int(i <= day.month), i, 1).isoformat()
    try:
        first, last = window(op.period, day, op.authority)
        if first == last and first >= day:
            return first.isoformat()
    except (ValueError, OverflowError):
        return None


def owner_estimate(c, target, state, op):
    from . import durations, quantity

    if durations.INVALID.search(op.authority):
        return STALE

    t = op.terms
    spans = [m[0] for m in quantity.EXPRESSION.finditer(op.authority)]
    phrases = (t.recurrence_quote, t.risk_quote, t.route_quote)
    if len(set(phrases)) != 3 or any(
        not s.strip() or s not in op.authority for s in phrases
    ):
        return "Please specify recurrence, risk and who should do it. Nothing changed."
    if sorted(spans) != sorted([t.effort, t.benefit]):
        return "Please supply both whole durations. Nothing changed."
    try:
        effort, benefit = quantity.quantity(t.effort), quantity.quantity(t.benefit)
    except (ValueError, OverflowError):
        return STALE
    if not 0 < effort <= 99999 or not 0 <= benefit <= 99999:
        return STALE
    return save_estimate(
        c, target, state, effort, benefit, t.recurrence, t.risk, t.route
    )


def compare(c, project=None, route="all", limit_minutes=None):
    p = registered(c, project)
    if (project and not p) or (
        limit_minutes is not None and not 0 < limit_minutes <= 99999
    ):
        return STALE
    rows = c.execute(
        """SELECT i.id,left(i.original,70) title,i.assessment,p.name,p.blocker IS NOT NULL blocked,
    count(*) OVER() total FROM ideas i LEFT JOIN projects p ON p.id=i.project_id
    WHERE (p.state='active' OR i.project_id IS NULL) AND (assessment->>'stale') IS DISTINCT FROM 'true' AND (%s::int IS NULL OR p.id=%s) AND i.stage IN ('captured','exploring','assessed','ready','prioritised')
    AND (%s::int IS NULL OR CASE WHEN jsonb_typeof(assessment->'effort')='number' THEN (assessment->'effort')::numeric<=%s ELSE false END)
    AND CASE %s WHEN 'codex' THEN assessment->>'route' IN ('codex','codex investigation')
    WHEN 'decision' THEN p.blocker IS NOT NULL OR assessment->>'route'='owner'
    WHEN 'automation' THEN p.state='active' AND assessment->>'route' IN ('codex','codex investigation','delegate') ELSE true END
    ORDER BY (p.blocker IS NOT NULL),coalesce(assessment->>'risk','unknown') IN ('high','unknown'),
    (assessment->'net')::numeric DESC NULLS LAST,
    CASE WHEN jsonb_typeof(assessment->'effort')='number' THEN (assessment->'effort')::numeric<=60
    ELSE assessment->>'effort'='single session' END DESC NULLS LAST,i.id LIMIT 3""",
        (p and p["id"], p and p["id"], limit_minutes, limit_minutes, route),
    ).fetchall()
    if not rows:
        return "No eligible active project items with those filters. Review /ideas and /estimate."
    scope = (
        p["name"]
        if p
        else "active projects"
        if route == "automation"
        else "active projects and Incubator"
    )
    basis = {
        "automation": "Delegation or Codex candidates only. Confirm automation feasibility. ",
        "decision": "Blocked or owner-routed. ",
        "codex": "Codex candidates. ",
    }.get(route, "")
    return (
        basis
        + f"Top {len(rows)} of {rows[0]['total']} eligible ideas across {scope} (stale estimates excluded) · blocked and risky last, then known 13-week net, then short scope (≤60 min or AI hypothesis). Unknown is unpriced. No execution.\n"
        + "\n".join(
            f"I{r['id']} {r['name'] or 'Incubator'} · {r['title']} · {'decision needed · ' if r['blocked'] else ''}{r['assessment']['reason'] if r['assessment'] else 'estimate unknown'}"
            for r in rows
        )
    )


def save_estimate(c, target, state, effort, benefit, frequency, risk, route):
    if not 0 < int(effort) <= 99999 or not 0 <= int(benefit) <= 99999:
        return STALE
    span = int(benefit) * {"once": 1, "weekly": 13, "monthly": 3}[frequency] - int(
        effort
    )
    reason = f"Owner estimate · {effort} min effort, {benefit} min returned {frequency} · net {span} min over 13 weeks (1 once, 13 weekly or 3 monthly returns) · {risk} risk · {route}. No verified savings."
    return revise(
        c,
        target,
        state,
        "estimate",
        stage="assessed",
        assessment={
            "reason": reason,
            "net": span,
            "route": route,
            "risk": risk,
            "effort": int(effort),
        },
    )
