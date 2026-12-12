"""Black-box agent: the live WebSocket protocol (docs/09 section 7.2)."""

from __future__ import annotations

import json
import sys
import tempfile
import time
from contextlib import ExitStack
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common import Case, client, run_agent, server, ws_url  # noqa: E402

STACK = ExitStack()
STATE: dict[str, Any] = {}


def api() -> tuple[Any, Any]:
    if "http" not in STATE:
        tmp = Path(tempfile.mkdtemp(prefix="ff-ws-"))
        runs = tmp / "runs"
        runs.mkdir(parents=True)
        STATE["runs"] = runs
        STATE["base"] = STACK.enter_context(server(runs, tmp))
        STATE["http"] = client(STATE["base"])
    return STATE["http"], STATE["base"]


def start(**body: Any) -> tuple[str, dict[str, Any]]:
    http, _ = api()
    payload = {"scenario": "nominal", "overrides": {"horizon": 140}, **body}
    response = http.post("/api/sessions", json=payload)
    assert response.status_code == 200, response.text
    data = response.json()
    return data["session_id"], data


def socket_for(session_id: str):
    from websockets.sync.client import connect

    _, base = api()
    return connect(ws_url(base, session_id), open_timeout=15)


def recv(ws: Any, kind: str, limit: int = 600) -> dict[str, Any]:
    for _ in range(limit):
        message = json.loads(ws.recv(timeout=20))
        if message.get("type") == kind:
            return message
    raise AssertionError(f"no {kind} message")


def recv_frame(ws: Any, tick: int = 0) -> dict[str, Any]:
    for _ in range(900):
        message = json.loads(ws.recv(timeout=20))
        if message.get("type") == "frame" and message.get("tick", -1) >= tick:
            return message
    raise AssertionError(f"no frame at tick {tick}")


def test_hello_and_frame() -> None:
    session_id, created = start()
    with socket_for(session_id) as ws:
        hello = json.loads(ws.recv(timeout=15))
        frame = json.loads(ws.recv(timeout=15))
        assert hello["type"] == "hello" and hello["session_id"] == session_id
        assert hello["agents"] == ["amr_0", "amr_1", "claw_0"]
        assert hello["speed"] == 5 and hello["human_wait"] is True
        assert hello["scenario"]["name"] == "nominal"
        assert frame["type"] == "frame" and frame["tick"] == 0
        assert len(frame["state"]) == 54
        assert set(frame["masks"]) == {"amr_0", "amr_1", "claw_0"}
    assert created["hello"]["layout"]["grid"] == {"width": 20, "height": 12}
    api()[0].delete(f"/api/sessions/{session_id}")


def test_play_pause_step() -> None:
    session_id, _ = start()
    with socket_for(session_id) as ws:
        recv(ws, "hello")
        recv(ws, "frame")
        ws.send(json.dumps({"type": "set_speed", "speed": 30}))
        ws.send(json.dumps({"type": "play"}))
        moving = recv_frame(ws, 6)
        ws.send(json.dumps({"type": "pause"}))
        time.sleep(0.3)
        ws.send(json.dumps({"type": "step"}))
        stepped = recv_frame(ws, moving["tick"] + 1)
        assert stepped["tick"] == moving["tick"] + 1, (moving["tick"], stepped["tick"])
    api()[0].delete(f"/api/sessions/{session_id}")


def test_bad_speed_and_unknown_command() -> None:
    session_id, _ = start()
    with socket_for(session_id) as ws:
        recv(ws, "hello")
        recv(ws, "frame")
        ws.send(json.dumps({"type": "set_speed", "speed": 7}))
        bad_speed = recv(ws, "error")
        assert bad_speed["code"] == "bad_speed", bad_speed
        ws.send(json.dumps({"type": "not_a_command"}))
        bad_command = recv(ws, "error")
        assert bad_command["code"] == "bad_command", bad_command
    api()[0].delete(f"/api/sessions/{session_id}")


