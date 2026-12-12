"""Take viewer screenshots for a visual review (dev tool, not part of the product)."""

from __future__ import annotations

import sys

from playwright.sync_api import sync_playwright

URL = "http://127.0.0.1:8000"


def main() -> None:
    out = sys.argv[1] if len(sys.argv) > 1 else "work/shot.png"
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1000})
        errors: list[str] = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.add_init_script("window.localStorage.setItem('fleetforge.tutorial.seen', '1')")
        page.goto(URL, wait_until="networkidle")
        page.wait_for_timeout(1200)
        if page.locator("#tutorial-close").is_visible():
            page.locator("#tutorial-close").click()
            page.wait_for_timeout(500)
        page.screenshot(path=out)
        page.get_by_role("button", name="Example runs").click()
        page.wait_for_timeout(800)
        page.screenshot(path=out.replace(".png", "-runs.png"))
        page.locator("#demo-cards .demo-card").first.click()
        page.wait_for_timeout(2500)
        page.select_option("#speed", "30")
        page.locator("#play").click()
        page.wait_for_timeout(9000)
        page.screenshot(path=out.replace(".png", "-playing.png"))
        page.wait_for_timeout(14000)
        page.screenshot(path=out.replace(".png", "-full.png"))
        tick = page.locator("#tick-readout").inner_text()
        profit = page.locator("#metrics").inner_text()
        print("tick:", tick)
        print("metrics:", " | ".join(profit.split("\n")))
        print("console errors:", errors[:5])
        browser.close()


if __name__ == "__main__":
    main()
