"""Black-box agent: the REST API (docs/09 section 7.1)."""

from __future__ import annotations

import sys
import tempfile
from contextlib import ExitStack
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common import Case, client, run_agent, run_cli, server  # noqa: E402

STACK = ExitStack()
STATE: dict[str, Any] = {}


def api() -> tuple[Any, Path]:
    if "http" not in STATE:
        tmp = Path(tempfile.mkdtemp(prefix="ff-api-"))
        runs = tmp / "runs"
        runs.mkdir(parents=True, exist_ok=True)
        STATE["runs"] = runs
        STATE["base"] = STACK.enter_context(server(runs, tmp))
        STATE["http"] = client(STATE["base"])
    return STATE["http"], STATE["runs"]


def long_episode() -> tuple[Any, Path, str]:
    http, runs = api()
    marker = runs / ".seeded"
    if not marker.exists():
        result = run_cli(
            ["run", "--scenario", "recovery_scripted", "--horizon", "1200", "--out", str(runs)],
            timeout=420,
        )
        assert result.returncode == 0, result.stdout[-600:] + result.stderr[-600:]
        marker.write_text("ok", encoding="utf-8")
    http = STATE["http"]
    listing = http.get("/api/episodes").json()
    assert listing, "no episodes recorded"
    episode_id = max(listing, key=lambda row: row["episode_id"])["episode_id"]
    return http, runs, episode_id


def test_health() -> None:
    http, _ = api()
    body = http.get("/api/health").json()
    assert body["ok"] is True
    assert "simulator_version" in body
    assert body["native_available"] is False, "health claims the native engine is ready"
    refused = http.post("/api/sessions", json={"scenario": "nominal", "backend": "native"})
    assert refused.status_code == 400, refused.status_code
    assert refused.json()["error"] == "backend"


def test_scenarios() -> None:
    http, _ = api()
    listing = http.get("/api/scenarios").json()
    assert len(listing) == 10, len(listing)
    assert {row["name"] for row in listing} >= {"nominal", "recovery_scripted"}
    for row in listing:
        detail = http.get(f"/api/scenarios/{row['name']}")
        assert detail.status_code == 200, (row["name"], detail.text)
        body = detail.json()
        assert len(body["hash"]) == 64, row["name"]
        assert body["layout"]["grid"] == {"width": 20, "height": 12}
        assert body["scenario"]["name"] == row["name"]
        assert any(item["id"] == "human" for item in body["controllers"])


def test_session_creation() -> None:
    http, _ = api()
    created = http.post(
        "/api/sessions", json={"scenario": "nominal", "overrides": {"horizon": 140}}
    )
    assert created.status_code == 200, created.text
    body = created.json()
    assert body["hello"]["type"] == "hello"
    assert body["hello"]["agents"] == ["amr_0", "amr_1", "claw_0"]
    assert len(body["frame"]["state"]) == 54
    assert body["frame"]["tick"] == 0
    http.delete(f"/api/sessions/{body['session_id']}")


def test_status_and_delete() -> None:
    http, _ = api()
    session_id = http.post("/api/sessions", json={"scenario": "nominal"}).json()["session_id"]
    status = http.get(f"/api/sessions/{session_id}").json()
    assert status["tick"] == 0 and status["running"] is False
    assert status["human_agents"] == [] and status["waiting_for"] == []
    assert http.delete(f"/api/sessions/{session_id}").status_code == 200
    assert http.get(f"/api/sessions/{session_id}").status_code == 404
    assert http.delete(f"/api/sessions/{session_id}").status_code == 404


def test_save_and_episode_listing() -> None:
    http, runs = api()
    session_id = http.post(
        "/api/sessions", json={"scenario": "nominal", "overrides": {"horizon": 140}}
    ).json()["session_id"]
    saved = http.post(f"/api/sessions/{session_id}/save")
    assert saved.status_code == 200, saved.text
    episode_id = saved.json()["episode_id"]
    assert (runs / episode_id / "manifest.json").is_file()
    listing = http.get("/api/episodes").json()
    row = next(item for item in listing if item["episode_id"] == episode_id)
    assert row["validation_ok"] is True, row
    assert row["ticks"] == 0, row
    detail = http.get(f"/api/episodes/{episode_id}").json()
    assert detail["manifest"]["episode_id"] == episode_id
    assert "summary" in detail and "boxes" in detail
    http.delete(f"/api/sessions/{session_id}")


