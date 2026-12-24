QUICK START FOR STEPHEN
=======================

For the follow-up TLS and procfs fix see [Day 6.1.2](DAY_SIX_ONE_TWO_HANDOVER.md).

**Aurora 0.6.1.1 · Mac mini upgrade from 0.6.1 · schema 13 unchanged · Codex CLI 0.180.0 unchanged**

This fixes the nested Bubblewrap launch seen on Ubuntu 26.04.1. The saved ChatGPT login stays in place. Leave AppArmor enabled. No API key, new login, sysctl change or capability grant is required. The first four sections make no model requests.

## 1. Check the reviewed release

Run these blocks separately in one private SSH session from your ordinary account. Stop on errors, local edits, unexpected versions or active assignments. Keep the guide open in the PR as the documentation follows the pinned code commit.

~~~bash
cd ~/aurora-source
git status --short --branch
make version
systemctl --version | head -1
git fetch origin refs/heads/feature/aurora-day-six:refs/remotes/origin/feature/aurora-day-six
candidate=ffa30a2b1e84a8c2b8204fe081b628da08c354cb
git merge-base --is-ancestor 8e6f4c09905589fad558918f2882ac5a04065d1d "$candidate" &&
git merge-base --is-ancestor "$candidate" origin/feature/aurora-day-six && echo 'Verified ancestry'
git diff --stat HEAD "$candidate"
git diff HEAD "$candidate" -- app builder scripts
~~~

Expect the installed 8e6f4c0 release, a clean tree and verified ancestry. Require systemd 257 or newer for private PID isolation. Review the diff before running the candidate's tests.

~~~bash
test -z "$(git status --porcelain)" && git switch --detach "$candidate"
test "$(git rev-parse HEAD)" = "$candidate" && make upgrade-plan TARGET="$candidate"
make builder-install-plan
~~~

## 2. Stop optional work and upgrade the core

In private Telegram send **/builder stop** and check /assignments. Keep BUILDER_EXECUTION_ENABLED=false, BUILDER_SCHEDULED_ENABLED=false, BUILDER_AUTH_MODE=chatgpt and BUILDER_ALLOW_API_FALLBACK=false in /etc/aurora/aurora.env. If needed use sudoedit and restart aurora.service. Wait for running work to stop.

~~~bash
sudo systemctl disable --now aurora-commission.timer
sudo systemctl stop aurora-commission.service
sudo systemctl disable --now aurora-engineering.socket
if test -f /etc/systemd/system/aurora-codex.socket; then
  sudo systemctl disable --now aurora-codex.socket
fi
sudo systemctl list-units --state=active 'aurora-engineering@*.service' 'aurora-codex@*.service'
sudo -u postgres env RETENTION_DAYS=9999 /opt/aurora/scripts/backup.sh
~~~

Require zero active instances and a verified [backup](docs/BACKUP_AND_RECOVERY.md). The release driver takes another backup and code snapshot. Review the proposed version and enter TEST and the first twelve SHA characters only when ready.

~~~bash
test "$(git rev-parse HEAD)" = "$candidate" && make upgrade TARGET="$candidate"
make version
make health
make builder-status
~~~

## 3. Upgrade the separate builder

~~~bash
make builder-upgrade
make builder-check-update
make builder-version
sudo systemd-analyze verify /etc/systemd/system/aurora-{codex,engineering}.{socket,@.service}
sudo systemctl start aurora-codex.socket
sudo systemctl is-active aurora-codex.socket
~~~

This installs the root-owned minimal filesystem and private client units. It preserves the existing authentication directory, project registry, mirrors and results. Only the client socket is needed for diagnostics. Do not start the commission timer or engineering socket yet.

## 4. Verify offline

~~~bash
make builder-auth-status
make builder-doctor
make builder-verify
make builder-status
~~~

