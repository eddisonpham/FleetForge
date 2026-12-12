"""Shared black-box tools for the FleetForge swarm.

The agents only touch the product the way a user does: the ``fleetforge``
console command, the HTTP and WebSocket server, the built viewer in a real
browser, and the documented Python API. No simulator internals are imported.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import traceback
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterator

import httpx

ROOT = Path(__file__).resolve().parents[2]
SWARM = Path(__file__).resolve().parent
PASS, FAIL, SKIP = "pass", "fail", "skip"


class SwarmSkip(Exception):
    """The case cannot run in this environment (missing browser, and so on)."""


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def ff(argv: list[str]) -> list[str]:
    """Command line that runs the installed console script, like a user would."""
    found = shutil.which("fleetforge")
    if found:
        return [found, *argv]
    for candidate in (
        ROOT / ".venv" / "Scripts" / "fleetforge.exe",
        ROOT / ".venv" / "bin" / "fleetforge",
    ):
        if candidate.is_file():
            return [str(candidate), *argv]
    return [sys.executable, "-m", "fleetforge.cli", *argv]


def run_cli(
    argv: list[str],
    cwd: Path | None = None,
    timeout: float = 300.0,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    merged = os.environ.copy()
    if env:
        merged.update(env)
    return subprocess.run(
        ff(argv),
        cwd=str(cwd or ROOT),
        env=merged,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )


def wait_health(base: str, timeout: float = 60.0) -> dict[str, Any]:
    deadline = time.time() + timeout
    last = "no attempt"
    while time.time() < deadline:
        try:
            response = httpx.get(f"{base}/api/health", timeout=2.0)
            if response.status_code == 200:
                return dict(response.json())
            last = f"status {response.status_code}"
        except Exception as exc:  # noqa: BLE001 - the server is still starting
            last = str(exc)
        time.sleep(0.2)
    raise RuntimeError(f"server never became healthy on {base}: {last}")


@contextmanager
def server(runs_dir: Path, log_dir: Path | None = None) -> Iterator[str]:
    """Boot the real server through the CLI and yield its base URL."""
    runs_dir.mkdir(parents=True, exist_ok=True)
    port = free_port()
    log_path = (log_dir or runs_dir.parent) / f"server-{port}.log"
    log = log_path.open("w", encoding="utf-8")
    proc = subprocess.Popen(
        ff(["serve", "--port", str(port), "--runs-dir", str(runs_dir)]),
        cwd=str(ROOT),
        stdout=log,
        stderr=subprocess.STDOUT,
        text=True,
    )
    base = f"http://127.0.0.1:{port}"
    try:
        wait_health(base)
        yield base
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=10)
        log.close()


@contextmanager
def fresh_server(prefix: str = "ff-swarm-") -> Iterator[str]:
    """A private server and runs folder, so parallel cases never share a cap."""
    tmp = Path(tempfile.mkdtemp(prefix=prefix))
    runs = tmp / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    with server(runs, tmp) as base:
        yield base


def client(base: str) -> httpx.Client:
    return httpx.Client(base_url=base, timeout=90.0)


def ws_url(base: str, session_id: str) -> str:
    return base.replace("http://", "ws://").replace("https://", "wss://") + f"/ws/sessions/{session_id}"


@dataclass
class Case:
    """One black-box test case with the pipeline stage it covers."""

    id: str
    stage: str
    title: str
    run: Callable[[], None]


@dataclass
class Row:
    id: str
    stage: str
    title: str
    status: str
    detail: str
    ms: int


def _execute(case: Case) -> Row:
    started = time.perf_counter()
    status, detail = PASS, ""
    try:
        case.run()
    except SwarmSkip as exc:
        status, detail = SKIP, str(exc)
    except Exception as exc:  # noqa: BLE001 - every failure is evidence
        status = FAIL
        detail = f"{type(exc).__name__}: {exc}".replace("\n", " ")[:600]
        traceback.print_exc()
    ms = int((time.perf_counter() - started) * 1000)
    line = f"[{status:4}] {case.id:22} {ms:6d}ms {case.title}"
    if detail:
        line += f" :: {detail}"
    print(line, flush=True)
    return Row(case.id, case.stage, case.title, status, detail, ms)


def run_agent(agent: str, domain: str, cases: list[Case]) -> int:
    parser = argparse.ArgumentParser(description=f"Black-box agent {agent}")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    rows = [_execute(case) for case in cases]
    summary = {
        PASS: sum(1 for row in rows if row.status == PASS),
        FAIL: sum(1 for row in rows if row.status == FAIL),
        SKIP: sum(1 for row in rows if row.status == SKIP),
    }
    payload = {
        "agent": agent,
        "domain": domain,
        "cases": [row.__dict__ for row in rows],
        "summary": summary,
        "finished": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"AGENT {agent}: {summary}", flush=True)
    return 0 if summary[FAIL] == 0 else 1


# --- artifacts -------------------------------------------------------------


def parquet_column(table_dir: Path, table: str, column: str) -> list[Any]:
    import pyarrow.parquet as pq

    return list(pq.read_table(table_dir / f"{table}.parquet").column(column).to_pylist())


def tamper_parquet(
    table_dir: Path, table: str, column: str, row_index: int, value: Any
) -> None:
    """Rewrite one cell of a recorded table, the way a corrupt file would look."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    path = table_dir / f"{table}.parquet"
    data = pq.read_table(path)
    index = data.schema.get_field_index(column)
    if index < 0:
        raise AssertionError(f"{table}.parquet has no column {column!r}")
    field = data.schema.field(index)
    values = data.column(index).to_pylist()
    values[row_index] = value
    updated = data.set_column(index, field, pa.array(values, type=field.type))
    pq.write_table(updated, path)


