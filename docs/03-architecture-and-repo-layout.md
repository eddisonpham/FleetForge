# 03. Architecture and repository layout

## 1. Layering

A headless, deterministic core sits behind a small set of facades. The recorder, replay, PettingZoo wrapper, CLI and server are clients of the core. The viewer is a client of the server. Nothing in the core knows about any client.

Read the import direction as "may import from". Anything not allowed here is forbidden, and a test enforces it (docs/12, T-ARCH-1).

| Layer | Package | May import from |
| --- | --- | --- |
| 1. Catalogue | `fleetforge.catalogue` | standard library only |
| 2. Scenario | `fleetforge.scenario` | catalogue |
| 3. RNG | `fleetforge.rng` | standard library only |
| 4. World | `fleetforge.world` | catalogue, scenario |
| 5. Dynamics | `fleetforge.dynamics` | world, scenario, rng |
| 6. Disruptions | `fleetforge.disruptions` | world, scenario, rng, catalogue |
| 7. Observation | `fleetforge.observation` | world, scenario, rng, disruptions |
| 7b. Native bridge | `fleetforge.native` | catalogue, scenario, standard library, and the compiled module `fleetforge._native` |
| 8. Simulator facade | `fleetforge.sim` | layers 1 to 7b |
| 9. Controllers | `fleetforge.controllers` | catalogue, scenario, observation.layout only |
| 10. Recording | `fleetforge.recording` | catalogue, sim, world, scenario, disruptions, observation.layout |
| 11. Runner | `fleetforge.runner` | sim, scenario, controllers (a recorder is passed in as an object with `begin`, `record_step` and `finish` methods; the runner does not import recording) |
| 12. Replay | `fleetforge.replay` | sim, recording, controllers, runner, scenario, disruptions |
| 13. Envs | `fleetforge.envs` | sim, observation, scenario |
| 14. Server | `fleetforge.server` | sim, recording, replay, runner, controllers, scenario |
| 15. CLI | `fleetforge.cli` | everything above |

The Python reference engine is layers 4 to 7; the native engine is layer 7b. The facade (layer 8) holds either one behind the same engine contract (docs/15 section 5). The compiled module is imported only by `fleetforge.native`.

Controllers must never import `world` or `dynamics` (invariant P1). Only `observation.layout` (the field index tables), the catalogue and the static map from `scenario` are shared.

## 2. Repository layout

```
<project root>
  CLAUDE.md  README.md  Makefile  pyproject.toml  .gitignore
  .claude/skills/...            (from the kit)
  docs/  templates/             (from the kit)
  work/                         STATUS.md DECISIONS.md BACKLOG.md briefs/ reports/
  scenarios/                    preset scenario files (docs/06 tiers, docs/04 default)
  src/fleetforge/
    __init__.py  version.py
    catalogue/    entity definitions, versions, validity rules
    scenario/     models, loading, hashing, presets, overrides
    rng.py        keyed random draws
    world/        state dataclasses, canonical form, state hash, snapshot and restore
    dynamics/     demand.py belts.py claw.py amr.py tick.py rewards.py masks.py
    observation/  layout.py builders.py history.py
    disruptions/  schedule.py rules.py effects.py injection.py labels.py
    controllers/  base.py pathfinding.py idle.py random_valid.py fixed_roles.py
                  greedy_nearest.py recovery_aware.py human.py registry.py
    native/       bridge.py: loads the compiled module, version handshake, NativeEngine, backend selection
    sim/          simulator.py
    runner.py     run_episode: steps controllers against the simulator, optional recorder
    recording/    schema.py writer.py reader.py validators.py summary.py
    replay/       exact.py counterfactual.py
    envs/         pettingzoo_env.py
    server/       app.py sessions.py protocol.py static/
    cli.py
  native/         C++20 engine, C ABI, bindings, C and C++ tests, CMakeLists.txt (docs/15)
  frontend/       Vite and TypeScript project (docs/10)
  tests/
    unit/         one file per module
    contract/     entity and interaction contracts (docs/12)
    integration/  runner, recording, replay, env, server
    golden/       committed reference traces and their README
    e2e/          browser smoke
  runs/           gitignored output
```

## 3. Module responsibilities

| Module | Responsibility | Does not |
| --- | --- | --- |
| catalogue | Names, versions, and validity rules of supported entities | Hold runtime state |
| scenario | Pydantic models, YAML loading, validation, canonical hash, preset library, override merge | Run anything |
| rng | The keyed draw function and stream identifiers | Hold mutable state |
| world | Plain-data state, canonical dictionary, state hash, snapshot, restore | Contain rules |
| dynamics | The tick update and every rule of docs/04, masks, rewards | Read observations or events beyond overlays |
| disruptions | Schedule generation, rule checks, overlays, human injection, label computation | Mutate the world directly except through overlays |
| observation | Build per-agent vectors from world, apply level, delay and dropout | Change the world |
| native | Load the compiled engine, check versions, adapt it to the engine contract, resolve the backend choice | Contain simulation rules (they live in `native/`, docs/15) |
| sim | One facade object that owns an engine (py or native), state access, step, reset, snapshot | Know about files or clients |
| controllers | Decide actions from decoded observations | Touch world state |
| recording | Write and read episode folders; validators; summaries | Run the simulation (except through `replay` for deep validation) |
| runner | Run an episode with controllers; feed an optional recorder | Contain simulation rules |
| replay | Re-run an episode from its record; counterfactual runs and labels | Write episodes except via recording |
| envs | PettingZoo adapter | Add rules |
| server | Sessions, protocol, streaming, human input, static files | Contain simulation rules |
| cli | Argument parsing and orchestration | Contain logic beyond wiring |

## 4. Public API surface (the only names other layers may rely on)

- `fleetforge.Simulator` (constructed from a scenario, seeds and an optional `backend`), with `reset`, `step`, `snapshot`, `restore`, `privileged_state`, `state_hash`, `events`.
- `fleetforge.load_scenario`, `fleetforge.list_presets`.
- `fleetforge.run_episode` (runner: controllers and a recorder in, an episode folder out).
- `fleetforge.read_episode`, `fleetforge.validate_episode`.
- `fleetforge.replay_exact`, `fleetforge.replay_counterfactual`.
- `fleetforge.envs.FleetForgeParallelEnv`.
- `fleetforge.controllers.registry`: controller ids to factories.

Everything else is internal. Facades are documented in docs/09.

## 5. Conventions

- Dataclasses use `slots` and frozen dataclasses where state is immutable; world state is mutable but only through `dynamics`.
- Enums are integer-valued and listed in docs/04, with a single definition site.
- Errors: domain errors derive from `FleetForgeError`; invalid scenarios raise `ScenarioError` with the failing path and rule.
- Logging: standard `logging`, no prints in `src/` except the CLI.
- Tests live beside the layer they test in `tests/unit`; cross-layer behavior goes in `tests/contract` or `tests/integration`.
- Public docstrings state units (ticks, permille, cells).
