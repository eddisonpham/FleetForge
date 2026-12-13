"""Blackbox layout and data test for the viewer (docs/12 marker e2e)."""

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

    runs = tmp_path_factory.mktemp("runs-layout")
    port = _free_port()
    config = uvicorn.Config(create_app(runs), host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    _wait_for_port(port)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=10)


def _box(page: Any, selector: str) -> dict[str, float]:
    box = page.locator(selector).bounding_box()
    assert box is not None, f"no bounding box for {selector}"
    return box


def _overlaps(first: dict[str, float], second: dict[str, float]) -> bool:
    return not (
        first["x"] + first["width"] <= second["x"] + 1
        or second["x"] + second["width"] <= first["x"] + 1
        or first["y"] + first["height"] <= second["y"] + 1
        or second["y"] + second["height"] <= first["y"] + 1
    )


def _within(inner: dict[str, float], outer: dict[str, float], slack: float = 2.0) -> bool:
    return (
        inner["x"] >= outer["x"] - slack
        and inner["y"] >= outer["y"] - slack
        and inner["x"] + inner["width"] <= outer["x"] + outer["width"] + slack
        and inner["y"] + inner["height"] <= outer["y"] + outer["height"] + slack
    )


def test_viewer_layout_is_clean_and_populated(live_server: str, tmp_path: Path) -> None:
    from playwright.sync_api import sync_playwright

    try:
        playwright = sync_playwright().start()
        browser = playwright.chromium.launch()
    except Exception as exc:  # pragma: no cover - environment dependent
        pytest.skip(f"no chromium available: {exc}")
    errors: list[str] = []
    try:
        page = browser.new_page(viewport={"width": 1600, "height": 1000})
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on(
            "console",
            lambda message: errors.append(message.text) if message.type == "error" else None,
        )
        page.goto(live_server, wait_until="networkidle")
        page.click("#tutorial-skip")

        page.click("#open-demos")
        page.wait_for_selector("#demo-drawer.open")
        assert page.locator(".demo-card").count() == 9
        for index in range(6):
            card = page.locator(".demo-card").nth(index)
            assert card.locator(".demo-title").inner_text().strip()
            assert card.locator(".demo-blurb").inner_text().strip()
        page.click("#close-demos")
        page.wait_for_selector("#demo-backdrop", state="hidden")

        rail = _box(page, ".rail")
        controls = _box(page, ".rail .panel:nth-of-type(1)")
        setup = _box(page, ".rail .panel:nth-of-type(2)")
        robots = _box(page, ".rail .panel:nth-of-type(3)")
        assert _within(controls, rail) and _within(setup, rail) and _within(robots, rail)
        assert not _overlaps(controls, setup), (controls, setup)
        assert not _overlaps(setup, robots), (setup, robots)
        assert controls["y"] + controls["height"] <= setup["y"] + 1
        assert setup["y"] + setup["height"] <= robots["y"] + 1

        viewport = _box(page, ".viewport")
        assert not _overlaps(viewport, rail)

        page.click("#open-demos")
        page.wait_for_selector("#demo-drawer.open")
        # Two claw stations and six lanes: eight agents and a layout with more than two lines.
        page.click(".demo-card[data-demo='dual-claw']")
        page.wait_for_function("document.querySelector('#connection').textContent === 'online'")
        page.select_option("#speed", "30")
        page.click("#play")
        page.wait_for_function(
            "Number(document.querySelector('#tick-readout').textContent.slice(2)) >= 20",
            timeout=15000,
        )
        page.click("#pause")

        # 14 metrics: the panel now leads with shelf stock, products, shipments, profit and
        # cost before the raw counters (D-046).
        assert page.locator("#metrics div").count() == 14
        for index in range(14):
            assert page.locator("#metrics dt").nth(index).inner_text().strip()
            assert page.locator("#metrics dd").nth(index).inner_text().strip()

        assert page.locator(".agent-card").count() == 8
        # The demo names a controller for every AMR of its six-lane floor, not just the two of
        # the nominal floor: the select list must follow the session's layout.
        assert page.locator("#controller-fields select").count() == 8
        for index in range(6):
            assert page.locator(f"#ctrl-amr_{index}").input_value() == "dispatch"
        robots_panel = _box(page, ".robots")
        for index in range(8):
            card = page.locator(".agent-card").nth(index)
            assert _within(_box(page, f".agent-card:nth-of-type({index + 1})"), robots_panel), index

        page.select_option("#inj-type", "belt_jam")
        # This demo plant has more than two lines, so targets are belt_0..belt_n-1 (D-037).
        target = page.eval_on_selector("#inj-target", "el => el.options[0].value")
        page.select_option("#inj-target", target)
        page.fill("#inj-duration", "8")
        page.click("#inj-submit")
        page.wait_for_function(
            "document.querySelector('#event-log').textContent.length > 40", timeout=10000
        )
        page.wait_for_function(
            "document.querySelectorAll('#event-log li').length >= 1", timeout=10000
        )

        # The builder paints every station, shelf cell and AMR bay, not only the conveyors: a
        # white cell is a missing `tone-*` rule and the floor looks empty.
        page.click("#open-builder")
        page.wait_for_selector("#builder:not([hidden])")
        assert page.locator(".builder-tools .tool").count() == 29
        for tone in (
            "infeed_buffer",
            "infeed_pick",
            "claw_base",
            "staging",
            "shelf",
            "shelf_drop",
            "amr",
        ):
            cells = page.locator(f".bcell.tone-{tone}")
            assert cells.count() > 0, tone
            colour = cells.first.evaluate("el => getComputedStyle(el).backgroundColor")
            assert colour not in ("rgba(0, 0, 0, 0)", "rgb(255, 255, 255)", "transparent"), (
                tone,
                colour,
            )
        page.click("#builder-close")

        page.click("#mode-replay")
        page.wait_for_selector("#replay-panel:not([hidden])")
        assert page.locator("#replay-panel").is_visible()

        assert not errors, errors
    finally:
        browser.close()
        playwright.stop()
