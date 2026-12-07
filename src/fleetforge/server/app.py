"""FastAPI application: REST, WebSocket and static viewer (docs/09 section 7)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from fleetforge.controllers.registry import list_controllers
from fleetforge.errors import BackendUnavailable, EpisodeError, FleetForgeError, ScenarioError
from fleetforge.recording import read_episode, runs_directory
from fleetforge.replay import replay_counterfactual, replay_exact, validate_episode
from fleetforge.scenario.layouts import layout_for
from fleetforge.scenario.presets import list_presets, load_scenario, scenario_to_json
from fleetforge.server.protocol import (
    CounterfactualRequest,
    SessionRequest,
    ValidateRequest,
    layout_payload,
)
from fleetforge.server.sessions import SessionManager
from fleetforge.sim import native_available
from fleetforge.version import SIMULATOR_VERSION

EPISODE_ID = re.compile(r"^[A-Za-z0-9._-]+$")
STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_app(
    runs_dir: Path | str | None = None, manager: SessionManager | None = None
) -> FastAPI:
    """Build the application; ``runs_dir`` selects the episode folder."""
    app = FastAPI(title="FleetForge", version=SIMULATOR_VERSION)
    sessions = manager or SessionManager(Path(runs_dir) if runs_dir else runs_directory())
    app.state.sessions = sessions

    def episode_path(episode_id: str) -> Path:
        if not EPISODE_ID.match(episode_id) or episode_id in (".", ".."):
            raise HTTPException(status_code=400, detail={"error": "bad_id", "detail": "invalid id"})
        root = sessions.runs_dir.resolve()
        path = (root / episode_id).resolve()
        if root not in path.parents:
            raise HTTPException(
                status_code=400, detail={"error": "bad_id", "detail": "outside runs"}
            )
        if not path.is_dir():
            raise HTTPException(
                status_code=404, detail={"error": "not_found", "detail": episode_id}
            )
        return path

    @app.exception_handler(ScenarioError)
    async def scenario_error(_request: Any, exc: ScenarioError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"error": "scenario", "detail": str(exc)})

    @app.exception_handler(BackendUnavailable)
    async def backend_error(_request: Any, exc: BackendUnavailable) -> JSONResponse:
        return JSONResponse(status_code=400, content={"error": "backend", "detail": str(exc)})

    @app.exception_handler(EpisodeError)
    async def episode_error(_request: Any, exc: EpisodeError) -> JSONResponse:
        return JSONResponse(status_code=400, content={"error": "episode", "detail": str(exc)})

    @app.exception_handler(FleetForgeError)
    async def domain_error(_request: Any, exc: FleetForgeError) -> JSONResponse:
        return JSONResponse(status_code=409, content={"error": "conflict", "detail": str(exc)})

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "ok": True,
            "simulator_version": SIMULATOR_VERSION,
            "native_available": native_available(),
            "runs_dir": str(sessions.runs_dir),
        }

    @app.get("/api/scenarios")
    def scenarios() -> list[dict[str, str]]:
        return list_presets()

    @app.get("/api/scenarios/{name}")
    def scenario_detail(name: str) -> dict[str, Any]:
        scenario = load_scenario(name)
        payload = json.loads(scenario_to_json(scenario))
        return {
            "scenario": payload,
            "hash": scenario.hash(),
            "layout": layout_payload(layout_for(scenario.layout)),
            "controllers": list_controllers(),
            "native_available": native_available(),
        }

    @app.post("/api/sessions")
    def create_session(request: SessionRequest) -> dict[str, Any]:
        session = sessions.create(request)
        session.last_active = __import__("time").monotonic()
        return {
            "session_id": session.session_id,
            "hello": session.hello(),
            "frame": session.current_frame(),
        }

    @app.get("/api/sessions/{session_id}")
    def session_status(session_id: str) -> dict[str, Any]:
        session = sessions.get(session_id)
        if session is None:
            raise HTTPException(
                status_code=404, detail={"error": "not_found", "detail": session_id}
            )
        return session.status()

    @app.delete("/api/sessions/{session_id}")
    def close_session(session_id: str) -> dict[str, bool]:
        if not sessions.remove(session_id):
            raise HTTPException(
                status_code=404, detail={"error": "not_found", "detail": session_id}
            )
        return {"closed": True}

    @app.post("/api/sessions/{session_id}/save")
    async def save_session(session_id: str) -> dict[str, str]:
        session = sessions.get(session_id)
        if session is None:
            raise HTTPException(
                status_code=404, detail={"error": "not_found", "detail": session_id}
            )
        episode_id = await session.save()
        return {"episode_id": episode_id}

    @app.get("/api/episodes")
    def episodes() -> list[dict[str, Any]]:
        root = sessions.runs_dir
        rows: list[dict[str, Any]] = []
        if root.is_dir():
            for path in sorted(root.iterdir(), reverse=True):
                if not path.is_dir() or path.name.startswith("."):
                    continue
                manifest_file = path / "manifest.json"
                if not manifest_file.is_file():
                    continue
                manifest = json.loads(manifest_file.read_text("utf-8"))
                summary_file = path / "summary.json"
                summary = (
                    json.loads(summary_file.read_text("utf-8")) if summary_file.is_file() else {}
                )
                validation_file = path / "validation.json"
                validation = (
                    json.loads(validation_file.read_text("utf-8"))
                    if validation_file.is_file()
                    else {}
                )
                rows.append(
                    {
                        "episode_id": manifest.get("episode_id", path.name),
                        "scenario": manifest.get("scenario_name"),
                        "seeds": manifest.get("seeds"),
                        "ticks": manifest.get("ticks"),
                        "delivered": summary.get("counters", {}).get("delivered"),
                        "events": summary.get("events_total", 0),
                        "validation_ok": bool(validation.get("ok", False)),
                        "human_involved": bool(manifest.get("human_involved", False)),
                    }
                )
        return rows

    @app.get("/api/episodes/{episode_id}")
    def episode_detail(episode_id: str) -> dict[str, Any]:
        episode = read_episode(episode_path(episode_id))
        return {
            "manifest": episode.manifest,
            "summary": episode.summary,
            "events": episode.events,
            "boxes": episode.boxes,
            "validation": episode.validation,
        }

    @app.get("/api/episodes/{episode_id}/frames")
    def episode_frames(episode_id: str, start: int = 0, stop: int = 1000) -> dict[str, Any]:
        episode = read_episode(episode_path(episode_id))
        rows = episode.trajectory
        low = max(0, int(start))
        high = min(len(rows), int(stop), low + 1000)
        actions: dict[int, dict[str, Any]] = {}
        for row in episode.agent_steps:
            actions.setdefault(int(row["tick"]), {})[str(row["agent"])] = {
                "action": int(row["action"]),
                "executed": int(row["action_executed"]),
                "valid": bool(row["action_valid"]),
                "source": row["action_source"],
                "reward": int(row["reward"]),
            }
        frames = [
            {
                "tick": int(row["tick"]),
                "state": row["state"],
                "active_events": row["active_events"],
                "actions": actions.get(int(row["tick"]), {}),
            }
            for row in rows[low:high]
        ]
        return {"from": low, "to": high, "total": len(rows), "frames": frames}

    @app.post("/api/episodes/{episode_id}/validate")
    def episode_validate(episode_id: str, request: ValidateRequest) -> dict[str, Any]:
        return validate_episode(episode_path(episode_id), deep=request.deep)

    @app.post("/api/episodes/{episode_id}/replay")
    def episode_replay(episode_id: str) -> dict[str, Any]:
        return replay_exact(episode_path(episode_id)).as_dict()

    @app.post("/api/episodes/{episode_id}/counterfactual")
    def episode_counterfactual(episode_id: str, request: CounterfactualRequest) -> dict[str, Any]:
        try:
            result = replay_counterfactual(episode_path(episode_id), request.remove, request.mode)
        except ValueError as exc:
            raise HTTPException(
                status_code=400, detail={"error": "bad_request", "detail": str(exc)}
            ) from exc
        return result.as_dict()

    @app.websocket("/ws/sessions/{session_id}")
    async def session_socket(socket: WebSocket, session_id: str) -> None:
        session = sessions.get(session_id)
        if session is None:
            await socket.close(code=4404)
            return
        await socket.accept()
        session.subscribers.add(socket)
        try:
            await socket.send_json(session.hello())
            await socket.send_json(session.current_frame())
            while True:
                message = await socket.receive_json()
                await session.handle(message)
        except WebSocketDisconnect:
            pass
        finally:
            session.subscribers.discard(socket)

    if STATIC_DIR.is_dir() and any(STATIC_DIR.iterdir()):
        app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="viewer")
    else:

        @app.get("/", response_class=PlainTextResponse)
        def viewer_missing() -> str:
            return (
                "FleetForge viewer is not built. Run `make frontend` to build it, "
                "then restart the server."
            )

    return app


__all__ = ["STATIC_DIR", "create_app"]
