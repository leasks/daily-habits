"""Create scoped observations, never rank problems or prescribe an intervention."""

from typing import get_args

from . import (
    authorisation,
    buttons,
    memory,
    objectives,
    privacy,
    profile,
    reasoning,
    semantic,
    specialists,
)


def reference(kind, key):
    return "R" + reasoning.digest([kind, key])[:12]


def extended(c, cfg, day):
    # Separate operator opt-in. No titles, names, profile facts, event text or time of day.
    result = {}
    for t in objectives.targets(c, cfg, day):
        if len(result) >= 8:
            break
        if (
            t.muted
            or t.kind == "board"
            or t.adviser == "work"
            or (t.adviser == "fitness" and memory.pref(c, "fitness_block"))
        ):
            continue
        rule = t.rule
        due = t.due or (rule and rule["last_day"])
        if (
            t.kind == "goal"
            and not c.execute(
                "SELECT 1 FROM knowledge WHERE id=%s AND shareable",
                (int(t.key.split(":")[1]),),
            ).fetchone()
        ):
            continue
        if t.kind == "commitment":
            # Reminder and attention own timed commitments. Never compete with them.
            aid = int(t.key.split(":")[1])
            if (
                not due
                or due > day + 2 * objectives.DAY
                or not c.execute(
                    """SELECT 1 FROM activities a JOIN commitments k ON k.activity_id=a.id
                WHERE a.id=%s AND NOT a.ai_excluded AND a.reminder_at IS NULL AND k.due_at IS NULL AND NOT k.waiting
                AND NOT EXISTS(SELECT FROM attention WHERE source=%s AND last_sent IS NOT NULL)
                AND NOT EXISTS(SELECT FROM scheduled_job_runs WHERE day=%s AND job LIKE %s)""",
                    (aid, f"promise:{aid}", day, f"remind-{aid}-%"),
                ).fetchone()
            ):
                continue
        facts = {
            "kind": t.kind,
            "family": t.adviser == "family",
            "days_to_deadline": (due - day).days if due else None,
        }
        signature = [t.stamp]
        if rule and rule["threshold"]:
            if rule["first_day"] > day or rule["last_day"] and rule["last_day"] < day:
                continue
            evidence = rule["evidence"]
            if (
                evidence not in ("project", "strength", "run")
                or (evidence == "project" and not cfg.portfolio_attention)
                or (evidence in ("strength", "run") and memory.pref(c, "fitness_block"))
            ):
                continue
            if (
                evidence == "project"
                and rule["project_id"]
                and cfg.project_interruptions
            ):
                facts["project"] = reference("project", rule["project_id"])
            reading = objectives.calculate(c, cfg, t, day)
            if c.execute(
                "SELECT 1 FROM activities WHERE id=ANY(%s) AND ai_excluded",
                (list(reading.contributions),),
            ).fetchone():
                continue
            target = rule["threshold"]
            left = target - reading.total
            unit = (
                "minutes"
                if rule["measure"] in ("minutes", "cumulative")
                else "sessions"
            )
            facts.update(
                measure=rule["measure"],
                evidence=evidence,
                total=reading.total,
                target=target,
                remaining=max(left, 0),
                unit=unit,
                estimated_minutes=reading.estimated,
                periods=rule["periods"],
                met_periods=reading.completed_periods,
            )
            signature.extend(
                [
                    sorted(reading.contributions.items()),
                    objectives.week(cfg, day).isoformat(),
                ]
            )
            facts.update(
                target_met=reading.reached, weekly_threshold_met=reading.week_met
            )
        key = reference("objective", t.key)
        result[key] = (facts, reasoning.digest([signature, facts]))
    return result


