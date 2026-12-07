"""Native core build entry point (docs/15 section 11).

The C++20 engine is not part of Release 0.1 as shipped here: the host has clang++ and
CMake but no ninja, make or C compiler driver, so no native gate can be built or run.
This script reports that plainly and leaves the Python core as the product, exactly as
the step 16 fallback in docs/11 requires. It never fakes a native build.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "native"


def toolchain() -> dict[str, str | None]:
    return {
        "clang++": shutil.which("clang++"),
        "g++": shutil.which("g++"),
        "cc": shutil.which("cc") or shutil.which("gcc"),
        "cmake": shutil.which("cmake"),
        "ninja": shutil.which("ninja"),
        "make": shutil.which("make"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the FleetForge native core.")
    parser.add_argument("--test", action="store_true", help="run the native test suite")
    parser.add_argument("--sanitize", action="store_true", help="build with sanitizers")
    _args = parser.parse_args()

    found = toolchain()
    print("native toolchain:")
    for name, path in found.items():
        print(f"  {name:<8} {path or 'missing'}")
    print(f"  sources  {'present' if (NATIVE / 'CMakeLists.txt').is_file() else 'absent'}")

    missing = [name for name in ("cmake", "ninja") if not found[name]]
    if missing or not (NATIVE / "CMakeLists.txt").is_file():
        print(
            "\nNative core not built: the C++20 sources and a complete build toolchain are\n"
            "not available on this host. Release 0.1 ships the Python reference core; the\n"
            "backend stays 'py' and every simulator test runs against it. See\n"
            "work/reports/step-16-21-native.md and work/DECISIONS.md (D-011)."
        )
        return 0

    configure = ["cmake", "-S", str(NATIVE), "-B", str(NATIVE / "build"), "-G", "Ninja"]
    build = ["cmake", "--build", str(NATIVE / "build")]
    for command in (configure, build):
        print("+", " ".join(command))
        result = subprocess.run(command, check=False)
        if result.returncode != 0:
            return result.returncode
    return 0


if __name__ == "__main__":
    sys.exit(main())
