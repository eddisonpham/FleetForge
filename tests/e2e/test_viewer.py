"""Browser smoke test of the viewer (docs/12, marker e2e). Skips without a browser."""

from __future__ import annotations

import socket
import threading
import time
from pathlib import Path
from typing import Any

import pytest

pytestmark = pytest.mark.e2e

pytest.importorskip("playwright.sync_api")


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


@pytest.fixture(scope="module")
def live_server(tmp_path_factory: pytest.TempPathFactory) -> Any:
    import uvicorn

    from fleetforge.server.app import create_app

    runs = tmp_path_factory.mktemp("runs")
    port = _free_port()
    config = uvicorn.Config(create_app(runs), host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    _wait_for_port(port)
    yield f"http://127.0.0.1:{port}", runs
    server.should_exit = True
    thread.join(timeout=10)


def test_viewer_end_to_end(live_server: tuple[str, Path], tmp_path: Path) -> None:
    from playwright.sync_api import sync_playwright

    base, runs = live_server
    console: list[str] = []
    errors: list[str] = []
    try:
        playwright = sync_playwright().start()
        browser = playwright.chromium.launch()
    except Exception as exc:  # pragma: no cover - environment dependent
        pytest.skip(f"no chromium available: {exc}")
    try:
        page = browser.new_page(viewport={"width": 1600, "height": 1000})
        page.on("console", lambda message: console.append(f"{message.type}: {message.text}"))
        page.on("pageerror", lambda error: errors.append(str(error)))

        page.goto(f"{base}/", wait_until="networkidle")
        page.wait_for_selector("#tick-readout")
        assert page.inner_text("#tick-readout").startswith("T+")
        assert "v0.1" not in page.content()

        page.wait_for_selector("#tutorial:not([hidden])")
        assert "Quick start" in page.inner_text("#tutorial")
        page.click("#tutorial-next")
        page.click("#tutorial-next")
        page.click("#tutorial-skip")
        page.wait_for_selector("#tutorial", state="hidden")

        page.click("#open-demos")
        page.wait_for_selector("#demo-drawer.open")
        assert page.locator(".demo-card").count() == 13
        page.click("#close-demos")
        page.wait_for_selector("#demo-backdrop", state="hidden")
        assert page.locator("#scenario option").count() == 10

        page.select_option("#scenario", "nominal")
        page.click(".advanced summary")
        page.fill("#seed", "4")
        page.click("#start")
        page.wait_for_function("document.querySelector('#connection').textContent === 'online'")

        page.click("#play")
        page.wait_for_function(
            "Number(document.querySelector('#tick-readout').textContent.slice(2)) >= 8",
            timeout=15000,
        )
        page.click("#pause")
        page.select_option("#speed", "30")

        page.select_option("#inj-type", "belt_jam")
        page.select_option("#inj-target", "belt_a")
        page.fill("#inj-duration", "12")
        page.click("#inj-submit")
        page.wait_for_function(
            "document.querySelector('#event-log').textContent.includes('belt jam')",
            timeout=10000,
        )
        assert "belt_a" in page.inner_text("#event-log")

        before = int(page.inner_text("#event-count"))
        page.select_option("#inj-type", "amr_unavailable")
        page.select_option("#inj-target", "amr_0")
        page.fill("#inj-duration", "5")
        page.click("#inj-submit")
        page.wait_for_function(
            "n => Number(document.querySelector('#event-count').textContent) > n",
            arg=before,
            timeout=10000,
        )
        assert "Could not inject" not in page.inner_text("#toast")

        before = int(page.inner_text("#event-count"))
        page.select_option("#inj-type", "sensor_dropout")
        page.fill("#inj-duration", "4")
        page.click("#inj-submit")
        page.wait_for_function(
            "n => Number(document.querySelector('#event-count').textContent) > n",
            arg=before,
            timeout=10000,
        )
        assert "Could not inject" not in page.inner_text("#toast")
        assert int(page.locator("#inj-agents").input_value()) <= 2

        page.click(".agent-card[data-agent='amr_0']")
        page.keyboard.press("KeyW")
        page.keyboard.press("Space")

        page.click("#save")
        page.wait_for_function(
            "document.querySelector('#replay-status').textContent.includes('recorded episode')",
            timeout=10000,
        )
        saved = [path for path in runs.iterdir() if path.is_dir() and not path.name.startswith(".")]
        assert saved, "no episode was written"
        assert (saved[0] / "validation.json").is_file()

        page.click("#mode-replay")
        page.wait_for_selector("#replay-panel:not([hidden])")
        page.wait_for_function("document.querySelectorAll('#episode option').length > 0")
        page.click("#load-episode")
        page.wait_for_function("Number(document.querySelector('#scrubber').max) > 0", timeout=10000)
        page.eval_on_selector(
            "#scrubber",
            "el => { el.value = String(Math.floor(Number(el.max) / 2));"
            " el.dispatchEvent(new Event('input', { bubbles: true })); }",
        )
        page.wait_for_function(
            "document.querySelector('#tick-readout').textContent !== 'T+0000'", timeout=5000
        )
        page.click("#verify")
        page.wait_for_function(
            "document.querySelector('#replay-status').textContent.includes('Replay verified')",
            timeout=15000,
        )
        page.click("#cf-run")
        page.wait_for_function(
            "document.querySelector('#replay-status').textContent.includes('divergence')",
            timeout=15000,
        )

        shot = tmp_path / "viewer.png"
        page.screenshot(path=str(shot), full_page=True)
        assert shot.stat().st_size > 20_000
        assert not errors, errors
        severe = [line for line in console if line.startswith("error")]
        assert not severe, severe
    finally:
        browser.close()
        playwright.stop()