# --- browser ---------------------------------------------------------------

TUTORIAL_SEEN = "try{localStorage.setItem('fleetforge.tutorial.seen','1');}catch(e){}"


@contextmanager
def browser_session() -> Iterator[Any]:
    from playwright.sync_api import sync_playwright

    playwright = sync_playwright().start()
    try:
        browser = playwright.chromium.launch()
    except Exception as exc:  # pragma: no cover - host dependent
        playwright.stop()
        raise SwarmSkip(f"no chromium available: {exc}") from exc
    try:
        yield browser
    finally:
        browser.close()
        playwright.stop()


@contextmanager
def open_viewer(
    browser: Any,
    base: str,
    width: int = 1600,
    height: int = 1000,
    tutorial: bool = False,
    ready: bool = True,
) -> Iterator[tuple[Any, list[str]]]:
    page = browser.new_page(viewport={"width": width, "height": height})
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(f"pageerror: {error}"))
    page.on(
        "console",
        lambda message: errors.append(f"console: {message.text}")
        if message.type == "error"
        else None,
    )
    if not tutorial:
        page.add_init_script(TUTORIAL_SEEN)
    page.goto(f"{base}/", wait_until="networkidle")
    if ready:
        page.wait_for_selector("#tick-readout")
        page.wait_for_function(
            "document.querySelectorAll('#scenario option').length > 0", timeout=20000
        )
    try:
        yield page, errors
    finally:
        page.close(run_before_unload=True)


def start_session(page: Any, speed: int = 30) -> None:
    page.click("#start")
    page.wait_for_function(
        "document.querySelector('#connection').textContent === 'online'", timeout=20000
    )
    page.select_option("#speed", str(speed))


def wait_tick(page: Any, tick: int, timeout: float = 20000.0) -> None:
    page.wait_for_function(
        "n => Number(document.querySelector('#tick-readout').textContent.slice(2)) >= n",
        arg=tick,
        timeout=timeout,
    )


def tick(page: Any) -> int:
    return int(page.inner_text("#tick-readout")[2:])


def assert_clean(errors: list[str]) -> None:
    if errors:
        raise AssertionError(f"browser console/page errors: {errors[:4]}")


__all__ = [
    "FAIL",
    "PASS",
    "ROOT",
    "SKIP",
    "SWARM",
    "Case",
    "SwarmSkip",
    "assert_clean",
    "browser_session",
    "client",
    "ff",
    "fresh_server",
    "free_port",
    "open_viewer",
    "parquet_column",
    "run_agent",
    "run_cli",
    "server",
    "start_session",
    "tamper_parquet",
    "tick",
    "wait_health",
    "wait_tick",
    "ws_url",
]