def test_human_wait_and_action() -> None:
    session_id, _ = start(
        controllers={"amr_0": "human", "amr_1": "fixed_roles", "claw_0": "fixed_roles"}
    )
    http, _ = api()
    with socket_for(session_id) as ws:
        hello = recv(ws, "hello")
        assert hello["human_agents"] == ["amr_0"]
        recv(ws, "frame")
        ws.send(json.dumps({"type": "play"}))
        time.sleep(0.8)
        status = http.get(f"/api/sessions/{session_id}").json()
        assert status["tick"] == 0, f"ran without the human: tick {status['tick']}"
        assert status["waiting_for"] == ["amr_0"], status
        ws.send(json.dumps({"type": "human_action", "agent": "amr_0", "action": 1}))
        frame = recv_frame(ws, 1)
        assert frame["tick"] == 1, frame["tick"]
        assert frame["actions"]["amr_0"]["action"] == 1
        assert frame["actions"]["amr_0"]["source"] == "human"
        ws.send(json.dumps({"type": "pause"}))
    http.delete(f"/api/sessions/{session_id}")


def test_release_control() -> None:
    session_id, _ = start()
    with socket_for(session_id) as ws:
        recv(ws, "hello")
        recv(ws, "frame")
        ws.send(json.dumps({"type": "take_control", "agent": "amr_0"}))
        taken = recv(ws, "control")
        assert taken["controller"] == "human"
        ws.send(json.dumps({"type": "release_control", "agent": "amr_0"}))
        released = recv(ws, "control")
        assert released["controller"] == "fixed_roles", released
        ws.send(json.dumps({"type": "set_speed", "speed": 30}))
        ws.send(json.dumps({"type": "play"}))
        recv_frame(ws, 3)
        ws.send(json.dumps({"type": "pause"}))
    api()[0].delete(f"/api/sessions/{session_id}")


def test_take_control_bad_agent() -> None:
    session_id, _ = start()
    with socket_for(session_id) as ws:
        recv(ws, "hello")
        recv(ws, "frame")
        ws.send(json.dumps({"type": "take_control", "agent": "amr_9"}))
        error = recv(ws, "error")
        assert error["code"] == "bad_agent", error
    api()[0].delete(f"/api/sessions/{session_id}")


def test_injection_accepted() -> None:
    session_id, _ = start()
    with socket_for(session_id) as ws:
        recv(ws, "hello")
        recv(ws, "frame")
        ws.send(json.dumps({"type": "pause"}))
        ws.send(json.dumps({"type": "inject_event", "type_name": "belt_jam",
                            "target": "belt_a", "duration": 5}))
        injected = recv(ws, "injected")
        event = injected["event"]
        assert event["type"] == "belt_jam" and event["target"] == "belt_a"
        assert event["source"] == "human"
        ws.send(json.dumps({"type": "step"}))
        frame = recv_frame(ws, 1)
        assert event["event_id"] in frame["active_events"], frame["active_events"]
        assert frame["actions"]["amr_0"]["source"] == "fixed_roles"
    api()[0].delete(f"/api/sessions/{session_id}")


def test_injection_rejected() -> None:
    session_id, _ = start()
    with socket_for(session_id) as ws:
        recv(ws, "hello")
        recv(ws, "frame")
        ws.send(json.dumps({"type": "inject_event", "type_name": "belt_jam",
                            "target": "claw", "duration": 5}))
        ineligible = recv(ws, "event_rejected")
        assert ineligible["reason"] == "ineligible_target", ineligible
        ws.send(json.dumps({"type": "inject_event", "type_name": "belt_jam",
                            "target": "belt_a", "duration": 6}))
        recv(ws, "injected")
        ws.send(json.dumps({"type": "inject_event", "type_name": "belt_jam",
                            "target": "belt_a", "duration": 6}))
        duplicate = recv(ws, "event_rejected")
        assert duplicate["reason"], duplicate
    api()[0].delete(f"/api/sessions/{session_id}")


