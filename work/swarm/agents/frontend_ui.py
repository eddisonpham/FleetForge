"""Black-box agent: the viewer, driven in Chromium like a person would."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common import (  # noqa: E402
    Case,
    assert_clean,
    browser_session,
    fresh_server,
    open_viewer,
    run_agent,
    start_session,
    tick,
    wait_tick,
)

EVENT_TYPES = (
    "belt_slowdown",
    "belt_jam",
    "claw_grasp_failure",
    "claw_payload_drop",
    "amr_unavailable",
    "demand_surge",
    "sensor_dropout",
)


def first_option(page: Any, selector: str) -> str:
    value = page.eval_on_selector(selector, "el => el.options[0] ? el.options[0].value : ''")
    assert value, f"{selector} has no options"
    return str(value)


def inject(page: Any, event_type: str, duration: int = 4, target: str | None = None) -> None:
    page.select_option("#inj-type", event_type)
    page.wait_for_function("document.querySelectorAll('#inj-target option').length > 0")
    page.select_option("#inj-target", target or first_option(page, "#inj-target"))
    page.fill("#inj-duration", str(duration))
    page.click("#inj-submit")


def run_and_save(page: Any) -> None:
    start_session(page)
    inject(page, "belt_jam", 6, "belt_a")
    page.wait_for_function("document.querySelector('#event-count').textContent !== '0'", timeout=15000)
    page.click("#play")
    wait_tick(page, 8)
    page.click("#pause")
    page.click("#save")
    page.wait_for_function(
        "document.querySelector('#replay-status').textContent.includes('recorded episode')",
        timeout=30000,
    )


def open_replay(page: Any) -> None:
    page.click("#mode-replay")
    page.wait_for_selector("#replay-panel:not([hidden])")
    page.wait_for_function("document.querySelectorAll('#episode option').length > 0", timeout=20000)
    page.select_option("#episode", first_option(page, "#episode"))
    page.click("#load-episode")
    page.wait_for_function("Number(document.querySelector('#scrubber').max) > 0", timeout=20000)


def test_load() -> None:
    with fresh_server("ff-ui-") as base, browser_session() as browser:
        with open_viewer(browser, base) as (page, errors):
            assert "FleetForge" in page.title(), page.title()
            assert page.inner_text("#tick-readout") == "T+0000"
            assert page.locator("#scenario option").count() == 10
            assert page.locator("#agent-list").count() == 1
            assert_clean(errors)


def test_tutorial() -> None:
    with fresh_server("ff-ui-") as base, browser_session() as browser:
        with open_viewer(browser, base, tutorial=True) as (page, errors):
            page.wait_for_selector("#tutorial:not([hidden])", timeout=15000)
            assert "Quick start" in page.inner_text("#tutorial")
            page.click("#tutorial-next")
            page.click("#tutorial-next")
            assert "PAGE 3" in page.inner_text("#tutorial").upper()
            page.click("#tutorial-skip")
            page.wait_for_selector("#tutorial", state="hidden")
            assert_clean(errors)


def test_demo_drawer() -> None:
    with fresh_server("ff-ui-") as base, browser_session() as browser:
        with open_viewer(browser, base) as (page, errors):
            page.click("#open-demos")
            page.wait_for_selector("#demo-drawer.open")
            assert page.locator(".demo-card").count() == 9
            for index in range(3):
                assert page.locator(".demo-card").nth(index).locator(".demo-title").inner_text()
            page.keyboard.press("Escape")
            page.wait_for_selector("#demo-drawer:not(.open)")
            assert_clean(errors)


def test_start_session() -> None:
    with fresh_server("ff-ui-") as base, browser_session() as browser:
        with open_viewer(browser, base) as (page, errors):
            start_session(page)
            assert page.inner_text("#run-state").strip().lower() == "paused"
            assert page.locator(".agent-card").count() == 3
            assert page.locator("#metrics dt").count() == 12
            assert page.locator("#metrics dd").count() == 12
            assert tick(page) == 0
            assert_clean(errors)


def test_play_pause() -> None:
    with fresh_server("ff-ui-") as base, browser_session() as browser:
        with open_viewer(browser, base) as (page, errors):
            start_session(page)
            page.click("#play")
            assert page.inner_text("#run-state").strip().lower() == "running"
            wait_tick(page, 6)
            page.click("#pause")
            page.wait_for_timeout(300)
            paused_at = tick(page)
            page.wait_for_timeout(700)
            assert tick(page) == paused_at, "tick advanced after pause"
            assert_clean(errors)


def test_step() -> None:
    with fresh_server("ff-ui-") as base, browser_session() as browser:
        with open_viewer(browser, base) as (page, errors):
            start_session(page)
            for _ in range(3):
                page.click("#step")
                page.wait_for_timeout(250)
            wait_tick(page, 3, timeout=10000)
            assert tick(page) >= 3
            assert_clean(errors)


def test_reset() -> None:
    with fresh_server("ff-ui-") as base, browser_session() as browser:
        with open_viewer(browser, base) as (page, errors):
            start_session(page)
            page.click("#play")
            wait_tick(page, 4)
            page.click("#pause")
            page.click("#reset")
            page.wait_for_function(
                "document.querySelector('#tick-readout').textContent === 'T+0000'", timeout=15000
            )
            assert page.inner_text("#run-state").strip().lower() == "paused"
            assert_clean(errors)


def test_speed() -> None:
    with fresh_server("ff-ui-") as base, browser_session() as browser:
        with open_viewer(browser, base) as (page, errors):
            start_session(page)
            page.select_option("#speed", "30")
            assert page.input_value("#speed") == "30"
            page.click("#play")
            page.wait_for_timeout(1500)
            advanced = tick(page)
            assert advanced >= 8, f"only {advanced} ticks in 1.5 s at 30x"
            page.click("#pause")
            assert_clean(errors)


def test_inject_belt_jam() -> None:
    with fresh_server("ff-ui-") as base, browser_session() as browser:
        with open_viewer(browser, base) as (page, errors):
            start_session(page)
            inject(page, "belt_jam", 8, "belt_a")
            page.wait_for_function(
                "document.querySelector('#event-log').textContent.includes('belt jam')",
                timeout=15000,
            )
            assert "belt_a" in page.inner_text("#event-log")
            assert page.locator("#timeline .timeline-event").count() >= 1
            assert_clean(errors)


def test_inject_every_fault_type() -> None:
    with fresh_server("ff-ui-") as base, browser_session() as browser:
        with open_viewer(browser, base) as (page, errors):
            start_session(page)
            for event_type in EVENT_TYPES:
                inject(page, event_type, 2)
                page.wait_for_timeout(150)
                page.click("#step")
                page.wait_for_timeout(80)
                page.click("#step")
                page.wait_for_timeout(80)
            count = int(page.inner_text("#event-count"))
            assert count == 7, f"only {count} of 7 fault types landed"
            families = page.eval_on_selector_all(
                "#event-log li", "rows => rows.map(row => row.dataset.family)"
            )
            assert len(set(families)) >= 4, families
            assert_clean(errors)


def test_duplicate_injection_is_refused() -> None:
    with fresh_server("ff-ui-") as base, browser_session() as browser:
        with open_viewer(browser, base) as (page, errors):
            start_session(page)
            inject(page, "belt_jam", 20, "belt_a")
            page.wait_for_function("document.querySelector('#event-count').textContent === '1'")
            inject(page, "belt_jam", 20, "belt_a")
            page.wait_for_timeout(700)
            assert page.inner_text("#event-count").strip() == "1", page.inner_text("#event-count")
            assert_clean(errors)


def test_human_control() -> None:
    with fresh_server("ff-ui-") as base, browser_session() as browser:
        with open_viewer(browser, base) as (page, errors):
            start_session(page)
            page.click(".agent-card[data-agent='amr_0']")
            page.wait_for_selector(".agent-card[data-agent='amr_0'].yours")
            page.keyboard.press("KeyW")
            page.keyboard.press("Space")
            page.click("#step")
            page.wait_for_timeout(400)
            assert page.locator(".agent-card[data-agent='amr_0'].yours").count() == 1
            page.click(".agent-card[data-agent='amr_0']")
            page.wait_for_timeout(300)
            assert page.locator(".agent-card[data-agent='amr_0'].yours").count() == 0
            assert_clean(errors)


def test_human_wait_mode() -> None:
    with fresh_server("ff-ui-") as base, browser_session() as browser:
        with open_viewer(browser, base) as (page, errors):
            start_session(page)
            page.click(".agent-card[data-agent='amr_0']")
            page.wait_for_selector(".agent-card[data-agent='amr_0'].yours")
            page.click("#play")
            page.wait_for_timeout(900)
            assert tick(page) == 0, f"ran without a human action: tick {tick(page)}"
            page.keyboard.press("Space")
            wait_tick(page, 1, timeout=15000)
            page.click("#pause")
            assert_clean(errors)


def test_keyboard_does_not_hijack_inputs() -> None:
    with fresh_server("ff-ui-") as base, browser_session() as browser:
        with open_viewer(browser, base) as (page, errors):
            start_session(page)
            page.click(".advanced summary")
            page.click("#seed")
            page.keyboard.press("KeyW")
            page.keyboard.press("KeyE")
            assert page.locator(".agent-card.controlled").count() == 0
            assert page.locator(".agent-card.yours").count() == 0
            assert_clean(errors)


def test_save_lists_an_episode() -> None:
    with fresh_server("ff-ui-") as base, browser_session() as browser:
        with open_viewer(browser, base) as (page, errors):
            run_and_save(page)
            page.click("#mode-replay")
            page.wait_for_selector("#replay-panel:not([hidden])")
            page.wait_for_function("document.querySelectorAll('#episode option').length > 0")
            assert_clean(errors)


def test_replay_load_and_scrub() -> None:
    with fresh_server("ff-ui-") as base, browser_session() as browser:
        with open_viewer(browser, base) as (page, errors):
            run_and_save(page)
            open_replay(page)
            page.eval_on_selector(
                "#scrubber",
                "el => { el.value = String(Math.floor(Number(el.max) / 2));"
                " el.dispatchEvent(new Event('input', { bubbles: true })); }",
            )
            page.wait_for_function(
                "document.querySelector('#tick-readout').textContent !== 'T+0000'", timeout=10000
            )
            assert_clean(errors)


def test_replay_verify() -> None:
    with fresh_server("ff-ui-") as base, browser_session() as browser:
        with open_viewer(browser, base) as (page, errors):
            run_and_save(page)
            open_replay(page)
            page.click("#verify")
            page.wait_for_function(
                "document.querySelector('#replay-status').textContent.includes('Replay verified')",
                timeout=30000,
            )
            assert_clean(errors)


def test_counterfactual_from_replay() -> None:
    with fresh_server("ff-ui-") as base, browser_session() as browser:
        with open_viewer(browser, base) as (page, errors):
            run_and_save(page)
            open_replay(page)
            page.wait_for_function("document.querySelectorAll('#cf-event option').length > 0")
            page.select_option("#cf-event", first_option(page, "#cf-event"))
            page.click("#cf-run")
            page.wait_for_function(
                "document.querySelector('#replay-status').textContent.includes('divergence')",
                timeout=30000,
            )
            assert_clean(errors)


def test_fault_overlay_and_canvas() -> None:
    with fresh_server("ff-ui-") as base, browser_session() as browser:
        with open_viewer(browser, base) as (page, errors):
            start_session(page)
            assert page.is_checked("#show-faults")
            page.click("label.switch")
            assert not page.is_checked("#show-faults")
            page.click("label.switch")
            assert page.is_checked("#show-faults")
            shot = page.locator("#scene").screenshot()
            assert len(shot) > 20_000, len(shot)
            assert page.locator("#scene").is_visible()
            assert_clean(errors)


CASES = [
    Case("ui-01", "viewer", "the viewer boots cleanly", test_load),
    Case("ui-02", "viewer", "the guide opens, pages and closes", test_tutorial),
    Case("ui-03", "viewer", "nine example runs, escape closes", test_demo_drawer),
    Case("ui-04", "viewer", "start paints agents and metrics", test_start_session),
    Case("ui-05", "viewer", "play advances and pause holds", test_play_pause),
    Case("ui-06", "viewer", "step advances one tick", test_step),
    Case("ui-07", "viewer", "reset returns to tick zero", test_reset),
    Case("ui-08", "viewer", "30x speed advances quickly", test_speed),
    Case("ui-09", "disruptions", "belt jam lands in log and timeline", test_inject_belt_jam),
    Case("ui-10", "disruptions", "all seven fault types can be injected", test_inject_every_fault_type),
    Case("ui-11", "disruptions", "a duplicate fault is refused", test_duplicate_injection_is_refused),
    Case("ui-12", "controllers", "take and release a robot", test_human_control),
    Case("ui-13", "controllers", "wait mode holds until a key", test_human_wait_mode),
    Case("ui-14", "viewer", "typing does not move robots", test_keyboard_does_not_hijack_inputs),
    Case("ui-15", "recording", "save lists the episode for replay", test_save_lists_an_episode),
    Case("ui-16", "replay", "load and scrub a recorded episode", test_replay_load_and_scrub),
    Case("ui-17", "replay", "verify replay from the panel", test_replay_verify),
    Case("ui-18", "replay", "counterfactual runs from the panel", test_counterfactual_from_replay),
    Case("ui-19", "viewer", "fault overlay toggles, scene renders", test_fault_overlay_and_canvas),
]

if __name__ == "__main__":
    sys.exit(run_agent("frontend_ui", "Viewer, as a user", CASES))
