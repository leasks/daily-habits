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

Use sudoedit on /etc/aurora/aurora.env. Set ICLOUD_USERNAME, ICLOUD_PASSWORD and CALENDAR_INCLUDE to exact comma-separated names. CALENDAR_EXCLUDE wins. A blank include list disables network sync. The adapter reads https://caldav.icloud.com/ over TLS, discovers calendars and searches selected ones only. It never writes to iCloud. Test before enabling the timer.

```bash
cd /opt/aurora
sudo -u aurora .venv/bin/python -m app.cli calendar
sudo -u aurora make preview MODE=evening
sudo systemctl enable --now aurora-calendar-sync.timer
```

Only identity, title, dates, recurrence, cancellation and modification metadata are retained. Titles are untrusted data and can themselves contain sensitive text. No locations, descriptions or attendees are imported. The ReadOnlySource protocol is available for future adapters. No email ingestion.
