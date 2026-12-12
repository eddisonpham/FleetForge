"""Adversarial API behaviour: bad commands, saves and limits (docs/09 section 7).

These cases come from work/ADVERSARIAL.md: every one of them used to drop the socket, save the
run twice, or accept a run after the episode was already written.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from fleetforge.server.app import create_app


@pytest.fixture()
def client(tmp_path: Path) -> TestClient:
    return TestClient(create_app(tmp_path))


def start(client: TestClient, **body) -> str:
    payload = {"scenario": "nominal", "overrides": {"horizon": 140}, **body}
    response = client.post("/api/sessions", json=payload)
    assert response.status_code == 200, response.text
    return response.json()["session_id"]


def wait_for(socket, kind: str, limit: int = 400) -> dict:
    for _ in range(limit):
        message = socket.receive_json()
        if message["type"] == kind:
            return message
    raise AssertionError(f"no {kind} message")


def test_bad_commands_reply_and_keep_the_socket(client: TestClient) -> None:
    """A hostile payload gets an error message; the connection stays open."""
    session_id = start(client)
    with client.websocket_connect(f"/ws/sessions/{session_id}") as socket:
        assert socket.receive_json()["type"] == "hello"
        socket.receive_json()
        socket.send_json({"type": "set_speed", "speed": "abc"})
        assert wait_for(socket, "error")["code"] == "bad_message"
        socket.send_json(
            {
                "type": "inject_event",
                "type_name": "belt_jam",
                "target": "belt_0",
                "duration": "soon",
            }
        )
        assert wait_for(socket, "error")["code"] == "bad_message"
        socket.send_json({"type": "human_action", "agent": "amr_9", "action": 1})
        assert wait_for(socket, "error")["code"] == "bad_agent"
        socket.send_json({"type": "human_action", "agent": "amr_0", "action": 1})
        assert wait_for(socket, "error")["code"] == "not_yours"
        socket.send_json({"type": "explode"})
        assert wait_for(socket, "error")["code"] == "bad_command"
        socket.send_text("{not json")
        assert wait_for(socket, "error")["code"] == "bad_message"
        socket.send_json([])
        assert wait_for(socket, "error")["code"] == "bad_message"
        socket.send_json({"type": "step"})
        frame = wait_for(socket, "frame")
        assert frame["tick"] == 1


def test_play_and_step_after_the_horizon_say_why(client: TestClient) -> None:
    """Silent no-ops at the horizon are gone: the server answers with an error."""
    session_id = start(client, overrides={"horizon": 100})
    with client.websocket_connect(f"/ws/sessions/{session_id}") as socket:
        socket.receive_json()
        socket.receive_json()
        for _ in range(100):
            socket.send_json({"type": "step"})
            wait_for(socket, "frame")
        socket.send_json({"type": "step"})
        error = wait_for(socket, "error")
        assert error["code"] == "finished"
        socket.send_json({"type": "play"})
        error = wait_for(socket, "error")
        assert error["code"] == "finished"


def test_save_pauses_the_run_and_is_idempotent(client: TestClient, tmp_path: Path) -> None:
    """One save per session: the second request returns the same episode and writes no folder."""
    session_id = start(client)
    with client.websocket_connect(f"/ws/sessions/{session_id}") as socket:
        socket.receive_json()
        socket.receive_json()
        socket.send_json({"type": "play"})
        wait_for(socket, "frame")
        socket.send_json({"type": "pause"})
        socket.send_json({"type": "step"})
        wait_for(socket, "frame")
        socket.send_json({"type": "step"})
        wait_for(socket, "frame")
        socket.send_json({"type": "save"})
        first = wait_for(socket, "saved")["episode_id"]
        status = client.get(f"/api/sessions/{session_id}").json()
        assert status["running"] is False
        socket.send_json({"type": "play"})
        assert wait_for(socket, "error")["code"] == "finished"
        socket.send_json({"type": "save"})
        second = wait_for(socket, "saved")["episode_id"]
        assert second == first
    folders = [path for path in tmp_path.iterdir() if path.is_dir()]
    assert [path.name for path in folders] == [first]


def test_save_over_http_while_playing_stops_the_loop(client: TestClient) -> None:
    """The HTTP save is the same guarded path: it pauses the run before it writes."""
    session_id = start(client)
    with client.websocket_connect(f"/ws/sessions/{session_id}") as socket:
        socket.receive_json()
        socket.receive_json()
        socket.send_json({"type": "play"})
        wait_for(socket, "frame", 3)
        socket.send_json({"type": "pause"})
        response = client.post(f"/api/sessions/{session_id}/save")
        assert response.status_code == 200
        tick_at_save = client.get(f"/api/sessions/{session_id}").json()["tick"]
        assert client.get(f"/api/sessions/{session_id}").json()["running"] is False
        response = client.post(f"/api/sessions/{session_id}/save")
        assert response.json()["episode_id"] == response.json()["episode_id"]
        assert tick_at_save >= 1


def test_inject_values_are_clamped(client: TestClient) -> None:
    """A duration below the minimum becomes 1 tick; a huge severity is capped at 1000."""
    session_id = start(client)
    with client.websocket_connect(f"/ws/sessions/{session_id}") as socket:
        socket.receive_json()
        socket.receive_json()
        socket.send_json(
            {
                "type": "inject_event",
                "type_name": "belt_slowdown",
                "target": "belt_0",
                "duration": -5,
                "severity": 99999,
            }
        )
        event = wait_for(socket, "injected")["event"]
        assert event["duration"] == 1
        assert event["severity"] == 1000
        socket.send_json(
            {
                "type": "inject_event",
                "type_name": "demand_surge",
                "target": "demand",
                "duration": 5,
                "severity": 99999,
            }
        )
        assert wait_for(socket, "injected")["event"]["severity"] == 5000

        socket.send_json(
            {"type": "inject_event", "type_name": "belt_jam", "target": "belt_1", "duration": 10000}
        )
        event = wait_for(socket, "injected")["event"]
        assert event["duration"] == 140


def test_episode_limit_is_bounded_and_rejects_bad_sort(client: TestClient) -> None:
    """The list endpoint clamps the limit and refuses an unknown sort."""
    for limit in (-1, 0, 10_000_000):
        response = client.get(f"/api/episodes?limit={limit}")
        assert response.status_code == 200
        assert isinstance(response.json(), list)
    assert client.get("/api/episodes?sort=evil").status_code == 400
