"""Black-box agent: viewer resilience and the served bundle."""

from __future__ import annotations

import re
import sys
import tempfile
from contextlib import ExitStack
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common import (  # noqa: E402
    Case,
    assert_clean,
    browser_session,
    fresh_server,
    open_viewer,
    run_agent,
    server,
    start_session,
    tick,
    wait_tick,
)


def test_laptop_viewport() -> None:
    with fresh_server("ff-res-") as base, browser_session() as browser:
        with open_viewer(browser, base, width=1280, height=800) as (page, errors):
            assert page.locator(".rail").is_visible()
            assert page.locator("#scene").is_visible()
            overflow = page.evaluate(
                "() => document.documentElement.scrollWidth - window.innerWidth"
            )
            assert overflow <= 2, f"page overflows by {overflow}px at 1280x800"
            start_session(page)
            page.click("#play")
            wait_tick(page, 3, timeout=15000)
            page.click("#pause")
            assert_clean(errors)


def test_desktop_viewport() -> None:
    with fresh_server("ff-res-") as base, browser_session() as browser:
        with open_viewer(browser, base, width=1920, height=1080) as (page, errors):
            start_session(page)
            assert page.locator("#metrics dd").count() == 12
            assert page.locator(".agent-card").count() == 3, page.locator(".agent-card").count()
            assert page.locator("#event-log").is_visible()
            assert_clean(errors)


def test_static_bundle() -> None:
    with fresh_server("ff-res-") as base:
        index = httpx.get(f"{base}/", timeout=20)
        assert index.status_code == 200
        assert 'id="app"' in index.text
        match = re.search(r'src="([^"]+\.js)"', index.text)
        assert match, "index.html has no module script"
        asset = match.group(1)
        script = httpx.get(f"{base}/{asset.lstrip('./')}", timeout=20)
        assert script.status_code == 200, (asset, script.status_code)
        assert len(script.content) > 50_000, len(script.content)
        assert "javascript" in script.headers.get("content-type", ""), script.headers


def test_unknown_route() -> None:
    with fresh_server("ff-res-") as base:
        response = httpx.get(f"{base}/no-such-page", timeout=20)
        assert response.status_code in (200, 404), response.status_code
        if response.status_code == 200:
            assert 'id="app"' in response.text
        missing = httpx.get(f"{base}/api/no-such-endpoint", timeout=20)
        assert missing.status_code == 404


def test_no_version_leak() -> None:
    with fresh_server("ff-res-") as base, browser_session() as browser:
        with open_viewer(browser, base) as (page, errors):
            content = page.content()
            assert "v0.1" not in content, "build version leaked into the viewer"
            assert "FleetForge" in content
            assert_clean(errors)


def test_dead_server_is_handled() -> None:
    tmp = Path(tempfile.mkdtemp(prefix="ff-dead-"))
    runs = tmp / "runs"
    runs.mkdir(parents=True)
    stack = ExitStack()
    base = stack.enter_context(server(runs, tmp))
    with browser_session() as browser:
        page = browser.new_page(viewport={"width": 1600, "height": 1000})
        errors: list[str] = []
        page.on("pageerror", lambda error: errors.append(f"pageerror: {error}"))
        page.add_init_script(
            "try{localStorage.setItem('fleetforge.tutorial.seen','1');}catch(e){}"
        )
        page.goto(f"{base}/", wait_until="networkidle")
        page.wait_for_function("document.querySelectorAll('#scenario option').length > 0")
        stack.close()  # the server dies while the viewer stays open
        page.click("#start")
        page.wait_for_timeout(2000)
        fatal = [line for line in errors if line.startswith("pageerror")]
        assert not fatal, fatal
        assert page.locator("#app").is_visible()
        note = page.inner_text("#status-note").lower()
        visible = page.locator("#toast").is_visible()
        assert visible or any(word in note for word in ("reach", "fail", "error")), (
            note,
            visible,
        )
        page.close()


def test_reload_mid_session() -> None:
    with fresh_server("ff-res-") as base, browser_session() as browser:
        with open_viewer(browser, base) as (page, errors):
            start_session(page)
            assert page.locator(".agent-card").count() == 3
            page.reload(wait_until="networkidle")
            page.wait_for_selector("#tick-readout")
            page.wait_for_function("document.querySelectorAll('#scenario option').length > 0")
            assert tick(page) == 0
            assert page.locator(".agent-card").count() == 0
            state = page.inner_text("#connection").strip().lower()
            assert state in ("offline", "disconnected"), state
            assert_clean(errors)


CASES = [
    Case("res-01", "viewer", "1280x800 has no overflow", test_laptop_viewport),
    Case("res-02", "viewer", "1920x1080 keeps every panel", test_desktop_viewport),
    Case("res-03", "viewer", "the served bundle is complete", test_static_bundle),
    Case("res-04", "api", "unknown routes answer predictably", test_unknown_route),
    Case("res-05", "viewer", "no build version leaks", test_no_version_leak),
    Case("res-06", "viewer", "a dead server does not break the page", test_dead_server_is_handled),
    Case("res-07", "viewer", "reload mid-session reboots the app", test_reload_mid_session),
]

if __name__ == "__main__":
    sys.exit(run_agent("frontend_resilience", "Viewer resilience", CASES))
