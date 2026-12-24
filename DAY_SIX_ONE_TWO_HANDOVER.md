QUICK START FOR STEPHEN
=======================

**0.6.1.2 for the Mac mini running 0.6.1.1** · Codex 0.180.0 · schema 13

The previous client failed the TLS bundle check. Both services saw the same login directory. The separate validation service was denied a new procfs mount. Neither failure establishes a problem with the subscription. No need to log out, change AppArmor or grant capabilities.

## 1. Check the host and release

Keep the timer and execution disabled. Use your ordinary SSH account. Run each block separately in the same Bash session. Stop on errors or unexpected changes. Keep this guide open in the PR while using the pinned code commit.

~~~bash
cd ~/aurora-source
git status --short --branch
make version
systemctl --version | head -1
namei -l /etc/ssl/certs/ca-certificates.crt
sudo -u aurora-builder /usr/bin/python3 -I -c 'import ssl; ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); ctx.load_verify_locations(cafile="/etc/ssl/certs/ca-certificates.crt"); assert ctx.get_ca_certs(); print("PASS host TLS roots")'
~~~

Require a clean tree, the expected prior release, systemd 257+ and **PASS host TLS roots**. If the host bundle fails, stop here. Check `dpkg-query -W ca-certificates` and the path above. Repair the distribution trust store according to your server policy before upgrading. Never disable TLS verification or copy a private key.

~~~bash
git fetch origin refs/heads/feature/aurora-day-six:refs/remotes/origin/feature/aurora-day-six
candidate=8316403f05f0e3ebcda010e29165ab53a32a6de3
git merge-base --is-ancestor ffa30a2 "$candidate" &&
git merge-base --is-ancestor "$candidate" origin/feature/aurora-day-six && echo 'Verified ancestry'
git diff HEAD "$candidate" -- app builder scripts tests
~~~

After review, require verified ancestry. Run the candidate's isolated tests.

~~~bash
test -z "$(git status --porcelain)" && git switch --detach "$candidate"
test "$(git rev-parse HEAD)" = "$candidate" && make upgrade-plan TARGET="$candidate"
~~~

## 2. Stop optional work and upgrade both installations

Send /builder stop in private Telegram. Check /assignments and wait for cancellations. Keep BUILDER_EXECUTION_ENABLED=false, BUILDER_SCHEDULED_ENABLED=false, BUILDER_AUTH_MODE=chatgpt and BUILDER_ALLOW_API_FALLBACK=false. Leave the existing login in place.

~~~bash
sudo systemctl disable --now aurora-commission.timer
sudo systemctl stop aurora-commission.service
sudo systemctl disable --now aurora-engineering.socket aurora-codex.socket
sudo systemctl list-units --state=active 'aurora-engineering@*.service' 'aurora-codex@*.service'
sudo -u postgres env RETENTION_DAYS=9999 /opt/aurora/scripts/backup.sh
~~~

Require no active instances and a verified [backup](docs/BACKUP_AND_RECOVERY.md). The driver asks for TEST and the first twelve candidate characters. Confirm only after reviewing the plan.

~~~bash
test "$(git rev-parse HEAD)" = "$candidate" && make upgrade TARGET="$candidate"
make version
make health
make builder-upgrade
make builder-check-update
make builder-version
sudo systemd-analyze verify /etc/systemd/system/aurora-{codex,engineering}.{socket,@.service}
~~~

The core and optional runtime have separate installers. The builder installer preserves the private login, project registry, mirrors and results. The client and runner protocol changed, so keep them on the same release.

## 3. Verify without a model call

~~~bash
sudo systemctl start aurora-codex.socket
make builder-auth-status
make builder-doctor
make builder-verify
make builder-status
~~~

Require recognised local ChatGPT login, matching versions, disabled execution and these two lines from **both** doctor and verify.

~~~text
PASS disconnected validation. No API env or gateway mounts.
PASS native child denied private marker, work writes and sockets
~~~

Doctor runs the validation probe as the dedicated account. Verify repeats it inside the restricted systemd service environment. Both contact the same private client socket. The subscription service checks a real CA bundle locally. These probes do not attempt a TLS handshake, test remaining allowance or request a model turn.

| Failure | Next check |
|---|---|
| missing TLS roots, invalid TLS roots | Check the host first, then the new single-file mount and installed unit overrides. The previous directory-based diagnostic script is obsolete. |
| client unavailable | Check the socket and journal. A missing mount source can prevent service startup before Python runs. |
| native proc mount denied, native namespace denied | Codex's own sandbox could not start. Preserve the restrictions and capture the exact error and matching kernel events. |
| validation sandbox failed | Check installed module versions and the disconnected Bubblewrap jail. Validation should have an empty /proc. |
| login mount mismatch, read-only login mount | Check the dedicated identity mount and permissions. Never print the login file. |

~~~bash
sudo systemctl show aurora-codex@check.service -p BindReadOnlyPaths -p DropInPaths
sudo journalctl -u 'aurora-codex@*.service' --since '10 minutes ago' --no-pager
sudo journalctl -k --since '10 minutes ago' --no-pager | grep -Ei 'apparmor|bwrap|userns|seccomp'
~~~

If checks pass, the next optional step is the [owner-confirmed synthetic turn](DAY_SIX_ONE_ONE_HANDOVER.md#5-optional-owner-only-subscription-acceptance). That separate step can consume subscription credits. Keep scheduling disabled until you verify billing and a supervised run. The same [shutdown and code rollback](DAY_SIX_ONE_ONE_HANDOVER.md#stop-and-roll-back) controls apply from this checkout. Restoring previous core code retains schema 13. Leave the optional builder stopped if versions differ or the earlier failures return.

## Why these changes are separate

The client receives the host's CA file as read-only /ca-bundle.crt and uses a fixed SSL_CERT_FILE. It checks for parsed CA certificates. The original diagnostic did not establish why the file was missing inside the directory mount. The validation jail now supplies an empty /proc and retains network and process isolation. Tools requiring procfs may fail. Do not bind host /proc into validation.

An offline experiment found that the pinned CLI requires /proc/self/exe even for login status. With the directory lock held, the runner now requests a status check inside the private systemd client before final approval and source transfer. That client checks the method again immediately before exec. The interactive login wrappers retain their own isolated procfs. The legacy paid API route remains separate and may encounter host-specific mount restrictions.

## Development verification

The full suite and the Git upgrade dry run at 8316403 each passed 633 tests. Lint, unit-file checks, the previous-release manifest rehearsal and ten demos and previews passed. The pinned native probe passed in a disposable minimal root with a read-only CA file. A real socket exchange rejected a synthetic empty login before source transfer. Python syntax and unittest checks passed with empty procfs. This environment could not run the Ubuntu systemd manager or check live account access. No model call or change to the Mac mini occurred.
