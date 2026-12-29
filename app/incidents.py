"""Aggregate health observations only. No log, credential or source access."""

import re
from datetime import timedelta

from . import builder_policy, engineering, portfolio

CAUSES = {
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
    for symptom in CAUSES:
        r = c.execute(
            """SELECT count(*) sample,count(*) FILTER(WHERE failure=%(symptom)s) n,
        min(created_at) FILTER(WHERE failure=%(symptom)s) first,
        max(created_at) FILTER(WHERE failure=%(symptom)s) last,
        min(created_at) FILTER(WHERE validated) clean_first,max(created_at) FILTER(WHERE validated) clean_last
        FROM ai_usage WHERE created_at BETWEEN %(start)s AND %(end)s AND (validated OR failure IS NOT NULL)""",
            {"symptom": symptom, "start": now - timedelta(hours=24), "end": now},
        ).fetchone()
        if r["n"] >= cfg.incident_threshold:
            c.execute(
                """INSERT INTO incidents(user_id,project_id,component,symptom,first_seen,last_seen,occurrences,sample)
            VALUES(aurora_uid(),%s,'AI',%s,%s,%s,%s,%s)
            ON CONFLICT(user_id,project_id,component,symptom) DO UPDATE SET
            last_seen=excluded.last_seen,occurrences=excluded.occurrences,sample=excluded.sample,status='open',
            revision=incidents.revision+1,job_id=CASE WHEN incidents.status='open' THEN incidents.job_id END
            WHERE excluded.last_seen>incidents.last_seen""",
                (project["id"], symptom, r["first"], r["last"], r["n"], r["sample"]),
            )
        elif (
            not r["n"]
            and r["sample"] >= cfg.incident_threshold
            and r["clean_last"]
            and r["clean_last"] - r["clean_first"] >= timedelta(hours=1)
        ):
            c.execute(
                """UPDATE incidents SET status='recovering',revision=revision+1
            WHERE project_id=%s AND symptom=%s AND status='open' AND last_seen<%s""",
                (project["id"], symptom, r["clean_first"]),
            )


def brief(r):
    return (
        f"{r['component']} {r['symptom']} · {r['occurrences']} of {r['sample']} attempts in detection window (24h). "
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
