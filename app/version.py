from pathlib import Path

VERSION = "0.10.2"
SCHEMA = 16


def version():
    marker = Path(__file__).resolve().parent.parent / "DEPLOYED"
    return (
        "Aurora "
        + VERSION
        + (" · " + marker.read_text().split()[0][:12] if marker.exists() else "")
    )
