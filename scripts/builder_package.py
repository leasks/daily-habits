"""Extract just the pinned native binary from the official platform package."""

import base64
import hashlib
import platform
import shutil
import sys
import tarfile
from pathlib import Path

PINS = {
    "x86_64": (
        "x64",
        "J4NDVus5omTCK+onN+a8KFUcXmP2ddc3FB/FPikrGQfIU5eJyMZ/5gu5bvp49+9pbbvx2YwO6VDMqmT+arcyQg==",
    ),
    "aarch64": (
        "arm64",
        "8biBqj5XLrjfB1PKB5/WlZjKUGhQ8koRBVi5CIRwg97ZXlcd039vizJ3gOfr/3z/0sUaI+9Rx8GVEtS+fsQ5sA==",
    ),
}
arch = platform.machine()
tag, pin = PINS[arch]
if sys.argv[1:] == ["url"]:
    print(f"https://registry.npmjs.org/@openai/codex/-/codex-0.180.0-linux-{tag}.tgz")
else:
    with Path(sys.argv[1]).open("rb") as src:
        if (
            base64.b64encode(hashlib.file_digest(src, "sha512").digest()).decode()
            != pin
        ):
            sys.exit("Package digest mismatch")
        src.seek(0)
        with tarfile.open(fileobj=src, mode="r:gz") as archive:
            member = archive.getmember(
                f"package/vendor/{arch}-unknown-linux-musl/bin/codex"
            )
            if not member.isfile():
                sys.exit("Unexpected package")
            dest = Path(sys.argv[2])
            with dest.open("xb") as stream:
                shutil.copyfileobj(archive.extractfile(member), stream)
            dest.chmod(0o755)
