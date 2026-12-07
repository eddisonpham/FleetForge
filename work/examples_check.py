"""Black-box check of the six example runs: each one its own plant, belts and fleet (D-024)."""

from __future__ import annotations

import hashlib
import re
from typing import Any

from playwright.sync_api import Page, sync_playwright

BASE = "http://127.0.0.1:8000"
CONNECTED = (
    "() => document.querySelector('#connection').textContent"
    ".trim().toLowerCase() === 'online'"
)
EXPECTED = {
    "first-shift": ("plant_l_shape", 5),
    "belt-blues": ("plant_wide", 4),
    "claw-drill": ("plant_zigzag", 5),
    "robot-downtime": ("plant_dual_line", 6),
    "peak-week": ("plant_loop", 6),
    "recovery-run": ("plant_compact", 4),
    "night-crew": ("plant_serpentine", 6),
    "dock-rush": ("plant_dock", 5),
    "corner-jam": ("plant_switchback", 4),
}
CHECKS: list[str] = []
HASHES: dict[str, str] = {}


def check(name: str, condition: bool, detail: Any = "") -> None:
    if not condition:
        raise AssertionError(f"FAILED: {name} {detail}")
    CHECKS.append(name)
    print(f"ok  {name}")


def has_turn(path: list[list[int]]) -> bool:
    deltas = {
        (b[0] - a[0], b[1] - a[1]) for a, b in zip(path, path[1:], strict=False)
    }
    axes = {"h" if dx else "v" for dx, dy in deltas}
    return len(axes) > 1


def tick(page: Page) -> int:
    return int(re.sub(r"\D", "", page.locator("#tick-readout").inner_text()) or 0)


def main() -> None:
    errors: list[str] = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.goto(BASE, wait_until="networkidle")
        if page.is_visible("#tutorial"):
            page.click("#tutorial-close")

        for demo_id, (layout_id, amr_count) in EXPECTED.items():
            if page.locator("#demo-drawer.open").count() == 0:
                page.click("#open-demos")
            with page.expect_response(
                lambda r: r.url.endswith("/api/sessions") and r.request.method == "POST",
                timeout=15000,
            ) as info:
                page.click(f'.demo-card[data-demo="{demo_id}"]')
            body = info.value.json()
            layout = body["hello"]["layout"]
            state = body["hello"]["agents"]
            check(f"{demo_id}: simulated plant {layout_id}", layout["id"] == layout_id, layout["id"])
            check(f"{demo_id}: fleet of {amr_count + 1} agents", len(state) == amr_count + 1, state)
            check(
                f"{demo_id}: second belt line exists",
                len(layout["belts"]) == 2
                and len(layout["belts"][0]["path"]) >= 1
                and len(layout["belts"][1]["path"]) >= 1,
            )
            check(
                f"{demo_id}: conveyor turns a corner",
                has_turn(layout["belts"][0]["path"]) or has_turn(layout["belts"][1]["path"]),
                layout["belts"],
            )
            page.wait_for_function(CONNECTED)
            page.click("#play")
            page.wait_for_timeout(2500)
            page.click("#pause")
            check(f"{demo_id}: simulation advances", tick(page) > 0, tick(page))
            check(
                f"{demo_id}: floor has placed objects",
                len(layout.get("props", [])) > 0,
                layout.get("props"),
            )
            check(
                f"{demo_id}: agent panel lists every robot",
                page.locator(".agent-card").count() == amr_count + 1,
            )
            HASHES[demo_id] = hashlib.sha256(
                page.locator("#scene").screenshot()
            ).hexdigest()[:10]

        browser.close()

    check("all example plants", len(EXPECTED) == len(CHECKS) // 7)
    check(f"{len(EXPECTED)} distinct floors on screen", len(set(HASHES.values())) == len(EXPECTED), HASHES)
    check("no console errors", not errors, errors)
    print(f"\n{len(CHECKS)} checks passed")


if __name__ == "__main__":
    main()
