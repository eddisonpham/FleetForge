"""Zoomed screenshots of the brand mark, the shelf and the metrics panel (dev tool)."""

from __future__ import annotations

from playwright.sync_api import sync_playwright

URL = "http://127.0.0.1:8000"


def main() -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1000}, device_scale_factor=2)
        page.add_init_script("window.localStorage.setItem('fleetforge.tutorial.seen', '1')")
        page.goto(URL, wait_until="networkidle")
        page.wait_for_timeout(800)
        page.locator(".brand").screenshot(path="work/zoom-brand.png")
        page.get_by_role("button", name="Example runs").click()
        page.wait_for_timeout(600)
        page.locator("#demo-cards .demo-card").first.click()
        page.wait_for_timeout(1500)
        page.select_option("#speed", "30")
        page.locator("#play").click()
        page.wait_for_timeout(22000)
        canvas = page.locator(".viewport").bounding_box()
        assert canvas is not None
        page.screenshot(
            path="work/zoom-shelf.png",
            clip={
                "x": canvas["x"] + canvas["width"] * 0.55,
                "y": canvas["y"] + canvas["height"] * 0.3,
                "width": canvas["width"] * 0.42,
                "height": canvas["height"] * 0.45,
            },
        )
        page.locator(".scoreboard").screenshot(path="work/zoom-metrics.png")
        print("metrics:", page.locator("#metrics").inner_text().replace("\n", " | "))
        browser.close()


if __name__ == "__main__":
    main()
