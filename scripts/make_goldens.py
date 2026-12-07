"""Regenerate the golden traces (documented in tests/golden/README.md)."""

from __future__ import annotations

import argparse

from fleetforge.golden import write_goldens


def main() -> None:
    parser = argparse.ArgumentParser(description="Regenerate FleetForge golden traces.")
    parser.add_argument("--force", action="store_true", help="overwrite existing traces")
    args = parser.parse_args()
    written = write_goldens(force=args.force)
    for path in written:
        print(f"wrote {path}")
    print(f"{len(written)} trace(s) written")


if __name__ == "__main__":
    main()
