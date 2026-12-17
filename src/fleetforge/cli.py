"""The ``fleetforge`` command line (docs/09 section 5)."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Any

import typer

from fleetforge.bench import run_benchmark
from fleetforge.errors import BackendUnavailable, FleetForgeError, InjectionError, ScenarioError
from fleetforge.replay import labels_for_all, replay_counterfactual, replay_exact, validate_episode
from fleetforge.scenario.presets import list_presets, load_scenario
from fleetforge.version import SIMULATOR_VERSION

app = typer.Typer(add_completion=False, no_args_is_help=True, help="FleetForge simulator CLI.")


def _fail(message: str, code: int = 2) -> None:
    typer.echo(f"FAIL: {message}")
    raise typer.Exit(code)


@app.command()
def scenarios() -> None:
    """List scenario presets."""
    for row in list_presets():
        typer.echo(f"{row['name']:<26} {row['tier']:<9} {row['description']}")
    typer.echo("OK")


@app.command()
def run(
    scenario: str = typer.Option("nominal", "--scenario", "-s"),
    controllers: str | None = typer.Option(None, "--controllers"),
    level: int | None = typer.Option(None, "--level", min=0, max=2),
    seed: int | None = typer.Option(None, "--seed"),
    seed_world: int | None = typer.Option(None, "--seed-world"),
    seed_events: int | None = typer.Option(None, "--seed-events"),
    seed_sensor: int | None = typer.Option(None, "--seed-sensor"),
    seed_controller: int | None = typer.Option(None, "--seed-controller"),
    horizon: int | None = typer.Option(None, "--horizon"),
    out: Path | None = typer.Option(None, "--out"),
    no_record: bool = typer.Option(False, "--no-record"),
    backend: str | None = typer.Option(None, "--backend"),
) -> None:
    """Run and record one episode."""
    try:
        resolved = _resolve(
            scenario, level, seed, seed_world, seed_events, seed_sensor, seed_controller, horizon
        )
        recorder = None
        if not no_record:
            from fleetforge.recording import Recorder

            recorder = Recorder(runs_dir=out)
        from fleetforge.runner import run_episode

        result = run_episode(
            resolved, _controllers(controllers), recorder=recorder, backend=backend
        )
    except ScenarioError as exc:
        _fail(str(exc), 2)
        return
    except BackendUnavailable as exc:
        _fail(str(exc), 2)
        return
    _print_summary(result)
    typer.echo("OK")


@app.command()
def validate(episode_dir: Path, deep: bool = typer.Option(False, "--deep")) -> None:
    """Validate an episode folder."""
    report = validate_episode(episode_dir, deep=deep)
    for error in report["errors"]:
        typer.echo(f"{error['id']} {error['table']} row {error['row']}: {error['reason']}")
    typer.echo("OK" if report["ok"] else "FAIL: validation errors")
    raise typer.Exit(0 if report["ok"] else 1)


@app.command()
def replay(episode_dir: Path) -> None:
    """Run the exact replay check."""
    result = replay_exact(episode_dir)
    if result.ok:
        typer.echo(f"replay matched {result.ticks_compared} ticks")
        typer.echo("OK")
        raise typer.Exit(0)
    typer.echo(f"mismatch at tick {result.first_mismatch_tick} ({result.field})")
    typer.echo("FAIL: replay mismatch")
    raise typer.Exit(1)


@app.command()
def counterfactual(
    episode_dir: Path,
    remove: int | None = typer.Option(None, "--remove"),
    all_events: bool = typer.Option(False, "--all"),
    mode: str = typer.Option("recorded", "--mode"),
) -> None:
    """Counterfactual replay for one event or every event."""
    if all_events:
        rows = labels_for_all(episode_dir, mode)
        typer.echo(f"wrote labels for {len(rows)} events to {episode_dir / 'labels.json'}")
        typer.echo("OK")
        return
    if remove is None:
        _fail("give --remove ID or --all", 2)
        return
    result = replay_counterfactual(episode_dir, remove, mode)
    typer.echo(
        f"event {result.event_id} mode {result.mode} divergence {result.first_divergence_tick}"
    )
    typer.echo("stage    deficit  latency")
    for stage, (deficit, latency) in enumerate(
        zip(result.labels["stage_deficit"], result.labels["stage_latency"], strict=True)
    ):
        typer.echo(f"{stage:<8} {deficit:<8} {latency}")
    typer.echo(
        "affected stages {affected} cascade {cascade} symptom {symptom}".format(
            affected=result.labels["affected_stages"],
            cascade=result.labels["cascade_depth"],
            symptom=result.labels["time_to_first_symptom"],
        )
    )
    typer.echo(
        f"delta delivered {result.deltas['delta_delivered']} rejected "
        f"{result.deltas['delta_rejected']} dropped {result.deltas['delta_dropped']}"
    )
    typer.echo("OK")


@app.command()
def export(
    episode_dir: Path,
    format_name: str = typer.Option("csv", "--format"),
    out: Path = typer.Option(Path("export"), "--out"),
) -> None:
    """Export the episode tables to CSV."""
    if format_name != "csv":
        _fail(f"unsupported format {format_name!r}", 2)
    from fleetforge.recording import read_episode

    episode = read_episode(episode_dir)
    out.mkdir(parents=True, exist_ok=True)
    for name, table in episode.tables.items():
        if table.num_columns == 0:
            continue
        target = out / f"{name.replace('.parquet', '')}.csv"
        with target.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(table.schema.names)
            for row in table.to_pylist():
                writer.writerow([_csv_cell(row[column]) for column in table.schema.names])
    typer.echo(f"exported {len(episode.tables)} tables to {out}")
    typer.echo("OK")


@app.command()
def bench(
    ticks: int = typer.Option(600, "--ticks"),
    backend: str | None = typer.Option(None, "--backend"),
) -> None:
    """Measure throughput per available backend."""
    try:
        rows = run_benchmark(ticks, backend)
    except BackendUnavailable as exc:
        _fail(str(exc), 2)
        return
    for row in rows:
        typer.echo(
            "backend {backend} recording {recording} ticks {ticks} "
            "seconds {seconds:.2f} ticks/s {rate:.0f}".format(
                backend=row["backend"],
                recording=row["recording"],
                ticks=int(row["ticks"]),
                seconds=row["seconds"],
                rate=row["ticks_per_second"],
            )
        )
    typer.echo("OK")


@app.command()
def serve(
    host: str = typer.Option("127.0.0.1", "--host"),
    port: int = typer.Option(8000, "--port"),
    runs_dir: Path = typer.Option(Path("runs"), "--runs-dir"),
    server: str = typer.Option("uvicorn", "--server"),
) -> None:
    """Start the API server and viewer (Uvicorn by default, or Granian when installed)."""
    if server not in ("uvicorn", "granian"):
        _fail(f"unknown server {server!r}; choose uvicorn or granian", 2)
        return
    from fleetforge.server.app import create_app

    if server == "granian":
        try:
            from granian import Granian
            from granian.constants import Interfaces
        except ImportError:
            _fail("granian is not installed; install the server extra or use --server uvicorn", 2)
            return
        import os

        os.environ["FLEETFORGE_RUNS_DIR"] = str(Path(runs_dir).resolve())
        typer.echo(f"FleetForge {SIMULATOR_VERSION} listening on http://{host}:{port} (granian)")
        Granian(
            "fleetforge.server.app:app_from_env",
            address=host,
            port=port,
            interface=Interfaces.ASGI,
            factory=True,
            log_level="warning",
        ).serve()
        return
    import uvicorn

    typer.echo(f"FleetForge {SIMULATOR_VERSION} listening on http://{host}:{port}")
    uvicorn.run(create_app(runs_dir), host=host, port=port, log_level="warning")


@app.command()
def demo(backend: str | None = typer.Option(None, "--backend")) -> None:
    """Run the nominal demo, record it, deep-validate it and print the summary."""
    from fleetforge.recording import Recorder
    from fleetforge.runner import run_episode

    try:
        scenario = load_scenario("nominal")
        recorder = Recorder()
        result = run_episode(scenario, "fixed_roles", recorder=recorder, backend=backend)
    except ScenarioError as exc:
        _fail(str(exc), 2)
        return
    except BackendUnavailable as exc:
        _fail(str(exc), 2)
        return
    _print_summary(result)
    if result.path is None:
        _fail("demo did not record", 1)
        return
    report = validate_episode(result.path, deep=True)
    typer.echo(f"episode {result.episode_id}")
    typer.echo(f"chain digest {result.chain_digest}")
    if not report["ok"]:
        for error in report["errors"]:
            typer.echo(f"{error['id']}: {error['reason']}")
        typer.echo("FAIL: deep validation")
        raise typer.Exit(1)
    typer.echo("deep validation ok")
    typer.echo("OK")


def _resolve(
    scenario: str,
    level: int | None,
    seed: int | None,
    seed_world: int | None,
    seed_events: int | None,
    seed_sensor: int | None,
    seed_controller: int | None,
    horizon: int | None,
) -> Any:
    overrides: dict[str, Any] = {}
    if level is not None:
        overrides["observation_level"] = level
    if horizon is not None:
        overrides["horizon"] = horizon
    seeds: dict[str, int] = {}
    if seed is not None:
        seeds = {"world": seed, "events": seed, "sensor": seed, "controller": seed}
    for key, value in (
        ("world", seed_world),
        ("events", seed_events),
        ("sensor", seed_sensor),
        ("controller", seed_controller),
    ):
        if value is not None:
            seeds[key] = value
    if seeds:
        overrides["seeds"] = seeds
    return load_scenario(scenario, overrides or None)


def _controllers(spec: str | None) -> dict[str, str] | str | None:
    if spec is None:
        return None
    if "=" not in spec:
        return spec
    mapping = {}
    for part in spec.split(","):
        agent, _, controller = part.partition("=")
        mapping[agent.strip()] = controller.strip()
    return mapping


def _print_summary(result: Any) -> None:
    counters = result.counters
    typer.echo(
        "ticks {ticks} delivered {delivered} rejected {rejected} dropped {dropped} "
        "arrived {arrivals} events {events}".format(
            ticks=result.ticks,
            delivered=counters.get("delivered", 0),
            rejected=counters.get("rejected", 0),
            dropped=counters.get("dropped", 0),
            arrivals=counters.get("arrivals", 0),
            events=result.events_total,
        )
    )


def _csv_cell(value: Any) -> str:
    if isinstance(value, list):
        return json.dumps(value)
    return str(value)


def main() -> None:
    """Console script entry point with documented exit codes."""
    try:
        app()
    except InjectionError as exc:
        typer.echo(f"FAIL: {exc.reason}")
        sys.exit(2)
    except FleetForgeError as exc:
        typer.echo(f"FAIL: {exc}")
        sys.exit(3)
    except typer.Exit:
        raise
    except Exception as exc:  # noqa: BLE001
        typer.echo(f"FAIL: {exc}")
        sys.exit(3)


if __name__ == "__main__":
    main()
