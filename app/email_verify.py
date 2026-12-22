"""Interactive MCP readiness check. No database connection or persistent attestation."""

from datetime import UTC

from . import email_sync, mail_schema, mailopoly

CHECKS = (
    "Authentication",
    "Mailbox discovery",
    "Selected account match",
    "Search inputs",
    "Search request",
    "Message identifier",
    "Timestamp mapping",
    "Email channel identity",
    "Unread indicator present",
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


def sdk_ready():
    try:
        from mcp import ClientSession
        from mcp.client.streamable_http import streamable_http_client

        return callable(ClientSession) and callable(streamable_http_client)
    except Exception:
        return False


async def probe(provider, cfg, today, report, stage):
    (account,) = mailopoly.selected(cfg)
    samples = []
    counts = []
    diagnostic = stage in ("schema", "schema-local")
    if diagnostic:
        schema = getattr(provider.tools[mailopoly.SEARCH], "outputSchema", None)
        mail_schema.advertised_schema(schema, stage == "schema-local")

    def observer(structured, texts):
        report["Search request"] = "PASS"
        report["Response representations"] = "FAIL"
        if diagnostic:
            mail_schema.inspect_result(
                schema, structured, texts, extra=stage == "schema-local"
            )

    for offset in (0,) if diagnostic else (0, 1, 0):
        report["Search request"] = "FAIL"
        report["Response representations"] = "BLOCKED"
        data = await provider._read(
            mailopoly.SEARCH,
            mailopoly.search_args(account, today, today, offset, 1),
            test_day=today,
            observer=observer,
        )
        report["Response representations"] = "PASS"
        report["Message schema"] = "FAIL"
        messages, count = email_sync.validate(
            data, account, today, today, offset, 1, cfg, report=report
        )
        if len(messages) != 1:
            print(
                "Expected one synthetic result per page. Check the UTC day and index."
            )
            raise mailopoly.CoverageError
        report["Pagination"] = "BLOCKED"
        samples.append(messages[0])
        counts.append(count)
    if diagnostic:
        print(
            "Single sample only. Use email-verify STAGE=search for repeated pages and operator checks."
        )
        return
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
    if stage not in ("local", "discover", "search", "schema", "schema-local"):
        raise ValueError("Unknown verification stage")
    report = dict.fromkeys(CHECKS, "NOT VERIFIED")
    try:
        mailopoly.header(cfg)
        header = True
    except ValueError:
        header = False
    checks = {
        "Official origin": cfg.mailopoly_mcp_url
        in (mailopoly.ENDPOINT, mailopoly.ENDPOINT + "/"),
        "SDK installed": sdk_ready(),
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
    search = stage in ("search", "schema", "schema-local")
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
    phase = "MCP initialisation or tool discovery"
    report[phase] = "FAIL"
    try:
        async with mailopoly.connect(cfg) as provider:
            report[phase] = "PASS"
            phase = "Mailbox discovery"
            health = await provider.accounts()
            report["Mailbox discovery"] = "PASS"
            report["Selected account match"] = (
                "PASS"
                if accounts
                and all(health.get(a) in ("active", "connected") for a in accounts)
                else "FAIL"
            )
            phase = "Search inputs"
            report["Authentication"] = "PASS"
            status = provider.search_check(health, today)
            print(
                "Selected active mailboxes ·",
                sum(health.get(a) in ("active", "connected") for a in accounts),
            )
            print("Search input schemas ·", status)
            report["Search inputs"] = (
                "PASS" if status == "compatible inputs only" else "FAIL"
            )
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
                stage == "schema-local"
                and ask(
                    "Private terminal only. Type LOCAL NAMES for additional filtered schema labels: "
                )
                != "LOCAL NAMES"
            ):
                return report
            target = "offset 0" if stage != "search" else "offsets 0, 1 and 0"
            if (
                ask(f"Type SEARCH SYNTHETIC to read {target} with limit one: ")
                != "SEARCH SYNTHETIC"
            ):
                return report
            phase = "Search request or response validation"
            for key in (
                "Message schema",
                "Message identifier",
                "Account filtering",
                "Email channel identity",
                "Timestamp mapping",
                "Unread indicator present",
                "Pagination",
                "Dates and sort",
                "Stable IDs",
                "Coverage",
                "Direction",
                "Unread preservation",
                "Scheduled sync",
            ):
                report[key] = "BLOCKED"
            await probe(
                provider,
                cfg.model_copy(update={"mailopoly_content_mode": "metadata"}),
                today,
                report,
                stage,
            )
            if stage != "search":
                return report
    except Exception:
        if phase in report:
            report[phase] = "FAIL"
        if report["Authentication"] != "PASS":
            print(
                "Failed during",
                phase,
                "· check SDK imports, connectivity, authentication and account-list compatibility.",
            )
        elif report.get("Response representations") == "FAIL":
            print(
                "Check for conflicting JSON, multiple responses or a provider error with make email-schema."
            )
        elif report["Coverage"] == "FAIL":
            print(
                "Check index bounds, coverage warnings, ignored filters and completeness."
            )
        elif report["Pagination"] == "FAIL":
            print("Check offset, total_count and sample availability.")
        elif report["Message schema"] == "FAIL":
            print("Rejected message. Compare required fields with make email-schema.")
        else:
            print(
                "Failed during",
                phase,
                "· check transport, tool schema and conflicting representations.",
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
        if all(
            v.startswith(("PASS", "ASSUMED"))
            for k, v in report.items()
            if k not in ("Scheduled sync", "Unread indicator present")
        )
        else "FAIL"
    )
    return report


async def run(cfg, stage, now):
    report = await verify(cfg, stage, now)
    print("Readiness · operator evidence applies to this test only")
    for name, status in report.items():
        if (
            name in ("Direction", "Unread preservation", "Read-only permission")
            and status == "NOT VERIFIED"
        ):
            status = "OPERATOR REQUIRED"
        print(status, name)
    if "Channel basis" in report or "Time basis" in report:
        print("Review assumptions against the native mailbox before enabling sync.")
    print("Production ingestion · DISABLED in verifier")
    print(
        "No settings or checkpoints changed. Review results and preview before scheduling."
    )
