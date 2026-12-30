# Calendar

Start with a local ICS file containing only intended calendars. The import window is today minus 14 through today plus 45 local days. Local files share one calendar identity. Duplicate UID and recurrence ID pairs update in place. Use a single consistent export. Calendar details in the original ICS remain sensitive.

```bash
sudo install -o aurora -g aurora -m 0600 "$HOME/calendar.ics" /var/lib/aurora/import.ics
cd /opt/aurora
sudo -u aurora .venv/bin/python -m app.cli import-ics /var/lib/aurora/import.ics
sudo -u aurora make preview MODE=morning
```

Remove the private ICS copy after review. Recurrence expansion handles ordinary daily through yearly rules, exceptions, explicit cancellations and moved instances. An all-day plan has no measured duration. Confirm actual attendance with /confirm ID, skip with /skip ID, or provide /correct ID 30 minutes. Confirmed records are protected from reimport. Absence from a later export is not proof of cancellation. Skip stale plans manually. No inference from unrecorded time.

## Optional iCloud

Live iCloud was not tested. The installed CalDAV library's iCloud compatibility notes recommend Basic authentication with an app-specific password. Apple support returned HTTP 403 here. Check [Apple's current guidance](https://support.apple.com/en-us/102654) first. If supported for your account, use two-factor authentication and generate a dedicated app-specific password under Sign-In and Security at account.apple.com. Never enter the primary account password. Revoke the dedicated credential if retiring access.

Use sudoedit on /etc/aurora/aurora.env. Set ICLOUD_USERNAME, ICLOUD_PASSWORD and CALENDAR_INCLUDE to exact comma-separated names. CALENDAR_EXCLUDE wins. A blank include list disables iCloud sync. The adapter reads https://caldav.icloud.com/ over TLS, discovers calendars and searches selected ones only. It never writes to iCloud. Test before enabling the timer.

```bash
cd /opt/aurora
sudo -u aurora .venv/bin/python -m app.cli calendar
sudo -u aurora make preview MODE=evening
sudo systemctl enable --now aurora-calendar-sync.timer
```

Only identity, title, dates, recurrence, cancellation and modification metadata are retained. Titles are untrusted data and can themselves contain sensitive text. No locations, descriptions or attendees are imported. The ReadOnlySource protocol is available for future adapters. No email ingestion.

## Troubleshooting a new calendar

Each calendar sync reads /etc/aurora/aurora.env afresh. Restarting the Telegram worker does not trigger it. Keep a single CALENDAR_INCLUDE line. Names are case-sensitive, with surrounding whitespace removed and Unicode normalised. Exclusions take precedence.

Run this read-only diagnostic in a private terminal. It contacts iCloud and prints calendar names, without reading events or writing to PostgreSQL. Keep the output private.

```bash
sudo -u aurora make -C /opt/aurora calendar-status
```

SELECTED means the calendar matches. AVAILABLE means iCloud returned a different or unrequested name. EXCLUDED means CALENDAR_EXCLUDE wins. NOT FOUND means the configured name was absent from discovery. Check spelling, sharing permissions, and whether the calendar belongs to another account on your phone. Names containing commas cannot be selected with the current list format.

After editing, run the sync and inspect the result. The journal reports counts only. A selected calendar can still have no events today, or none in the import window.

```bash
sudo systemctl start aurora-calendar-sync.service
sudo journalctl -u aurora-calendar-sync.service -n 15 --no-pager
```

## Subscribed calendars

Apple Calendar may show subscriptions that the account does not publish via CalDAV. If the calendar is absent from discovery and the provider offers a direct ICS subscription, use sudoedit /etc/aurora/aurora.env to set ICS_SUBSCRIPTION_URL to the original trusted HTTPS feed. A webcal link is upgraded to HTTPS. Use the final feed address without redirects or embedded login credentials. Never share the URL, which may grant access to the calendar. Do not make the calendar public.

This optional single feed is independent of CALENDAR_INCLUDE and CALENDAR_EXCLUDE. Remove its name from the iCloud list to avoid duplicate imports. The same timer retrieves both sources independently every 30 minutes. Run the sync and check the journal as above. Look for the Subscription processed count. Clear the URL to stop fetching. Previously imported plans remain. A provider must publish an explicit cancellation to cancel a plan automatically.

[Day 14 device and calendar feasibility](APPLE_ACTIONS.md) describes a proposed approval flow. This release keeps the live adapters read-only.
