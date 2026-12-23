# Project selection

[Stage E](../DAY_SIX_HANDOVER.md) demonstrates registration on a synthetic project. No repository is enabled on installation. /projects remains personal. /builder projects lists permitted engineering projects.

The operator maintains a JSON array at /etc/aurora-builder/projects.json and a corresponding root-owned /opt/aurora-builder/sources/KEY.git bare mirror. Only the administrator writes either. Each entry needs all of the following.

| Field | Policy |
|---|---|
| key, name, aliases | Short lower-case key, friendly name and distinct alternative keys. No conflicting keys |
| repo, branch, base | Owner/name label, simple branch and exact 40-character lowercase Git commit |
| types | Explicit allowed assignment types from [assignments](ENGINEERING_ASSIGNMENTS.md) |
| files, write | Up to 32 relative plain source paths. Write is a subset. A missing writable file may be added |
| profile | inspect or unittest. The latter uses Python standard library discovery and requires a nonzero test count |
| minutes, model, enabled | 1–60, explicitly available model ID and JSON boolean |

The approved origin at runtime is the local mirror. There is no automatic fetch. For a real project verify the canonical repository on a trusted workstation, use a repository-scoped reader as an ordinary user, and clone a single branch with no submodules or credentials in the URL. Inspect the commit, allowlisted contents and Git configuration privately. Remove stored credentials and remotes before installing a bare copy. Avoid a partial clone or an alternates file. The repo label itself cannot verify provenance. Give aurora-builder read and traversal access only. Keep metadata free of secrets. The registry must be readable by both accounts.

A moved local branch blocks execution. Upstream drift is unknown until the operator refreshes the mirror. Pause, stop the units, review and replace the mirror and base together, then revise and approve again. To remove access cancel outstanding jobs, disable or remove the entry, and quarantine the mirror as administrator. An invalid registry fails closed. A project named Aurora receives exactly the same isolation. Use the source mirror, never /opt/aurora or the running checkout.
