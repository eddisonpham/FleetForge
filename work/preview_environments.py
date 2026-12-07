"""Capture the example-run drawer and every preset environment."""

from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8140"
OUT = Path("work/screenshots")
DEMOS = [
    "first-shift",
    "belt-blues",
    "claw-drill",
    "robot-downtime",
    "peak-week",
    "recovery-run",
]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    errors: list[str] = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1000})
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(BASE, wait_until="networkidle")
        page.click("#tutorial-skip")
        page.wait_for_selector("#tutorial", state="hidden")

        page.click("#open-demos")
        page.wait_for_selector("#demo-drawer.open")
        page.wait_for_timeout(350)
        page.screenshot(path=str(OUT / "drawer.png"))

        for demo in DEMOS:
            if not page.locator("#demo-drawer.open").count():
                page.click("#open-demos")
                page.wait_for_selector("#demo-drawer.open")
            page.click(f".demo-card[data-demo='{demo}']")
            page.wait_for_function(
                "document.querySelector('#connection').textContent === 'online'", timeout=15000
            )
            page.wait_for_timeout(1400)
            page.locator(".viewport").screenshot(path=str(OUT / f"env-{demo}.png"))

        print(f"sizes: { {p.name: p.stat().st_size for p in sorted(OUT.glob('env-*.png'))} }")
        print(f"errors: {errors}")
        browser.close()


if __name__ == "__main__":
    main()