Expect recognised ChatGPT login, **PASS disconnected validation** and **PASS native child denied private marker, work writes and sockets**. Zero registered projects is fine. The AppArmor user namespace restriction can remain 1. A local login check cannot establish current entitlement or remaining credits.

| Failure | Next check |
|---|---|
| client unavailable | Confirm the socket is active, files match, and the unit started. Check the service journal below. |
| client isolation failed | Check systemd version, root mount points, effective privileges, writable private home and the read-only empty checkout. Inspect local overrides. |
| native namespace denied | Check AppArmor denials at the same timestamp. The native client now runs directly inside systemd. Do not weaken the profile. |
| native isolation failed | The named profile or its marker, write or socket test failed. Keep execution off. |
| validation sandbox failed | Check the independent Bubblewrap environment. This failure precedes the native client test. |

~~~bash
sudo systemctl status aurora-codex.socket --no-pager
sudo systemctl show aurora-codex@check.service -p FragmentPath -p DropInPaths -p RootDirectory -p PrivatePIDs
sudo journalctl -u 'aurora-codex@*.service' --since '10 minutes ago' --no-pager
sudo journalctl -k --since '10 minutes ago' --no-pager | grep -Ei 'apparmor|bwrap|userns|seccomp'
~~~

Do not share auth files, keys or sign-in codes. No automatic retry or alternative billing route is available.

## 5. Optional owner-only subscription acceptance

**The next command requires express consent and can consume shared Codex allowance or purchased credits.** Check account policy, model access, top-ups and billing first. Leave both execution switches off.

~~~bash
read -rp 'Eligible Codex model ID: ' model
read -rp 'Type CONFIRM-SUBSCRIPTION to request a real synthetic turn: ' consent
if test "$consent" = CONFIRM-SUBSCRIPTION; then
  make builder-smoke MODEL="$model" CONFIRM="$consent"
fi
~~~

Require a complete result, just planner.py changed and a passing isolated unittest. Check Codex usage and separate API billing after posting delays. The smoke uses disposable synthetic data outside the assignment ledger. No publishing or deployment. Leave execution disabled on any uncertainty.

Continue with [registration and supervised approval](DAY_SIX_ONE_HANDOVER.md#6-register-the-first-project) from section 6 only. Keep aurora-codex.socket active in addition to the engineering socket. Use /builder resume only after reviewing pending jobs. Recreate old ChatGPT briefs under the new workspace policy. Before enabling overnight starts, verify a supervised result, confirm account terms and enable client activation across reboots with `sudo systemctl enable --now aurora-codex.socket`. Existing assignment limits and explicit one-use approvals remain in force.

## Stop and roll back

Send /builder stop and wait for cancellations. Disable the execution and scheduling flags. Stop both sockets as in section 2. Verify no active instances, the previous managed snapshot, compatible requirements and trusted backup before running `make rollback` and `make health` from the 0.6.1.1 checkout. This restores core code only. Keep the optional runtime stopped if mismatched. The previous 0.6.1 subscription path has the known nested sandbox failure. Do not enable it on this host. No logout or database rollback is required.

## Evidence and limits

The Mac mini accepted standalone Codex and rejected Codex inside Bubblewrap with unpriv_bwrap capability denials. The new private client has a separate systemd root, no project mount and a standalone named Codex sandbox. The runner still checks authorisation before sending reviewed source. Generated code runs only in the separate disconnected validation jail. See [security](docs/BUILDER_SECURITY.md).

Development verified the pinned standalone profile with synthetic paths and the minimal root in a disposable mount namespace. Mocked turns used a real local Unix socket. The development container has no running systemd manager. Ubuntu service activation, the Mac mini's AppArmor outcome, live authentication refresh, model access and billing still require operator verification.

The clean 0.6.1 baseline passed 624 tests. The remote upgrade plan for ffa30a2 passed 629 tests and dependency checks. Lint, user-mode unit verification and ten offline demos and previews passed. These checks made no live model requests.
