# Private workout file v1

This optional offline Python command processes completed, owner-supplied summaries. It does not read Apple Health XML, GPX, FIT, Strava, Runna or ZIP archives. Do not send an entire Health archive to the server. Select only authorised original Watch or Health records or your own manual summaries. There is no automatic sync. The [synthetic sample](../examples/workout.json) uses the UK autumn clock change.

Use the source checkout and an ordinary private account. Try this in a disposable private directory before using real data.

~~~bash
cd "$HOME/aurora-source"
umask 077
folder=$(mktemp -d "$HOME/aurora-example.XXXXXXXX")
workouts() { .venv/bin/python -m app.workout_import "$@"; }
sample=examples/workout.json
store="$folder/observations.json"
workouts validate "$sample"
workouts preview "$sample" --store "$store"
workouts import "$sample" --store "$store" --confirm
workouts list --store "$store" --units mi
workouts summary --store "$store"
workouts preview "$sample" --store "$store"
workouts remove --store "$store" --key fc38572840504e4e733bccf4 --confirm
~~~

For real records create a separate directory with mode 0700, assign store to a new file there, set sample to a private workout-only JSON file and repeat validation and preview. Review before confirmation. Preserve the file separately on encrypted storage. Backups of PostgreSQL do not contain it. Removal deletes one stored record. Old exports can reintroduce it. No tombstone, revision history or secure erasure is provided. Output contains private exercise details. Do not redirect it to shared logs.

Each UTF-8 document has exactly version (integer 1) and workouts (array, 1–2000 for import). Maximum 1 MiB including the resulting store. No extra keys or repeated object keys. Each observation has:

| Field | Rule |
|---|---|
| source | apple-health, apple-watch or manual. Owner attestation only |
| identifier | Optional opaque stable ID, 1–80 ASCII letters, digits, underscore or hyphen. Never use a name |
| sport | run, walk, ride, swim, gym or football |
| start and end | ISO date and seconds with T and Z or explicit numeric offset. Completed interval greater than zero and at most 24 hours |
| distance and unit | Both omitted or both provided. Positive distance with m, km or mi. A mile is 1609.344 metres |

Elapsed time includes pauses. Moving time and physiological metrics are unknown. UTC comparisons handle offsets. Original timestamps remain in the file. IDs use the source and identifier or sport and start instant. Replays are idempotent. Any overlap, including across sports, or inconsistent identity stops the entire batch. Split out conflicts and check the original before resubmission. Keep one observation. For a correction with the same identity preview a single replacement using --key with the key from list, then repeat with import and --confirm. A changed identity needs separate removal and import. Close non-overlapping copies can escape detection. Distinct workouts on one day are allowed.

**Optional read-only comparison** needs a configured Aurora account, its own private folder and peer-authenticated PostgreSQL. On the managed server, use an administrator-reviewed transfer of the minimal file to that account. Example with a new private folder and the ordinary user's sample path already set:

~~~bash
private_dir=$(sudo -u aurora mktemp -d /var/tmp/aurora-workouts.XXXXXXXX)
sudo install -o aurora -g aurora -m 600 "$sample" "$private_dir/input.json"
compare_workouts() { sudo -u aurora sh -c 'cd /opt/aurora && exec .venv/bin/python -B -m app.workout_import "$@"' sh "$@" --store "$private_dir/observations.json" --check-manual; }
compare_workouts preview "$private_dir/input.json"
~~~

After reviewing, use the following only for authorised records. Keep a protected copy outside temporary storage.

~~~bash
compare_workouts import "$private_dir/input.json" --confirm
compare_workouts summary
~~~

Preview checks eligible manual exercise over the most recent 56 local days. Timed overlaps and unplaced records on the relevant day prompt review. Summary compares 28 days, withholding potential matches even if manual entries were added later. It never edits timestamps or annotations. Without --check-manual, summary uses UTC and imports only. No file observations enter Telegram, PostgreSQL, Ledger, AI, goals or verified effort. Continue normal logging for those functions.
