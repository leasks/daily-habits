# Move a working Week 1 server to Git releases

Use a private SSH terminal on Ubuntu. Run each block separately and stop on any unexpected failure. Keep the existing worker running during review. Leave /opt/aurora outside Git. Never run setup, deploy, bind, remove-webhook or install_systemd for this transition.

## 1. Inspect the existing installation with sudo

```bash
sudo systemctl status aurora.service --no-pager
sudo systemctl list-timers --all 'aurora*' --no-pager
sudo test -f /etc/aurora/.managed && sudo test -s /etc/aurora/.database && echo 'Markers present'
sudo stat -c '%U:%G %a %n' /etc/aurora/aurora.env
sudo ls -ld /opt/aurora /var/lib/aurora /var/backups/aurora
sudo -u postgres psql -X -h /var/run/postgresql -p 5432 -d aurora -c 'SELECT max(version) FROM aurora_versions' -c "SELECT count(*) AS activities, count(*) FILTER (WHERE source_type='calendar') AS calendar_rows FROM activities"
```

Expect an active worker, your existing timers, both markers, root:aurora 640 and schema 7 for Week 1. Record the counts privately. A missing marker, unknown schema or missing data needs investigation. Never reconstruct a marker by guessing. In step 4 make health compares the stored cluster identifier and database OID to PostgreSQL itself.

## 2. Configure ordinary-user Git access once

Check tools. Use updated Ubuntu 24.04 packages with Python 3.12, PostgreSQL 14+ binaries, FFmpeg and make.
```bash
command -v git ssh make ffmpeg pg_restore
python3 --version
```
If Git or SSH is missing, install only the missing packages with sudo.
```bash
sudo apt-get update
sudo apt-get install git openssh-client
```

Prefer a dedicated repository-scoped read-only deploy key. Skip key creation if provisioned. To create one manually as your login user, first verify neither path exists. Never overwrite an existing key.
```bash
install -d -m 700 "$HOME/.ssh"
test ! -e "$HOME/.ssh/aurora_readonly" && test ! -e "$HOME/.ssh/aurora_readonly.pub" && ssh-keygen -t ed25519 -f "$HOME/.ssh/aurora_readonly" -C aurora-readonly
cat "$HOME/.ssh/aurora_readonly.pub"
```
Add only that public line in GitHub → leasks/daily-habits → Settings → Deploy keys → Add deploy key. Leave write access unchecked. Compare the host fingerprint with [GitHub’s published fingerprints](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints) before accepting. GitHub’s successful no-shell greeting normally exits 1. The decisive access check is ls-remote returning both branches.
```bash
ssh -T -i "$HOME/.ssh/aurora_readonly" -o IdentitiesOnly=yes git@github.com
export GIT_SSH_COMMAND="ssh -i $HOME/.ssh/aurora_readonly -o IdentitiesOnly=yes"
git ls-remote git@github.com:leasks/daily-habits.git refs/heads/feature/aurora-week-one refs/heads/feature/aurora-day-two
git clone --branch feature/aurora-day-two git@github.com:leasks/daily-habits.git "$HOME/aurora-source"
cd "$HOME/aurora-source"
git config core.sshCommand "$GIT_SSH_COMMAND"
unset GIT_SSH_COMMAND
git fetch origin
git status --short --branch
git log --oneline origin/feature/aurora-week-one..HEAD
```
If that directory exists, stop and inspect it first. Never reset it to resolve differences. Keep keys outside the checkout. Root needs no Git credentials.

## 3. Identify any server-only fixes as the ordinary user

Compare only public application paths, never the environment or databases. These commands list differing filenames. A diff exit code of 1 means differences. Exit 2 means the check failed.
```bash
baseline=$(mktemp -d)
git archive b9e875756eb61b0adffb3b4fd0b9614fc58a1da3 app sql scripts systemd Makefile requirements.txt | tar -x -C "$baseline"
for path in app sql scripts systemd Makefile requirements.txt; do
  diff -qr --exclude=__pycache__ "$baseline/$path" "/opt/aurora/$path"
done
git diff --stat b9e8757 HEAD
git diff b9e8757 HEAD -- scripts sql systemd Makefile
```
Week 1 deploy copied shell scripts and Python modules selectively. Review every difference privately. If an important server-only change exists, pause the upgrade, preserve it and have a sanitised patch reviewed and included in the target first. Never copy the whole server tree into Git. Keep configuration in /etc/aurora.

If the match is uncertain, make a separate root-only application snapshot before proceeding. Review the matched file list first. The archive excludes secrets by path. Check for any local hard-coded secrets before copying.
```bash
sudo find /opt/aurora/{app,sql,scripts,systemd} -type f ! -path '*/__pycache__/*'
sudo bash -ec 'umask 077; cd /opt/aurora; dest=$(mktemp /root/aurora-manual.XXXXXXXX.tar); tar -cf "$dest" app/*.py scripts/*.sh sql/*.sql sql/migrations/*.sql systemd/aurora*.service systemd/aurora*.timer Makefile requirements.txt; tar -tf "$dest" >/dev/null; echo "$dest"'
```

## 4. Validate from the reviewed checkout

Run as your ordinary user. Health requests sudo for offline inspection. No shared development or production database is used by the tests.
```bash
cd "$HOME/aurora-source"
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
make version
make health
make test
make conversation-demo
make check-update TARGET=feature/aurora-day-two
pin=$(git rev-parse HEAD)
make upgrade-plan TARGET="$pin"
```
Expect a manual unknown deployed commit on the first run. Compare the proposed full SHA with the reviewed checkout and PR. Read every changed path. The dry run executes candidate tests as your user and cannot check protected state. Verify backups separately with sudo after health passes.
```bash
sudo -u postgres env RETENTION_DAYS=9999 /opt/aurora/scripts/backup.sh
```
Require PASS. The dump is read back and published under /var/backups/aurora. A full restore rehearsal on a separate host provides stronger assurance. See [backup and recovery](BACKUP_AND_RECOVERY.md).

## 5. Deploy the reviewed SHA

In the same ordinary-user shell, away from scheduled jobs, allow a short interruption. Do not close SSH during the upgrade.
```bash
cd "$HOME/aurora-source"
make upgrade TARGET="${pin:?Repeat the reviewed plan first}"
make version
make health
```
Type TEST, then the displayed first twelve SHA characters only if the proposal matches. Sudo is requested internally. Expect version 0.2.0, schema 8, active worker and the prior timers. See [release checks](GIT_DEPLOYMENT.md).

Verify locally with sudo.
```bash
sudo systemctl status aurora.service --no-pager
sudo systemctl list-timers --all 'aurora*' --no-pager
sudo journalctl -u aurora.service -u aurora-calendar-sync.service -n 40 --no-pager
sudo -u postgres psql -X -h /var/run/postgresql -p 5432 -d aurora -c 'SELECT max(version) FROM aurora_versions' -c "SELECT count(*) AS activities, count(*) FILTER (WHERE source_type='calendar') AS calendar_rows FROM activities"
```
Compare with the earlier counts, allowing for new records. Check the next scheduled sync result. In your existing private Telegram chat try /version, /status, /today and /week. No new binding, credential entry or webhook change is required. If anything fails see [rollback](ROLLBACK.md) before retrying.
