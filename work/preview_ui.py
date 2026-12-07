"""Grab viewer screenshots for manual review (not part of the test suite)."""

from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8125"
OUT = Path("work/screenshots")
OUT.mkdir(parents=True, exist_ok=True)

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1600, "height": 1000})
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)

    page.goto(BASE, wait_until="networkidle")
    page.wait_for_selector("#tutorial:not([hidden])")
    page.screenshot(path=str(OUT / "tutorial.png"))

    page.click("#tutorial-next")
    page.click("#tutorial-next")
    page.screenshot(path=str(OUT / "tutorial-page.png"))

    page.click("#tutorial-skip")
    page.wait_for_selector("#tutorial", state="hidden")
    page.screenshot(path=str(OUT / "overview.png"))

    page.click(".demo-card[data-demo='first-shift']")
    page.wait_for_function("document.querySelector('#connection').textContent === 'online'")
    page.select_option("#speed", "30")
    page.click("#play")
    page.wait_for_function(
        "Number(document.querySelector('#tick-readout').textContent.slice(2)) >= 40",
        timeout=20000,
    )
    page.screenshot(path=str(OUT / "live.png"))

    page.click(".demo-card[data-demo='robot-downtime']")
    page.wait_for_function("document.querySelector('#connection').textContent === 'online'")
    page.wait_for_timeout(1500)
    page.screenshot(path=str(OUT / "theme-coral.png"))

    print("errors:", errors)
    print("sizes:", {p.name: p.stat().st_size for p in OUT.glob("*.png")})
    browser.close()
