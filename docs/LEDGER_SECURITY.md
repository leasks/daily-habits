# Ledger security review

## Who can read what

The owner trusts the Ubuntu administrator, the aurora service account and the devices used for SSH and browsing. Anyone controlling those endpoints may read private data. Run on a private computer, keep the SSH session private and avoid browser extensions or other untrusted local services. Cookies are scoped by host, not port. Use a dedicated browser profile and sign out when finished.

| Boundary | Access |
|---|---|
| Refresh unit | Runs as aurora with the aurora-report primary group and supplementary aurora membership. Peer authentication uses the existing local socket. A repeatable-read, read-only transaction sets the Telegram ID and verifies the bound owner under forced RLS. No new database role, policy or grant. The existing OS identity retains its normal rights outside that transaction. Only this timer reads the core settings. Network namespace isolated. |
| Report | Atomic replacement of /run/aurora-ledger/report.json with mode 0640 inside 0750. Only root, aurora and the dedicated report group should have access. No other members. The report contains sensitive short titles and times. A handled refresh failure removes it. Hard failures can leave the last file. The server refuses reports older than five minutes or from the future. Stop both services and clear it before owner changes or restore. |
| Web service | Ephemeral aurora-view identity with primary group aurora-report, separate root-managed settings and a systemd credential containing only a digest. No PostgreSQL grants or aurora group. The unit hides the PostgreSQL socket, core settings, backups and builder state. Address policy restricts IP access to loopback where supported. The executable refuses a non-loopback bind. No data directory is mounted writable. |
| Browser | Exact loopback host and port, same-origin POST, Fetch Metadata checks, no framing, no external resources, no script execution, no persistent local storage. The only POSTs are sign-in and sign-out. GET requests never trigger refresh or other operations. No raw JSON endpoint. |

The original worker grants still allow writes by a compromised aurora identity. The dedicated web process has no such credential. Never run it manually as aurora. Keep the unit sandbox and the group boundary intact. Do not serve /run or the checkout through another web server.

## Authentication

The installer starts nothing. An admin generates 32 random bytes encoded as a URL-safe key and stores it in a password manager. Only a SHA-256 digest of that high-entropy value is stored on disk in a root-only directory, mode 0600 for the file. Do not replace it with a human password. Credential generation prints the key once to the private terminal. Avoid recorded sessions, screenshots, command arguments and history.

The server compares digests in constant time and throttles after eight recent failures. A successful login creates a random server-side session with a 30-minute absolute lifetime and a Secure, HttpOnly, SameSite Strict host cookie. At most eight sessions exist in one process. Restarting clears all sessions. No credentials in URLs. Same-origin referrer policy preserves the form Origin header. Unrecognised origins fail closed. Chromium on localhost and 127.0.0.1 permits Secure cookies over loopback HTTP. If another browser rejects them use a supported local browser. Keep the SSH tunnel. Never relax cookie checks or expose plain HTTP outside loopback.

## Projection and incident response

Only selected activity fields, short labels, manual promises, case figures, decision states, aggregate usage, job metadata and trial calculations reach the report. No inbox payloads, mail content, AI answers, journal access, assignment prompts, result files or source references. The exporter masks credential-shaped strings and collapses Workday text to generic labels. Titles remain private. Pattern matching cannot identify every secret or employer detail someone types into a title or trial name. Keep confidential material out of personal logs, calendar titles and proposals. There is no employer integration.

All user-supplied strings are escaped by the HTML renderer. No external text is interpreted as a template or command. Access logs and OpenAPI routes are disabled. Unhandled errors produce a generic failure. The web process does not execute shell commands or import providers. Sign out, close the tunnel and stop the service immediately on unexpected access. Rotate the key, restart to invalidate all sessions and audit group membership and localhost listeners before reopening. If a core credential has also leaked, rotate it separately.

Keep the browser closed during restore, rebind, upgrade or rollback. Historical dumps and prior code snapshots are separate sensitive resources. Do not publish report files, real screenshots or sign-in credentials.

## Inbox and operational evidence

The read-only exporter supplies current aggregate counts, dates, eligibility flags and fixed status labels for the authorised selection. It never serialises an email subject, excerpt, address, message hash, private follow-up detail, provider exception or generated narrative. Counts and timing still reveal activity. Treat the local report and tunnel as private. Revoking an account affects the next export. Stop the web service during a sensitive scope change until a new snapshot is verified. An existing browser tab may retain what it displayed.

System has no privileged host probe or action route. Keep systemd, credential checks, rotations and provider access outside the web identity. Restart clears sessions. Reuse the existing key for login.

## Optional 0.9.0 private origin

[Operator steps](MOBILE_ACCESS.md). The web unit alone reads remote settings. Exact machine.tailnet.ts.net with HTTPS is the sole additional origin. Sessions are bound to Host and last 5–120 minutes remotely. No trusted forwarded headers. Serve and tailnet policy provide the network boundary. Ledger cannot attest the physical client behind a loopback proxy. Existing local access still requires the key. Local icons and manifest contain no owner data. No service worker, new database privileges or raw report route.

The 0.9.1 Board projects only the two latest meeting dates, fixed adviser and topic names, status, review dates, partial evidence labels and an assistance flag. The lead topic is derived locally. No revised wording, decision narrative, objective, record reference or generated text enters this projection. The browser cannot trigger analysis.
