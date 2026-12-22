"""Narrow MCP boundary. Only the two named, schema-checked calls exist here."""

import asyncio
import json
import re
from contextlib import asynccontextmanager
from datetime import date, timedelta
from typing import Protocol

import httpx
from pydantic import AwareDatetime, BaseModel, Field, StrictBool

ACCOUNTS = "list_email_accounts"
SEARCH = "search_emails"
ALLOWED = frozenset((ACCOUNTS, SEARCH))
FIELDS = {
    "query",
    "account",
    "start_date",
    "end_date",
    "limit",
    "offset",
    "sort_order",
    "timezone",
}
ENDPOINT = "https://mcp.mailopoly.com"


class CoverageError(Exception):
    """Unusable coverage. Never include remote error text."""


class Message(BaseModel):
    account: str
    email_id: str = Field(min_length=1, max_length=512)
    thread_id: str | None = None
    date: AwareDatetime
    sender_email: str = Field(min_length=3, max_length=320)
    subject: str = Field(max_length=2048)
    sent_by_user: StrictBool | None = None
    answered: StrictBool | None = None
    needs_reply: StrictBool | None = None
    snippet: str = ""
    folder: str = ""
    categories: list[str] = []


class Provider(Protocol):
    async def accounts(self) -> dict[str, str]: ...
    async def page(
        self, account: str, first: date, last: date, offset: int, limit: int
    ) -> dict: ...


def csv(value):
    return {x.strip().casefold() for x in value.split(",") if x.strip()}


def address(value):
    return isinstance(value, str) and re.fullmatch(
        r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}", value
    )


def selected(cfg):
    accounts = csv(cfg.mailopoly_allowed_accounts)
    if not accounts or not all(map(address, accounts)):
        raise PermissionError("Select personal email addresses")
    return sorted(accounts)


def header(cfg):
    key = cfg.mailopoly_api_key.get_secret_value()
    if (
        not key
        or not key.isascii()
        or not key.isprintable()
        or any(x.isspace() for x in key)
        or key.lower() == "bearer"
    ):
        raise ValueError("Expected raw API key")
    return {"Authorization": "Bearer " + key}


def authorised(cfg):
    return (
        cfg.mailopoly_enabled
        and bool(cfg.mailopoly_api_key)
        and cfg.mailopoly_mcp_url.rstrip("/") == ENDPOINT
    )


def schema_ok(tool, arguments):
    if tool.name not in ALLOWED:
        return False
    schema = tool.inputSchema
    annotations = tool.annotations
    if annotations and (
        annotations.readOnlyHint is False or annotations.destructiveHint is True
    ):
        return False
    keys = set(arguments)
    if keys != (FIELDS if tool.name == SEARCH else set()):
        return False
    if (
        schema.get("type") != "object"
        or not keys <= schema.get("properties", {}).keys()
    ):
        return False
    from jsonschema import validate
    from jsonschema.exceptions import SchemaError, ValidationError
    from referencing import Registry

    try:
        validate(arguments, schema, registry=Registry())
    except (ValidationError, SchemaError):
        return False
    return True


def search_args(account, first, last, offset, limit):
    if not 1 <= limit <= 50 or offset < 0 or last < first:
        raise ValueError
    return {
        "query": "",
        "account": account,
        "start_date": str(first),
        "end_date": str(last),
        "limit": limit,
        "offset": offset,
        "sort_order": "oldest",
        "timezone": "UTC",
    }


class Mailopoly:
    def __init__(self, cfg, session):
        self.cfg = cfg
        self.session = session
        self.tools = {}

    async def discover(self):
        cursor = None
        for _ in range(12):
            page = await self.session.list_tools(cursor=cursor)
            for t in page.tools:
                if t.name in (ACCOUNTS, SEARCH):
                    if t.name in self.tools:
                        raise CoverageError
                    self.tools[t.name] = t
            cursor = page.nextCursor
            if not cursor:
                break
        else:
            raise CoverageError
        if ACCOUNTS not in self.tools:
            raise CoverageError

    async def _read(self, name, args, *, test_day=None):
        if not authorised(self.cfg) or name not in ALLOWED:
            raise PermissionError
        if name == SEARCH:
            accounts = selected(self.cfg)
            if args.get("account") not in accounts:
                raise PermissionError
            if test_day is not None:
                if (
                    len(accounts) != 1
                    or self.cfg.mailopoly_scheduled
                    or self.cfg.mailopoly_search_verified
                    or args
                    not in [
                        search_args(accounts[0], test_day, test_day, i, 1)
                        for i in (0, 1)
                    ]
                ):
                    raise PermissionError
            elif not self.cfg.mailopoly_search_verified:
                raise PermissionError
        if name not in self.tools or not schema_ok(self.tools[name], args):
            raise CoverageError
        result = await self.session.call_tool(name, args)
        if result.isError:
            raise CoverageError
        data = result.structuredContent
        if (
            data is None
            and len(result.content) == 1
            and result.content[0].type == "text"
        ):
            data = json.loads(result.content[0].text)
        if not isinstance(data, dict) or data.get("error") or data.get("error_code"):
            raise CoverageError
        return data

    async def accounts(self):
        data = await self._read(ACCOUNTS, {})
        accounts = {}
        for row in data["accounts"]:
            if row.get("kind") != "mailbox" or not address(row.get("email")):
                continue
            status = row.get("status")
            if status not in (
                "active",
                "onboarding",
                "pending",
                "not_syncing",
                "reauthorization_required",
                "inactive",
                "connected",
            ):
                status = "unknown"
            if (
                (row.get("capabilities") or {}).get("can_read") is False
                or row.get("reauthorization_required")
                or row.get("is_syncing") is False
            ):
                status = "unavailable"
            name = row["email"].casefold()
            if name in accounts:
                raise CoverageError
            accounts[name] = status
        return accounts

    def search_check(self, health, today):
        """Validate the planned arguments locally, before enabling mailbox reads."""
        if SEARCH not in self.tools:
            return "unavailable"
        if not self.cfg.mailopoly_allowed_accounts.strip():
            return "awaiting account selection"
        accounts = selected(self.cfg)
        if any(health.get(a) not in ("active", "connected") for a in accounts):
            return "selected mailbox unavailable"
        first = today - timedelta(days=self.cfg.mailopoly_initial_lookback_days - 1)
        limit = min(50, self.cfg.mailopoly_max_messages_per_sync)
        for account in accounts:
            for offset in (0, limit):
                args = search_args(account, first, today, offset, limit)
                if not schema_ok(self.tools[SEARCH], args):
                    return "incompatible"
        return "compatible inputs only"

    async def page(self, account, first, last, offset, limit):
        return await self._read(
            SEARCH, search_args(account, first, last, offset, limit)
        )


@asynccontextmanager
async def connect(cfg):
    if not authorised(cfg):
        raise PermissionError
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    async def restrict(request):
        if request.url != httpx.URL(ENDPOINT) or request.method not in ("GET", "POST"):
            raise PermissionError

    async with (
        asyncio.timeout(90),
        httpx.AsyncClient(
            headers=header(cfg),
            follow_redirects=False,
            trust_env=False,
            timeout=20,
            event_hooks={"request": [restrict]},
        ) as client,
        streamable_http_client(
            cfg.mailopoly_mcp_url.rstrip("/"),
            http_client=client,
            terminate_on_close=False,
        ) as (reader, writer, _),
        ClientSession(reader, writer) as session,
    ):
        await session.initialize()
        provider = Mailopoly(cfg, session)
        await provider.discover()
        yield provider
