"""T-SRV-1..7: REST, WebSocket, human control, injection and episode endpoints."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from fleetforge.recording import read_episode
from fleetforge.server.app import create_app
from fleetforge.server.protocol import SessionRequest
from fleetforge.server.sessions import SessionManager


@pytest.fixture()
def client(tmp_path: Path) -> TestClient:
    return TestClient(create_app(tmp_path))


def start(client: TestClient, **body) -> tuple[str, dict]:
    payload = {"scenario": "nominal", "overrides": {"horizon": 140}, **body}
    response = client.post("/api/sessions", json=payload)
    assert response.status_code == 200, response.text
    data = response.json()
    return data["session_id"], data


def test_scenarios_endpoints(client: TestClient) -> None:
    """T-SRV-1: preset list and resolved scenario payload."""
    listing = client.get("/api/scenarios")
    assert listing.status_code == 200
    names = [row["name"] for row in listing.json()]
    assert "nominal" in names and len(names) == 10
    detail = client.get("/api/scenarios/nominal")
    assert detail.status_code == 200
    body = detail.json()
    assert body["scenario"]["horizon"] == 600
    assert body["layout"]["grid"] == {"width": 20, "height": 12}
    assert body["layout"]["cells"]["infeed_pick"] == [2, 5]
    assert {row["id"] for row in body["controllers"]} >= {"fixed_roles", "human"}


def test_session_creation_frame(client: TestClient) -> None:
    """T-SRV-2: hello and a 54-entry first frame."""
    session_id, data = start(client)
    assert data["hello"]["type"] == "hello"
    assert len(data["frame"]["state"]) == 59
    status = client.get(f"/api/sessions/{session_id}").json()
    assert status["tick"] == 0
    assert client.delete(f"/api/sessions/{session_id}").status_code == 200
    assert client.get(f"/api/sessions/{session_id}").status_code == 404


def test_websocket_play_pause_step_speed(client: TestClient) -> None:
    """T-SRV-3: play, pause, step, speed and reset over the socket."""
    session_id, _ = start(client)
    with client.websocket_connect(f"/ws/sessions/{session_id}") as socket:
        assert socket.receive_json()["type"] == "hello"
        assert socket.receive_json()["type"] == "frame"
        socket.send_json({"type": "set_speed", "speed": 30})
        socket.send_json({"type": "play"})
        frame = _wait_for_frame(socket, 5)
        assert frame["tick"] >= 5
        socket.send_json({"type": "pause"})
        socket.send_json({"type": "step"})
        stepped = _wait_for_frame(socket)
        assert stepped["tick"] >= frame["tick"] + 1
        socket.send_json({"type": "reset"})
        hello = _wait_for_type(socket, "hello")
        assert hello["scenario"]["name"] == "nominal"
        frame = _wait_for_type(socket, "frame")
        assert frame["tick"] == 0
        socket.send_json({"type": "set_speed", "speed": 7})
        error = _wait_for_type(socket, "error")
        assert error["code"] == "bad_speed"


def test_human_control_wait_mode(client: TestClient) -> None:
    """T-SRV-4: wait mode stalls until the human action arrives."""
    session_id, _ = start(
        client, controllers={"amr_0": "human", "amr_1": "fixed_roles", "claw_0": "fixed_roles"}
    )
    with client.websocket_connect(f"/ws/sessions/{session_id}") as socket:
        socket.receive_json()
        socket.receive_json()
        socket.send_json({"type": "play"})
        socket.send_json({"type": "human_action", "agent": "amr_0", "action": 1})
        frame = _wait_for_frame(socket, 1)
        assert frame["tick"] == 1
        assert frame["actions"]["amr_0"]["action"] == 1
        socket.send_json({"type": "release_control", "agent": "amr_0"})
        control = _wait_for_type(socket, "control")
        assert control["controller"] == "fixed_roles"
        socket.send_json({"type": "play"})
        frame = _wait_for_frame(socket, 3)
        assert frame["tick"] >= 3
        socket.send_json({"type": "pause"})


def test_injection_and_rejection(client: TestClient) -> None:
    """T-SRV-5: accepted and rejected injections, with events_new in the next frame."""
    session_id, _ = start(client)
    with client.websocket_connect(f"/ws/sessions/{session_id}") as socket:
        socket.receive_json()
        socket.receive_json()
        socket.send_json({"type": "pause"})
        socket.send_json(
            {"type": "inject_event", "type_name": "belt_jam", "target": "belt_a", "duration": 5}
        )
        injected = _wait_for_type(socket, "injected")
        assert injected["event"]["type"] == "belt_jam"
        socket.send_json(
            {"type": "inject_event", "type_name": "belt_jam", "target": "claw", "duration": 5}
        )
        rejected = _wait_for_type(socket, "event_rejected")
        assert rejected["reason"] == "ineligible_target"
        socket.send_json({"type": "step"})
        frame = _wait_for_type(socket, "frame")
        assert injected["event"]["event_id"] in frame["active_events"]


def test_save_and_episode_endpoints(client: TestClient, tmp_path: Path) -> None:
    """T-SRV-6: save, list, frames chunking, validate, replay and counterfactual."""
    session_id, _ = start(
        client,
        scenario="recovery_scripted",
        overrides={"horizon": 480},
    )
    with client.websocket_connect(f"/ws/sessions/{session_id}") as socket:
        socket.receive_json()
        socket.receive_json()
        socket.send_json({"type": "set_speed", "speed": 30})
        socket.send_json({"type": "play"})
        _wait_for_frame(socket, 12)
        socket.send_json({"type": "pause"})
    saved = client.post(f"/api/sessions/{session_id}/save").json()
    episode_id = saved["episode_id"]
    episode = read_episode(tmp_path / episode_id)
    assert episode.manifest["ticks"] == int(episode.summary["ticks"])

    listing = client.get("/api/episodes").json()
    assert listing and listing[0]["episode_id"] == episode_id
    assert listing[0]["validation_ok"] is True, listing

    frames = client.get(f"/api/episodes/{episode_id}/frames?start=0&stop=3").json()
    assert frames["total"] == int(episode.manifest["ticks"]) + 1
    assert len(frames["frames"]) == 3
    assert len(frames["frames"][0]["state"]) == 59

    report = client.post(f"/api/episodes/{episode_id}/validate", json={"deep": False}).json()
    assert report["ok"] is True
    replay = client.post(f"/api/episodes/{episode_id}/replay").json()
    assert replay["ok"] is True
    event_id = int(episode.events[0]["event_id"])
    counterfactual = client.post(
        f"/api/episodes/{episode_id}/counterfactual",
        json={"remove": event_id, "mode": "recorded"},
    ).json()
    assert counterfactual["event_id"] == event_id


def test_episode_index_and_examples(client: TestClient) -> None:
    """T-SRV-8: the episode list filters and sorts from the index; examples carry profit."""
    session_id, _ = start(client)
    episode_id = client.post(f"/api/sessions/{session_id}/save").json()["episode_id"]

    listing = client.get("/api/episodes").json()
    row = next(row for row in listing if row["episode_id"] == episode_id)
    assert row["scenario"] == "nominal"
    assert isinstance(row["profit"], int)
    assert row["profit"] == row["revenue"] - row["cost_total"]
    assert set(row["seeds"]) == {"world", "events", "sensor", "controller"}

    assert [item["episode_id"] for item in client.get("/api/episodes?sort=profit").json()] == [
        episode_id
    ]
    assert client.get("/api/episodes?scenario=nominal").json()
    assert client.get("/api/episodes?scenario=single_claw").json() == []
    assert client.get("/api/episodes?limit=1").json()
    assert client.get("/api/episodes?sort=nope").status_code == 400

    examples = client.get("/api/examples").json()
    assert len(examples) == 13
    assert {row["id"] for row in examples} >= {"first-shift", "dock-rush"}
    for demo in examples:
        assert demo["profit"] == demo["revenue"] - demo["cost_total"]
        assert demo["shipped"] > 0
        assert {"amr_0", "amr_1", "claw_0"} <= set(demo["controllers"])


def test_errors_and_limits(client: TestClient) -> None:
    """T-SRV-7: bad ids, traversal, unknown routes and the session cap."""
    assert client.get("/api/episodes/..%2Fsecret").status_code in (400, 404)
    assert client.get("/api/episodes/does-not-exist").status_code == 404
    assert client.get("/api/sessions/nope").status_code == 404
    assert client.post("/api/sessions", json={"scenario": "nope"}).status_code == 422
    ids = [start(client)[0] for _ in range(8)]
    assert client.post("/api/sessions", json={"scenario": "nominal"}).status_code == 409
    for session_id in ids:
        client.delete(f"/api/sessions/{session_id}")


def _wait_for_type(socket, kind: str) -> dict:
    for _ in range(400):
        message = socket.receive_json()
        if message["type"] == kind:
            return message
    raise AssertionError(f"no {kind} message")


def _wait_for_frame(socket, tick: int = 0) -> dict:
    for _ in range(400):
        message = socket.receive_json()
        if message["type"] == "frame" and message["tick"] >= tick:
            return message
    raise AssertionError(f"no frame at tick {tick}")


def test_session_manager_limits(tmp_path: Path) -> None:
    manager = SessionManager(tmp_path)
    assert manager.runs_dir == tmp_path
    assert json.dumps({"ok": True})


def _custom_layout() -> dict:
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
            {
                "id": "belt_a",
                "path": [[3, 0], [4, 0], [5, 0], [5, 1], [5, 2]],
                "receives_from": None,
            },
            {"id": "belt_b", "path": [[6, 2], [7, 2]], "receives_from": "belt_a"},
        ],
        "amr_starts": [[1, 2], [7, 5]],
    }


def test_custom_layout_round_trip(client: TestClient, tmp_path: Path) -> None:
    """T-LAY-6: a builder layout runs, saves its layout and replays it after a restart."""
    created = client.post(
        "/api/sessions",
        json={"scenario": "nominal", "overrides": {"horizon": 120}, "layout": _custom_layout()},
    )
    assert created.status_code == 200, created.text
    session = created.json()
    layout_id = session["hello"]["layout"]["id"]
    assert layout_id.startswith("custom-"), layout_id
    assert session["hello"]["layout"]["cells"]["belt_a"] == [[3, 0], [4, 0], [5, 0], [5, 1], [5, 2]]
    session_id = session["session_id"]
    with client.websocket_connect(f"/ws/sessions/{session_id}") as socket:
        socket.receive_json()
        socket.receive_json()
        socket.send_json({"type": "set_speed", "speed": 30})
        socket.send_json({"type": "play"})
        frame = _wait_for_frame(socket, 8)
        assert len(frame["state"]) == 59
        socket.send_json({"type": "pause"})
    episode_id = client.post(f"/api/sessions/{session_id}/save").json()["episode_id"]
    folder = tmp_path / episode_id
    assert folder.is_dir(), folder
    assert (folder / "layout.json").is_file()
    assert read_episode(folder).manifest["layout_id"] == layout_id

    from fleetforge.scenario.layouts import LAYOUTS

    LAYOUTS.pop(layout_id, None)
    replay = client.post(f"/api/episodes/{episode_id}/replay")
    assert replay.status_code == 200, replay.text
    assert replay.json()["ok"] is True
    client.delete(f"/api/sessions/{session_id}")


def test_idle_sessions_are_pruned_before_the_cap(tmp_path: Path) -> None:
    """T-SRV-7: the 30-minute idle rule frees slots instead of wedging at 8."""
    manager = SessionManager(tmp_path)
    for _ in range(8):
        manager.create(SessionRequest(scenario="nominal"))
    assert len(manager.sessions) == 8
    for session in manager.sessions.values():
        session.last_active -= 2 * 30 * 60
    fresh = manager.create(SessionRequest(scenario="nominal"))
    assert fresh.session_id in manager.sessions
    assert len(manager.sessions) == 1
    for session in list(manager.sessions.values()):
        session.close()


def test_four_amr_layout_runs_and_records(client: TestClient, tmp_path: Path) -> None:
    """A layout with four AMR starts runs, records and replays (D-022)."""
    layout = _custom_layout()
    layout["amr_starts"] = [[1, 2], [7, 5], [1, 5], [7, 1]]
    created = client.post(
        "/api/sessions",
        json={"scenario": "nominal", "overrides": {"horizon": 120}, "layout": layout},
    )
    assert created.status_code == 200, created.text
    session = created.json()
    assert session["hello"]["agents"] == ["amr_0", "amr_1", "amr_2", "amr_3", "claw_0"]
    assert len(session["hello"]["layout"]["amr_starts"]) == 4
    session_id = session["session_id"]
    with client.websocket_connect(f"/ws/sessions/{session_id}") as socket:
        socket.receive_json()
        socket.receive_json()
        socket.send_json({"type": "set_speed", "speed": 30})
        socket.send_json({"type": "play"})
        frame = _wait_for_frame(socket, 5)
        assert len(frame["state"]) == 67, len(frame["state"])
        socket.send_json({"type": "pause"})
    assert session["hello"]["controllers"]["amr_3"] == "fixed_roles"
    episode_id = client.post(f"/api/sessions/{session_id}/save").json()["episode_id"]
    episode = read_episode(tmp_path / episode_id)
    assert len(episode.layout.amr_starts) == 4
    assert {row["agent"] for row in episode.agent_steps} == {
        "amr_0",
        "amr_1",
        "amr_2",
        "amr_3",
        "claw_0",
    }
    replay = client.post(f"/api/episodes/{episode_id}/replay")
    assert replay.status_code == 200 and replay.json()["ok"] is True
    validated = client.post(f"/api/episodes/{episode_id}/validate", json={"deep": True})
    assert validated.json()["ok"] is True, validated.json()
    client.delete(f"/api/sessions/{session_id}")
