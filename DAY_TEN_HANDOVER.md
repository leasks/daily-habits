# QUICK START FOR STEPHEN

Aurora 0.10.0 · schema 14 · [stacked PR #29](https://github.com/leasks/daily-habits/pull/29)

**Recommendation** — review the stack first. Start with local /profile, /fitness, /board preview and /insights. No API key, additional service or mobile configuration is needed for those. Keep the SSH tunnel and existing authentication. No production installation has been performed.

| Release evidence | Value |
|---|---|
| Development branch | feature/aurora-day-ten |
| Main | a6437735378382e5d26573a3920ab10a76a1f3e3, 0.8.1 |
| Reviewed Day 9.1 executable | e5d8a45000fc734b4353037353064bfa31a6636d |
| Selected parent | 77289e5e95e97b24d27bc1f89cbb2172a287f5e7, documentation only after that executable |
| **Installation pin** | **b963784c38557e5498edfa958866a76302860ab6** |
| Managed SHA-256 manifest | **9200de92588cd2784cfcdd8542873873fecd72c76b437668226ffbb3787819ed** |

[PR #28](https://github.com/leasks/daily-habits/pull/28) was open on 26 December 2026. Main was the merge base and lacked the implementation. Merge #28 first after review. For a history-preserving merge retarget #29 to main and rerun checks. For a squash or rebase compare trees, then replay only commits after 77289e5 on a fresh branch from updated main and review the resulting diff. Preserve subsequent changes. Never force push. Re-pin and revalidate any changed executable. Branch merge order is independent of installation order. Managed 0.8.1 and 0.9.1 both support direct upgrade to this pin. SQL and requirements are unchanged. No new table, data copying or rebind. Next migration remains 015.

## 1. Mandatory managed upgrade

For the existing Ubuntu Server Mac mini with PostgreSQL, Telegram, calendar connections, Mailopoly and optional Ledger. Use one private Bash session as the ordinary deployment user after approval. Keep this guide open outside the checkout. Stop at any error, unknown installation marker, drift, unexpected unit state or active assignment. Never source credentials, run setup, deploy afresh, re-register providers or change the optional builder. Keep its supervised chatgpt authentication, false API fallback, false scheduling and existing execution setting.

### Inspect and pin

~~~bash
cd "$HOME/aurora-source"
umask 077
sudo cat /opt/aurora/DEPLOYED
sudo grep -E '^(VERSION|SCHEMA) =' /opt/aurora/app/version.py
sudo test -f /etc/aurora/.managed && sudo test -s /etc/aurora/.database && echo Managed
aurora_sql() { sudo -u postgres psql -X -v ON_ERROR_STOP=1 -h /var/run/postgresql -p 5432 -d aurora -Atc "$1"; }
aurora_sql 'SELECT max(version) FROM aurora_versions'
counts() { aurora_sql 'SELECT (SELECT count(*) FROM activities),(SELECT count(*) FROM knowledge),(SELECT count(*) FROM email_progress),(SELECT count(*) FROM follow_ups),(SELECT count(*) FROM ai_usage)'; }
counts
systemctl is-active aurora.service
systemctl list-timers --all 'aurora*' --no-pager
sudo grep -E '^BUILDER_(AUTH_MODE|ALLOW_API_FALLBACK|SCHEDULED_ENABLED|EXECUTION_ENABLED)=' /etc/aurora/aurora.env
git status --short --branch
git remote get-url origin | grep -Eq '^(https://github.com/|git@github.com:|ssh://git@github.com/)leasks/daily-habits(\.git)?$' && echo 'Expected origin'
~~~

Require managed schema 14, expected origin, clean source checkout and known healthy worker. Review the fetched files before running them. The following works with the exact candidate even after the documentation commit, while that commit is reachable on origin.

~~~bash
candidate=b963784c38557e5498edfa958866a76302860ab6
base=77289e5e95e97b24d27bc1f89cbb2172a287f5e7
test -z "$(git status --porcelain)" &&
git fetch --no-tags origin "$candidate" &&
test "$(git rev-parse FETCH_HEAD)" = "$candidate" &&
git merge-base --is-ancestor "$base" "$candidate" &&
git diff --stat "$base" "$candidate"
git diff "$base" "$candidate" -- app scripts sql tests Makefile .env.example 'requirements*.txt'
~~~

If upgrading directly from 0.8.1 also review the intervening Day 9 changes with git diff a643773 "$base". If the pin is unavailable or a newer installation is present, stop and obtain a newly reviewed pin.

~~~bash
test -z "$(git status --porcelain)" && git switch --detach "$candidate" &&
test "$(git rev-parse HEAD)" = "$candidate" && echo 'Pin verified'
maintenance=$(mktemp -d "$HOME/aurora-maintenance.XXXXXXXX")
echo "$maintenance"
state="$maintenance/units.json"
optional_services() { /usr/bin/python3 -I scripts/maintenance.py "$1" "$state"; }
fingerprints() {
  sudo sha256sum /etc/aurora/aurora.env || return 1
  if sudo test -f /etc/aurora-ledger/ledger.env; then
    sudo sha256sum /etc/aurora-ledger/{ledger.env,ledger.digest} || return 1
  fi
}
fingerprints > "$maintenance/settings.before" && optional_services record
~~~

Save the maintenance path privately. The snapshot lasts 24 hours. Wait for idle one-shot units and require inactive commissioning. Keep existing development venv dependencies. Only if missing, install in the source venv as in [Day 9.1 step 6](DAY_NINE_ONE_HANDOVER.md). Do not alter the installed venv.

~~~bash
.venv/bin/python -m pip check && make lint && scripts/verify_units.sh &&
make check-update TARGET="$candidate" &&
make upgrade-plan TARGET="$candidate" && make health
~~~

Require the exact manifest above, successful offline tests, Dry run complete and healthy installation. Verify original units on Ubuntu with the installed paths and system manager before rotation. If necessary check optional units only when installed.

~~~bash
sudo systemd-analyze --man=no verify systemd/aurora*
if sudo test -f /etc/systemd/system/aurora-ledger.service; then sudo systemd-analyze --man=no verify ledger/aurora*; fi
~~~

### Back up, restore in isolation, then rotate

~~~bash
sudo -u postgres env RETENTION_DAYS=9999 /opt/aurora/scripts/backup.sh &&
latest=$(sudo find /var/backups/aurora -maxdepth 1 -type f -name 'aurora-*.dump' | sort | tail -1) &&
printf 'Check this new trusted archive %s\n' "$latest"
~~~

Check the path against the new archive before trusting it. Keep a protected independent copy. The temporary copy below is also private.

~~~bash
test -n "$latest" && sudo cat "$latest" > "$maintenance/backup.dump" &&
scripts/restore.sh --trust-dump "$maintenance/backup.dump"
~~~

Require PASS and plausible counts. Then pause previously active optional services, leave inactive services alone and let the managed driver handle core timers.

~~~bash
test "$(git rev-parse HEAD)" = "$candidate" &&
test -z "$(git status --porcelain)" &&
optional_services pause &&
make upgrade TARGET="$candidate"
~~~

Review the pin and manifest again. Type TEST at the test prompt and only confirm **b963784c3855** after success. On failure use section 8. Never substitute a moving branch tip.

~~~bash
make version && make health &&
fingerprints > "$maintenance/settings.after" &&
cmp "$maintenance/settings.before" "$maintenance/settings.after"
counts
aurora_sql 'SELECT max(version) FROM aurora_versions'
sudo -u aurora make -s -C /opt/aurora polling-status
~~~

Require verified 0.10.0, schema 14, matching settings, expected counts and normal polling. Restore only previously active Ledger units. Confirm a fresh report, private loopback binding and HTTP 401 before login. Verify SSH access and existing login privately. No builder start or commission is required. If supervised sockets were previously active, keep them paused until separately authorised and follow [Day 9.1 step 14](DAY_NINE_ONE_HANDOVER.md) with pre-maintenance fingerprints.

~~~bash
optional_services ledger
systemctl list-timers --all 'aurora*' --no-pager
sudo ss -ltnp 'sport = :8787'
if systemctl is-active --quiet aurora-ledger.service; then
  sudo stat -c '%U:%G %a %y %n' /run/aurora-ledger/report.json
  curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8787/
fi
~~~

Check calendar and Mailopoly status via existing diagnostics. Do not repeat initial authorisation. Retire the temporary dump securely after recovery checks according to your private backup policy.

## 2. Optional AI context

Preserve settings during upgrade. For balanced use start with /ai local and inspect /ai. Once project access, structured output support, rates and hard limits are verified, consider ADVISER_AI_ENABLED=true with aggregates and /ai smart. Review /why and /aiusage week after a question before enabling any other sharing. Add approved_personal only for the desired role and grant individual statements separately. Keep scheduled synthesis off initially.

Edit only the relevant lines once. For changes to the application environment use this block after maintenance. Never paste a key into chat.

~~~bash
sudoedit /etc/aurora/aurora.env &&
sudo -u aurora make -s -C /opt/aurora email-report >/dev/null &&
sudo systemctl restart aurora.service && make health
~~~

| Exact setting | Purpose | Default | Initial recommendation | Potential cost and privacy | Restart | Optional |
|---|---|---|---|---|---|---|
| ADVISER_CONTEXT_MODE | On-demand context | aggregates | aggregates | approved_personal can add approved wording and tokens | worker | yes |
| BOARD_CONTEXT_MODE | First meeting context | aggregates | aggregates | same, independent of adviser setting | worker | yes |
| ADVISER_AI_ENABLED | Single opinion | false | off then opt in | paid aggregate or approved context | worker | yes |
| BOARD_AI_ENABLED | Single synthesis | false | off | paid on first eligible meeting | worker | yes |
| AI_PROCESSING_MODE | Initial text routing | legacy | preserve, use /ai smart after review | eligible conversation may be external | worker for env | yes |
| WORKDAY_AI_ENABLED | Employment aggregates | false | preserve, prefer off | shares eligible totals only | worker | yes |
| REASONING_MODEL | Opinion model | empty | preserve | inherits conversational role, billed | worker | yes |
| REVIEW_MODEL | Meeting model | empty | preserve | inherits reasoning role, billed | worker | yes |
| INPUT_USD_PER_MILLION | Input rate | unset | verified upper bound | shared pricing, no content | worker | needed for adviser AI |
| OUTPUT_USD_PER_MILLION | Output rate | unset | verified upper bound | shared pricing, no content | worker | needed for adviser AI |
| DAILY_BUDGET | UTC daily USD | 0 | preserve | zero blocks paid calls | worker | positive for paid use |
| MONTHLY_BUDGET | UTC monthly USD | 0 | preserve or tighten | zero means uncapped month | worker | yes |
| CONVERSATION_DAILY_CAP | Conversation USD | 0 | preserve or tighten | zero adds no sub-cap | worker | yes |
| REQUEST_RESERVE | Minimum hold USD | 0.05 | preserve | larger computed reservation can apply | worker | yes |
| BOARD_ENABLED | Replace weekly briefing | false | off | local unless separately authorised | worker | yes |
| BOARD_DAY | Week start | 6 | Sunday | changes meeting boundary | worker | yes |
| BOARD_TIME | Local schedule | 18:00 | preserve | no extra slot | worker | yes |
| BOARD_MAX_PRIORITIES | Visible decisions | 3 | 3 | local | worker | yes |
| SPECIALISTS_DISABLED | Excluded domains | empty | preserve | reduces eligible sources | worker | yes |

Existing Telegram mode overrides the initial mode. /ai local leaves separate voice permissions intact. The two context settings are the only new environment variables. No price estimate is possible without the selected models and actual usage. See [cost controls](docs/AI_COSTS.md) and [routing](docs/AI_ROUTING.md).

## 3. Personal profile and first week in private Telegram

Use your own words, goals and real IDs. The following are examples. No example was seeded in production.

1. Day one — /profile review, /onboard, answer a question, then yes or no. /onboard pause and /onboard resume are optional. Try “I prefer exercising in daylight” if true.
2. Day two — /profile preferences and /profile goals. /remember 17 Replacement wording corrects an entry. /forget 17 needs confirmation. /profile allow 17 fitness permits eligible wording only in authorised modes. /private 17 revokes specialist and general sharing.
3. Day three — /fitness goal run three times a week, confirm only if appropriate. /fitness and “How many runs have I completed this month?” are local.
4. Day four — /timeline then /correct 42 Administration for a wrongly classified log or /correct 42 35 minutes to amend duration. /undo reverses the last eligible change.
5. Day five — /profile depth balanced, “How is my running going?”, “Why?”, “Challenge that”, /why and /aiusage week. /ask What competing priority should I reconsider? uses general chat permissions.
6. Day six — /insights, /assess and the workout-file demo below. Compare illustrative estimates with /experiments before accepting a claim.
7. Day seven — /board preview, then /board if ready to save. “What about the second one?”, “Challenge that”, /board details and /board review. See [synthetic transcript and limitations](docs/DAY_TEN.md).

## 4. Optional insights

No new proactive delivery. /insights month shows diary comparisons only with sufficient samples. /insights dismiss diary, /insights reset diary and /insights feedback manage local preferences. Never interpret missing logs as free time.

## 5. Board configuration

Use the table above only if you want the weekly replacement. The local Chair ranks evidence and preserves up to three decisions. One intention no longer blocks an entire domain. New evidence can change the ranking. Reopen for buttons, preview for updated evidence. /board review 2 pages through older outstanding meetings. Use /board revise 1 followed by your proposal and confirm before accepting. For a fitness proposal try “Make that two runs rather than three, and review it in a fortnight.” Confirm, accept and press Remind only if desired. Start and Complete record progress, never measured recovery. /board feedback explains ranking controls. [Detailed behaviour](docs/BOARD_MEETING.md).

## 6. Fitness import

~~~bash
cd "$HOME/aurora-source"
make fitness-import-demo
.venv/bin/python -m app.workout_import validate examples/workout.json
~~~

Follow the [preview, confirmed import, comparison, correction and removal procedure](docs/WORKOUT_IMPORT.md). Only the private CLI sees these imports. Continue Telegram logging for coaching. No native Apple archive ingestion, background transfer or Strava connection. [Official evidence and unresolved permissions](docs/FITNESS_INTEGRATIONS.md).

## 7. Optional mobile configuration

Keep the SSH tunnel. If later approved use [private Ledger instructions](docs/MOBILE_ACCESS.md) with an exact private origin, device controls, authentication and loopback. No Funnel, workout endpoint or Ledger changes.

## 8. Recovery and rollback

A failed plan stops nothing. After a failed rotation inspect make version, make health and the installed marker before doing anything else. If the driver recovered the known earlier release, verify counts and settings then resume recorded Ledger state. Do not blindly roll back a second time.

For deliberate rollback first select /ai local, turn off enhanced advice, board AI and new scheduling in the environment, restart and check health. Disable incompatible mobile exposure. Wait for old buttons and pending deliveries to expire or drain. Older code cannot enforce newer context or feedback choices. Back up again as in section 1. Use the same 0.10.0 source pin. For a later maintenance window take a fresh optional_services record while healthy. Never replace an active-unit record with paused states.

~~~bash
prior=$(sudo cat /opt/aurora-releases/previous)
if [[ "$prior" =~ ^[0-9]+T[0-9]+Z-previous$ ]]; then
  sudo cat "/opt/aurora-releases/$prior/DEPLOYED"
  sudo cat "/opt/aurora-releases/$prior/ACTIVE"
fi
aurora_sql "SELECT count(*) FROM outbox WHERE sent_at IS NULL AND (expires_at IS NULL OR expires_at>now())"
~~~

Require no pending deliveries and the expected compatible snapshot. Confirm ROLLBACK only at the prompt.

~~~bash
test "$(git rev-parse HEAD)" = "$candidate" &&
optional_services pause && make rollback &&
make version && make health
counts
~~~

Confirm the previous marker and unchanged schema 14 before optional_services ledger. Keep the database intact. If uncertain, leave optional units paused and preserve backups and snapshots. [Recovery guide](docs/ROLLBACK.md).

## Validation and limits

- Baseline 993 passed, 23 skipped without MCP. Both mail suites then passed all 94 with the pinned optional SDK. The remote installation pin passed **1,055 tests**, one Starlette test-client deprecation warning, no skips. Pip check, Ruff, formatting, Bash syntax, ShellCheck, the repository user-mode unit verifier and synthetic demos passed. Original system-mode verification could not create /run/systemd as the cloud user. Check on Ubuntu before installation.
- Disposable PostgreSQL with real archived 0.8.1 and 0.9.1 files, synthetic activity, knowledge and preferences. Both direct rotations, migration replay, backup, isolated restore and rollback to matching managed files passed. System control and privileged host health were mocked. Synthetic settings and auth files stayed unchanged. No production claims.
- Existing arithmetic tests preserve 135 observed professional minutes and 34 illustrative minutes, 225 personal minutes and 56 illustrative minutes. Verified recovery stays separate. No additional automatic spend. Browser checks of unchanged synthetic Today and Board at 375, 390, 768, 1024 and 1440 pixels returned 200 without horizontal overflow. No material Ledger page changes.
- Model behaviour is mocked. Text filters cannot prove truth or detect every sensitive phrase. Context is intentionally bounded, with fixed intents, partial records and one candidate per adviser. No automated conflict resolution, full free-form memory, new provider, monthly strategic review or live mobile testing. No deployment, merge, paid inference or live builder activity.