def test_frames_and_cap() -> None:
    http, _, episode_id = long_episode()
    first = http.get(f"/api/episodes/{episode_id}/frames?start=0&stop=3").json()
    assert first["from"] == 0 and first["to"] == 3
    assert len(first["frames"]) == 3
    assert len(first["frames"][0]["state"]) == 54
    assert first["frames"][0]["tick"] == 0
    capped = http.get(f"/api/episodes/{episode_id}/frames?start=0&stop=5000").json()
    assert capped["total"] == 1201, capped["total"]
    assert len(capped["frames"]) == 1000, len(capped["frames"])
    tail = http.get(f"/api/episodes/{episode_id}/frames?start=1200&stop=1300").json()
    assert len(tail["frames"]) == 1 and tail["frames"][0]["tick"] == 1200


def test_validate() -> None:
    http, _, episode_id = long_episode()
    shallow = http.post(f"/api/episodes/{episode_id}/validate", json={"deep": False})
    assert shallow.status_code == 200
    assert shallow.json()["ok"] is True, shallow.json()
    deep = http.post(f"/api/episodes/{episode_id}/validate", json={"deep": True})
    assert deep.json()["ok"] is True, deep.json()


def test_replay() -> None:
    http, _, episode_id = long_episode()
    replay = http.post(f"/api/episodes/{episode_id}/replay")
    assert replay.status_code == 200, replay.text
    body = replay.json()
    assert body["ok"] is True, body
    assert body["ticks_compared"] >= 1200, body


def test_counterfactual() -> None:
    http, _, episode_id = long_episode()
    detail = http.get(f"/api/episodes/{episode_id}").json()
    assert detail["events"], "the scripted preset recorded no events"
    event_id = int(detail["events"][0]["event_id"])
    for mode in ("recorded", "controller:fixed_roles"):
        result = http.post(
            f"/api/episodes/{episode_id}/counterfactual",
            json={"remove": event_id, "mode": mode},
        )
        assert result.status_code == 200, result.text
        body = result.json()
        assert body["event_id"] == event_id
        assert body["mode"] == mode
        assert len(body["labels"]["stage_deficit"]) >= 1
    bad = http.post(
        f"/api/episodes/{episode_id}/counterfactual", json={"remove": 999999, "mode": "recorded"}
    )
    assert bad.status_code == 400, bad.status_code


def custom_layout() -> dict[str, Any]:
    return {
        "grid": {"width": 10, "height": 8},
        "cells": {
            "infeed_buffer": [0, 0],
            "infeed_pick": [1, 0],
            "belt_load": [2, 0],
            "belt_a": [[3, 0], [4, 0], [5, 0], [5, 1], [5, 2]],
            "belt_b": [[6, 2], [7, 2]],
            "claw_base": [8, 2],
            "staging": [9, 2],
            "staging_pick": [8, 3],
            "shelf_drop": [9, 1],
            "shelf": [[9, 0], [8, 0]],
            "obstacles": [],
        },
        "belts": [
            {"id": "belt_a", "path": [[3, 0], [4, 0], [5, 0], [5, 1], [5, 2]], "receives_from": None},
            {"id": "belt_b", "path": [[6, 2], [7, 2]], "receives_from": "belt_a"},
        ],
        "amr_starts": [[1, 2], [7, 5]],
    }


def test_custom_layout() -> None:
    http, runs = api()
    created = http.post(
        "/api/sessions",
        json={"scenario": "nominal", "overrides": {"horizon": 140}, "layout": custom_layout()},
    )
    assert created.status_code == 200, created.text
    body = created.json()
    layout_id = body["hello"]["layout"]["id"]
    assert layout_id.startswith("custom-"), layout_id
    assert body["hello"]["layout"]["cells"]["belt_a"] == custom_layout()["cells"]["belt_a"]
    assert len(body["frame"]["state"]) == 54
    session_id = body["session_id"]
    saved = http.post(f"/api/sessions/{session_id}/save").json()["episode_id"]
    assert (runs / saved / "layout.json").is_file()
    detail = http.get(f"/api/episodes/{saved}").json()
    assert detail["manifest"]["layout_id"] == layout_id, detail["manifest"].get("layout_id")
    http.delete(f"/api/sessions/{session_id}")


