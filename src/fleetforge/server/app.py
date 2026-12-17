"""FastAPI application: REST, WebSocket and static viewer (docs/09 section 7)."""

from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
import uuid
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

from fleetforge.controllers.registry import list_controllers
from fleetforge.errors import BackendUnavailable, EpisodeError, FleetForgeError, ScenarioError
from fleetforge.recording import index as episode_index
from fleetforge.recording import read_episode, runs_directory
from fleetforge.replay import replay_counterfactual, replay_exact, validate_episode
from fleetforge.scenario.layouts import layout_for
from fleetforge.scenario.presets import list_presets, load_scenario, scenario_to_json
from fleetforge.server.examples import example_rows
from fleetforge.server.protocol import (
    CounterfactualRequest,
    SessionRequest,
    ValidateRequest,
    layout_payload,
)
from fleetforge.server.sessions import SessionManager
from fleetforge.sim import native_ready
from fleetforge.version import SIMULATOR_VERSION

EPISODE_ID = re.compile(r"^[A-Za-z0-9._-]+$")
STATIC_DIR = Path(__file__).resolve().parent / "static"
ACCESS_LOG = logging.getLogger("fleetforge.access")


class ErrorResponse(BaseModel):
    """Every 4xx response: a short machine code and a readable message."""

    error: str
    detail: str


HTTP_ERROR_CODES = {
    400: "bad_request",
    404: "not_found",
    405: "method_not_allowed",
}


def app_from_env() -> FastAPI:
    """Zero-argument factory for ASGI servers that load a target string (Granian)."""
    return create_app(os.environ.get("FLEETFORGE_RUNS_DIR") or None)


def create_app(
    runs_dir: Path | str | None = None, manager: SessionManager | None = None
) -> FastAPI:
    """Build the application; ``runs_dir`` selects the episode folder."""
    error_responses: dict[int | str, dict[str, Any]] = {
        status: {"model": ErrorResponse} for status in (400, 404, 409, 422)
    }
    app = FastAPI(title="FleetForge", version=SIMULATOR_VERSION, responses=error_responses)
    sessions = manager or SessionManager(Path(runs_dir) if runs_dir else runs_directory())
    app.state.sessions = sessions
    metrics_lock = threading.Lock()
    metrics = {"requests": 0, "seconds": 0.0, "errors": 0}
    started = time.monotonic()

    @app.middleware("http")
    async def record_metrics(request: Any, call_next: Any) -> Any:
        """Count requests, time them and write one JSON access line with a request id."""
        request_id = uuid.uuid4().hex[:12]
        begin = time.perf_counter()
        response = await call_next(request)
        elapsed = time.perf_counter() - begin
        response.headers["X-Request-ID"] = request_id
        with metrics_lock:
            metrics["requests"] += 1
            metrics["seconds"] += elapsed
            if response.status_code >= 500:
                metrics["errors"] += 1
        ACCESS_LOG.info(
            json.dumps(
                {
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code,
                    "duration_ms": round(elapsed * 1000, 3),
                },
                separators=(",", ":"),
            )
        )
        return response

    @app.get("/metrics", response_class=PlainTextResponse)
    def prometheus_metrics() -> str:
        """Prometheus text exposition: request count, latency sum and uptime, no exporter needed."""
        with metrics_lock:
            requests = metrics["requests"]
            seconds = metrics["seconds"]
            errors = metrics["errors"]
        lines = [
            "# HELP fleetforge_http_requests_total HTTP requests served.",
            "# TYPE fleetforge_http_requests_total counter",
            f"fleetforge_http_requests_total {requests}",
            "# HELP fleetforge_http_request_seconds_sum Total HTTP request time in seconds.",
            "# TYPE fleetforge_http_request_seconds_sum counter",
            f"fleetforge_http_request_seconds_sum {seconds:.6f}",
            "# HELP fleetforge_http_request_seconds_count HTTP requests timed.",
            "# TYPE fleetforge_http_request_seconds_count counter",
            f"fleetforge_http_request_seconds_count {requests}",
            "# HELP fleetforge_http_responses_5xx_total HTTP responses with status 5xx.",
            "# TYPE fleetforge_http_responses_5xx_total counter",
            f"fleetforge_http_responses_5xx_total {errors}",
            "# HELP fleetforge_uptime_seconds Process uptime in seconds.",
            "# TYPE fleetforge_uptime_seconds gauge",
            f"fleetforge_uptime_seconds {time.monotonic() - started:.3f}",
        ]
        return "\n".join(lines) + "\n"

    @lru_cache(maxsize=16)
    def cached_episode(path: str, mtime_ns: int) -> Any:
        """Parsed episode, keyed by folder and manifest mtime (B-014)."""
        return read_episode(Path(path))

    def load_episode(path: Path) -> Any:
        """Read an episode once per manifest version; episodes are immutable after save."""
        return cached_episode(str(path), (path / "manifest.json").stat().st_mtime_ns)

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

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_request: Any, exc: StarletteHTTPException) -> JSONResponse:
        raw = exc.detail
        if isinstance(raw, dict):
            error = str(raw.get("error", "http_error"))
            detail = str(raw.get("detail", raw))
        else:
            error = HTTP_ERROR_CODES.get(exc.status_code, "http_error")
            detail = str(raw)
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": error, "detail": detail},
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: Any, exc: RequestValidationError) -> JSONResponse:
        parts = []
        for item in exc.errors():
            location = ".".join(str(part) for part in item.get("loc", ()))
            message = str(item.get("msg", "invalid"))
            parts.append(f"{location}: {message}" if location else message)
        return JSONResponse(
            status_code=422,
            content={"error": "validation", "detail": "; ".join(parts)},
        )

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
            "native_available": native_ready(),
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
            "native_available": native_ready(),
        }

    @app.post("/api/sessions")
    def create_session(request: SessionRequest) -> dict[str, Any]:
        session = sessions.create(request)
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
    def episodes(
        scenario: str | None = None,
        sort: str = "recent",
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        if sort not in episode_index.SORTS:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "bad_sort",
                    "detail": f"sort must be one of {episode_index.SORTS}",
                },
            )
        return episode_index.query(sessions.runs_dir, scenario=scenario, sort=sort, limit=limit)

    @app.get("/api/examples")
    def examples() -> list[dict[str, Any]]:
        return example_rows()

    @app.get("/api/episodes/{episode_id}")
    def episode_detail(episode_id: str) -> dict[str, Any]:
        episode = load_episode(episode_path(episode_id))
        return {
            "manifest": episode.manifest,
            "summary": episode.summary,
            "events": episode.events,
            "boxes": episode.boxes,
            "validation": episode.validation,
            "layout": layout_payload(episode.layout) if episode.layout is not None else None,
        }

    @app.get("/api/episodes/{episode_id}/frames")
    def episode_frames(episode_id: str, start: int = 0, stop: int = 1000) -> dict[str, Any]:
        episode = load_episode(episode_path(episode_id))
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
                try:
                    message = await socket.receive_json()
                except json.JSONDecodeError:
                    await socket.send_json(
                        {"type": "error", "code": "bad_message", "detail": "message is not JSON"}
                    )
                    continue
                if not isinstance(message, dict):
                    await socket.send_json(
                        {
                            "type": "error",
                            "code": "bad_message",
                            "detail": "message is not an object",
                        }
                    )
                    continue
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


__all__ = ["STATIC_DIR", "app_from_env", "create_app"]
