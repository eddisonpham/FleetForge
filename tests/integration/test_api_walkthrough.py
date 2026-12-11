"""Blackbox API walkthrough: every public endpoint and socket command in one run."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from fleetforge.server.app import create_app


@pytest.fixture()
def client(tmp_path: Path) -> TestClient:
    return TestClient(create_app(tmp_path))


def _wait_type(socket, kind: str) -> dict:
    for _ in range(600):
        message = socket.receive_json()
        if message["type"] == kind:
            return message
    raise AssertionError(f"no {kind} message")


def _wait_frame(socket, tick: int = 0) -> dict:
    for _ in range(600):
        message = socket.receive_json()
        if message["type"] == "frame" and message["tick"] >= tick:
            return message
    raise AssertionError(f"no frame at tick {tick}")


def test_api_walkthrough(client: TestClient, tmp_path: Path) -> None:
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["ok"] is True

    listing = client.get("/api/scenarios")
    assert listing.status_code == 200
    names = [row["name"] for row in listing.json()]
    assert len(names) == 10
    for name in names:
        detail = client.get(f"/api/scenarios/{name}")
        assert detail.status_code == 200, name
        body = detail.json()
        assert len(body["hash"]) == 64
        assert body["layout"]["grid"] == {"width": 20, "height": 12}
        assert body["scenario"]["name"] == name

    created = client.post(
        "/api/sessions",
        json={
            "scenario": "nominal",
            "overrides": {"horizon": 200},
            "controllers": {
                "amr_0": "fixed_roles",
                "amr_1": "fixed_roles",
                "claw_0": "fixed_roles",
            },
            "human_wait": True,
        },
    )
    assert created.status_code == 200, created.text
    session = created.json()
    session_id = session["session_id"]
    assert session["hello"]["type"] == "hello"
    assert len(session["frame"]["state"]) == 54

    status = client.get(f"/api/sessions/{session_id}").json()
    assert status["tick"] == 0 and status["running"] is False

    with client.websocket_connect(f"/ws/sessions/{session_id}") as socket:
        assert socket.receive_json()["type"] == "hello"
        assert socket.receive_json()["type"] == "frame"

        socket.send_json({"type": "set_speed", "speed": 30})
        socket.send_json({"type": "play"})
        frame = _wait_frame(socket, 10)
        socket.send_json({"type": "pause"})

        socket.send_json({"type": "take_control", "agent": "amr_0"})
        control = _wait_type(socket, "control")
        assert control == {"type": "control", "agent": "amr_0", "controller": "human"}

        socket.send_json({"type": "human_action", "agent": "amr_0", "action": 1})
        socket.send_json({"type": "step"})
        stepped = _wait_type(socket, "frame")
        assert stepped["tick"] > frame["tick"]
        assert stepped["actions"]["amr_0"]["action"] == 1

        socket.send_json({"type": "release_control", "agent": "amr_0"})
        released = _wait_type(socket, "control")
        assert released["controller"] == "fixed_roles"

        socket.send_json(
            {"type": "inject_event", "type_name": "belt_jam", "target": "belt_a", "duration": 6}
        )
        injected = _wait_type(socket, "injected")
        event_id = injected["event"]["event_id"]
        socket.send_json({"type": "step"})
        active = _wait_type(socket, "frame")
        assert event_id in active["active_events"]

        socket.send_json(
            {"type": "inject_event", "type_name": "belt_jam", "target": "claw", "duration": 4}
        )
        rejected = _wait_type(socket, "event_rejected")
        assert rejected["reason"] == "ineligible_target"

    saved = client.post(f"/api/sessions/{session_id}/save")
    assert saved.status_code == 200
    episode_id = saved.json()["episode_id"]

    episodes = client.get("/api/episodes").json()
    assert any(row["episode_id"] == episode_id for row in episodes)
    row = next(item for item in episodes if item["episode_id"] == episode_id)
    assert row["validation_ok"] is True, row

    detail = client.get(f"/api/episodes/{episode_id}").json()
    assert detail["manifest"]["episode_id"] == episode_id
    assert detail["events"]
    assert detail["summary"]["ticks"] >= 10

    frames = client.get(f"/api/episodes/{episode_id}/frames?start=0&stop=4").json()
    assert frames["total"] >= 10
    assert len(frames["frames"]) == min(4, frames["total"])
    assert len(frames["frames"][0]["state"]) == 54

    shallow = client.post(f"/api/episodes/{episode_id}/validate", json={"deep": False}).json()
    assert shallow["ok"] is True
    deep = client.post(f"/api/episodes/{episode_id}/validate", json={"deep": True}).json()
    assert deep["ok"] is True

    replay = client.post(f"/api/episodes/{episode_id}/replay").json()
    assert replay["ok"] is True
    assert replay["ticks_compared"] >= 10

    counterfactual = client.post(
        f"/api/episodes/{episode_id}/counterfactual",
        json={"remove": event_id, "mode": "recorded"},
    )
    assert counterfactual.status_code == 200
    assert counterfactual.json()["event_id"] == event_id

    closed = client.delete(f"/api/sessions/{session_id}")
    assert closed.status_code == 200
    assert client.get(f"/api/sessions/{session_id}").status_code == 404

    assert client.post("/api/sessions", json={"scenario": "nope"}).status_code == 422
    assert client.get("/api/episodes/does-not-exist").status_code == 404
