> Week 1 reference and fresh installation only. For an existing server start with [Day 2](../DAY_TWO_HANDOVER.md).

For an existing installation use [0.15.2 upgrade and recovery](../DAY_FIFTEEN_TWO_HANDOVER.md). Run `make test-storage` from the new source checkout as the ordinary deployment user. Put large tests on a [private filesystem path](TEST_WORKSPACE.md) with adequate free space and inodes. Leave the operating system temporary directory and service environments unchanged.

# Native Ubuntu Server

Use an ordinary SSH administrator account and a reviewed local checkout. Target Ubuntu 24.04 LTS or newer with Python 3.11+, native systemd and a PostgreSQL 14+ cluster on port 5432. Check the actual release and architecture before proceeding. Unsupported Python or wheel availability on old hardware may require a newer supported Ubuntu release. Never install Python dependencies globally.

```bash
scripts/doctor.sh
scripts/setup_ubuntu.sh --dry-run
scripts/deploy.sh --dry-run
sudo scripts/setup_ubuntu.sh
pg_lsclusters
sudo scripts/deploy.sh
```

Setup installs missing prerequisites via apt, creates the unprivileged account, root-managed code directory, 0700 state and postgres-owned backup directories, and a 0640 root:aurora config template. No SSH, firewall, router, apt upgrade or public listener changes. Existing installations need local peer auth, postgres admin access and an online cluster on the standard socket. Inspect existing listeners and PostgreSQL listen_addresses yourself. Do not expose PostgreSQL. Resolve conflicts manually before rerunning. Setup will not appropriate an existing account, directory, DB role or database. If provisioning fails halfway, inspect created resources rather than deleting or reusing them blindly.

Deploy copies only application modules, SQL, scripts, units, Makefile and requirements into /opt/aurora and installs a local venv. It records cluster and database identity under /etc/aurora and applies transactional additive migrations. Use a clean reviewed source tree. Apply a reviewed data transfer at this point, **before binding**, only when recovering into a fresh empty database. See [Render migration](RENDER_MIGRATION.md).

```bash
sudoedit /etc/aurora/aurora.env
sudo scripts/bind.sh
sudo make doctor
```

Use simple KEY=value pairs without shell expansion. Set the numeric private Telegram user ID and token. Keep polling and leave AI budget zero initially. Binding validates an existing registration and refuses a different owner. Do not edit the singleton manually. Continue with [Telegram](TELEGRAM_SETUP.md) and [services](SYSTEMD.md). The application deliberately ignores cloud DATABASE_URL and TEST_MODE.