def observations(c, cfg, day):
    result = {}
    if cfg.cos_proactive_aggregates:
        result.update(extended(c, cfg, day))
    elif cfg.cos_objective_context and not memory.pref(c, "fitness_block"):
        for t in objectives.targets(c, cfg, day):
            if not (
                t.kind == "goal"
                and t.rule
                and t.rule["measure"] == "frequency"
                and t.rule["evidence"] == "strength"
                and t.rule["threshold"]
                and t.rule["first_day"] <= day
                and (not t.rule["last_day"] or t.rule["last_day"] >= day)
            ):
                continue
            if not c.execute(
                "SELECT 1 FROM knowledge WHERE id=%s AND shareable",
                (int(t.key.split(":")[1]),),
            ).fetchone():
                continue
            reading = objectives.calculate(c, cfg, t, day)
            if not c.execute(
                "SELECT 1 FROM activities WHERE id=ANY(%s) AND ai_excluded",
                (list(reading.contributions),),
            ).fetchone():
                target = t.rule["threshold"]
                result["strength"] = (
                    {"kind": "strength", "total": reading.total, "target": target},
                    reasoning.digest([t.stamp, sorted(reading.contributions)]),
                )
                break
    rows = c.execute(
        """SELECT a.id FROM activities a JOIN user_preferences p ON p.key=':friction.'||a.id
    WHERE a.day BETWEEN %s AND %s AND NOT a.cancelled AND NOT a.ai_excluded AND a.status='CONFIRMED' AND a.source_type IN ('text','voice')
    AND (p.value LIKE '%%leave interrupted%%' OR p.value LIKE '%%avoidable interruption%%') ORDER BY a.id LIMIT 20""",
        (day - 6 * objectives.DAY, day),
    ).fetchall()
    if rows:
        result["interruptions"] = (
            {"count": len(rows)},
            reasoning.digest(rows),
        )
    if cfg.portfolio_attention and cfg.project_interruptions:
        rows = c.execute(
            """SELECT id,revision FROM ideas WHERE stage='captured' AND project_id IS NOT NULL ORDER BY id LIMIT 20"""
        ).fetchall()
        if rows:
            result["ideas"] = (
                {"count": len(rows)},
                reasoning.digest(rows),
            )
    return result


GROUPS = ("memory", "objectives", "activities", "projects", "advisers")
SIGNALS = get_args(get_args(semantic.Observation.model_fields["signals"].annotation)[0])


def sources(c, cfg, day, base):
    """Yield local evidence and separately approvable wording for this revision."""
    blocked = memory.pref(c, "fitness_block")
    for row in memory.facts(c, day):
        kind = row["kind"]
        if (
            kind == "goal"
            or not profile.eligible(row)
            or row.get("adviser") in ("work", "engineering")
            or (
                blocked
                and (
                    kind.startswith("profile.fitness.")
                    or row.get("adviser") == "fitness"
                )
            )
        ):
            continue
        yield (
            "memory",
            reference("memory", row["id"]),
            {"kind": kind},
            row["content"],
            row["revision"],
        )
    # Supplying a title here requires BOTH a current matching grant and a second
    # purpose-specific approval. Numeric facts have no title by default.
    for target in privacy.candidates(c, cfg).values():
        key = reference("objective", target.key)
        if key in base:
            yield "objectives", key, base[key][0], target.title, target.stamp
    projects = {}
    if cfg.portfolio_attention and cfg.project_interruptions:
        for p in c.execute(
            """SELECT id,name,revision,coalesce(blocker,'')<>'' blocked FROM projects WHERE state='active' ORDER BY id LIMIT 6"""
        ).fetchall():
            key = reference("project", p["id"])
            projects[p["name"].casefold()] = key
            yield (
                "projects",
                key,
                {"kind": "project", "blocked": p["blocked"]},
                p["name"],
                p["revision"],
            )
        for row in c.execute("""SELECT i.id,i.revision,i.original,p.name FROM ideas i JOIN projects p ON p.id=i.project_id
            WHERE i.stage='captured' AND i.origin IN ('text','voice') AND p.state='active' ORDER BY i.id DESC LIMIT 5""").fetchall():
            key = projects.get(row["name"].casefold())
            if key:
                yield (
                    "projects",
                    reference("idea", row["id"]),
                    {"kind": "idea", "project": key},
                    row["original"],
                    row["revision"],
                )
    for a in c.execute(
        """SELECT a.id,a.title,a.xmin::text rev,a.day,a.minutes,a.confidence,a.domains,a.effort_kind,a.project,
      a.frustration,a.opportunity,p.value signals FROM activities a LEFT JOIN user_preferences p ON p.key=':friction.'||a.id
      WHERE a.day BETWEEN %s AND %s AND a.kind IN ('activity','friction','achievement') AND a.source_type IN ('text','voice')
      AND a.status='CONFIRMED' AND NOT a.ai_excluded AND NOT a.cancelled AND NOT a.ongoing_effort
      AND NOT 'work'=ANY(a.domains) AND a.work_band IS NULL AND a.work_subset IS NULL
      ORDER BY a.day DESC,a.id DESC LIMIT 10""",
        (day - 6 * objectives.DAY, day),
    ).fetchall():
        if blocked and (
            "fitness" in a["domains"] or a["effort_kind"] in ("run", "strength")
        ):
            continue
        facts = {
            "kind": "activity",
            "days_ago": (day - a["day"]).days,
            "domains": [d for d in a["domains"] if d in specialists.REGISTRY],
            "minutes": a["minutes"],
            "estimated": a["confidence"] == "estimated",
            "effort": a["effort_kind"],
            "frustration": a["frustration"],
            "opportunity": a["opportunity"],
            "signals": [s for s in (a["signals"] or "").split(", ") if s in SIGNALS],
        }
        if project := projects.get((a["project"] or "").casefold()):
            facts["project"] = project
        yield "activities", reference("activity", a["id"]), facts, a["title"], a["rev"]
    if cfg.adviser_ai_enabled:
        for role in ("fitness", "learning", "family", "strategy"):
            if (role == "fitness" and blocked) or not specialists.enabled(cfg, role):
                continue
            reports = specialists.consult(c, cfg, day, [role])
            if reports:
                yield (
                    "advisers",
                    reference("adviser", role),
                    {"kind": "local_observation", "adviser": role},
                    reports[0].observation.replace(" · ", ", "),
                    str(day),
                )


