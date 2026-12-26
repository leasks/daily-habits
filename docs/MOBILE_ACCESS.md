# Secure mobile access for Stephen

Optional after the ordinary upgrade and SSH checks. This is a deployment guide, with no live Tailscale or device verification. The phone must have both private network access and the Ledger key. PostgreSQL and Ledger stay on their current local interfaces. No router changes, public sharing, Funnel, new database role or SSH replacement.

## Prepare the mini

Keep an independent working SSH session. Check the Ubuntu release, system clock, existing listener and VPN before changing anything.

~~~bash
cat /etc/os-release
timedatectl status
sudo ss -ltnp 'sport = :8787'
if command -v tailscale; then
  tailscale version
  tailscale status
  sudo tailscale serve status --json
fi
~~~

Require loopback only. If already installed, preserve the existing tailnet, authentication and independent Serve configuration. Stop if this is a managed network, an unexpected account or an existing HTTPS 443 mapping. Do not reset Serve. Use the current [Linux installation instructions](https://tailscale.com/docs/install/linux) for your Ubuntu version. For a new installation only, download and inspect the official installer before running it.

~~~bash
installer=$(mktemp)
curl -fsSL https://tailscale.com/install.sh -o "$installer" && less "$installer"
~~~

After reviewing the file, run the next block only on a new installation.

~~~bash
sh "$installer" && sudo systemctl enable --now tailscaled
sudo tailscale up
~~~

Open the private sign-in link on a trusted browser and authenticate your personal account with MFA. Do not publish the link. No Tailscale SSH option is needed. Check current [pricing](https://tailscale.com/pricing) and limits. Personal is for non-commercial use and currently supports up to six users. Check feature availability on your actual plan.

## Restrict access before serving

In the admin console review Machines, shared nodes, device approval and [access policies](https://tailscale.com/docs/features/access-control/grants). Install the official Tailscale app from the iPhone App Store or Android Play Store, sign in to the same personal tailnet, approve the VPN and identify the phone and mini by their machine records. Permit only the intended device to reach the mini on TCP 443. A grant fragment using illustrative Tailscale addresses is below. Substitute actual addresses, account for IPv6 if used and merge into the existing grants array only after reviewing other services.

~~~json
{"src":["100.70.0.10"],"dst":["100.70.0.20"],"ip":["tcp:443"]}
~~~

Grants are additive. A broad allow rule still grants access. Audit both ACLs and grants, preserve independent administration paths, test the intended allow and another device’s denial with policy tests before applying. Stop if you cannot isolate access. Do not assign this port to other services.

Enable MagicDNS and HTTPS certificates in DNS settings. [HTTPS certificates](https://tailscale.com/docs/how-to/set-up-https-certificates) expose the machine and tailnet domain in public certificate transparency logs even though the service is private. Choose a non-identifying hostname first. Check for unrelated mappings again.

~~~bash
tailscale status --json | python3 -c 'import json,sys; print("https://"+json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))'
sudo tailscale serve status --json
sudoedit /etc/aurora-ledger/ledger.env
~~~

Keep LEDGER_ENABLED=true, LEDGER_HOST=127.0.0.1 and LEDGER_PORT=8787. Set these additional values once, replacing the example with the exact lower-case HTTPS name just printed, without path, port or trailing slash. Never change the key or put it in these settings.

~~~ini
LEDGER_REMOTE_ENABLED=true
LEDGER_EXTERNAL_ORIGIN=https://mini.example.ts.net
LEDGER_REMOTE_SESSION_MINUTES=120
~~~

~~~bash
sudo systemctl restart aurora-ledger.service
sudo systemctl is-active aurora-ledger.service
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8787/
sudo tailscale serve --help
sudo tailscale serve status --json
~~~

Require 401 and a working SSH login with the saved key. Check the [current Serve command](https://tailscale.com/docs/reference/tailscale-cli/serve) and [proxy behaviour](https://tailscale.com/docs/features/tailscale-serve). If flags differ, 443 is occupied or any public route is configured, stop. Only for a free private 443 listener run the following.

~~~bash
sudo tailscale serve --bg --https=443 http://127.0.0.1:8787
sudo tailscale serve status
~~~

Require the exact private hostname and backend. Serve terminates HTTPS. Ledger requires the original Host and matching HTTPS Origin on POST. It ignores proxy identity headers. If the proxy rewrites Host or login returns 403, stop and retain SSH. Do not relax validation.

## Verify and remove

1. In Safari on the authorised phone visit the exact HTTPS address. Check the certificate and sign in using the password manager. Check Today, Board and refresh time. Confirm Board shows fixed topics and status only. Keep revisions and decisions in Telegram. Use Share → Add to Home Screen and Open as Web App if offered. Android Chrome offers Add to Home screen or Install. The standalone app can require its own login.
2. Verify over Wi-Fi and then mobile data with Tailscale connected. Sign out, refresh and verify that authentication is required again. With Tailscale disconnected the site should be unreachable on a fresh load. Check denial from an unauthorised device. Close old tabs before testing. No offline dashboard is provided.
3. Background Serve persists across daemon restarts and reboot. At the next planned reboot verify tailscaled, Serve status, Ledger and refresh timer, SSH fallback and both mobile paths again. No scheduled reboot is needed now.
4. For loss or revocation [remove the phone](https://tailscale.com/docs/features/access-control/device-management/how-to/remove), remove its grant, prevent re-enrolment and restart Ledger to clear all sessions. Rotate the Ledger key using the existing incident procedure if exposed.
5. To disable this mapping, first confirm Serve status still shows exactly the dedicated listener you added. If it has changed, inspect ownership before proceeding. Remove only the matching mapping. Never reset the entire configuration.

~~~bash
sudo tailscale serve status --json
~~~

~~~bash
sudo tailscale serve --bg --https=443 http://127.0.0.1:8787 off
sudo tailscale serve status
sudoedit /etc/aurora-ledger/ledger.env
~~~

Set LEDGER_REMOTE_ENABLED=false and clear LEDGER_EXTERNAL_ORIGIN. Keep unrelated services and the VPN intact.

~~~bash
sudo systemctl restart aurora-ledger.service
sudo ss -ltnp 'sport = :8787'
~~~

Recheck denial from the phone and authenticated SSH tunnel access. Existing tabs may still display old content until closed.

### Day 10 workout transfer

Ledger remains read-only. A future receiver would need its own loopback process behind private HTTPS, a device allowlist, independent expiring and revocable submit credentials, replay protection and rate and size limits. Revoke the old credential on rotation or device loss. No command interface, database access, payload logs, Funnel or shared Ledger cookies. There is no ingestion service in this release. Use [private offline files](WORKOUT_IMPORT.md).
