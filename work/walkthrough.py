"""Manual-style end-to-end walkthrough of the viewer and the API.

Usage: uv run python work/walkthrough.py [base-url]
"""

from __future__ import annotations

import sys
import traceback
from pathlib import Path
from typing import Callable

import httpx
from playwright.sync_api import Page, sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
SHOTS = Path("work/screenshots")
results: list[tuple[str, bool, str]] = []


def check(name: str, fn: Callable[[], str]) -> None:
    try:
        detail = fn()
    except Exception as exc:  # noqa: BLE001 - report, keep walking
        results.append((name, False, f"{type(exc).__name__}: {exc}"))
        print(f"FAIL {name}: {exc}")
        traceback.print_exc(limit=2)
    else:
        results.append((name, True, detail))
        print(f"PASS {name}: {detail}")


def shot(page: Page, name: str) -> None:
    SHOTS.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(SHOTS / f"walk-{name}.png"), full_page=True)


def main() -> int:
    api = httpx.Client(base_url=BASE, timeout=30)
    check("api.health", lambda: f"ok={api.get('/api/health').json()['ok']}")

    def scenarios() -> str:
        rows = api.get("/api/scenarios").json()
        for row in rows:
            detail = api.get(f"/api/scenarios/{row['name']}").json()
            grid = detail["layout"]["grid"]
            assert grid == {"width": 20, "height": 12}, (row["name"], grid)
            assert len(detail["hash"]) == 64
        return f"{len(rows)} scenarios, all layouts 20x12"

    check("api.scenarios", scenarios)

    def observation_levels() -> str:
        seen = []
        for level in (0, 1, 2):
            created = api.post(
                "/api/sessions",
                json={"scenario": "nominal", "overrides": {"observation_level": level}},
            )
            created.raise_for_status()
            body = created.json()
            session_id = body["session_id"]
            seen.append(len(body["frame"]["state"]))
            api.delete(f"/api/sessions/{session_id}")
        return f"frame states {seen}"

    check("api.observation_levels", observation_levels)

    def api_errors() -> str:
        assert api.post("/api/sessions", json={"scenario": "nope"}).status_code == 422
        assert api.get("/api/episodes/nope").status_code == 404
        assert api.get("/api/sessions/nope").status_code == 404
        return "422/404 paths behave"

    check("api.errors", api_errors)

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        errors: list[str] = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.on(
            "console",
            lambda msg: errors.append(msg.text) if msg.type == "error" else None,
        )

        def load() -> str:
            page.goto(BASE, wait_until="networkidle")
            page.wait_for_selector("#tutorial")
            shot(page, "01-tutorial")
            return "tutorial opens on first visit"

        check("viewer.load", load)

        def guide() -> str:
            for _ in range(6):
                page.click("#tutorial-next")
                page.wait_for_timeout(150)
            shot(page, "02-guide-last")
            title = page.locator("#tutorial h2").inner_text()
            page.click("#tutorial-close")
            page.wait_for_selector("#tutorial", state="hidden")
            return f"7 pages, last title {title!r}"

        check("viewer.guide", guide)

        def drawer() -> str:
            page.click("#open-demos")
            page.wait_for_selector("#demo-drawer.open")
            shot(page, "03-drawer")
            count = page.locator(".demo-card").count()
            page.click("#close-demos")
            page.wait_for_selector("#demo-backdrop", state="hidden")
            return f"{count} cards, drawer closes"

        check("viewer.drawer", drawer)

        def demo_run() -> str:
            page.click("#open-demos")
            page.click(".demo-card[data-demo='first-shift']")
            page.wait_for_function(
                "document.querySelector('#connection').textContent === 'online'", timeout=20000
            )
            page.select_option("#speed", "30")
            page.click("#play")
            page.wait_for_function(
                "Number(document.querySelector('#tick-readout').textContent.slice(2)) >= 45",
                timeout=25000,
            )
            page.click("#pause")
            shot(page, "04-demo-running")
            tick = page.locator("#tick-readout").inner_text()
            metrics = page.locator("#metrics div").count()
            return f"running to {tick}, {metrics} metric rows"

        check("viewer.demo_run", demo_run)

        def scenario_switch() -> str:
            page.select_option("#scenario", "compound_conveyor_claw")
            page.wait_for_timeout(600)
            page.click("#start")
            page.wait_for_function(
                "document.querySelector('#connection').textContent === 'online'", timeout=20000
            )
            page.select_option("#speed", "30")
            page.click("#play")
            page.wait_for_function(
                "Number(document.querySelector('#tick-readout').textContent.slice(2)) >= 12",
                timeout=20000,
            )
            page.click("#pause")
            shot(page, "05-compound-scenario")
            return page.locator("#fault-note").inner_text()

        check("viewer.scenario_switch", scenario_switch)

        def inject() -> str:
            page.select_option("#inj-type", "belt_jam")
            page.select_option("#inj-target", "belt_a")
            page.fill("#inj-duration", "10")
            page.click("#inj-submit")
            page.wait_for_function(
                "document.querySelectorAll('#event-log li').length >= 1", timeout=15000
            )
            shot(page, "06-injected")
            text = page.locator("#event-log li").first.inner_text()
            page.click(".switch")
            assert page.is_checked("#show-faults") is False
            page.click(".switch")
            assert page.is_checked("#show-faults") is True
            return text.replace("\n", " ")[:70]

        check("viewer.inject", inject)

        def human_control() -> str:
            page.click(".agent-card")
            page.wait_for_timeout(300)
            before = page.locator("#agent-list").inner_text()
            page.keyboard.press("ArrowRight")
            page.keyboard.press("Space")
            page.wait_for_timeout(500)
            shot(page, "07-human-control")
            return f"controlled card active; panel={before.replace(chr(10), ' ')[:50]}"

        check("viewer.human_control", human_control)

        def save_episode() -> str:
            page.click("#save")
            page.wait_for_selector("#toast", state="visible", timeout=20000)
            text = page.locator("#toast").inner_text()
            return text[:90]

        check("viewer.save", save_episode)

        def replay() -> str:
            page.click("#mode-replay")
            page.wait_for_selector("#replay-panel:not([hidden])")
            page.select_option("#episode", index=0)
            page.click("#load-episode")
            page.wait_for_function(
                "Number(document.querySelector('#scrubber').max) > 0", timeout=25000
            )
            total = page.eval_on_selector("#scrubber", "el => el.max")
            page.eval_on_selector(
                "#scrubber",
                "el => { el.value = String(Math.floor(Number(el.max) / 2));"
                " el.dispatchEvent(new Event('input', {bubbles: true})); }",
            )
            page.wait_for_timeout(800)
            shot(page, "08-replay")
            page.click("#verify")
            page.wait_for_function(
                "document.querySelector('#replay-status').textContent.includes('tick')"
                " || document.querySelector('#replay-status').textContent.includes('match')"
                " || document.querySelector('#replay-status').textContent.includes('OK')",
                timeout=25000,
            )
            status = page.locator("#replay-status").inner_text()
            return f"{total} frames, verify: {status[:80]}"

        check("viewer.replay", replay)

        def counterfactual() -> str:
            options = page.locator("#cf-event option").count()
            if options == 0:
                return "no event in episode (skipped)"
            page.select_option("#cf-event", index=0)
            page.select_option("#cf-mode", "recorded")
            page.click("#cf-run")
            page.wait_for_function(
                "document.querySelector('#replay-status').textContent.length > 20", timeout=30000
            )
            status = page.locator("#replay-status").inner_text()
            shot(page, "09-counterfactual")
            return status[:90]

        check("viewer.counterfactual", counterfactual)

        def back_live() -> str:
            page.click("#mode-live")
            page.wait_for_selector("#replay-panel", state="hidden")
            return "live restored"

        check("viewer.back_live", back_live)

        def narrow() -> str:
            page.set_viewport_size({"width": 1024, "height": 768})
            page.wait_for_timeout(600)
            shot(page, "10-narrow")
            rail = page.locator(".rail").bounding_box()
            viewport = page.locator(".viewport").bounding_box()
            assert rail and viewport
            assert rail["x"] >= viewport["x"] + viewport["width"] - 2, (rail, viewport)
            return f"rail x={rail['x']:.0f}, viewport ends {viewport['x'] + viewport['width']:.0f}"

        check("viewer.narrow", narrow)

        def wide() -> str:
            page.set_viewport_size({"width": 1680, "height": 1050})
            page.wait_for_timeout(500)
            shot(page, "11-wide")
            return "wide viewport renders"

        check("viewer.wide", wide)

        check("viewer.console_clean", lambda: "no console errors" if not errors else (_ for _ in ()).throw(AssertionError(errors)))
        browser.close()

    api.close()
    failed = [row for row in results if not row[1]]
    print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
    for name, _, detail in failed:
        print(f"  FAILED {name}: {detail}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
