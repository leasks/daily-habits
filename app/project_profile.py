"""Reviewed constants only. No repository, filesystem or network access."""

from .version import SCHEMA, VERSION

PROFILES = {
    "aurora": {
        "purpose": "Single-owner Chief of Staff. Preserve private capture and minimise administration.",
        "reviewed_base": "918713aa50b148eb60779807f9400302f0c921c1",
        "application": VERSION,
        "deployed": "unverified",
        "schema": SCHEMA,
        "stack": "Python, psycopg, PostgreSQL with forced owner isolation, Telegram polling and systemd",
        "architecture": "worker commits inbox and replies. dispatch selects typed operations. ai reserves spend outside business transactions. objectives calculates evidence locally.",
        "limits": "No proof of production language accuracy or time returned. No execution authority. Codex must inspect and test changes.",
    }
}


def approved(cfg, role, name):
    if cfg.engineering_profile_enabled and role == "engineering" and name:
        return PROFILES.get(name.casefold())
