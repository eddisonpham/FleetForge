"""Black-box browser check for the floor builder (docs/09 viewer, work/BACKLOG tooling)."""

from __future__ import annotations

import re
from typing import Any

from playwright.sync_api import Page, sync_playwright

BASE = "http://127.0.0.1:8000"
CONNECTED = (
    "() => document.querySelector('#connection').textContent"
    ".trim().toLowerCase() === 'online'"
)
CHECKS: list[str] = []


def check(name: str, condition: bool) -> None:
    if not condition:
        raise AssertionError(f"FAILED: {name}")
    CHECKS.append(name)
    print(f"ok  {name}")


def click_cell(page: Page, x: int, y: int) -> None:
    page.click(f'.bcell[data-cell="{x},{y}"]')


def pick(page: Page, tool: str) -> None:
    page.click(f'.tool[data-tool="{tool}"]')


def paint_floor(page: Page, cells: list[tuple[str, int, int]]) -> None:
    for tool, x, y in cells:
        pick(page, tool)
        click_cell(page, x, y)


def start_floor(page: Page) -> dict[str, Any]:
    with page.expect_response(
        lambda r: r.url.endswith("/api/sessions") and r.request.method == "POST",
        timeout=15000,
    ) as info:
        page.click("#builder-start")
    return info.value.json()


def tick(page: Page) -> int:
    text = page.locator("#tick-readout").inner_text()
    return int(re.sub(r"\D", "", text) or 0)


def main() -> None:
    errors: list[str] = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda exc: errors.append(str(exc)))

        page.goto(BASE, wait_until="networkidle")
        page.wait_for_selector("#scene")
        check("viewer boots", page.locator("#scene").is_visible())
        if page.is_visible("#tutorial"):
            page.click("#tutorial-close")

        page.click("#open-builder")
        check("builder opens", page.is_visible("#builder"))
        check("grid has 20x12 cells", page.locator(".bcell").count() == 240)
        check("palette lists every tool", page.locator(".tool").count() == 22)
        check("default floor is runnable", not page.locator("#builder-start").is_disabled())

        page.click("#builder-reset")
        check("empty floor blocks start", page.locator("#builder-start").is_disabled())
        check(
            "empty floor explains what is missing",
            "Belt A" in page.locator("#builder-status").inner_text(),
        )

        page.click("#builder-default")
        pick(page, "obstacle")
        click_cell(page, 4, 8)
        check(
            "obstacle paints on the grid",
            "obstacle" in (page.get_attribute('.bcell[data-cell="4,8"]', "class") or ""),
        )
        page.click("#builder-default")

        # Default floor through the UI.
        body = start_floor(page)
        check("builder closes after start", not page.is_visible("#builder"))
        layout = body["hello"]["layout"]
        check("default floor registers as a custom layout", str(layout["id"]).startswith("custom-"))
        check("custom floor keeps both conveyor lines", len(layout["belts"]) == 2)
        page.wait_for_function(CONNECTED)
        connected = page.locator("#connection").text_content().strip().lower()
        check("session connects", connected == "online")

        page.click("#play")
        page.wait_for_timeout(4000)
        check("simulation advances on the custom floor", tick(page) > 0)
        page.click("#pause")

        # Turning conveyor painted by hand.
        page.click("#open-builder")
        page.click("#builder-reset")
        paint_floor(
            page,
            [
                ("belt_a", 4, 5),
                ("belt_a", 4, 4),
                ("belt_a", 4, 3),
                ("belt_b", 5, 3),
                ("belt_b", 5, 4),
                ("infeed_buffer", 1, 5),
                ("infeed_pick", 2, 5),
                ("belt_load", 3, 5),
                ("claw_base", 6, 3),
                ("staging", 7, 3),
                ("staging_pick", 8, 3),
                ("shelf_drop", 9, 3),
                ("shelf", 10, 3),
                ("shelf", 10, 4),
                ("amr_0", 2, 7),
                ("amr_1", 8, 7),
            ],
        )
        check(
            "hand-painted turning floor validates",
            not page.locator("#builder-start").is_disabled(),
        )
        body = start_floor(page)
        layout = body["hello"]["layout"]
        check(
            "turning belt path is sent intact",
            layout["cells"]["belt_a"] == [[4, 5], [4, 4], [4, 3]],
        )
        check(
            "second belt starts a new custom layout", str(layout["id"]).startswith("custom-"),
        )
        page.wait_for_function(CONNECTED)
        page.click("#play")
        page.wait_for_timeout(4000)
        check("turning floor runs", tick(page) > 0)
        page.click("#pause")

        # Four-AMR fleet painted in the builder.
        page.click("#open-builder")
        page.click("#builder-default")
        pick(page, "amr_2")
        click_cell(page, 2, 9)
        pick(page, "amr_3")
        click_cell(page, 16, 9)
        check("four AMR starts validate", not page.locator("#builder-start").is_disabled())
        body = start_floor(page)
        layout = body["hello"]["layout"]
        check("four AMR starts reach the server", len(layout["amr_starts"]) == 4)
        check("hello lists five agents", len(body["hello"]["agents"]) == 5)
        page.wait_for_function(CONNECTED)
        page.click("#play")
        page.wait_for_timeout(4000)
        check("four-AMR floor runs", tick(page) > 0)
        check("agent panel shows five agents", page.locator(".agent-card").count() == 5)
        page.click("#pause")

        with page.expect_response(
            lambda r: r.url.endswith("/save") and r.request.method == "POST",
            timeout=15000,
        ) as saved:
            page.click("#save")
        check("episode saves", saved.value.ok)

        browser.close()

    print(f"\n{len(CHECKS)} checks passed; console errors: {errors}")
    if errors:
        raise AssertionError(f"console errors: {errors}")


if __name__ == "__main__":
    main()
