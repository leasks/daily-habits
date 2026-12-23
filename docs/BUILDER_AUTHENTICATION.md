# Authentication choices

**Unattended Aurora jobs require a dedicated project API key.** Use [Stage D](../DAY_SIX_HANDOVER.md) to create the root-only credential. Restrict the project to the necessary Responses access and model. Compare the account’s usage, rate limits and billing before and after one small test. API spend is independent of ChatGPT subscriptions and Aurora's conversational budget. Provider limits, expiry and model access can change.

The runner receives a read-only systemd credential. Only its gateway adds the Bearer header to HTTPS requests. The key never enters the disposable workspace, CLI arguments, tool environment or raw event logs. builder-auth-status checks local availability and shape, without testing provider access. After a 401 or 403 stop starts, check scope, model and project, rotate through sudoedit, revoke the old key in the provider console and recheck. Each new activation reloads the credential. A local file deletion does not revoke a provider key.

**Separate interactive CLI use.** Codex supports ChatGPT sign-in on eligible plans. Headless device login depends on account and workspace policy. Use a browser on a trusted device to follow the link and enter the one-time code from the terminal. Never share the code. Only in a separate ordinary user's private CLI session, outside Aurora and project trees, use

~~~bash
umask 077
export CODEX_HOME="$HOME/.codex-manual"
mkdir -p "$CODEX_HOME"
cd "$HOME"
/opt/aurora-builder/codex login --device-auth
/opt/aurora-builder/codex login status
~~~

If unavailable, use ordinary browser login on a trusted workstation. For a standalone manual API login the pinned CLI also accepts a key via stdin with `codex login --with-api-key`. Never type a key as a command argument. Local login may use a keyring or CODEX_HOME/auth.json. Keep any such files at mode 600 and directories 700. Use `/opt/aurora-builder/codex logout` in the same home, revoke access in the account as appropriate, and repeat login if expired. ChatGPT plan quotas and overages vary. Subscription access is not unlimited. Neither login cache is imported by the unattended service. An unattended ChatGPT path needs independently verified credential isolation.
