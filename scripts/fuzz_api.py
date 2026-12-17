"""Optional API fuzzing with Schemathesis (not part of the pytest suite).

Runs ``schemathesis run`` against a temporary FleetForge server, or against a server URL
you pass with ``--base-url``. If Schemathesis is not installed it prints a skip message
and exits 0.

Schemathesis reports ST202 for schema-valid values that our semantic checks reject
(unknown preset names, invalid episode ids, bad sort values) and ST205 for the SPA
static mount's 405 Allow header on OPTIONS requests. Both are expected.

    uv run --with schemathesis python scripts/fuzz_api.py --max-examples 20
"""

from __future__ import annotations

import argparse
import importlib.util
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_for_port(port: int, timeout: float = 15.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                return
        except OSError:
            time.sleep(0.1)
    raise RuntimeError(f"server did not start on {port}")


def _start_server(runs_dir: Path, port: int) -> Any:
    import uvicorn

    from fleetforge.server.app import create_app

    config = uvicorn.Config(create_app(runs_dir), host="127.0.0.1", port=port, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    _wait_for_port(port)
    return server


def main() -> int:
    parser = argparse.ArgumentParser(description="Fuzz the FleetForge HTTP API with Schemathesis")
    parser.add_argument("--base-url", default="", help="existing server URL; default starts one")
    parser.add_argument("--max-examples", type=int, default=20, help="examples per operation")
    args = parser.parse_args()

    executable = shutil.which("schemathesis")
    if executable is None and importlib.util.find_spec("schemathesis") is None:
        print(
            "SKIP: schemathesis is not installed. "
            "Run: uv run --with schemathesis python scripts/fuzz_api.py"
        )
        return 0
    if executable is None:
        print("SKIP: the schemathesis package is installed without its command line tool.")
        return 0

    base = args.base_url.rstrip("/")
    server = None
    temporary: Path | None = None
    if not base:
        port = _free_port()
        temporary = Path(tempfile.mkdtemp(prefix="ff-fuzz-"))
        runs = temporary / "runs"
        runs.mkdir()
        server = _start_server(runs, port)
        base = f"http://127.0.0.1:{port}"
    try:
        command = [
            executable,
            "run",
            f"{base}/openapi.json",
            "--url",
            base,
            "--checks",
            "all",
            "--max-examples",
            str(max(1, args.max_examples)),
            "--workers",
            "1",
        ]
        print("running:", " ".join(command))
        return int(subprocess.call(command))
    finally:
        if server is not None:
            server.should_exit = True
            time.sleep(0.5)


if __name__ == "__main__":
    sys.exit(main())
