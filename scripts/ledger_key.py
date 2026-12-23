"""Generate a high-entropy key once on a private terminal. Keep only the digest."""

import hashlib
import os
import secrets
import sys
import tempfile
from pathlib import Path


def generate(directory):
    key = secrets.token_urlsafe(32)
    with tempfile.NamedTemporaryFile(dir=directory, delete=False) as f:
        f.write(hashlib.sha256(key.encode()).hexdigest().encode())
        f.flush()
        Path(f.name).replace(directory / "ledger.digest")
    return key


if __name__ == "__main__":
    directory = Path("/etc/aurora-ledger")
    if (
        os.geteuid()
        or not sys.stdout.isatty()
        or not (directory / ".managed").is_file()
    ):
        raise SystemExit("Use a private administrator terminal after installing Ledger")
    print("Save this once in your password manager. Restart Ledger after rotation.")
    print(generate(directory))
