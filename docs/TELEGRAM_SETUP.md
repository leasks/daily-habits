# Telegram

> Existing polling installation? Skip the original cutover below. Follow [the Git transition](MIGRATE_TO_GIT.md).

Recover your existing bot via BotFather. Verify its username and your own numeric user ID from a trusted Telegram Desktop JSON export or a verified historical private registration. Do not use a group ID, bot ID or username. Only messages with matching sender and private chat IDs are accepted. Never paste the token into a command or Shortcut. Store it via sudoedit in /etc/aurora/aurora.env.

After binding, inspect from the installed directory. This contacts Telegram only when you run it.

```bash
sudo -u aurora make -C /opt/aurora telegram-status
```

Record the old hostname, pending count and whether Telegram reported an error. Keep the complete original webhook configuration securely for rollback. Verify the Render service, cron and any other poller are stopped. To switch, separately authorise deletion by running the following once if active. This preserves pending updates. Consider their age before enabling AI.

```bash
sudo -u aurora make -C /opt/aurora remove-webhook
sudo -u aurora make -C /opt/aurora telegram-status
sudo -u aurora make -C /opt/aurora worker
```

Send /start and a short observation in the private bot chat. Stop with Ctrl-C before enabling systemd. The default worker requires no inbound route. For an existing secured webhook deployment only, set TRANSPORT=webhook and a separate high-entropy Telegram-compatible WEBHOOK_SECRET. Run the same worker for processing plus the following local adapter behind your existing authenticated HTTPS ingress. Register the matching secret_token with Telegram separately. Limit request size at ingress. No automatic registration is provided.

```bash
cd /opt/aurora
sudo -u aurora .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 3000 --no-access-log
```

## Everyday use

- /log text, /idea text and /friction text work alongside normal messages. Separate observations with semicolons or new lines.
- /today, /yesterday, /review, /week, /automate, /commitments, /settings, /status, /help. Try “How much time did I spend on admin this week?” or “What have I repeatedly complained about?”
- /correct 42 30 minutes, /category 42 Administration, /confirm 42, /skip 42, /done 42, /undo. Replace 42 with an actual ID. Natural corrections use the active subject for two hours or a direct Telegram reply for twelve hours. Use an explicit ID when ambiguous.
- /accept reporting, /defer reporting or /dismiss reporting after /week. Substitute the suggested topic.
- With COACHING=true and AI enabled, use /coach leadership followed by your question. Other modes are morning, intraday, evening and weekly.

## iPhone

Pin the chat. Create a Shortcut with Dictate Text, Copy to Clipboard, then Open URLs using https://t.me/YOUR_BOT_USERNAME. Review the chat, paste and send. Avoid clipboard use for sensitive material by using the keyboard microphone directly. For voice notes hold Telegram's microphone and release to send. Voice requires a configured OpenAI key, positive budget and FFmpeg. Default cap is 180 seconds and 5 MB. Prefer dictated text when offline AI processing is required.
