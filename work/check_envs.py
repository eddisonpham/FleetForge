"""Click each example run and hash the rendered canvas.

Usage: uv run python work/check_envs.py <base-url>
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path("work/screenshots")


def main() -> int:
    base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
    OUT.mkdir(parents=True, exist_ok=True)
    results: list[tuple[str, str]] = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        errors: list[str] = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.on("console", lambda msg: errors.append(f"{msg.type}: {msg.text}")
                if msg.type == "error" else None)
        page.goto(base, wait_until="networkidle")
        skip = page.query_selector("#tutorial-skip")
        if skip is not None:
            skip.click()
        cards = page.query_selector_all(".demo-card")
        print("demo cards:", len(cards))
        ids = [card.get_attribute("data-demo") for card in cards]
        for demo_id in ids:
            if page.query_selector("#demo-drawer.open") is None:
                page.click("#open-demos")
            page.click(f'.demo-card[data-demo="{demo_id}"]')
            page.wait_for_timeout(2500)
            data = page.evaluate(
                """() => {
                    const canvas = document.querySelector('#scene');
                    return {
                      theme: document.querySelector('.demo-card.active')?.dataset.demo ?? null,
                      env: window.__ffTheme ?? null,
                      w: canvas.width, h: canvas.height,
                    };
                }"""
            )
            shot = page.locator("#scene").screenshot()
            digest = hashlib.sha256(shot).hexdigest()[:12]
            (OUT / f"check-{demo_id}.png").write_bytes(shot)
            results.append((str(demo_id), digest))
            print(demo_id, digest, data)
        print("page errors:", errors)
        browser.close()
    unique = {digest for _, digest in results}
    print("distinct canvases:", len(unique), "of", len(results))
    return 0 if len(unique) == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
