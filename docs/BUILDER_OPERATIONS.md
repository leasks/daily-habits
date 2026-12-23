# Operation and review

See the [handover](../DAY_SIX_HANDOVER.md) for installation, smoke test, queue and rollback commands. Run make builder-status from the reviewed checkout. /builder usage reports London month attempts, elapsed seconds and available reported tokens. /builder failed includes expiries and cancellations. /builder stop both pauses admission and cancels scheduled or running jobs. Pausing alone retains scheduled jobs. Disable the timer and socket before any upgrade or restore.

| Result | Next check |
|---|---|
| missing CLI, unsupported CLI, sandbox failed | Verify exact staged package, nested namespaces and service restrictions. Leave disabled on failure |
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
