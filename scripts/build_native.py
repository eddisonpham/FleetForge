"""Native build entry point (docs/15 section 11).

On Windows the MSVC environment lives in `vcvars64.bat`, and `cl.exe` is not on the
default PATH. This script finds that file, runs CMake and Ninja inside one shell that
has the environment loaded, and reports plainly when a tool is missing. It never
fakes a build: a missing tool is an error, not a silent success.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "native"
BUILD = NATIVE / "build"
VSWHERE = Path("C:/Program Files (x86)/Microsoft Visual Studio/Installer/vswhere.exe")


def _venv_ninja() -> Path | None:
    candidate = ROOT / ".venv" / "Scripts" / "ninja.exe"
    return candidate if candidate.is_file() else None


def _vcvars() -> Path | None:
    """Path to vcv64.bat for the newest Visual Studio with the C++ tools."""
    if not VSWHERE.is_file():
        return None
    query = [
        str(VSWHERE),
        "-latest",
        "-products",
        "*",
        "-requires",
        "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
        "-property",
        "installationPath",
    ]
    result = subprocess.run(query, capture_output=True, text=True, check=False)
    for line in result.stdout.splitlines():
        folder = Path(line.strip())
        candidate = folder / "VC" / "Auxiliary" / "Build" / "vcvars64.bat"
        if candidate.is_file():
            return candidate
    return None


def configure_command(sanitize: bool, with_module: bool) -> list[str]:
    command = [
        "cmake",
        "-S",
        str(NATIVE),
        "-B",
        str(BUILD),
        "-G",
        "Ninja",
        f"-DCMAKE_BUILD_TYPE={'Debug' if sanitize else 'Release'}",
        f"-DFLEETFORGE_SANITIZE={'ON' if sanitize else 'OFF'}",
        f"-DFLEETFORGE_NATIVE={'ON' if with_module else 'OFF'}",
        f"-DPython_EXECUTABLE={sys.executable}",
    ]
    ninja = _venv_ninja()
    if ninja is not None:
        command.append(f"-DCMAKE_MAKE_PROGRAM={ninja}")
    return command


def run_commands(commands: list[list[str]]) -> int:
    """Run the commands, loading the MSVC environment first on Windows."""
    if os.name == "nt":
        vcvars = _vcvars()
        if vcvars is None:
            print("native build: no MSVC C++ toolchain found (vcvars64.bat)")
            return 1
        script = BUILD / "build_native.cmd"
        BUILD.mkdir(parents=True, exist_ok=True)
        lines = [f'call "{vcvars}" || exit /b 1']
        for command in commands:
            lines.append(subprocess.list2cmdline(command) + " || exit /b 1")
        script.write_text("\r\n".join(lines) + "\r\n", encoding="ascii")
        return subprocess.run(["cmd", "/c", str(script)], check=False).returncode
    for command in commands:
        print("+", " ".join(command))
        code = subprocess.run(command, check=False).returncode
        if code != 0:
            return code
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the FleetForge native core.")
    parser.add_argument("--test", action="store_true", help="run the native test suite")
    parser.add_argument("--sanitize", action="store_true", help="build with sanitizers")
    parser.add_argument("--no-module", action="store_true", help="build the C ABI and tests only")
    args = parser.parse_args()

    print(f"native sources: {NATIVE}")
    print(f"build folder:   {BUILD}")
    print(f"python:         {sys.executable}")
    if not (NATIVE / "CMakeLists.txt").is_file():
        print("native build: native/CMakeLists.txt is missing")
        return 1

    commands = [configure_command(args.sanitize, not args.no_module)]
    commands.append(["cmake", "--build", str(BUILD), "--target", "fleetforge_core"])
    targets = ["ff_tests", "ff_c_smoke"] + ([] if args.no_module else ["_native"])
    commands.append(["cmake", "--build", str(BUILD), "--target", *targets])
    if args.test:
        commands.append(["ctest", "--test-dir", str(BUILD), "--output-on-failure"])

    code = run_commands(commands)
    if code != 0:
        print(f"native build failed with exit code {code}")
        return code
    print("native build: ok")
    if not args.test:
        print("run the native tests with: uv run python scripts/build_native.py --test")
    return 0


if __name__ == "__main__":
    sys.exit(main())
