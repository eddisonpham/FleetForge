"""Production operations: request-id access logs and optional Granian selection."""

from __future__ import annotations

import importlib.util
import json
import logging
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from fleetforge.cli import app
from fleetforge.server.app import create_app


def test_access_log_carries_a_request_id(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    client = TestClient(create_app(tmp_path))
    with caplog.at_level(logging.INFO, logger="fleetforge.access"):
        response = client.get("/api/health")
    assert response.status_code == 200
    request_id = response.headers["x-request-id"]
    assert len(request_id) == 12
    lines = [record.getMessage() for record in caplog.records if record.name == "fleetforge.access"]
    entry = next(json.loads(line) for line in lines if json.loads(line)["path"] == "/api/health")
    assert entry["request_id"] == request_id
    assert entry["method"] == "GET"
    assert entry["status"] == 200
    assert entry["duration_ms"] >= 0


def test_serve_rejects_an_unknown_server() -> None:
    result = CliRunner().invoke(app, ["serve", "--server", "bogus"])
    assert result.exit_code == 2
    assert "unknown server" in result.output


@pytest.mark.skipif(
    importlib.util.find_spec("granian") is not None,
    reason="granian is installed; the missing-package branch does not apply",
)
def test_serve_granian_reports_a_missing_package(tmp_path: Path) -> None:
    result = CliRunner().invoke(app, ["serve", "--server", "granian", "--runs-dir", str(tmp_path)])
    assert result.exit_code == 2
    assert "granian is not installed" in result.output


def test_api_errors_share_one_documented_shape(tmp_path: Path) -> None:
    client = TestClient(create_app(tmp_path))
    missing = client.get("/api/episodes/does-not-exist")
    assert missing.status_code == 404
    assert missing.json() == {"error": "not_found", "detail": "does-not-exist"}
    invalid_body = client.post("/api/sessions", json={"scenario": "nominal", "overrides": "bad"})
    assert invalid_body.status_code == 422
    assert set(invalid_body.json()) == {"error", "detail"}
    assert invalid_body.json()["error"] == "validation"
    unknown = client.post("/api/sessions", json={"scenario": "nope"})
    assert unknown.status_code == 422
    assert unknown.json()["error"] == "scenario"
    schema = client.get("/openapi.json").json()
    responses = schema["paths"]["/api/episodes/{episode_id}"]["get"]["responses"]
    for status in (400, 404, 409, 422):
        ref = responses[str(status)]["content"]["application/json"]["schema"]["$ref"]
        assert ref == "#/components/schemas/ErrorResponse"
    assert "HTTPValidationError" not in schema["components"]["schemas"]