def test_four_amr_layout() -> None:
    http, _ = api()
    layout = custom_layout()
    layout["amr_starts"] = [[1, 2], [7, 5], [1, 5], [7, 1]]
    created = http.post(
        "/api/sessions", json={"scenario": "nominal", "overrides": {"horizon": 140}, "layout": layout}
    )
    assert created.status_code == 200, created.text
    body = created.json()
    assert body["hello"]["agents"] == ["amr_0", "amr_1", "amr_2", "amr_3", "claw_0"]
    assert len(body["frame"]["state"]) == 62, len(body["frame"]["state"])
    assert len(body["hello"]["layout"]["amr_starts"]) == 4
    episode_id = http.post(f"/api/sessions/{body['session_id']}/save").json()["episode_id"]
    detail = http.get(f"/api/episodes/{episode_id}").json()
    assert len(detail["manifest"]["seeds"]) == 4
    http.delete(f"/api/sessions/{body['session_id']}")


def test_error_codes() -> None:
    http, _ = api()
    bad_scenario = http.post("/api/sessions", json={"scenario": "not_here"})
    assert bad_scenario.status_code == 422, bad_scenario.status_code
    assert bad_scenario.json()["error"] == "scenario"
    assert http.get("/api/scenarios/not_here").status_code == 422
    assert http.get("/api/sessions/nope").status_code == 404
    assert http.get("/api/episodes/does-not-exist").status_code == 404
    traversal = http.get("/api/episodes/%2E%2E%2Fsecret")
    assert traversal.status_code in (400, 404), traversal.status_code
    bad_layout = http.post(
        "/api/sessions", json={"scenario": "nominal", "layout": {"grid": {"width": 2, "height": 2}}}
    )
    assert bad_layout.status_code in (400, 422), bad_layout.status_code


def test_session_cap() -> None:
    http, _ = api()
    created: list[str] = []
    try:
        for _ in range(8):
            response = http.post(
                "/api/sessions", json={"scenario": "nominal", "overrides": {"horizon": 140}}
            )
            assert response.status_code == 200, response.text
            created.append(response.json()["session_id"])
        ninth = http.post("/api/sessions", json={"scenario": "nominal"})
        assert ninth.status_code == 409, ninth.status_code
        assert ninth.json()["error"] == "conflict"
    finally:
        for session_id in created:
            http.delete(f"/api/sessions/{session_id}")


CASES = [
    Case("api-01", "api", "health reports version and backend", test_health),
    Case("api-02", "scenario", "all ten scenarios resolve", test_scenarios),
    Case("api-03", "api", "session creation returns hello and frame", test_session_creation),
    Case("api-04", "api", "status and delete follow the session", test_status_and_delete),
    Case("api-05", "recording", "save writes a listable episode", test_save_and_episode_listing),
    Case("api-06", "api", "frames paginate and cap at 1000", test_frames_and_cap),
    Case("api-07", "recording", "validate shallow and deep", test_validate),
    Case("api-08", "replay", "replay compares 1200 ticks", test_replay),
    Case("api-09", "replay", "counterfactual modes and bad id", test_counterfactual),
    Case("api-10", "api", "custom layout round trip", test_custom_layout),
    Case("api-11", "api", "four AMR layout runs at 62 cells", test_four_amr_layout),
    Case("api-12", "api", "error codes are specific", test_error_codes),
    Case("api-13", "api", "the ninth session is refused", test_session_cap),
]

if __name__ == "__main__":
    try:
        code = run_agent("backend_api", "REST API", CASES)
    finally:
        if "http" in STATE:
            STATE["http"].close()
        STACK.close()
    sys.exit(code)
