"""Aggregate health observations only. No log, credential or source access."""

import re
from datetime import timedelta

from . import builder_policy, diagnostics, engineering, memory, portfolio, reasoning

CAUSES = {
    "budget_blocks": "Allowance pressure or outstanding reservations. Inspect /budget before changing limits",
    "aged_holds": "Unknown billing for unfinished requests older than one hour. Keep reservations until verified",
    "invalid_output": "Schema, prompt or application validation mismatch",
    "timeout": "Transport or provider latency",
    "provider_error": "Provider or network rejection",
}
STALE = "Review the current /incidents and specify ID vREV."


def observe(c, cfg, now):
    project = c.execute(
        "SELECT id FROM projects WHERE repository=%s AND state='active' AND name='Aurora' FOR UPDATE",
        (portfolio.REPO,),
    ).fetchone()
    if not project:
        return
    window = {"start": now - timedelta(hours=24), "end": now}
    for symptom in ("invalid_output", "timeout", "provider_error"):
        rows = c.execute(
            """SELECT role,model,count(*) sample,count(*) FILTER(WHERE failure=%(symptom)s) n,
        min(created_at) FILTER(WHERE failure=%(symptom)s) first,
        max(created_at) FILTER(WHERE failure=%(symptom)s) last,
        count(*) FILTER(WHERE validated) good,
        min(created_at) FILTER(WHERE validated) clean_first,max(created_at) FILTER(WHERE validated) clean_last
        FROM ai_usage WHERE created_at BETWEEN %(start)s AND %(end)s AND (validated OR failure IS NOT NULL)
        GROUP BY role,model ORDER BY n DESC,role,model LIMIT 64""",
            window | {"symptom": symptom},
        ).fetchall()
        for r in rows:
            role = r["role"] if r["role"] in diagnostics.ROLES else "other"
            component = f"AI {role} " + reasoning.digest([r["role"], r["model"]])[:12]
            record(c, cfg, project["id"], component, symptom, r)
    for symptom, sql in {
        "budget_blocks": """SELECT stamp t, reason='budget' failed FROM reply_metrics WHERE stamp BETWEEN %(start)s AND %(end)s""",
        "aged_holds": """SELECT created_at t, estimated_usd IS NULL AND NOT provider_completed AND failure IS NULL AND reserved_usd>0 AND created_at<%(end)s - interval '1 hour' failed FROM ai_usage WHERE created_at BETWEEN %(start)s AND %(end)s""",
    }.items():
        r = c.execute(
            f"""SELECT count(*) sample,count(*) FILTER(WHERE failed) n,min(t) FILTER(WHERE failed) first,max(t) FILTER(WHERE failed) last FROM ({sql}) events""",
            window,
        ).fetchone()
        record(c, cfg, project["id"], "Accounting", symptom, r)


def record(c, cfg, project, component, symptom, r):
    from .activities import remember

    key = (project, component, symptom)
    old = c.execute(
        "SELECT * FROM incidents WHERE project_id=%s AND component=%s AND symptom=%s FOR UPDATE",
        key,
    ).fetchone()
    if r["n"] >= cfg.incident_threshold or (
        r["n"] and old and old["status"] == "recovering"
    ):
        if old and r["last"] <= old["last_seen"]:
            return
        if old and old["status"] != "open" and old["job_id"]:
            name = f"prior_briefs.{old['id']}"
            remember(
                c,
                ":" + name,
                (memory.pref(c, name, "") + " " + str(old["job_id"])).strip(),
            )
        c.execute(
            """INSERT INTO incidents(user_id,project_id,component,symptom,first_seen,last_seen,occurrences,sample)
            VALUES(aurora_uid(),%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT(user_id,project_id,component,symptom) DO UPDATE SET
            last_seen=excluded.last_seen,occurrences=excluded.occurrences,sample=excluded.sample,status='open',
            revision=incidents.revision+1,job_id=CASE WHEN incidents.status='open' THEN incidents.job_id END
            WHERE excluded.last_seen>incidents.last_seen""",
            (*key, r["first"], r["last"], r["n"], r["sample"]),
        )
    elif (
        old
        and not r["n"]
        and r.get("good", 0) >= cfg.incident_threshold
        and r["clean_last"] - r["clean_first"] >= timedelta(hours=1)
    ):
        c.execute(
            """UPDATE incidents SET status='recovering',revision=revision+1 WHERE id=%s AND status='open' AND last_seen<%s""",
            (old["id"], r["clean_first"]),
        )


