# Operation and review

See the [handover](../DAY_SIX_ONE_TWO_HANDOVER.md) for installation, smoke test, queue and rollback commands. Run make builder-status from the reviewed checkout. /builder usage reports London month attempts, elapsed seconds and available reported tokens. /builder failed includes expiries and cancellations. /builder stop both pauses admission and cancels scheduled or running jobs. Pausing alone retains scheduled jobs. Disable the timer and socket before any upgrade or restore.

| Result | Next check |
|---|---|
| missing CLI, unsupported CLI, sandbox failed | Verify exact staged package, native namespaces and service restrictions. Leave disabled on failure |
| missing credentials, unverified login method, unsafe login storage, authentication expired | Stop work. Check ownership, login method and selected mode. Use official logout and reauthentication if needed |
| subscription exhausted, rate limited, provider unavailable | Check plan usage, credits and service health. Wait for recovery, review pending approvals and request a fresh revision |
| source limit, out of scope | Narrow reviewed paths or divide the work. Never bypass the checks |
| authentication failed, permission required, rate limited | Check key, project, model access, approval scope or provider limits before creating a fresh revision |
| expired, base changed, approval withdrawn | Compare the mirror, registry, runtime and schedule. Revise and review again |
| timeout, runner failed, lease expired | Stop services and check cgroups, disk, system journal and provider usage. Work may have been charged |
| invalid result, partial, out of scope, failed tests | Inspect protected artifacts if present. Missing results remain unknown. Reject or request a revision |

Execution creates /var/lib/aurora-builder/results/ID-vREVISION with result.json and changes.patch when collection succeeds. A failure can leave only a patch or nothing. Treat both as untrusted and inspect escaped output. Never source a report or send diffs by bot. Back up or remove reviewed results separately. The application dump excludes this directory.

## Optional publication by the owner

After review and separate explicit publication approval, use an independent private review clone with the same approved base. Transfer only the reviewed patch into a private file. Verify the target and branch with credentials that the builder cannot read. Example for a reviewed local clone and a new branch

~~~bash
read -rp 'Approved full base SHA: ' base
read -rp 'Absolute private patch path: ' patchfile
read -rp 'Unique numeric assignment ID: ' job
[[ "$base" =~ ^[0-9a-f]{40}$ && "$job" =~ ^[0-9]+$ && "$patchfile" = /* ]] &&
test -z "$(git status --porcelain)" &&
git switch -c "feature/commission-$job" "$base" &&
git apply --check "$patchfile" &&
git apply --index "$patchfile" &&
git diff --cached --check &&
git diff --cached --stat
~~~

Inspect the staged contents privately. Have the policy owner separately review sensitive controls. Test in an isolated environment. Only after deciding to publish this exact diff

~~~bash
test "$(git branch --show-current)" = "feature/commission-$job" &&
git commit -m "Reviewed assignment $job" &&
git push origin "HEAD:refs/heads/feature/commission-$job"
~~~

Open a PR manually. Grant no administration or main-branch write rights to the builder. No merge, production change or deployment follows acceptance.

## Launch and diagnosis

Use `make builder-doctor` for prerequisites, CLI flags, registration, local login and offline probes. Before installation a missing CLI is expected. `make builder-version` reports the installed versions. `make builder-check-update` compares the reviewed checkout with the optional runtime. `make builder-status` reads the core configuration and owner queue. `make builder-auth-status` checks only the dedicated ChatGPT identity. `make builder-api-status` is for an explicitly provisioned API credential. `make builder-verify` runs an offline transient unit. Only `make builder-smoke` with explicit confirmation requests a real synthetic turn. The smoke runs outside the job ledger and quotas.

With the socket active and scheduling disabled, approve Run once and use `make builder-run-approved JOB=123` with the actual ID within 15 minutes. Keep SSH open. It checks the same live approval, caps and cancellation state as the timer. An interrupted run may have consumed usage. A later claim closes an expired lease. Inspect /builder, /builder failed and /builder usage. Some login, quota and sandbox failures pause admission. Check remaining approvals before /builder resume. Never retry automatically.

Start aurora-codex.socket before doctor, verify, smoke and subscription runs. Enable it across reboots for overnight work. Stop it and wait for all client instances before maintenance. See [offline diagnosis](../DAY_SIX_ONE_TWO_HANDOVER.md#3-verify-without-a-model-call) for the separate native and validation failure codes. The older gateway still uses the original disconnected CLI environment. Never use it to work around a failed subscription check.

[Incident investigations](DAY_THIRTEEN.md#attention-and-engineering) can create draft INVESTIGATION assignments under matching supervised ChatGPT policy. No change to the execution gate, identity location or operator mirror verification. Keep scheduling and fallback off.
