# 13. Post-MVP roadmap

Nothing here is built during Release 0.1. It exists so that backlog items have a home, and so that MVP design choices keep these doors open. Each release must be a complete increment, validated against the MVP's golden traces unless a spec change is made on purpose.

## 1. Hooks the MVP already provides

| Hook | Where | Used by |
| --- | --- | --- |
| Action masks and per-agent observation vectors | docs/05 | Any learning algorithm |
| Privileged state channel | docs/09 section 3 | Centralized critics, world models |
| Four seeds and keyed draws | docs/07 | Matched-seed experiments, counterfactuals |
| Event table with ground-truth labels, counterfactual labels | docs/06, 07 | Robustness studies, root-cause tasks |
| Recorded tables with action source and reward components | docs/07 | Offline learning and reward relabeling |
| Golden traces and the equivalence contract | docs/07 section 9, docs/15 section 4 | Validating any further implementation (Rust, GPU, WebAssembly) |
| C ABI | docs/15 section 9 | Bindings for other languages |
| PettingZoo parallel API | docs/09 | Common MARL libraries |

## 2. Candidate releases

| Release | Theme | Contents | Needs first |
| --- | --- | --- | --- |
| 0.2 | Learning baselines | Training harness; independent and centralized-critic PPO baselines on the PettingZoo env; evaluation harness over presets; learning curves and a results table | MVP; the native core of 0.1 is helpful but not required |
| 0.3 | Datasets | Behavior-source mixtures; dataset cards; train, validation and test split tooling by scenario and event configuration; offline BC and offline RL baselines; quality tiers | 0.2 |
| 0.4 | Throughput at scale | Native controllers; batched, multithreaded multi-episode stepping and parallel episode generation on the existing native core; zero-copy arrays for the environment | MVP native core (steps 16 to 21) |
| 0.5 | Builder | Interactive scenario builder in the 3D view: place and configure supported entities with validity checks; scenario versioning | MVP viewer |
| 0.6 | More world | More AMRs, second claw, diverters, a second topology, battery and charging, more disruption types (AMR degradation, communication loss) | Catalogue version bump and new contracts |
| 0.7 | Experiments | The research experiment grid of docs/14, statistics and plotting, preregistration notes | 0.2 to 0.4 |
| later | More languages | Rust or WebAssembly bindings over the C ABI; in-browser simulation; GPU rollout experiments, each validated against the golden traces | 0.4 |
| later | Beyond | Human-demonstration collection tooling, camera or sensor rendering, real-data calibration of event rates, blueprint import | A clear need |

Order is a suggestion; the research plan decides priority.

## 3. Rules for every future release

- Bump versions in `version.py`; changes that alter dynamics bump the simulator version and regenerate golden traces with a decision entry.
- Keep the specs disjoint: update the one file that owns each fact.
- Keep the loop, invariants and gates; extend docs/11 with a new plan file rather than editing the MVP plan.
- Never claim sim-to-real validity without external validation.
