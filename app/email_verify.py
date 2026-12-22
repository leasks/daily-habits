"""Interactive MCP readiness check. No database connection or persistent attestation."""

from datetime import UTC
from importlib.util import find_spec

from . import email_sync, mailopoly

CHECKS = (
    "Authentication",
    "Account filtering",
    "Read-only permission",
    "Message schema",
    "Pagination",
    "Dates and sort",
    "Stable IDs",
    "Coverage",
    "Direction",
    "Unread preservation",
    "Scheduled sync",
)
# Only print literal, reviewed field names. Unknown keys themselves may contain addresses or IDs.
FIELDS = {
    "account",
    "mailbox",
    "account_email",
    "email_account",
    "account_id",
    "mailbox_id",
    "source",
    "result_source",
    "email_id",
    "id",
    "date",
    "timestamp",
    "sender_email",
    "sender_name",
    "subject",
    "snippet",
    "categories",
    "folder",
    "answered",
    "thread_id",
    "sent_by_user",
    "read",
    "is_read",
    "unread",
    "email_type",
    "app_context",
}
REQUIRED = {"account", "source", "email_id", "sender_email", "subject", "date"}


def inspect(row):
    if not isinstance(row, dict):
        raise TypeError
    print(
        "Row schema ·",
        ", ".join(
            f"{k} {type(row[k]).__name__}" for k in sorted(FIELDS.intersection(row))
        ),
    )
    print("Additional fields (names withheld) ·", len(set(row) - FIELDS))
    if missing := REQUIRED - set(row):
        print("Missing ·", ", ".join(sorted(missing)))
    print(
        "Read indicator ·",
        "present" if {"read", "unread", "is_read"}.intersection(row) else "unavailable",
    )


async def probe(provider, cfg, today, report):
    (account,) = mailopoly.selected(cfg)
    samples = []
    counts = []
    for offset in (0, 1, 0):
        data = await provider._read(
            mailopoly.SEARCH,
            mailopoly.search_args(account, today, today, offset, 1),
            test_day=today,
        )
        if not isinstance(data, dict):
            raise TypeError
        if rows := data.get("results"):
            inspect(rows[0])
            row = rows[0]
            if (
                not isinstance(row.get("account"), str)
                or row["account"].casefold() != account
            ):
                report["Account filtering"] = "FAIL"
                raise ValueError
            if row.get("source") != "email":
                print("FAIL · missing or non-email source")
                raise ValueError
        if any(
            data.get(k)
            for k in (
                "coverage",
                "coverage_note",
                "ignored_filters",
                "ignored_operators",
                "next_call",
                "partial",
                "incomplete",
            )
        ):
            report["Coverage"] = "FAIL"
        messages, count = email_sync.validate(
            data, account, today, today, offset, 1, cfg
        )
        if len(messages) != 1:
            report["Pagination"] = "FAIL"
            raise ValueError
        samples.append(messages[0])
        counts.append(count)
    a, b, again = samples
    report["Account filtering"] = "PASS"
    report["Message schema"] = "PASS"
    report["Coverage"] = "PASS"
    report["Pagination"] = (
        "PASS" if len(set(counts)) == 1 and a.email_id != b.email_id else "FAIL"
    )
    report["Stable IDs"] = (
        "PASS" if a.email_id == again.email_id and a.date == again.date else "FAIL"
    )
    report["Dates and sort"] = (
        "PASS" if a.date < b.date else "WARN" if a.date == b.date else "FAIL"
    )
    # Only the operator can confirm the direction and flags in the native client.
    report["Direction"] = "WARN"
    print(
        "First two inferred directions ·",
        ", ".join("outbound" if m.sent_by_user else "inbound" for m in (a, b)),
    )


async def verify(cfg, stage, now, ask=input):
    if stage not in ("local", "discover", "search"):
        raise ValueError("Use local, discover or search")
    report = dict.fromkeys(CHECKS, "NOT VERIFIED")
    try:
        mailopoly.header(cfg)
        header = True
    except ValueError:
        header = False
    checks = {
        "Official origin": cfg.mailopoly_mcp_url
        in (mailopoly.ENDPOINT, mailopoly.ENDPOINT + "/"),
        "SDK installed": find_spec("mcp") is not None,
        "Enabled": cfg.mailopoly_enabled,
        "Raw key and header": header,
        "Read tool allowlist": mailopoly.ALLOWED
        == {"list_email_accounts", "search_emails"},
    }
    for label, ready in checks.items():
        print("PASS" if ready else "FAIL", label)
    try:
        accounts = mailopoly.selected(cfg)
    except PermissionError:
        accounts = []
    print("Selected mailbox count ·", len(accounts))
    if stage == "local" or not all(checks.values()):
        return report
    search = stage == "search"
    if search and (
        len(accounts) != 1 or cfg.mailopoly_scheduled or cfg.mailopoly_search_verified
    ):
        print(
            "FAIL · select one isolated personal test mailbox, disable schedule and search verification."
        )
        return report
    if (
        ask(
            "Check key permissions in Security. Type READ ONLY to confirm no write or send access: "
        )
        != "READ ONLY"
    ):
        return report
    report["Read-only permission"] = "PASS (operator)"
    today = now.astimezone(UTC).date()
    try:
        async with mailopoly.connect(cfg) as provider:
            health = await provider.accounts()
            report["Authentication"] = "PASS"
            status = provider.search_check(health, today)
            print(
                "Selected active mailboxes ·",
                sum(health.get(a) in ("active", "connected") for a in accounts),
            )
            print("Search input schemas ·", status)
            if status != "compatible inputs only":
                if accounts:
                    report["Account filtering"] = "FAIL"
                return report
            if not search:
                return report
            print(
                "Use only synthetic mail dated today UTC. Record the order, folders and unread flags in the native mailbox without opening the messages."
            )
            if (
                ask("Type SEARCH SYNTHETIC to read offsets 0, 1 and 0 with limit one: ")
                != "SEARCH SYNTHETIC"
            ):
                return report
            await probe(
                provider,
                cfg.model_copy(update={"mailopoly_content_mode": "metadata"}),
                today,
                report,
            )
    except Exception:
        if report["Authentication"] != "PASS":
            report["Authentication"] = "FAIL"
        else:
            report["Message schema"] = "FAIL"
        print(
            "FAIL · check credentials, SDK, supported fields, index coverage and mailbox selection."
        )
        return report
    if (
        ask(
            "Refresh the native inbox and sent folder. Type MATCH if order, folders and directions match both examples: "
        )
        == "MATCH"
    ):
        report["Direction"] = "PASS (operator)"
    flag = ask(
        "Without opening either item, compare with your recorded flags including a previously unread item. Type UNCHANGED or CHANGED: "
    )
    report["Unread preservation"] = {
        "UNCHANGED": "PASS (operator)",
        "CHANGED": "FAIL",
    }.get(flag, "NOT VERIFIED")
    report["Scheduled sync"] = (
        "WARN"
        if all(v.startswith("PASS") for k, v in report.items() if k != "Scheduled sync")
        else "FAIL"
    )
    return report


async def run(cfg, stage, now):
    report = await verify(cfg, stage, now)
    print("Readiness · operator evidence applies to this test only")
    for name, status in report.items():
        print(status, name)
    print(
        "No settings or checkpoints changed. Review results and preview before scheduling."
    )
