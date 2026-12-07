"""Copy frontend/dist into src/fleetforge/server/static (docs/10 section 8)."""

from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "frontend" / "dist"
TARGET = ROOT / "src" / "fleetforge" / "server" / "static"


def main() -> None:
    if not (SOURCE / "index.html").is_file():
        raise SystemExit("frontend/dist is missing; run `make frontend` first")
    if TARGET.exists():
        shutil.rmtree(TARGET)
    shutil.copytree(SOURCE, TARGET)
    files = sum(1 for path in TARGET.rglob("*") if path.is_file())
    print(f"copied {files} file(s) from {SOURCE} to {TARGET}")


if __name__ == "__main__":
    main()
