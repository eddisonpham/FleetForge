"""Black-box agent: the floor builder, driven in Chromium like a person would."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common import (  # noqa: E402
    Case,
    assert_clean,
    browser_session,
    fresh_server,
    open_viewer,
    run_agent,
    wait_tick,
)


def open_builder(page: Any) -> None:
    page.click("#open-builder")
    page.wait_for_selector("#builder:not([hidden])")
    page.wait_for_function("document.querySelectorAll('#builder-tools .tool').length > 0")


def cell(page: Any, x: int, y: int) -> Any:
    return page.locator(f"#builder-grid .bcell[data-cell='{x},{y}']")


def paint(page: Any, tool: str, x: int, y: int) -> None:
    page.click(f"#builder-tools .tool[data-tool='{tool}']")
    cell(page, x, y).click()


def test_open_panel() -> None:
    with fresh_server("ff-build-") as base, browser_session() as browser:
        with open_viewer(browser, base) as (page, errors):
            open_builder(page)
            assert page.locator("#builder-tools .tool").count() == 26
            assert page.locator("#builder-backdrop").is_visible()
            assert "Floor builder" in page.inner_text("#builder")
            assert_clean(errors)


def test_grid_and_default_floor() -> None:
    with fresh_server("ff-build-") as base, browser_session() as browser:
        with open_viewer(browser, base) as (page, errors):
            open_builder(page)
            cells = page.locator("#builder-grid .bcell").count()
            status = page.inner_text("#builder-status").strip()
            assert cells == 240, cells
            assert status == "Floor ready.", status
            assert page.is_enabled("#builder-start"), status
            painted = page.locator("#builder-grid .bcell.filled").count()
            assert 30 <= painted <= 60, painted
            assert_clean(errors)


def test_clear_blocks_start() -> None:
    with fresh_server("ff-build-") as base, browser_session() as browser:
        with open_viewer(browser, base) as (page, errors):
            open_builder(page)
            page.click("#builder-reset")
            status = page.inner_text("#builder-status")
            assert "Paint at least one conveyor cell." in status, status
            assert page.is_disabled("#builder-start")
            assert page.locator("#builder-grid .bcell.filled").count() == 0
            assert_clean(errors)


def test_load_default_again() -> None:
    with fresh_server("ff-build-") as base, browser_session() as browser:
        with open_viewer(browser, base) as (page, errors):
            open_builder(page)
            page.click("#builder-reset")
            assert page.is_disabled("#builder-start")
            page.click("#builder-default")
            assert page.inner_text("#builder-status").strip() == "Floor ready."
            assert page.is_enabled("#builder-start")
            assert_clean(errors)


def test_paint_and_erase_a_prop() -> None:
    with fresh_server("ff-build-") as base, browser_session() as browser:
        with open_viewer(browser, base) as (page, errors):
            open_builder(page)
            paint(page, "obstacle", 0, 0)
            assert "tone-obstacle" in cell(page, 0, 0).get_attribute("class")
            paint(page, "obstacle", 0, 0)
            assert "tone-obstacle" not in cell(page, 0, 0).get_attribute("class")
            assert_clean(errors)


def test_second_lane_needs_a_pair() -> None:
    with fresh_server("ff-build-") as base, browser_session() as browser:
        with open_viewer(browser, base) as (page, errors):
            open_builder(page)
            paint(page, "infeed_pick_2", 1, 4)
            status = page.inner_text("#builder-status")
            assert "second supply lane" in status, status
            assert page.is_disabled("#builder-start")
            assert_clean(errors)


def test_second_lane_completes_the_floor() -> None:
    with fresh_server("ff-build-") as base, browser_session() as browser:
        with open_viewer(browser, base) as (page, errors):
            open_builder(page)
            paint(page, "infeed_pick_2", 1, 4)
            paint(page, "belt_load_2", 5, 8)
            status = page.inner_text("#builder-status")
            assert "second supply lane" not in status, status
            assert status.strip() == "Floor ready.", status
            assert page.is_enabled("#builder-start")
            assert_clean(errors)


def test_escape_closes() -> None:
    with fresh_server("ff-build-") as base, browser_session() as browser:
        with open_viewer(browser, base) as (page, errors):
            open_builder(page)
            page.keyboard.press("Escape")
            page.wait_for_selector("#builder", state="hidden")
            assert page.locator("#builder-backdrop").is_hidden()
            page.wait_for_timeout(200)
            assert_clean(errors)


def test_run_a_hand_built_floor() -> None:
    with fresh_server("ff-build-") as base, browser_session() as browser:
        with open_viewer(browser, base) as (page, errors):
            open_builder(page)
            page.click("#builder-start")
            page.wait_for_selector("#builder", state="hidden")
            page.wait_for_function(
                "document.querySelector('#connection').textContent === 'online'", timeout=20000
            )
            page.select_option("#speed", "30")
            assert page.locator(".agent-card").count() == 4, page.locator(".agent-card").count()
            page.click("#play")
            wait_tick(page, 5, timeout=20000)
            page.click("#pause")
            assert_clean(errors)


CASES = [
    Case("build-01", "builder", "the panel opens with every tool", test_open_panel),
    Case("build-02", "builder", "the default floor is ready", test_grid_and_default_floor),
    Case("build-03", "builder", "clear lists problems and blocks start", test_clear_blocks_start),
    Case("build-04", "builder", "load default restores the floor", test_load_default_again),
    Case("build-05", "builder", "paint and erase a prop cell", test_paint_and_erase_a_prop),
    Case("build-06", "builder", "a lone second pickup is refused", test_second_lane_needs_a_pair),
    Case("build-07", "builder", "a paired second lane is accepted", test_second_lane_completes_the_floor),
    Case("build-08", "builder", "escape closes the builder", test_escape_closes),
    Case("build-09", "builder", "a hand-built floor runs a session", test_run_a_hand_built_floor),
]

if __name__ == "__main__":
    sys.exit(run_agent("frontend_builder", "Floor builder, as a user", CASES))
