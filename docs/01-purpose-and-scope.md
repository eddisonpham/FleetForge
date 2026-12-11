# 01. Purpose and scope

## 1. Purpose

FleetForge is a controllable simulator of a small automated material-handling system. A fixed library of entities (boxes, conveyors, a claw station, AMRs, a shelf sink, an order stream) interacts in one shared world. Seeded disruptions perturb that world in reproducible, labeled ways. Every run is recorded as one complete, synchronized episode.

The product serves two groups: people who want to watch, steer and break a simulated line (the viewer), and people who want clean, reproducible multi-agent control data and a standard environment API (the library). The MVP delivers both at small scale.

Release 0.1 is a *foundation*: complete and fully usable on its own, and shaped so that learning and experiments can be added without redesign (docs/13). It is deliberately polyglot: Python for orchestration and the reference core, C++20 (with a C ABI) for the fast core, TypeScript for the viewer (docs/15 section 2).

## 2. MVP capabilities (the full in-scope list)

| ID | Capability | Specified in |
| --- | --- | --- |
| C1 | Validated scenario files and a versioned entity catalogue | 03, 04 |
| C2 | Deterministic headless simulation of the four-stage workflow | 04 |
| C3 | Three agents (amr_0, amr_1, claw_0) with discrete actions and action masks | 05 |
| C4 | Three observation levels (O0 oracle, O1 symptom-only, O2 delayed and lossy) | 05 |
| C5 | Reward components and per-agent scalar rewards | 05 |
| C6 | Seeded disruption generator, five families, ground-truth labels, human injection | 06 |
| C7 | Complete episode recording (Parquet and JSON) with validators | 07 |
| C8 | Exact replay and counterfactual replay | 07 |
| C9 | Scripted controllers: idle, random_valid, fixed_roles, greedy_nearest, recovery_aware | 08 |
| C10 | PettingZoo parallel environment with a privileged state channel | 09 |
| C11 | CLI: run, validate, replay, counterfactual, scenarios, export, bench, serve | 09 |
| C12 | Browser viewer: isometric 3D, live run, human control, event injection, recording, replay | 10 |
| C13 | Native C++20 simulation core with a C ABI, bit-exact with the Python reference, selectable per run | 15 |

## 3. Fence: explicitly out of scope for Release 0.1

Nothing in this list may appear in the code, even partly or behind a flag:

- Any learning algorithm, training loop, policy network, reward shaping tool, or experiment grid.
- A drag-and-drop scenario builder or any editor that places entities in the 3D view.
- Blueprint, CAD or mesh import; articulated robots; physics beyond the rules in docs/04.
- More than six AMRs, more than one claw, or any belt topology other than one chained conveyor run (any number of lines, each up to five cells).
- Battery, charging, diverters, junctions, or additional entity types.
- Offline dataset packaging, dataset cards, train/test split tooling, or statistics and plotting for research.
- Rendered video or image dataset export; sensor camera simulation.
- Multi-user, accounts, remote deployment, authentication, or databases other than files.
- Native controllers, batched or multithreaded multi-episode stepping, GPU kernels, and bindings for languages other than Python and C (Rust, WebAssembly, Julia).

Ideas that fall here go to `work/BACKLOG.md` (skill `ff-scope-guard`).

## 4. Definition of usable

The MVP is usable when a person on a clean Linux or macOS machine, with Python and Node installed, can do journeys J1 to J6 without editing code. J7 additionally needs a C++20 compiler and CMake; without them the product still runs on the Python core.

| Journey | Steps | Success looks like |
| --- | --- | --- |
| J1 Install and demo | `make setup`, then `make demo` | A nominal episode is run, recorded, deep-validated, and a summary is printed |
| J2 Watch | `fleetforge serve`, open the printed address, choose a scenario, press play | The line runs with scripted controllers; disruptions appear in the event panel and in the scene |
| J3 Steer and break | Take over amr_0 with the keyboard; inject a conveyor jam; record; export | The episode is saved with human-tagged actions and a human-tagged event |
| J4 Replay | Load a saved episode; scrub; step; run exact-replay check; run a counterfactual without one event | The viewer shows the episode; the check reports hash match; the counterfactual reports per-stage differences |
| J5 Program it | Create the PettingZoo environment, roll out valid random actions, read the privileged state | The official PettingZoo API test passes; masks and `state()` behave as documented |
| J6 Read the data | Open an episode directory with pyarrow or pandas | Tables match docs/07 and the validation report is clean |
| J7 Go fast | `make native`, then `fleetforge bench --backend native` and `fleetforge demo --backend native` | The native core builds, reports a much higher tick rate, and the demo episode has the same chain digest as the Python run |

## 5. Design principles

1. **Contracts over features.** Each entity and interaction has a stated rule and a test.
2. **Determinism is non-negotiable.** Reproducibility is the product's main asset (docs/07).
3. **Ground truth is recorded, never leaked.** Observations are derived; privileged data stays on its own channel.
4. **Small and complete beats large and partial.** The world is small on purpose.
5. **Assumptions are labeled.** Event rates and severities are synthetic design assumptions, and every output says so (docs/06).

## 6. Glossary

| Term | Meaning |
| --- | --- |
| Tick | One simulated second; one decision step for every agent |
| Episode | One complete run of the shared world from reset to truncation |
| Agent | amr_0, amr_1, claw_0. The only decision makers. Conveyors are not agents in the MVP |
| Privileged state | Ground-truth world data, never part of an observation (except O0 flags) |
| Event | A disruption record: family, target, onset, duration, severity, source |
| Root event | An injected event. Downstream effects are consequences, not new events |
| Stage | One of supply, transport, transfer, takeaway (docs/04) |
| Golden trace | A committed reference run (state hashes and summary) that guards against behavior drift |
