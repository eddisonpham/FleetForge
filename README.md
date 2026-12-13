# FleetForge

Deterministic factory simulator in the spirit of a tycoon game: conveyor lines that merge, several package spawn points, refining machines that can shut down, one to three claw stations and a fleet of mobile robots. It records, replays and verifies every episode bit for bit, and ships a browser viewer with a floor builder and human control.

## Run

```bash
uv sync --all-extras
uv run fleetforge demo
uv run fleetforge serve
```

Open <http://127.0.0.1:8000>. Pick a run under **Example runs**, press **Play**.

Nine example runs climb one ladder: a single line, a second conveyor, two spawn points that merge,
refiners on each lane, a scripted machine shutdown, two claws on six lanes, a demand surge, a
three-spawn factory under severe faults, and a recovery drill. Each run names one of six plants
(`plant_starter`, `plant_l_shape`, `plant_hub`, `plant_refinery`, `plant_express`, `plant_mega`).

Windows: run these in Git Bash. Python 3.11+ and [uv](https://docs.astral.sh/uv/) only.
The viewer ships prebuilt; Node 20+ is needed only to rebuild it.

## Commands

```bash
uv run fleetforge scenarios                  # list presets
uv run fleetforge run -s nominal --seed 7    # run and record into runs/
uv run fleetforge validate runs/<id> --deep  # validators V1-V15
uv run fleetforge replay runs/<id>           # bit-exact action replay
uv run fleetforge counterfactual runs/<id> --all
uv run fleetforge export runs/<id> --out export/
uv run fleetforge bench                      # ticks/s
```

Exit codes: `0` ok, `1` validation or replay failure, `2` usage, `3` internal.

## Python

```python
import fleetforge

scenario = fleetforge.load_scenario("nominal", {"seeds": {"world": 7}})
result = fleetforge.run_episode(scenario, "fixed_roles", recorder=None)

env = fleetforge.FleetForgeParallelEnv("nominal")
observations, infos = env.reset(seed=0)
```

Agents: `amr_0`..`amr_5`, then `claw_0`..`claw_2`, in that order. AMR actions:
`NOOP UP DOWN LEFT RIGHT PICK DROP`. Claw actions: `NOOP PICK RELEASE`. An agent sees its
observation vector and its mask only.

## Factory rules

- Up to three package spawn points, each with its own queue of six boxes and its own pickup cell.
- Up to six conveyor lines. A line can receive from one line or merge from several; a merge is a
  collision point that admits one box per tick, offered in line order.
- A refiner sits on a conveyor cell, holds a box for its cycle and releases a finished product that
  skips the assembler. A `machine_breakdown` disruption stops it and stalls the lane.
- One to three claw stations, each unloading its own line. Raw boxes go to the assembler; refined
  boxes go straight to staging.
- Eleven scenario presets, including `machine_faults`, and a floor builder with tools for a second
  spawn point, a second claw and refiners.

## Develop

```bash
make check          # ruff + mypy
make test-fast      # unit and integration tests
make frontend-test  # viewer typecheck and tests
make e2e            # browser smoke test
make frontend       # rebuild the viewer into the package
make all            # everything
```

## Rules

- Integers only, keyed random draws, no wall clock. Same seeds and actions, same hashes.
- Controllers never read world state; ground truth stays in the privileged channel.
- Every output file carries `schema_version`, `simulator_version`, `catalogue_version`.

## Docs

`docs/01`-`docs/15`: world, agents, disruptions, determinism, controllers, interfaces,
viewer, native core.

MIT licensed.
