"""T-NAT-1: the native bridge handshake and backend order (docs/15 section 10)."""

from __future__ import annotations

import pytest

from fleetforge.errors import BackendError, BackendUnavailable
from fleetforge.native import bridge
from fleetforge.version import ABI_VERSION, CATALOGUE_VERSION, SCHEMA_VERSION, SIMULATOR_VERSION

GOOD = {
    "simulator": SIMULATOR_VERSION,
    "catalogue": CATALOGUE_VERSION,
    "schema": str(SCHEMA_VERSION),
    "abi": ABI_VERSION,
}


def test_handshake_accepts_the_package_versions() -> None:
    assert bridge.handshake(dict(GOOD)) == ""


def test_handshake_rejects_a_simulator_mismatch() -> None:
    bad = dict(GOOD, simulator="9.9.9")
    reason = bridge.handshake(bad)
    assert "simulator" in reason and "9.9.9" in reason


def test_handshake_rejects_a_schema_mismatch() -> None:
    bad = dict(GOOD, schema=str(SCHEMA_VERSION + 1))
    assert "schema" in bridge.handshake(bad)


def test_handshake_rejects_a_missing_key() -> None:
    incomplete = dict(GOOD)
    incomplete.pop("abi")
    assert "abi" in bridge.handshake(incomplete)


def test_handshake_reports_no_versions() -> None:
    assert bridge.handshake(None) == "module reported no versions"


def test_unavailable_module_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bridge, "available", lambda: False)
    monkeypatch.delenv(bridge.ENV_VAR, raising=False)
    assert bridge.available() is False
    with pytest.raises(BackendUnavailable) as caught:
        bridge.resolve_backend("native")
    assert caught.value.reason


def test_auto_resolves_to_python_without_the_module(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bridge, "available", lambda: False)
    monkeypatch.delenv(bridge.ENV_VAR, raising=False)
    assert bridge.resolve_backend(None) == "py"
    assert bridge.resolve_backend("auto") == "py"
    assert bridge.resolve_backend("py") == "py"


def test_environment_variable_is_used_after_the_argument(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bridge, "available", lambda: False)
    monkeypatch.setenv(bridge.ENV_VAR, "native")
    with pytest.raises(BackendUnavailable):
        bridge.resolve_backend("auto")
    assert bridge.resolve_backend("py") == "py"


def test_auto_stays_on_python_until_the_port_is_ready(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bridge, "available", lambda: True)
    monkeypatch.delenv(bridge.ENV_VAR, raising=False)
    assert bridge.ENGINE_READY is False
    assert bridge.resolve_backend("auto") == "py"
    with pytest.raises(BackendUnavailable):
        bridge.resolve_backend("native")


def test_ready_needs_the_ported_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bridge, "available", lambda: True)
    monkeypatch.setattr(bridge, "ENGINE_READY", False)
    assert bridge.ready() is False
    monkeypatch.setattr(bridge, "ENGINE_READY", True)
    assert bridge.ready() is True
    monkeypatch.setattr(bridge, "available", lambda: False)
    assert bridge.ready() is False


def test_bench_skips_an_unready_native_core() -> None:
    if not bridge.available():
        pytest.skip("compiled module not built")
    from fleetforge import bench

    assert bridge.ENGINE_READY is False
    rows = bench.run_benchmark(ticks=100)
    assert [row["backend"] for row in rows] == ["py"]


def test_unknown_backend_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(bridge.ENV_VAR, raising=False)
    with pytest.raises(BackendError):
        bridge.resolve_backend("gpu")
    monkeypatch.setenv(bridge.ENV_VAR, "gpu")
    with pytest.raises(BackendError):
        bridge.resolve_backend("auto")


def test_versions_are_absent_when_the_module_is_absent(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bridge, "_module", None)
    assert bridge.available() is False
    assert bridge.versions() is None


@pytest.mark.skipif(not bridge.available(), reason="compiled module not built")
def test_compiled_module_reports_the_package_versions() -> None:
    reported = bridge.versions()
    assert reported is not None
    assert bridge.handshake(reported) == ""
    assert reported["schema"] == str(SCHEMA_VERSION)