def test_reset_with_seeds() -> None:
    session_id, _ = start()
    http, _ = api()
    with socket_for(session_id) as ws:
        recv(ws, "hello")
        recv(ws, "frame")
        ws.send(json.dumps({"type": "reset", "seeds": {"world": 5, "events": 6}}))
        hello = recv(ws, "hello")
        assert hello["scenario"]["seeds"]["world"] == 5, hello["scenario"]["seeds"]
        assert hello["scenario"]["seeds"]["events"] == 6
        frame = recv(ws, "frame")
        assert frame["tick"] == 0
        status = http.get(f"/api/sessions/{session_id}").json()
        assert status["tick"] == 0 and status["running"] is False
    http.delete(f"/api/sessions/{session_id}")


def test_save_over_socket() -> None:
    session_id, _ = start()
    http, _ = api()
    with socket_for(session_id) as ws:
        recv(ws, "hello")
        recv(ws, "frame")
        ws.send(json.dumps({"type": "save"}))
        saved = recv(ws, "saved")
        assert saved["episode_id"]
        assert (STATE["runs"] / saved["episode_id"] / "manifest.json").is_file()
    listing = http.get("/api/episodes").json()
    assert any(row["episode_id"] == saved["episode_id"] for row in listing)
    http.delete(f"/api/sessions/{session_id}")


def test_end_of_shift() -> None:
    session_id, _ = start(overrides={"horizon": 100})
    with socket_for(session_id) as ws:
        recv(ws, "hello")
        recv(ws, "frame")
        ws.send(json.dumps({"type": "set_speed", "speed": 30}))
        ws.send(json.dumps({"type": "play"}))
        ended = recv(ws, "ended")
        assert ended["tick"] == 100, ended["tick"]
        assert ended["save_available"] is True
        ws.send(json.dumps({"type": "step"}))
        time.sleep(0.2)
    api()[0].delete(f"/api/sessions/{session_id}")


def test_frame_contract() -> None:
    session_id, _ = start()
    with socket_for(session_id) as ws:
        recv(ws, "hello")
        recv(ws, "frame")
        ws.send(json.dumps({"type": "step"}))
        frame = recv_frame(ws, 1)
        assert set(frame) >= {"type", "tick", "state", "active_events", "events_new",
                              "actions", "rewards", "masks", "done"}
        assert set(frame["actions"]) == {"amr_0", "amr_1", "claw_0"}
        for agent, action in frame["actions"].items():
            assert set(action) == {"action", "executed", "valid", "source"}, (agent, action)
            assert action["source"] in ("fixed_roles", "greedy_nearest", "human", "scripted")
        assert frame["masks"] == {}, "masks are only for human-controlled agents"
        assert frame["done"] is False
    api()[0].delete(f"/api/sessions/{session_id}")


CASES = [
    Case("ws-01", "api", "hello and first frame", test_hello_and_frame),
    Case("ws-02", "api", "play, pause and step", test_play_pause_step),
    Case("ws-03", "api", "bad speed and unknown command errors", test_bad_speed_and_unknown_command),
    Case("ws-04", "controllers", "human wait mode stalls then ticks", test_human_wait_and_action),
    Case("ws-05", "controllers", "release returns the crew controller", test_release_control),
    Case("ws-06", "api", "unknown agent cannot be taken", test_take_control_bad_agent),
    Case("ws-07", "disruptions", "injection starts and shows in frames", test_injection_accepted),
    Case("ws-08", "disruptions", "ineligible and duplicate injections are refused", test_injection_rejected),
    Case("ws-09", "api", "reset restarts with new seeds", test_reset_with_seeds),
    Case("ws-10", "recording", "save over the socket writes an episode", test_save_over_socket),
    Case("ws-11", "api", "the shift ends at the horizon", test_end_of_shift),
    Case("ws-12", "observation", "frame payload keeps its shape", test_frame_contract),
]

if __name__ == "__main__":
    try:
        code = run_agent("backend_ws", "WebSocket protocol", CASES)
    finally:
        if "http" in STATE:
            STATE["http"].close()
        STACK.close()
    sys.exit(code)