def material(c, cfg, day, base, preview=False):
    result = {}
    for group, key, facts, text, revision in sources(c, cfg, day, base):
        if (
            not text
            or len(text) > 160
            or not profile.safe_value(text)
            or reasoning.PRIVATE.search(text)
        ):
            if group in ("advisers", "memory", "objectives"):
                continue
            text = None
        if group == "objectives":
            revision = [revision, memory.pref(c, "matching_epoch")]
        stamp = reasoning.digest([key, revision, text])
        granted = bool(text and memory.pref(c, "assessment." + key) == stamp)
        if preview:
            if text:
                result[key] = (group, text, stamp, granted)
        elif granted or group in ("projects", "activities"):
            value = facts | ({"description": text} if granted else {})
            result[key] = (value, reasoning.digest([stamp, value]))
    return result


def reset(c, key=None):
    c.execute(
        "UPDATE conversation_turns SET subject=subject-'ui'-'keyboard'-'assessment_grants' WHERE subject ? 'assessment_grants'"
    )
    c.execute("DELETE FROM user_preferences WHERE key=':checkin.brief'")
    if key:
        c.execute("DELETE FROM user_preferences WHERE key=%s", (":assessment." + key,))
    else:
        c.execute("DELETE FROM user_preferences WHERE key LIKE ':assessment.%%'")


def panel(c, cfg, state, group):
    if not cfg.cos_proactive_aggregates:
        return "Extended assessment context is off. Review COS_PROACTIVE_AGGREGATES. /privacy unassess clears previous wording grants."
    if group not in GROUPS:
        return (
            "Scheduled AI · approve screened wording by revision for cross-domain reasoning. Use /privacy assessment followed by "
            + ", ".join(GROUPS)
            + ". Objective wording also requires a matching grant. /privacy unassess clears scheduled wording."
        )
    day = authorisation.today(cfg)
    selected = material(c, cfg, day, observations(c, cfg, day), True)
    lines = [
        "Allow this exact wording in future scheduled AI assessments alongside other approved context? A revision ends access. /privacy unassess clears all."
    ]
    choices = state["assessment_grants"] = []
    for key, (domain, text, stamp, granted) in selected.items():
        if domain != group or len(choices) >= 12:
            continue
        choices.append([key, stamp, granted])
        i = len(choices)
        buttons.add(
            state,
            (("Revoke" if granted else "Allow") + f" {i}", f"privacy assessment {i}"),
        )
        lines.append(f"{i}. {text}")
    return (
        "\n".join(lines)
        if choices
        else "No eligible wording here. Review /privacy and individual source permissions."
    )


def confirm(c, cfg, old, index):
    from .activities import remember

    if not cfg.cos_proactive_aggregates:
        return "Extended assessment context is off."
    key, stamp, granted = old["assessment_grants"][int(index) - 1]
    day = authorisation.today(cfg)
    value = material(c, cfg, day, observations(c, cfg, day), True).get(key)
    if not value or value[2:] != (stamp, granted):
        return "That evidence changed. Reopen /privacy assessment."
    reset(c, key)
    if not granted:
        remember(c, ":assessment." + key, stamp)
    return (
        "Revoked scheduled wording."
        if granted
        else "Approved for scheduled AI at this revision. /privacy unassess revokes all scheduled wording."
    )
