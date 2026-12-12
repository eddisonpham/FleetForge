"""Adversarial browser probe: press everything, at the wrong time (dev tool).

The script drives the viewer like a hostile user: it clicks controls before a session exists,
starts a second session while the first one runs, saves three times during play, injects bad
numbers and reloads a replay while it plays. It records console errors, toast text, HTTP calls
and the screen state, and writes the evidence behind work/ADVERSARIAL.md.
"""

from __future__ import annotations

import json
import sys
from collections import Counter

from playwright.sync_api import Page, sync_playwright

URL = "http://127.0.0.1:8000"
FINDINGS: list[dict[str, object]] = []


def note(case: str, detail: object) -> None:
    FINDINGS.append({"case": case, "detail": detail})
    print(f"- {case}: {json.dumps(detail)[:300]}", flush=True)


def press(page: Page, selector: str, count: int = 1) -> None:
    """Click even a disabled control: the browser ignores it, which is the point."""
    try:
        page.click(selector, click_count=count, force=True, timeout=2000)
    except Exception:  # noqa: BLE001
        pass


def toast_text(page: Page) -> str:
    return " | ".join(page.locator(".toast").all_inner_texts()) or ""


def state(page: Page) -> dict[str, object]:
    return {
        "run": page.locator("#run-state").inner_text(),
        "tick": page.locator("#tick-readout").inner_text(),
        "status": page.locator("#status-note").inner_text(),
        "toast": toast_text(page),
        "disabled": {
            name: page.locator(f"#{name}").is_disabled()
            for name in ("play", "pause", "step", "reset", "save", "start", "load-episode", "inj-submit")
        },
    }


def main() -> None:
    errors: list[str] = []
    console: Counter[str] = Counter()
    calls: Counter[str] = Counter()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1000})
        page.add_init_script("window.localStorage.setItem('fleetforge.tutorial.seen', '1')")
        page.on("console", lambda m: (errors.append(m.text), console.update([m.type])))
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        page.on(
            "request",
            lambda r: calls.update([f"{r.method} {r.url.split('8000')[-1].split('?')[0]}"])
            if "/api/" in r.url
            else None,
        )
        page.on("dialog", lambda dialog: dialog.accept())
        page.goto(URL, wait_until="networkidle")
        page.wait_for_timeout(800)

        # A. controls with no session at all
        for _ in range(5):
            press(page, "#play")
        press(page, "#step")
        press(page, "#pause")
        press(page, "#save")
        page.wait_for_timeout(300)
        note("controls with no session", state(page))

        # B. double start: two sessions from one double click
        before = dict(calls)
        press(page, "#start", 2)
        page.wait_for_timeout(2500)
        created = calls["POST /api/sessions"] - before.get("POST /api/sessions", 0)
        note("double click Start session", {"sessions_created": created, **state(page)})

        # C. start a second session while the first one plays
        page.select_option("#speed", "30")
        press(page, "#play")
        page.wait_for_timeout(1200)
        played_tick = page.locator("#tick-readout").inner_text()
        press(page, "#start")
        page.wait_for_timeout(1500)
        note(
            "Start session while the first one plays",
            {"tick_before": played_tick, **state(page)},
        )

        # D. save three times during play
        press(page, "#play")
        page.wait_for_timeout(900)
        for _ in range(3):
            press(page, "#save")
            page.wait_for_timeout(250)
        page.wait_for_timeout(1800)
        note("three saves during play", state(page))

        # E. bad inject values
        for duration, severity in (("", ""), ("0", ""), ("-5", "99999"), ("1e9", "1e9")):
            page.fill("#inj-duration", duration)
            page.fill("#inj-severity", severity)
            press(page, "#inj-submit")
            page.wait_for_timeout(400)
        page.evaluate(
            "() => { const el = document.querySelector('#inj-duration');"
            " el.value = 'abc'; el.dispatchEvent(new Event('input', {bubbles: true})); }"
        )
        press(page, "#inj-submit")
        page.wait_for_timeout(400)
        note("inject with empty, zero, negative, huge and text values", state(page))

        # F. example card while a session plays
        press(page, "#play")
        page.wait_for_timeout(700)
        page.click("#open-demos")
        page.wait_for_timeout(400)
        page.locator("#demo-cards .demo-card").first.click()
        page.wait_for_timeout(2500)
        note("open an example while a session plays", state(page))

        # G. take control twice, then spam keys
        cards = page.locator('#agent-list .agent-card[data-agent="amr_0"]')
        if cards.count() == 0:
            note("take and release control", {"agent_cards": 0, **state(page)})
        else:
            cards.first.click()
            cards.first.click()
        page.wait_for_timeout(300)
        for key in ("ArrowUp", "ArrowUp", "ArrowLeft", "Space", "Enter", "Tab"):
            page.keyboard.press(key)
        page.wait_for_timeout(400)
        note("take and release control, then spam keys", state(page))

        # H. replay: load twice, play, then load again
        press(page, "#mode-replay")
        page.wait_for_timeout(800)
        if page.locator("#episode option").count() > 0:
            press(page, "#load-episode")
            page.wait_for_timeout(1500)
            page.click("#replay-play")
            page.wait_for_timeout(500)
            page.click("#load-episode", click_count=2)
            page.wait_for_timeout(1500)
            press(page, "#replay-forward")
            page.wait_for_timeout(300)
            note("load a replay twice while it plays", state(page))
        else:
            note("load a replay twice while it plays", "no episodes to load")

        # I. scrubber before a replay is loaded, then verify with nothing loaded
        press(page, "#mode-live")
        press(page, "#replay-forward")
        press(page, "#verify")
        page.wait_for_timeout(400)
        note("replay controls with nothing loaded", state(page))

        # J. narrow viewport: does the layout overflow?
        page.set_viewport_size({"width": 390, "height": 844})
        page.wait_for_timeout(600)
        overflow = page.evaluate(
            "() => ({scroll: document.documentElement.scrollWidth,"
            " inner: window.innerWidth,"
            " body: document.body.scrollWidth})"
        )
        page.screenshot(path="work/torture-mobile.png")
        note("narrow viewport overflow", overflow)

        page.set_viewport_size({"width": 1600, "height": 1000})
        page.wait_for_timeout(400)
        page.screenshot(path="work/torture-end.png")
        note(
            "console summary",
            {
                "errors": errors[:12],
                "counts": dict(console),
                "api_calls": {k: v for k, v in calls.items() if v > 1},
            },
        )
        browser.close()
    with open("work/torture-ui.json", "w", encoding="utf-8") as handle:
        json.dump(FINDINGS, handle, indent=1)
    print(f"\n{len(FINDINGS)} cases, {len(errors)} console errors")


if __name__ == "__main__":
    sys.exit(main())
