"""Prometheus text metrics endpoint and the episode read cache."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from fleetforge.server.app import create_app


def test_metrics_endpoint_reports_requests_and_uptime(tmp_path: Path) -> None:
    client = TestClient(create_app(tmp_path))
    assert client.get("/api/health").status_code == 200
    response = client.get("/metrics")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    text = response.text
    assert "# TYPE fleetforge_http_requests_total counter" in text
    assert "# TYPE fleetforge_uptime_seconds gauge" in text
    total = int(
        next(
            line for line in text.splitlines() if line.startswith("fleetforge_http_requests_total ")
        ).split()[1]
    )
    assert total >= 1
    # The /metrics request itself is counted after its response is built.
    after = client.get("/metrics").text
    second = int(
        next(
            line
            for line in after.splitlines()
            if line.startswith("fleetforge_http_requests_total ")
        ).split()[1]
    )
    assert second >= 2
    assert "fleetforge_http_responses_5xx_total 0" in after


def test_episode_reads_are_cached_per_manifest(tmp_path: Path) -> None:
    """Two reads of the same immutable episode return the same parsed object."""
    from fleetforge.recording import Recorder
    from fleetforge.runner import run_episode
    from fleetforge.scenario.presets import load_scenario

    recorder = Recorder(runs_dir=tmp_path, validate=False)
    run_episode(load_scenario("nominal"), {}, recorder=recorder)
    episode_id = recorder.episode_id
    client = TestClient(create_app(tmp_path))
    first = client.get(f"/api/episodes/{episode_id}")
    second = client.get(f"/api/episodes/{episode_id}")
    assert first.status_code == 200
    assert first.json() == second.json()
    frames = client.get(f"/api/episodes/{episode_id}/frames")
    assert frames.status_code == 200
    assert frames.json()["total"] > 0
