# Builder sign-in

Read the [evidence](BUILDER_AUTH_REVIEW.md) and [Ubuntu instructions](../DAY_SIX_ONE_ONE_HANDOVER.md). An existing installation with no authentication setting remains able to draft work. Execution requires an explicit choice. Both core execution switches and the independent scheduler switch default false. Setting BUILDER_ALLOW_API_FALLBACK=true fails configuration validation.

## ChatGPT on the Mac mini

Use a private SSH terminal without recording, screen sharing or shell tracing. After installing the separate runner, select BUILDER_AUTH_MODE=chatgpt and BUILDER_ALLOW_API_FALLBACK=false in /etc/aurora/aurora.env. Keep execution disabled during setup. No API file or systemd credential override is needed. Stop the timer and socket and remove any previous API override from the unit search path before switching. Restart the worker after editing config.

~~~bash
make builder-login
make builder-auth-status
sudo systemctl start aurora-codex.socket
make builder-verify
make builder-status
~~~

The login, status and logout wrappers use aurora-builder, a clean environment and the pinned CLI inside Bubblewrap. The command is codex login --device-auth with the release's file-store override. Follow the official link in a trusted browser, enter the one-time code privately and check the account and workspace. Device login may need enabling by the owner or administrator. If unavailable, leave the builder disabled. Never copy a browser session, a login file, a key, a code or status output into Telegram, a ticket or the repository.

The CLI alone reads and refreshes its protected file under /var/lib/aurora-builder/codex-home, mounted as /identity. Aurora checks ownership and permissions, excludes user config and serialises use with a directory lock. A pre-existing login file blocks a new device login. Status calls codex login status offline. Success only establishes the locally recognised method. A real successful turn establishes service availability at that time. Check usage and billing separately.

For expiry or suspected compromise send /builder stop, stop services, run make builder-logout (codex logout), verify make builder-auth-status reports missing credentials and revoke sessions through account security as needed. For reauthentication repeat login and verification. Review existing scheduled work and approve a new revision. Never rely solely on deleting a file.

## Opting into separate API charges

Only if choosing paid API usage, stop and revoke existing work first. Provision a restricted project with appropriate model access, spend monitoring and minimal Responses permissions. Keep its key outside all environment files. Preserve any existing root-only key. Inspect existing overrides before adding this dedicated file.

~~~bash
sudo test -e /etc/aurora-builder/api-key || sudo install -o root -g root -m600 /dev/null /etc/aurora-builder/api-key
sudoedit /etc/aurora-builder/api-key
sudo stat -c '%U:%G %a' /etc/aurora-builder/api-key
sudo install -d -m755 /etc/systemd/system/aurora-engineering@.service.d
sudoedit /etc/systemd/system/aurora-engineering@.service.d/api.conf
~~~

The key file contains just the key, root:root 600. In api.conf put

~~~ini
[Service]
LoadCredential=builder-key:/etc/aurora-builder/api-key
~~~

~~~bash
sudo systemctl daemon-reload
make builder-api-status
sudoedit /etc/aurora/aurora.env
sudo systemctl restart aurora.service
make builder-status
~~~

Set BUILDER_AUTH_MODE=api_key and keep automatic fallback false. Local shape checks cannot verify billing or access. Each paid activation reads a new systemd credential. Only the gateway attaches it to requests. The API jail has a fresh home. Revoke old keys with the provider when rotating. To return to ChatGPT, stop work, move api.conf outside the drop-in directory, reload systemd, edit the mode, restart and verify again. A loaded credentials directory blocks ChatGPT dispatch. Review and reapprove under the new mode.
