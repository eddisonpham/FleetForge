"""Browser test of replay loading, vehicle swap and the Live/Replay round trip (marker e2e)."""

from __future__ import annotations

import socket
import threading
import time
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

    runs = tmp_path_factory.mktemp("runs-replay")
    port = _free_port()
    config = uvicorn.Config(create_app(runs), host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    _wait_for_port(port)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=10)


def _tick(page: Any) -> int:
    return int(page.inner_text("#tick-readout").strip()[2:])


def test_replay_restores_its_episode_and_live_restores_the_run(live_server: str) -> None:
    from playwright.sync_api import sync_playwright

    errors: list[str] = []
    console: list[str] = []
    try:
        playwright = sync_playwright().start()
        browser = playwright.chromium.launch()
    except Exception as exc:  # pragma: no cover - environment dependent
        pytest.skip(f"no chromium available: {exc}")
    try:
        page = browser.new_page(viewport={"width": 1600, "height": 1000})
        page.on("console", lambda message: console.append(f"{message.type}: {message.text}"))
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{live_server}/", wait_until="networkidle")
        page.wait_for_selector("#tutorial:not([hidden])")
        page.click("#tutorial-skip")
        page.wait_for_selector("#tutorial", state="hidden")

        assert page.locator("#load-episode").is_disabled()
        page.click("#start")
        page.wait_for_function(
            "document.querySelector('#connection').textContent === 'online'"
            " && document.querySelector('#status-note').textContent.includes('Session ready')"
        )
        page.click("#step")
        page.click("#step")
        page.wait_for_function(
            "Number(document.querySelector('#tick-readout').textContent.trim().slice(2)) === 2"
        )

        page.select_option("#inj-type", "belt_jam")
        page.select_option("#inj-target", "belt_a")
        page.fill("#inj-duration", "5")
        page.click("#inj-submit")
        page.wait_for_function(
            "document.querySelector('#event-log').textContent.toLowerCase().includes('belt jam')"
        )
        page.click("#save")
        page.wait_for_function(
            "document.querySelector('#guard-hint').textContent.includes('Saved')"
        )
        page.wait_for_function("document.querySelectorAll('#episode option').length > 0")
        episode_id = page.input_value("#episode")

        page.click("#mode-replay")
        page.wait_for_selector("#replay-panel:not([hidden])")
        page.wait_for_function("document.querySelectorAll('#episode option').length > 0")
        page.select_option("#episode", episode_id)
        page.click("#load-episode")
        page.wait_for_function(
            "id => document.querySelector('#replay-status').textContent.includes(id)",
            arg=episode_id,
        )
        page.wait_for_function("Number(document.querySelector('#scrubber').max) > 0")
        assert "1 event" in page.inner_text("#replay-status")
        assert _tick(page) == 0
        page.click("#replay-forward")
        assert _tick(page) == 1

        page.click("#mode-live")
        page.wait_for_selector("#replay-panel", state="hidden")
        assert _tick(page) == 2
        assert page.locator("#agent-list .agent-card").count() == 3

        page.click("#mode-replay")
        page.wait_for_selector("#replay-panel:not([hidden])")
        page.wait_for_function(
            "Number(document.querySelector('#tick-readout').textContent.trim().slice(2)) === 1"
        )
        assert page.locator("#agent-list .agent-card").count() == 3
        page.click("#mode-live")
        page.wait_for_selector("#replay-panel", state="hidden")
        assert _tick(page) == 2

        assert not errors, errors
        severe = [line for line in console if line.startswith("error")]
        assert not severe, severe
    finally:
        browser.close()
        playwright.stop()
