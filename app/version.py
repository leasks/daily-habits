from pathlib import Path

VERSION = "0.10.1"
SCHEMA = 15


def version():
    marker = Path(__file__).resolve().parent.parent / "DEPLOYED"
    return (
        "Aurora "
        + VERSION
        + (" · " + marker.read_text().split()[0][:12] if marker.exists() else "")
    )