def brief(r):
    return (
        f"{r['component']} {r['symptom']} · {r['occurrences']} of {r['sample']} observations in detection window (24h). "
        f"Replies may fail. Possible cause (low confidence): {CAUSES[r['symptom']]}. "
        "Investigate the affected boundary using synthetic HTTP fixtures only. Compare valid and failing responses. "
        "Require accurate receipts, bounded retries, conservative unknown costs and no duplicate writes on replay. "
        "No live data, credentials, network, deployment or permissions changes. Preserve owner isolation. Test prior release rollback. Investigation only."
    )


def command(c, cfg, now, cmd, arg, state):
    if cmd == "/incidents":
        observe(c, cfg, now)
        rows = c.execute(
            """SELECT * FROM incidents ORDER BY status='resolved',last_seen DESC LIMIT 15"""
        ).fetchall()
        if len(rows) == 1:
            state["incident"] = [rows[0]["id"], rows[0]["revision"]]
        return (
            "\n".join(
                f"R{r['id']} v{r['revision']} · P{r['project_id']} · {r['status']} · {r['component']} {r['symptom']} ×{r['occurrences']} · last {r['last_seen']:%d %b %H:%M} UTC · /brief {r['id']} v{r['revision']}"
                for r in rows
            )
            or "No recorded incidents. Coverage unknown outside retained AI requests. Requires active Aurora bootstrap."
        )
    m = re.fullmatch(r"(\d{1,18}) v(\d{1,9})", arg)
    if not m:
        return STALE
    r = c.execute(
        """SELECT i.*,p.repository,p.name,p.state FROM incidents i JOIN projects p ON p.id=i.project_id
    WHERE i.id=%s AND i.revision=%s FOR UPDATE""",
        m.groups(),
    ).fetchone()
    if not r:
        return STALE
    if cmd == "/brief":
        return (
            f"Draft investigation · {r['name']} · {r['repository']} (metadata)\n"
            + brief(r)
            + "\nPrevious assignment IDs · "
            + memory.pref(c, f"prior_briefs.{r['id']}", "none")
        )
    if cmd == "/resolveincident":
        if r["status"] != "recovering":
            return "Insufficient recovery evidence."
        c.execute(
            "UPDATE incidents SET revision=revision+1,status='resolved' WHERE id=%s",
            (r["id"],),
        )
        return "Resolution recorded."
    if r["job_id"]:
        return f"Already linked to assignment {r['job_id']}."
    policies = {
        p["key"]: p
        for p in builder_policy.registry().values()
        if p["repo"] == r["repository"]
    }
    if (
        len(policies) != 1
        or r["repository"] != portfolio.REPO
        or cfg.builder_auth_mode != "chatgpt"
        or cfg.builder_allow_api_fallback
        or cfg.builder_scheduled_enabled
        or r["status"] != "open"
        or r["state"] != "active"
    ):
        return "No draft saved. Check supervised ChatGPT policy and repository association."
    key = next(iter(policies))
    try:
        with c.transaction():
            job = engineering.draft(c, cfg, now, key, "INVESTIGATION", brief(r))
            if job["policy"] != policies[key]:
                raise ValueError
    except ValueError:
        return "No draft saved. Review investigation policy."
    c.execute(
        "UPDATE incidents SET job_id=%s,revision=revision+1 WHERE id=%s",
        (job["id"], r["id"]),
    )
    return (
        f"Draft assignment {job['id']} · review /assignments. No approval or execution."
    )
