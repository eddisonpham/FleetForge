"""Adversarial probe of the HTTP and WebSocket API (dev tool, not part of the product).

Each case runs against the live server and records what a hostile user sees: an HTTP status,
a server reply, a dropped socket or an exception. The output is the evidence behind
work/ADVERSARIAL.md.
"""

from __future__ import annotations

import asyncio
import json
import time
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8000"
WS = "ws://127.0.0.1:8000"
RESULTS: list[tuple[str, str]] = []


def record(case: str, outcome: str) -> None:
    RESULTS.append((case, outcome))
    print(f"- {case}: {outcome}", flush=True)


def http(method: str, path: str, body: dict | None = None, timeout: float = 30) -> tuple[int, str]:
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(
        BASE + path,
        data=data,
        headers={"Content-Type": "application/json"},
        method=method,
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.read().decode()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode()
    except Exception as exc:  # noqa: BLE001
        return 0, f"{type(exc).__name__}: {exc}"


def new_session(**body: object) -> str:
    status, text = http("POST", "/api/sessions", {"scenario": "nominal", **body})
    if status != 200:
        raise SystemExit(f"cannot create session: {status} {text}")
    return json.loads(text)["session_id"]


async def drain(ws, seconds: float) -> list[dict]:
    out: list[dict] = []
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            raw = await asyncio.wait_for(ws.recv(), max(0.05, deadline - time.monotonic()))
        except (asyncio.TimeoutError, TimeoutError):
            break
        out.append(json.loads(raw))
    return out


async def case_save_while_running() -> None:
    from websockets.asyncio.client import connect

    session = new_session()
    async with connect(f"{WS}/ws/sessions/{session}") as ws:
        await drain(ws, 0.4)
        await ws.send(json.dumps({"type": "play"}))
        await asyncio.sleep(1.2)
        await ws.send(json.dumps({"type": "save"}))
        replies = await drain(ws, 2.0)
        saved = [m for m in replies if m.get("type") == "saved"]
        ticks = [m.get("tick") for m in replies if "tick" in m]
        status, text = http("GET", f"/api/sessions/{session}")
        record(
            "save while playing",
            f"saved={bool(saved)} frames_after_save={len(ticks)} status={status} body={text[:90]}",
        )
        await asyncio.sleep(1.5)
        replies = await drain(ws, 1.0)
        status, text = http("GET", f"/api/sessions/{session}")
        record(
            "session state 1.5 s after saving during play",
            f"status={status} body={text[:120]}",
        )
    http("DELETE", f"/api/sessions/{session}")


async def case_step_at_horizon() -> None:
    from websockets.asyncio.client import connect

    session = new_session(overrides={"horizon": 100})
    async with connect(f"{WS}/ws/sessions/{session}") as ws:
        await drain(ws, 0.4)
        for _ in range(100):
            await ws.send(json.dumps({"type": "step"}))
            await drain(ws, 0.05)
        await ws.send(json.dumps({"type": "step"}))
        replies = await drain(ws, 1.0)
        record(
            "step past the horizon",
            f"replies={[m.get('type') for m in replies]} (a silent no-op leaves the user guessing)",
        )
        await ws.send(json.dumps({"type": "play"}))
        replies = await drain(ws, 1.0)
        record("play after the horizon", f"replies={[m.get('type') for m in replies]}")
    http("DELETE", f"/api/sessions/{session}")


async def case_bad_payloads() -> None:
    from websockets.asyncio.client import connect

    session = new_session()
    bad: list[tuple[str, dict]] = [
        ("speed is text", {"type": "set_speed", "speed": "abc"}),
        ("human action is text", {"type": "human_action", "agent": "amr_0", "action": "x"}),
        ("inject duration is text", {"type": "inject_event", "type_name": "belt_jam",
                                     "target": "belt_0", "duration": "soon"}),
        ("inject duration negative", {"type": "inject_event", "type_name": "belt_jam",
                                      "target": "belt_0", "duration": -5}),
        ("unknown command", {"type": "explode"}),
        ("take unknown agent", {"type": "take_control", "agent": "amr_9"}),
        ("human action for a bot", {"type": "human_action", "agent": "amr_1", "action": 5}),
    ]
    for name, payload in bad:
        try:
            async with connect(f"{WS}/ws/sessions/{session}") as ws:
                await drain(ws, 0.3)
                await ws.send(json.dumps(payload))
                replies = await drain(ws, 0.8)
                kinds = [m.get("type") for m in replies]
                record(name, f"replies={kinds}")
        except Exception as exc:  # noqa: BLE001
            record(name, f"server dropped the socket: {type(exc).__name__}")
    try:
        async with connect(f"{WS}/ws/sessions/{session}") as ws:
            await drain(ws, 0.3)
            await ws.send("{not json")
            replies = await drain(ws, 0.8)
            record("malformed JSON", f"replies={[m.get('type') for m in replies]}")
    except Exception as exc:  # noqa: BLE001
        record("malformed JSON", f"server dropped the socket: {type(exc).__name__}")
    http("DELETE", f"/api/sessions/{session}")


async def case_double_save() -> None:
    session = new_session(overrides={"horizon": 100})
    await asyncio.to_thread(lambda: None)
    for _ in range(20):
        http("POST", f"/api/sessions/{session}/save")
    status, text = http("POST", f"/api/sessions/{session}/save")
    episodes = json.loads(http("GET", "/api/episodes?limit=50")[1])
    same = [row for row in episodes if row["ticks"] <= 100]
    record(
        "21 saves in a row of one session",
        f"last status={status} body={text[:80]} episodes_with_<=100_ticks={len(same)}",
    )
    http("DELETE", f"/api/sessions/{session}")


async def case_session_storm() -> None:
    created: list[str] = []
    codes: list[int] = []
    for _ in range(12):
        status, text = http("POST", "/api/sessions", {"scenario": "nominal"})
        codes.append(status)
        if status == 200:
            created.append(json.loads(text)["session_id"])
    record("12 session creates in a row", f"codes={codes} created={len(created)}")
    for session in created:
        http("DELETE", f"/api/sessions/{session}")


async def case_delete_twice() -> None:
    session = new_session()
    first = http("DELETE", f"/api/sessions/{session}")[0]
    second, text = http("DELETE", f"/api/sessions/{session}")
    record("delete the same session twice", f"first={first} second={second} body={text[:80]}")
    status, text = http("POST", f"/api/sessions/{session}/save")
    record("save a deleted session", f"status={status} body={text[:80]}")


async def case_replay_while_live() -> None:
    from websockets.asyncio.client import connect

    session = new_session()
    async with connect(f"{WS}/ws/sessions/{session}") as ws:
        await drain(ws, 0.3)
        await ws.send(json.dumps({"type": "play"}))
        await asyncio.sleep(0.5)
        await ws.send(json.dumps({"type": "reset"}))
        frames = await drain(ws, 1.5)
        ticks = [m.get("tick") for m in frames if "tick" in m]
        status, text = http("GET", f"/api/sessions/{session}")
        record(
            "reset while playing",
            f"ticks={ticks[:6]} status={status} body={text[:110]}",
        )
    http("DELETE", f"/api/sessions/{session}")


async def case_bad_ids() -> None:
    for path in (
        "/api/episodes/..",
        "/api/episodes/%2e%2e",
        "/api/episodes/nope",
        "/api/episodes/..%2f..%2fpyproject.toml",
        "/api/episodes/nominal%00",
    ):
        status, text = http("GET", path)
        record(f"GET {path}", f"status={status} body={text[:70]}")


async def case_bad_requests() -> None:
    for path, body in (
        ("/api/sessions", {"scenario": "nope"}),
        ("/api/sessions", {"scenario": "nominal", "backend": "rust"}),
        ("/api/sessions", {"scenario": "nominal", "observation_level": 9}),
        ("/api/sessions", {"scenario": "nominal", "layout": {"id": "x"}}),
        ("/api/sessions", {"scenario": "nominal", "seeds": {"world": "x"}}),
        ("/api/scenarios/nope", None),
        ("/api/episodes?sort=evil", None),
        ("/api/episodes?limit=-1", None),
        ("/api/episodes?limit=999999999", None),
    ):
        method = "POST" if body is not None else "GET"
        status, text = http(method, path, body)
        record(f"{method} {path} {body or ''}", f"status={status} body={text[:90]}")


async def main() -> None:
    for case in (
        case_bad_ids,
        case_bad_requests,
        case_save_while_running,
        case_step_at_horizon,
        case_bad_payloads,
        case_double_save,
        case_delete_twice,
        case_replay_while_live,
        case_session_storm,
    ):
        try:
            await case()
        except Exception as exc:  # noqa: BLE001
            record(case.__name__, f"probe crashed: {type(exc).__name__}: {exc}")
    print("\n" + json.dumps([{"case": c, "outcome": o} for c, o in RESULTS], indent=1))


if __name__ == "__main__":
    asyncio.run(main())
