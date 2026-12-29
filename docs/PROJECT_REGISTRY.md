# Project selection

[Day 6.1](../DAY_SIX_ONE_HANDOVER.md) demonstrates registration on a synthetic project. No repository is enabled on installation. /projects remains personal. /builder projects lists permitted engineering projects.

The operator maintains a JSON array at /etc/aurora-builder/projects.json and a corresponding root-owned /opt/aurora-builder/sources/KEY.git bare mirror. Only the administrator writes either. Each entry needs all of the following.

| Field | Policy |
|---|---|
| key, name, aliases | Short lower-case key, friendly name and distinct alternative keys. No conflicting keys |
| repo, branch, base | Owner/name label, simple branch and exact 40-character lowercase Git commit |
| types | Explicit allowed assignment types from [assignments](ENGINEERING_ASSIGNMENTS.md) |
| files, write | Up to 256 unique reviewed relative source paths. Write is a subset of at most 32. A missing writable file may be added |
| profile | One fixed validation profile below. No command strings |
| minutes, model, enabled | 1–60, explicitly available model ID and JSON boolean |

The approved origin at runtime is the local mirror. There is no automatic fetch. For a real project verify the canonical repository on a trusted workstation, use a repository-scoped reader as an ordinary user, and clone a single branch with no submodules or credentials in the URL. Inspect the commit, allowlisted contents and Git configuration privately. Remove stored credentials and remotes before installing a bare copy. Avoid a partial clone or an alternates file. The repo label itself cannot verify provenance. Give aurora-builder read and traversal access only. Keep metadata free of secrets. The registry must be readable by both accounts.

A moved local branch blocks execution. Upstream drift is unknown until the operator refreshes the mirror. Pause, stop the units, review and replace the mirror and base together, then revise and approve again. To remove access cancel outstanding jobs, disable or remove the entry, and quarantine the mirror as administrator. An invalid registry fails closed. A project named Aurora receives exactly the same isolation. Use the source mirror, never /opt/aurora or the running checkout.

## Reviewed inventory

List individual UTF-8 files, never directories, globs or symlinks. A suffix alone grants nothing. Supported suffixes are .py, .js, .jsx, .ts, .tsx, .css, .html, .sql, .md, .json, .toml, .yaml, .yml, .txt, .go, .rs and .sh. Paths use simple alphanumeric, underscore, hyphen and dot components with no leading dot or hyphen. Framework directories using brackets or parentheses need a separate policy review. Limit each file to 256,000 bytes and the total ChatGPT source to 256,000 bytes. Use smaller slices for model context. Example for a React review

~~~json
{"files":["src/App.tsx","src/Team.jsx","src/team.ts","src/team.css","tsconfig.json"],"write":["src/App.tsx"],"profile":"inspect"}
~~~

Merge those fields into a complete project definition. Review all content at the approved SHA, including lockfile URLs, YAML, SQL and configuration. Exclude environment material, keys, tokens, identity caches, local and production secrets, personal records, dumps, dependency trees, bundles and generated artifacts. Path denials and content scans catch common hazards only. No automatic classification can certify a file safe. A restricted component may invalidate the complete registry.

## Disconnected checks

| Profile | Fixed validation |
|---|---|
| inspect | No execution. Use for read-only investigation or where dependencies are unavailable |
| python_static | Parse at least one Python source with the standard AST parser |
| unittest | System Python discovery with at least one recorded test |
| pytest | System Python pytest, automatic third-party plugin loading and cache provider disabled |
| node_test | /usr/bin/node --test with a positive pass count |
| typescript | /usr/bin/tsc --noEmit --incremental false --pretty false --project tsconfig.json |

Select inspect for investigation without tests. Other profiles run after complete results even for read-only investigations. Only the named executable and its fixed arguments are selected. Tests and configuration remain untrusted. Missing tools, missing dependencies, attempted writes or configuration conflicts may fail validation. No npm scripts, dependency installation or lifecycle hooks are part of the validation profiles.

Use only already-reviewed system tooling. For React builds, Next.js, ESLint, Vitest or dependency-heavy projects, prepare dependencies in a separate disposable build environment from a reviewed lockfile with lifecycle scripts disabled. Review build steps and run offline without secrets on that isolated host. These build profiles and mounting dependency caches are future work. Do not install project packages on the Mac mini or import an operator venv.

## Portfolio distinction

The [personal project register](DAY_THIRTEEN.md) uses PostgreSQL. Its repository field cannot enable a mirror, add a file, change a validation profile or approve a job. An investigation draft must separately match the administrator's enabled registry. A matching label alone does not verify the remote repository.
