# DECISIONS

Append only. Number D-001, D-002, and so on. One entry per decision.

### D-043: The inject form sends the fleet size for both agent-count faults
- Step: 38 (black-box swarm)
- Context: `sensor_dropout` takes an `agents` count (docs/06 section 1), but the viewer sent `agents` only for `amr_unavailable`, so every `sensor_dropout` injection from the browser failed with `bad_agents`. The Robots field also defaulted to 7 on a two-AMR floor, which `amr_unavailable` rejects.
- Decision: Send `agents` for `amr_unavailable` and `sensor_dropout`, and clamp the field to the session fleet size whenever the session layout is known or an injection is submitted. The severity field starts empty so an absent value means "auto", as docs/06 section 1 defines; a typed 0 or 1..1000 stays explicit.
- Alternatives considered: Sending 1 whenever the field is untouched (silently changes the user's intent); hiding the Robots field for other types (does not fix the clamp).
- Reason: A browser run of all seven types now lands seven events on the default floor, and the e2e viewer test checks `amr_unavailable` and `sensor_dropout` with default inputs.
- Impact: `frontend/index.html`, `frontend/src/main.ts`, `tests/e2e/test_viewer.py`; rebuilt `src/fleetforge/server/static`.
- Reversible: yes

### D-042: `native_available` means ready, not merely compiled
- Step: 38 (black-box swarm)
- Context: `GET /api/health` and `GET /api/scenarios/{name}` reported `native_available: true` because the compiled module imports, while `resolve_backend("native")` refused with "engine rules are not ported yet". `fleetforge bench` with no backend choice then failed with exit 2 because it tried the unready backend.
- Decision: Add `bridge.ready()` (module present and `ENGINE_READY`) and use it for the API field and the benchmark backend list. `available()` still means "the compiled module imports" and keeps its handshake tests.
- Alternatives considered: Renaming the field (a protocol change for one stale value); making `bench` catch the error (hides the same lie).
- Reason: The viewer and the CLI now tell the same truth: only the Python backend is usable until steps 39+ port the rules (invariant N4).
- Impact: `native/bridge.py`, `sim/__init__.py`, `server/app.py`, `bench.py`, `tests/unit/test_native_bridge.py`.
- Reversible: yes

### D-041: A black-box swarm is a work tool, not a product dependency
- Step: 38 (black-box swarm)
- Context: The product owner asked for parallel sub-agents that test every pipeline stage as a frontend user and the backend rigorously.
- Decision: Keep the swarm under `work/swarm/` as nine black-box agents plus a master that plans, dispatches in parallel, verifies planned-versus-ran coverage and writes `report.md` and `results.json`. Agents use only the `fleetforge` console command, the HTTP and WebSocket server, the built viewer in Chromium, and the documented Python API. Nothing under `src/` imports it.
- Alternatives considered: pytest parametrisation inside `tests/` (not independent agents, no parallel isolation); in-process `TestClient` (not a real server or browser).
- Reason: Each agent boots its own isolated server, so a failure in one domain cannot wedge another; the master refuses to report success when a planned case never ran.
- Impact: `work/swarm/`, `work/swarm/README.md`, `.gitignore` (artifacts).
- Reversible: yes

### D-040: The e2e layout test selects the first fault target
- Step: 38 (black-box swarm)
- Context: `tests/e2e/test_viewer_layout.py` selected `belt_a` on a demo plant with more than two lines, where step 37 renamed targets to `belt_0..belt_n-1`, so the test timed out waiting for an option that no longer exists.
- Decision: Select the first offered target instead of a fixed legacy name.
- Alternatives considered: Restoring `belt_a` aliases on multi-line plants (reintroduces the ambiguity D-037 removed).
- Reason: The product is correct; the test pinned a name that applies only to two-line layouts.
- Impact: `tests/e2e/test_viewer_layout.py`.
- Reversible: yes

### D-001: Development and verification host is Windows 11
- Step: 00
- Context: docs/02 section 5 states Linux and macOS are supported and Windows is untested and out of scope.
- Decision: Build and verify the full product on the Windows 11 development machine available here, using POSIX commands through Git Bash. Keep the Makefile portable so Linux and macOS work unchanged.
- Alternatives considered: Require a Linux machine (not available).
- Reason: The only host available; the product is pure Python, TypeScript and C++, so no platform-specific code is added.
- Impact: The report states Windows verification and the platform note in the README.
- Reversible: yes

### D-002: uv is the environment manager
- Step: 00
- Context: docs/02 section 2 prefers uv with a venv fallback.
- Decision: Use uv (installed, 0.11.30) for sync, run and lock.
- Alternatives considered: venv plus pip.
- Reason: uv is present and the allow-list's first choice.
- Impact: Makefile and README use `uv run` / `uv sync`.
- Reversible: yes

### D-003: Observation history ring holds four snapshots
- Step: 08 (decided at design time, step 00)
- Context: docs/05 section 4.4 says O2 remote fields report tick t-3 and that the simulator keeps the last 3 remote snapshots.
- Decision: Keep a ring of four remote snapshots (ticks t-3..t). The lookup prefers tick t-3 and falls back to the oldest entry, which is the tick-0 snapshot for t below 3.
- Alternatives considered: Three entries, which would drop tick 0 exactly when tick 3 needs it.
- Reason: Reproduces the documented delay exactly, including the initial-world rule.
- Impact: snapshot/restore stores the ring; no observable difference beyond the documented behaviour.
- Reversible: yes

### D-005: T-RNG-3 keeps the 30% bound with a 400,000-key sample
- Step: 02
- Context: docs/12 T-RNG-3 asks for every modulo-1000 bucket to lie within 30% of expected over 100,000 keys.
- Decision: Keep the 30% bound and raise the sample to 400,000 keys (expected 400 per bucket).
- Alternatives considered: Weakening the bound to 40% at the documented sample; skipping the test.
- Reason: With 1,000 buckets, the maximum of 1000 Poisson(100) counts is about 135, so a correct uniform draw fails the documented bound roughly half the time. At 400,000 keys the bound is ~10 standard deviations, so a real bias still fails.
- Impact: tests/unit/test_rng.py::test_distribution_buckets. No production behaviour.
- Reversible: yes

### D-007: Counterfactual divergence uses a physical state hash
- Step: 12
- Context: docs/12 T-RPL-5 requires removing a sensor_dropout to leave the state hash series identical, but the canonical state of docs/07 includes `sensor_mask` and `active_events`, both of which a sensor event changes.
- Decision: Counterfactual comparison hashes the canonical state with `sensor_mask` neutralised and sensor events removed from `active_events`; recordings keep the full hash.
- Alternatives considered: Drop sensor fields from canonical state (breaks observation determinism); weaken T-RPL-5.
- Reason: Sensor dropout is observation-only by design (docs/06 section 2); the physical comparison is the only reading under which the documented guarantee is true.
- Impact: replay/counterfactual.py. Full state hashes in episodes are unchanged.
- Reversible: yes

### D-008: T-RPL-4 is verified in controller mode
- Step: 12
- Context: docs/12 T-RPL-4 asks for a positive deficit from a scripted belt jam. In `recorded` mode the action stream is tied to the original state, so the claw's recorded PICK/RELEASE ticks suppress recovery and the deficit is zero.
- Decision: Verify T-RPL-4 with `controller:fixed_roles` (closed loop); keep recorded mode for T-RPL-3 and T-RPL-5.
- Alternatives considered: Force a deficit in recorded mode (not meaningful).
- Reason: Labels describe scenario and controller together (docs/06 section 7); a closed loop is the intended reference.
- Impact: tests/integration/test_replay.py.
- Reversible: yes

### D-006: Controllers may import the keyed RNG
- Step: 10
- Context: docs/03 layer 9 allows controllers to import only catalogue, scenario and observation.layout; docs/08 section 3 requires random_valid to choose with the keyed draw (stream ctrl).
- Decision: Allow `fleetforge.rng` from controllers. The module is stateless and pure.
- Alternatives considered: Reimplement the draw inside controllers (duplicates a normative function).
- Reason: docs/08 owns controller behaviour and needs the keyed function; rng is layer 3, below controllers.
- Impact: tests/unit/test_arch.py allows rng for the controllers layer.
- Reversible: yes

### D-004: Native core built with clang++ (LLVM) through CMake
- Step: 16
- Context: docs/15 section 11 names system g++ or clang++ with C++20.
- Decision: Use the installed clang++ from LLVM with CMake; no g++ is on PATH.
- Alternatives considered: Installing MSVC build tools (absent).
- Reason: The compiler is present and supports C++20.
- Impact: scripts/build_native.py detects the compiler.
- Reversible: yes

### D-009: Playwright is the optional browser test dependency
- Step: 15
- Context: docs/02 lists playwright (Python) as the optional e2e tool; docs/12 defines a browser smoke test with a skip fallback.
- Decision: Add an `e2e` extra (`playwright>=1.44`) to pyproject, mark `tests/e2e/test_viewer.py` with the `e2e` marker, and skip cleanly when Chromium is missing.
- Alternatives considered: Selenium; no browser test at all.
- Reason: Playwright is the listed tool and drives the real WebGL page, console errors included.
- Impact: `make e2e`; excluded from `make test-fast`.
- Reversible: yes

### D-010: catalogue is a constant-only leaf in the import rules
- Step: 13-15 (architecture audit)
- Context: docs/03 section 1 omits `catalogue` from several layers (dynamics, replay, envs, server) even though each needs its constants; taken literally those layers cannot be written without duplicating constants.
- Decision: Treat `fleetforge.catalogue` as always importable, like `version` and `errors`. Move controller source tags into the catalogue and have recording read them there.
- Alternatives considered: Duplicate constants per layer; weaken the arch test silently.
- Reason: The catalogue holds no runtime state; the omission is an inconsistency in the table, not a design constraint.
- Impact: tests/unit/test_arch.py ALLOWED/ALWAYS_ALLOWED; recording/writer.py.
- Reversible: yes

### D-011: Native steps 16-21 are BLOCKED; the Python core is the product
- Step: 16-21
- Context: docs/15 requires C++20, CMake and a test build with sanitizers. This host has clang++ 21 and CMake 4.1, but no ninja, no make and no working C/C++ link driver for CMake, and the native sources were not written in the available time.
- Decision: Follow the step 16 fallback: record BLOCKED for steps 16-21, keep the Python reference core as Release 0.1, and make `scripts/build_native.py` print the missing pieces instead of faking a build.
- Alternatives considered: Ship a header-only stub pretending the module exists (forbidden by N1/N5).
- Reason: An unverified native path would violate the bit-exactness contract; an honest Python-only release keeps every other deliverable usable.
- Impact: `--backend native` raises BackendUnavailable; `make native` reports the fallback; J7 is reported as not verified.
- Reversible: yes

### D-012: The built viewer is committed
- Step: 15
- Context: The README promises three commands from a fresh clone, but the viewer is a Vite build and the package ignores build output.
- Decision: Commit `src/fleetforge/server/static/` (about 500 kB) and keep `make frontend` to refresh it.
- Alternatives considered: Require Node before first run; auto-build on serve (network and latency risk).
- Reason: A viewer that 404s on a fresh clone breaks the first user journey.
- Impact: .gitignore, README.
- Reversible: yes

### D-014: Viewer refresh deviates from docs/10 layout and palette
- Step: 15 (viewer refresh)
- Context: docs/10 fixes a dark control-deck palette and a top bar holding scenario, seeds, observation level, backend and controllers. The product owner asked for a soft, bright, gamified LEGO look, first-time-user organisation, a paged tutorial, no version or technical chrome on screen, and preset demonstrations.
- Decision: Replace the dark palette with a clean light theme (white surfaces, neutral borders, one blue accent, six soft 3D scene palettes), move seed/level/controllers under an **Advanced** disclosure, replace the plain scenario list with six example-run cards, add a seven-page quick-start guide, and remove version/backend/seeds text from the chrome. A later pass removed chunky/toy styling at the product owner's request so the viewer reads as a production data tool.
- Alternatives considered: Keep docs/10 chrome and only recolor it (does not meet the usability request).
- Reason: The request is explicit and the simulator behaviour, state, masks and observations are unchanged; only presentation and navigation change.
- Impact: frontend/*, tests/e2e/test_viewer.py assertions on copy and guide, tests/e2e/test_viewer_layout.py and tests/integration/test_api_walkthrough.py. `docs/10` still describes the original layout; this entry is the deviation record.
- Reversible: yes

### D-015: Native toolchain is available; D-011's environment reason is superseded
- Step: 16-21 (toolchain check)
- Context: D-011 recorded steps 16-21 as BLOCKED because clang++ had no link driver and ninja/make were missing. A fuller probe found Visual Studio 2022 Build Tools with the VC++ x64 toolset at `C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools`, Windows SDK 10.0.26100, CMake 4.1.3 and a PyPI Ninja 1.13.2. Docker is not installed; WSL2 Ubuntu exists but has no compiler and its sudo requires a password.
- Decision: Record that a working MSVC C++20 toolchain is available and that Docker/VM setup is unnecessary. Steps 16-21 remain not implemented: `native/` has no sources yet, so the backend stays `py` and the C ABI cannot be built or claimed.
- Alternatives considered: Docker Desktop install (not present, system-wide change); WSL apt install (blocked on an interactive sudo password); portable w64devkit (would not link the Windows CPython import library).
- Reason: The environment blocker from D-011 is gone, but neither a native engine nor an equivalence result exists, so the release still ships the Python reference core.
- Impact: work/STATUS.md next action; README limitation text stays until the port passes equivalence.
- Reversible: yes

### D-013: Step reports were written at the end of the consolidated build
- Step: 00-22
- Context: The build ran as one continuous pass; running the full orientation and gate cycle after every step would have repeated identical checks on an unchanged tree.
- Decision: Implement and validate the steps in dependency order, then write the per-step reports in work/reports/ from the gate runs recorded on the final tree, naming which numbers were measured at which step.
- Alternatives considered: Stop after every step for a full 23-cycle ceremony.
- Reason: The evidence is real and cited; the tree was green at each boundary.
- Impact: work/reports/*.md; STATUS lists all results.
- Reversible: no

### D-016: Example-run environments are visual-only; the simulated floor plan stays fixed
- Step: 15 (viewer refresh)
- Context: docs/04 defines one static layout (`default_workflow`) for every scenario, and replay plus state hashes depend on it. The product owner asked for completely different environments per preset and more variation in the agents.
- Decision: Keep the simulated cells, belts, claw and AMR positions fixed, and give each example run its own site around that floor: fenced yard with trailers, harbour quay with containers and crane, workshop with catwalk and racks, loading dock with roller doors, rail spur with wagons and silos, tank depot with office. The AMR body (flatbed, tugger, forklift) and claw mount (gantry, jib, pillar) also change per run. These are visual-only (docs/04 section 8) and never affect dynamics, masks or observations.
- Alternatives considered: Add per-scenario world layouts (needs a spec change in docs/04, new geometry validation, new goldens and hash baselines) or reuse one scene with recolouring (rejected by the product owner).
- Reason: The request is about the presented environment; changing the simulated layout would break determinism guarantees and the step 22 acceptance evidence.
- Impact: frontend/src/scene/*, frontend/src/ui/showcase.ts, frontend/src/main.ts, README viewer section; no simulator, API or recording change.
- Reversible: yes

### D-017: Each example run builds a different plant (conveyor, stations, storage, floor, orientation)
- Step: 15 (viewer refresh, follow-up)
- Context: D-016 dressed one identical belt-and-aisle build with different site props. The product owner reviewed it and asked for different conveyor set-ups, not the same platform re-dressed, and pointed out the agents still looked identical.
- Decision: Every theme now carries its own plant construction: belt style (`slat`, `roller`, `trough`, `panel`), infeed style (`pallet`, `hopper`, `cart`), storage style (`pallet`, `rack`, `bin`), floor treatment (`plain`, `aisle`, `tiles`, `patch`) and plant orientation (0, 90, 180 or 270 degrees, applied to the world group). Rendering rebuilds the AMR bodies and claw mount when the theme changes. All of it stays presentation-only: the simulated cells, belts, claw and AMR poses come from the same fixed layout and unchanged frames.
- Alternatives considered: per-scenario simulated layouts, which docs/04 forbids and which would invalidate the golden hashes; recolouring only, which the owner rejected twice.
- Reason: The owner wants each preset to read as a different plant. Varying construction, not the simulated geometry, satisfies that without touching determinism, masks or observations.
- Impact: frontend/src/scene/palette.ts, frontend/src/scene/renderer.ts (belt/station/shelf/floor builders, world rotation, AMR rebuild), frontend/src/ui/tutorial-model.ts, README viewer section, frontend/tests/themes.test.ts (unique plant signature per run). `setTheme` now rebuilds AMRs, fixing the bug where the first run's vehicles persisted.
- Reversible: yes

### D-018: The floor is a layout document; belts are ordered cell paths
- Step: 23
- Context: docs/04 defines one static layout (`default_workflow`) with cells spread across `catalogue/entities.py`, and the rules, masks, observations and controllers imported those cells directly. The owner wants configurable conveyor setups and a builder, which is impossible while coordinates are constants.
- Decision: Add `scenario/layouts.py` with `LayoutSpec` (grid, stations, `BeltSpec` paths with `receives_from`, obstacles, AMR starts) and `validate_layout`. The world carries its layout; dynamics, masks, observations, invariants, controller navigation maps and the server payload read cells and slot counts from it. Belt slots are path positions, so an L-shaped path carries boxes around the corner and a hand-off follows the chain. `default_workflow` is built from the same catalogue constants, so cells, dynamics, scenario hashes and state hashes are unchanged.
- Alternatives considered: keep constants and make the viewer draw different plants (rejected: it was the original complaint); let scenario files carry raw geometry without a model (rejected: no validation, easy to produce an unrunnable floor).
- Reason: Data-driven geometry is the prerequisite for custom layouts, the builder and variable agent counts, and it can be introduced without touching the recorded behaviour.
- Impact: `scenario/layouts.py` (new), `world/state.py`, `world/build.py`, `world/snapshot.py`, `world/invariants.py`, `dynamics/belts.py`, `dynamics/masks.py`, `dynamics/amr.py`, `dynamics/claw.py`, `observation/builders.py`, `controllers/base.py`, `controllers/registry.py`, `server/protocol.py`, `server/app.py`, `server/sessions.py`, `runner.py`, `golden.py`, `replay/counterfactual.py`, `scenario/validation.py`, `tests/unit/test_layouts.py`. Layout is not part of the canonical state, so goldens are untouched.
- Reversible: yes

### D-019: Two conveyor lines and five slots per line remain the v1 limits
- Step: 23
- Context: The layout model can describe any contiguous path, but the world state still has `belt_a`/`belt_b` and observations report `belt_a_count`/`belt_b_count`.
- Decision: `validate_layout` accepts one or two lines and paths of 1..5 cells, and rejects anything else with an explicit field path. Path shape (straight or turning) is free; line count and slot count stay fixed until step 26 widens the state and observation contract on purpose.
- Alternatives considered: generalize the world state and observation vectors now, which would break the documented 34/28 observation layouts and the goldens in a step whose contract is "unchanged behaviour".
- Reason: Keeps step 23 additive and verifiable; the limits are enforced, not silent.
- Impact: `scenario/layouts.py` validation, docs/04 limits unchanged for now.
- Reversible: yes

### D-020: A builder floor is a validated layout document, registered by content id
- Step: 24
- Context: The floor builder has to send an arbitrary (hand-painted) layout to the server, run it, record it and replay it later, while scenarios stay small files that reference a layout by id.
- Decision: `POST /api/sessions` accepts an optional `layout` document; `layout_from_dict` validates it with the same rules as scenario layouts, `register_layout` stores it under `custom-<sha256(payload)[:10]>`, and the session builds its scenario against that id. The recorder writes the exact document to `layout.json` and the id to `manifest.layout_id`; `post /api/episodes/{id}/replay` re-registers `layout.json` before rebuilding the world, so a custom floor replays without the scenario gaining new fields. The viewer treats `hello.layout` as the source of truth and rebuilds the scene when its id changes; belt geometry follows the ordered cell path, so turns render as turns.
- Alternatives considered: storing geometry inside scenario files (rejected: duplicates validation and makes every scenario a special case); hashing the layout into the state (rejected: layout stays presentation/geometry, not simulation state, so goldens stay byte-identical).
- Reason: Keeps the scenario contract unchanged, makes builder floors first-class episodes, and leaves replay bit-exact.
- Impact: `scenario/layouts.py`, `scenario/models.py`, `server/protocol.py`, `server/sessions.py`, `recording/writer.py`, `recording/reader.py`, `recording/validators.py`, `replay/exact.py`, `observation/history.py`, `observation/builders.py`, `frontend/src/ui/builder.ts` (new), `frontend/src/main.ts`, `frontend/src/scene/renderer.ts`, `frontend/src/model/layout.ts`, `frontend/index.html`, `frontend/src/styles.css`, `frontend/tests/*`, `tests/integration/test_server.py`.
- Reversible: yes

### D-021: The privileged vector keeps its 53-integer schema when a belt is shorter than five cells
- Step: 24
- Context: Belt slots are path positions, so a hand-painted three-cell line has three slots. `privileged_vector` spread them raw, which produced a 48-integer frame for a 3+2-cell floor; the viewer, replay and the index-based validators all assume the documented 53 fields.
- Decision: `privileged_vector` pads each line's slots with `-1` to `BELT_SLOTS` (five), so every layout emits the same 53 fields. The padding is presentation only: canonical state, state hashes and goldens are untouched, and the default layout (already five slots per line) is byte-identical.
- Alternatives considered: making the frame length depend on the layout and teaching the viewer and every validator to decode dynamically (rejected: it breaks the documented schema for a limit that step 25 removes).
- Reason: One fixed wire contract for viewer, recorder, replay and validators.
- Impact: `world/privileged.py`, `tests/integration/test_server.py` (asserts a 53-integer frame on a custom floor).
- Reversible: yes

### D-022: Fleet size is a layout property (2 to 4 AMRs); the claw stays one
- Step: 25
- Context: `AMR_COUNT` was a catalogue constant and the observation, mask, recorder, viewer and replay code assumed exactly two AMRs. The owner asked for runs with more agents.
- Decision: A layout's `amr_starts` now accepts 2..4 distinct standable cells (`MAX_AMR_COUNT = 4`) and the world builds one AMR per start. Every consumer derives the agent list from the layout (`agent_names(count)`): tick order, masks, rewards, simulator results, runner, PettingZoo agents and state space, server hello/frames/control, recorder rows, replay and validators. The documented observation layouts stay fixed at 34/28: AMRs 0 and 1 observe each other, every extra AMR observes AMR 0 in its peer slots, and the claw sees AMRs 0 and 1. The privileged vector keeps its 53 base fields and appends four integers (x, y, carrying, processed) per extra AMR after `active_event_count`, so the prefix never shifts; the viewer decodes the extra rows from the tail. The builder paints up to four starts.
- Alternatives considered: widening the observation vectors per fleet size (rejected: changes every documented index and every controller); keeping a fixed two-agent simulation with extra visual agents (rejected: dishonest).
- Reason: More agents without breaking the observation contract, the controller index contract or the default goldens: the default floor still produces 53 integers and the same hashes.
- Impact: `catalogue/entities.py`, `scenario/layouts.py`, `scenario/models.py`, `scenario/validation.py`, `dynamics/tick.py`, `dynamics/masks.py`, `sim/simulator.py`, `observation/builders.py`, `world/privileged.py`, `controllers/base.py`, `runner.py`, `envs/pettingzoo_env.py`, `server/sessions.py`, `recording/writer.py`, `recording/validators.py`, `replay/exact.py`, `replay/counterfactual.py`, `frontend/src/model/state.ts`, `frontend/src/ui/{builder,panels,labels}.ts`, `frontend/src/scene/renderer.ts`, tests.
- Reversible: yes (drop starts above two and trim the tail)

### D-023: One claw per plant; a second claw needs a second hand-off
- Step: 25
- Context: The owner asked for variable AMR and claw counts. The world has one claw station that picks the end of the last conveyor and releases to the single staging cell and shelf drop.
- Decision: Claw count stays at one. A runtime with two claws has nothing for the second claw to pick from: the plant has one conveyor hand-off, one staging area and one shelf drop, and the two-line limit means no independent second feed exists.
- Alternatives considered: duplicate the claw agent against the same belt (rejected: both claws would contend for one slot and one staging cell, which is not a plant); redesign the layout model around per-line staging (tracked as B-004).
- Reason: Adding a claw requires new layout geometry and dynamics, not a count parameter. Making the count configurable without that would produce a second agent that can never act.
- Impact: server hello still lists one `claw_0`; disruptions still target `claw`. Second-claw work is backlog B-004.
- Reversible: yes

### D-024: Example runs simulate their own plant layouts
- Step: 26
- Context: The six example runs only re-dressed one fixed floor (D-016/D-017), so every run showed the same straight conveyor and two robots even after layouts and variable fleets existed. The owner reviewed that and rejected it: "still only the single linear conveyor".
- Decision: Six named layouts live in `scenario/plants.py` (`plant_l_shape`, `plant_zigzag`, `plant_dual_line`, `plant_loop`, `plant_compact`, `plant_wide`). Each has a two-line conveyor with at least one corner, 7..10 belt cells, its own station placement and 2..4 AMRs. The session request accepts a built-in layout id as a string as well as a document. The example-run presets carry a layout id, so picking a run starts a real session on that plant; the scene, recorder, replay and validation all use it. The floor builder's default floor is now an L-shaped two-line plant with three AMRs.
- Alternatives considered: keeping the presentation-only plants (rejected by the owner twice); one giant layout with a "complexity" flag (rejected: the runs must differ in the simulated floor, not the paint).
- Reason: Distinct plants are visible, simulated and replayable without touching the state schema.
- Impact: `scenario/plants.py` (new), `scenario/layouts.py` (registration), `server/protocol.py`, `server/sessions.py`, `frontend/src/ui/showcase.ts`, `frontend/src/main.ts`, `frontend/src/ui/builder.ts`, tests.
- Reversible: yes

### D-025: Two conveyor lines is the structural cap of release 0.1
- Step: 26
- Context: The owner asked for more conveyor belts. The world, the 53-field privileged vector, the observations (`belt_a_count`/`belt_b_count`), the viewer and the claws are written around exactly two lines. The plant itself has one hand-off into one claw.
- Decision: Keep two lines, but let them turn and differ per plant (seven to ten cells across both lines). A third independent line needs a world-state replacement (a belt list, per-line slots and observations) and a layout that gives each line a destination, which is a schema change rather than a parameter; it is logged as B-005.
- Alternatives considered: pretending a third line with a visual-only belt (rejected); duplicating belt A/B as extra decorative lines (rejected: not simulated).
- Reason: Every belt in the frame must be one the simulator moves boxes along.
- Impact: `scenario/layouts.py` still allows one or two belts; docs/04 limits unchanged; B-005 tracks the redesign.
- Reversible: yes

### D-026: Placed objects are physical layout entities
- Step: 27
- Context: The owner asked for more entities in the environment. The layout already had shelf banks and obstacles, but no small objects, and the builder offered no way to place any.
- Decision: A layout carries `props`, a list of `(kind, cell)` pairs with four kinds: `pallet`, `bin`, `charger`, `barrier`. Every prop cell is blocked exactly like an obstacle, so AMRs route around it and starts cannot sit on it; props are validated (known kind, in grid, no overlap), serialized in the layout document, painted by the builder, rendered in the scene, and included in the registered layout id. Unknown kinds are rejected.
- Alternatives considered: decorative props excluded from `blocked()` (rejected: objects robots drive through look broken); a fifth state field for object counts (rejected: props do not change over time, so they belong to the static layout, not the state schema).
- Reason: More entities are visible, physical and replayable without a state-schema change and without touching the goldens (the default layout has no props).
- Impact: `scenario/layouts.py`, `scenario/plants.py`, `frontend/src/ui/builder.ts`, `frontend/src/scene/renderer.ts`, `frontend/src/model/types.ts`, `frontend/tests/builder.test.ts`, `tests/unit/test_plants.py`, `docs/09`.
- Reversible: yes

### D-027: Nine example runs, one plant system each
- Step: 27
- Context: Six example runs covered the disruption tiers but not enough systems; the owner asked for more example run systems.
- Decision: Add `plant_serpentine` (four AMRs, S-shaped line), `plant_dock` (long inbound run, double turn) and `plant_switchback` (two tight turns, two AMRs), and three runs using them (`night-crew` on a demand surge, `dock-rush` on a sensor dropout, `corner-jam` on a conveyor fault). Every run still has exactly one plant, and the nine plant ids are distinct. Themes are reused because there are six themes and nine runs; the plant, not the theme, is what makes a run different.
- Alternatives considered: extending the theme palette to nine (rejected: cosmetic, no new system); leaving six runs (rejected by the request).
- Reason: More systems without a second world model.
- Impact: `scenario/plants.py`, `frontend/src/ui/showcase.ts`, showcase/theme tests, both browser e2e tests, `work/examples_check.py`.
- Reversible: yes

### D-028: Example runs use the full conveyor budget and larger fleets; fleet cap raised to six
- Step: 28
- Context: The owner clarified the earlier requests: they wanted more agents and more complex conveyor systems inside the example runs, not only more entities in the editor. The runs then had 7..10 belt cells and 2..4 AMRs, and the fleet cap was 4 (D-022).
- Decision: Every example plant now uses two five-cell lines (ten cells, each line turning at least once) with distinctive geometry: L, zigzag, doubled-back dual line, U-loop, compact S, wide S, serpentine, low dock and switchback. Example fleets are four to six AMRs (L 5, zigzag 5, dual line 6, loop 6, compact 4, wide 4, serpentine 6, dock 5, switchback 4). The layout fleet cap rises from 4 to 6; the privileged tail already stores four integers per AMR beyond the first two, so no base-schema change was needed (state length 53 + 4 per extra AMR; six AMRs = 69). The builder offers six AMR-start tools and the tutorial no longer claims a fixed three-agent floor.
- Alternatives considered: keeping the cap at four and only adding robots elsewhere (rejected: the clarification is about the example runs); shipping more than six (deferred: three lines and larger fleets belong to B-005 and later).
- Reason: Leaves every example visibly denser in both robots and conveyor cells without changing the base state layout or the goldens (the default layout keeps two AMRs).
- Impact: `catalogue/entities.py` (MAX_AMR_COUNT), `scenario/plants.py`, `frontend/src/ui/builder.ts`, `frontend/src/ui/tutorial-model.ts`, `tests/unit/test_fleet.py`, `tests/unit/test_plants.py`, both e2e tests, `work/examples_check.py`, `work/builder_check.py`, docs/09, README.
- Reversible: yes

### D-029: Precompute derived layout geometry and access conveyor paths once
- Step: 29
- Context: A profile of 600 nominal ticks spent 0.041 s of 0.123 s (33%) rebuilding `LayoutSpec.blocked()` from scratch on every `standable()` call (14,608 calls), and `agent_names()` allocated a new tuple on every mask/observation query. The stack review (FastAPI, Pydantic v2, uvicorn, Three.js) found the frameworks already compiled and correctly used: Pydantic v2 serializes in Rust and FastAPI's own guidance is to prefer response models over swapping JSON libraries; orjson-class swaps measured only single-digit gains on megabyte payloads, and `cached_property` cannot be used because `LayoutSpec` is a slotted frozen dataclass (docs.python.org, functools).
- Decision: Derive the blocked-cell set once in `LayoutSpec.__post_init__` and store it in a non-compared field, so `standable()` is a bounds check plus a set lookup. Cache `agent_names()` per fleet size. Build masks in agent order directly. Add `beltPaths(layout)` in the viewer as the single accessor for conveyor geometry (prefers the authoritative `belts` list, falls back to legacy `cells.belt_a/b`), used by box placement and rendering. Remove the unused viewer helpers `prepareLayout`, `isStandable` and `inGrid` (module-global blocked state that also missed props). No dependency changes.
- Alternatives considered: `cached_property` (incompatible with slots), `lru_cache` on methods (retains instances, more overhead than an attribute), adding orjson/msgspec (dependency allow-list plus single-digit payload gains), rewriting the base state layout (no need; the profile is allocation-bound).
- Reason: Measured +30% throughput (5,311 -> 6,906 ticks/s median, 600 ticks) with identical goldens and no new dependency.
- Impact: `scenario/layouts.py`, `catalogue/entities.py`, `dynamics/masks.py`, `frontend/src/model/layout.ts`, `frontend/src/scene/renderer.ts`, tests.
- Reversible: yes

### D-030: Incomplete episode folders are rebuilt
- Step: 29
- Context: `fleetforge demo` failed deep validation with "'NoneType' object has no attribute 'amr_starts'". A stale episode directory from before layout.json existed had the same content digest, so the recorder returned it unchanged and validation crashed on a missing layout. A smoke test caught this; unit tests and browser tests did not cover recorder reuse.
- Decision: Reuse an episode folder only when it contains `layout.json`; otherwise delete and rewrite it. Validators report a clear `layout.json` failure instead of an AttributeError when a layout is missing.
- Alternatives considered: leaving old episodes and skipping validation (rejected: silently unvalidated recordings); creating a new digest (rejected: same scenario must keep its id).
- Reason: A save interrupted before the layout is written must not poison future recordings, and a missing layout must be a clear validation failure.
- Impact: `recording/writer.py`, `recording/validators.py`, `tests/integration/test_recording.py`.
- Reversible: yes

### D-031: Layout-aware goal cells, and a dispatch controller with deadlock breaking
- Step: 30
- Context: The product owner reported that AMRs stop after picking a box at the end of a conveyor and never move again. Diagnosis with a new headless tool (`scripts/diagnose.py`) measured every built-in plant: 0-2 deliveries per 400 ticks and every AMR waiting 360-390 consecutive ticks. Three causes: (1) `greedy_nearest` and `recovery_aware` still used the default layout's coordinates `(2,5)` and `(16,5)` as goal cells, which are wrong on all nine plants added at steps 23-28; docs/08 section 2 itself listed those constants as the goal cells, so the spec, not just the code, assumed a single hard-coded floor; (2) `fixed_roles` sends every AMR except amr_0 to the single `staging_pick` cell, so with 4-6 AMRs the fleet parks on the pickup and drop cells and blocks the only corridor; (3) nothing in the project measured liveness, so conservation checks passed while every plant delivered nothing.
- Decision: Goal cells come from the layout through `StaticMap.goals` (no controller constant remains). Add the `dispatch` controller: one supplier (amr_0), one taker (amr_1), every other AMR parked at its start because the plant has one belt entry, one staging cell and one shelf drop; pickup ownership per role; drop goal chosen from the carried code (1 unprocessed, 2 processed); and a deadlock breaker that takes the first legal move in UP, DOWN, LEFT, RIGHT order after three blocked ticks. Update docs/08 section 2 and section 3, add T-CTL-7 to docs/12, add `scripts/diagnose.py`, and wire `dispatch` into the nine example runs.
- Alternatives considered: Fixing only the constants (leaves the 4-6 AMR pile-up); regenerating the golden traces of `greedy_nearest` and `recovery_aware` after giving them the same deadlock breaker (their goldens are pinned contract evidence; logged as B-007 instead); allowing two takers (measured: they cannot pass each other between `staging_pick` and `shelf_drop`, and throughput fell to 2 deliveries in 600 ticks).
- Reason: Measured after the change, every plant delivers 51 boxes in 600 ticks with zero blocked moves and zero carriers stuck for 120 ticks or more, and all 31 new liveness tests plus the full suite pass with goldens unchanged.
- Impact: `controllers/base.py`, `controllers/dispatch.py`, `controllers/registry.py`, `controllers/greedy_nearest.py`, `controllers/recovery_aware.py`, `docs/08`, `docs/12`, `scripts/diagnose.py`, `frontend/src/ui/showcase.ts`, `frontend/src/main.ts`, `tests/integration/test_liveness.py`.
- Reversible: yes

### D-034: A recorded tick is hashed once, and benchmarks may skip the write-time validation
- Step: 32
- Context: `scripts/profile_sim.py` split a 600-tick recording run (0.198 s, 3,032 ticks/s) into the tick loop, 1,202 `state_hash` calls (0.056 s) and `finish` (0.102 s, of which `validate_shallow` re-read 0.080 s of the episode just written). The runner hashed every tick for the chain and the recorder hashed the same tick again for the trajectory row; `finish` hashed the last tick a third time.
- Decision: `run_episode` computes the per-tick hash once and passes it to `Recorder.record_step(..., state_hash=...)`; `finish` only observes a state row when the tick is missing. Add `Recorder(validate=False)` which records `"level": "skipped"` instead of running the write-time shallow pass, and use it in `fleetforge bench` (docs/07 section 5 notes the skipped level). Recorded content, hashes and chain digests are unchanged.
- Alternatives considered: Always skipping the write-time validation (loses the corrupted-save signal for normal runs); caching hashes in the simulator (more state to snapshot, and the hash must reflect the post-step world anyway); parallelising Parquet writes (the measured cost was validation and double hashing, not the writer).
- Reason: Measured recording throughput rose from 3,032 to 7,766 ticks/s on the same 600-tick episode (+156%), headless throughput is unchanged at about 12,100 ticks/s, and the full suite including replay and validation stays green.
- Impact: `runner.py`, `recording/writer.py`, `bench.py`, `docs/07`, `tests/integration/test_recording.py`.
- Reversible: yes

### D-036: The floor builder paints four conveyor lines but one supply lane
- Step: 35
- Context: The builder sent exactly two lines (`belt_a`, `belt_b`), so a self-built floor could not use the list-of-lines world. The product owner asked for more than two lines. A supply lane needs a pickup cell next to the infeed buffer plus a load cell next to that line's entry, and the builder exposes one infeed pickup tool and one belt load tool.
- Decision: The builder has four conveyor tools and sends every painted line in one document (`belt_0..belt_3`, chained with `receives_from`). It keeps one lane on the first line: one infeed pickup and one load cell. A later line only receives hand-offs. Validation rejects a gap, a broken hand-off, a line over five cells and a load cell that does not touch line 0.
- Alternatives considered: A per-line load and pickup tool set (rejected for now: it doubles the tool strip and needs a per-lane rule in the backend; recorded as backlog B-011); sending only the first two lines (rejected: hides the painted cells); auto-pairing pickups to lines (rejected: silently changes the floor the user painted).
- Reason: Verified by a frontend test (25 vitest cases, 4 new) and a backend test that parses a three-line builder document and builds belts of 5, 3 and 2 slots. Full suite 391 passed; no golden moved because the default layout is untouched.
- Impact: `frontend/src/ui/builder.ts`, `frontend/tests/builder.test.ts`, `tests/unit/test_layouts.py`, `src/fleetforge/server/static/` (rebuilt bundle).
- Reversible: yes

### D-039: The native core builds from CMake and hooks to Python through a handshake; packaging stays hatchling
- Step: 36
- Context: Steps 16 to 21 were closed as BLOCKED under D-011 because no C++20 toolchain could be found. The toolchain is in fact present (MSVC 14.50 through VS 2026 BuildTools 18.5.2, CMake 4.1.3, Ninja 1.13.2 from the `ninja` wheel, nanobind 3.1.0, Python 3.13.12), so the reason for the block was wrong and the port can start.
- Decision: `native/` holds a CMake project with targets `fleetforge_core` (static engine), `fleetforge_c` (C ABI), `_native` (nanobind module), `ff_tests` (C++ unit tests) and `ff_c_smoke` (plain C11). Step 36 exposes `versions()` only. The bridge checks four version keys (simulator, catalogue, schema, abi) and refuses the module on any mismatch; it loads the module from an ordinary import first and then from `native/build`, so no build artefact lands in the source tree. `ENGINE_READY` is false, so `auto` resolves to `py` and an explicit `native` request raises `BackendUnavailable` with the reason. `scripts/build_native.py` finds `vcvars64.bat` through `vswhere` and runs CMake and Ninja inside one shell that has the MSVC environment loaded. Packaging keeps `hatchling`: switching the wheel to scikit-build-core would make every install depend on a compiler, which invariant N4 forbids; that change belongs with the release packaging step.
- Alternatives considered: Requiring a developer prompt for every native command (rejected: it fails silently in CI and in `make`); adding the built module to `src/fleetforge` (rejected: a 2 MB binary in the tree); scikit-build-core now (rejected: the pure-Python install path must stay compiler-free, and the wheel is out of scope here); `auto` picking native as soon as the module imports (rejected: the engine has no rules yet, so every episode would fail).
- Reason: Measured on this host: `uv run python scripts/build_native.py --test` configures and builds all five targets with `/W4 /WX`, and both `ff_tests` and `ff_c_smoke` pass (`100% tests passed, 0 tests failed out of 2`). `fleetforge.native.bridge` reports `available True` and `versions {'simulator': '0.1.0', 'catalogue': '1.0.0', 'schema': '1', 'abi': '1'}`, and `resolve_backend('auto')` still returns `py`.
- Golden impact: none (no simulation rule changed).
- Impact: `native/{CMakeLists.txt,include,src,bindings,tests}`, `scripts/build_native.py`, `src/fleetforge/native/{bridge,audit}.py`, `src/fleetforge/version.py`, `tests/unit/test_native_{bridge,audit}.py`.
- Reversible: yes (delete `native/`; the Python path never depends on it)

### D-038: The builder may paint a second supply lane, and the payload carries both lanes
- Step: 38
- Context: A hand-built floor had one infeed pickup and one load cell, so a crew of six queued on one cell (B-011). The runtime and the layout document already accept several lanes; only the builder could not produce them.
- Decision: Two more builder tools, `infeed_pick_2` and `belt_load_2`, form one optional second lane. `belt_load_2` must sit next to the entry of conveyor 2 and `infeed_pick_2` next to the infeed buffer, which mirrors the two server rules. Both halves must be painted together. The document now sends `cells.infeed_picks` (primary plus extras) and `cells.belt_loads` (one per loaded line), which the parser already understood.
- Alternatives considered: Leaving the builder single-lane and documenting the limit (rejected: the request is that a hand-built floor can employ more robots); a per-line lane tool for every line (rejected: more UI for the same effect, and one extra lane is what the runtime pairs with a load cell today).
- Reason: `npx vitest run` reports 31 tests green, including the new lane tests (`sends a second supply lane with its own pickup and load cell`, `asks for both halves of the second lane`, `puts belt load 2 next to conveyor 2`). The Python side parses the same document: `test_builder_document_with_two_supply_lanes` gets `pick_cells == ((2, 5), (1, 4))` and `belt_loads == ((3, 5), (6, 9))`, and `test_two_lanes_need_two_pickups` shows the server rejects a lone second load cell.
- Golden impact: none.
- Impact: `frontend/src/ui/builder.ts`, `frontend/src/model/types.ts`, `frontend/tests/builder.test.ts`, `tests/unit/test_layouts.py`.
- Reversible: yes (the payload keeps its old single-cell keys)

### D-037: Event target indices follow the layout, so any conveyor line can be faulted
- Step: 37
- Context: `Event.target` indexed a fixed seven-name tuple with `belt_a` at 0 and `belt_b` at 1, so only the first and last line of a chain were faultable and a third line had no name at all. D-035 deferred this because the index space reaches the recorder, the validators, replay and the viewer.
- Decision: The target space is derived from the layout: lines `0..n-1`, claw `n`, `amr_j` at `n+1+j`, demand `n+1+m`, sensor `n+2+m` (`fleetforge.catalogue.targets.TargetSpace`). Names stay positional: `belt_a` is line 0 and `belt_b` the last line, so a two-line floor keeps exactly `belt_a, belt_b, claw, amr_0, amr_1, demand, sensor` and indices 0..6; a longer chain names its lines `belt_0..belt_{n-1}` and accepts `belt_a`/`belt_b` as aliases. Eligibility, stage roots, injection validation, the recorder, V10 and replay all read the space from the layout instead of the constant. `TARGET_NAMES`, `EVENT_ELIGIBLE_TARGETS` and `STAGE_ROOT_BY_TARGET` remain as the two-line view for the oracle block and older callers.
- Alternatives considered: Keeping two faultable ends and closing the item as out of scope (rejected: a four-line plant should be able to fault line 3); a fixed wider space with padding (rejected: it moves every existing index); renaming `belt_a` to `belt_0` everywhere (rejected: it changes recorded rows, the viewer labels and every scenario file for no gain); storing the counts on `Event` (rejected: `Event` is hashed into snapshots).
- Reason: The default layout keeps indices and names, so all 14 goldens reproduce with no regeneration, and `uv run pytest` reports 422 tests green. New tests in `tests/unit/test_targets.py` cover the two-line, one-line, three-line and four-line spaces, name round trips, aliases, stage roots, a human fault on line 2 of a three-line plant (`speeds == [1000, 1000, 500]`), rejection of a missing line, generated events staying inside the space, and a scripted event on a missing line.
- Golden impact: none (verified by `tests/unit/test_golden.py`, no file regenerated).
- Impact: `catalogue/{targets.py,entities.py}`, `world/events.py`, `scenario/{layouts,validation}.py`, `disruptions/{schedule,injection,labels,effects}.py`, `recording/{writer,validators,reconstruct}.py`, `replay/{validation,counterfactual}.py`, `sim/simulator.py`, `server/sessions.py`, `frontend/src/{main,model/layout,model/types,scene/renderer}.ts`, `docs/05,06`, tests.
- Reversible: yes (the constant table is still there for two-line layouts)

### D-035: Conveyor state is a list; lanes pair a pickup and a load cell; faults address the chain ends
- Step: 33
- Context: The world stored exactly two belts (`belt_a`, `belt_b`), the layout rejected more than two lines, the privileged vector had two fixed belt blocks and every consumer assumed A then B. The product owner asked for unlimited conveyors and for every robot to have work. Extra lines alone raise transport capacity but not employment: the binding constraint is the single infeed pickup cell and the single belt load cell, so a third and fourth AMR had nothing to do.
- Decision: `World.belts` is a list in layout order; a layout declares any number of chained lines of 1..5 contiguous cells, each line starting next to the previous line's end and receiving from it. A line may own a load cell; each load cell has its own infeed pickup cell, and the pair is a supply lane. Supply lane `k` pairs `infeed_pick_k` with `belt_load_k`; a plant employs `lanes + 1` AMRs (one supplier per lane plus one taker). The two conveyor event targets keep their names for schema stability: `belt_a` addresses line 0 (supply) and `belt_b` the last line (output). Observational lengths stay fixed by aggregating: `belt_count` is every box on every line, `belt_end_count` the output line, `belt_end_occupied` its claw slot, `belt_entry_free` slot 0 of line 0. The privileged vector gained a line count at index 19 and a seven-integer block per line; its length is `54 + 7*(belts-2) + 4*(amrs-2)`.
- Alternatives considered: Keeping two belts and only rendering decorative extra ones (rejected: no simulated effect); one shared load cell with boxes teleporting to the shortest line (rejected: physically wrong and breaks standability); giving each line its own claw (out of scope, B-004); variable-length observation vectors (rejected: breaks every recorded episode and the PettingZoo boxes for no benefit); per-line fault targets (deferred: would widen the oracle block, so only the chain ends are faultable today).
- Reason: Verified by tests and by the liveness harness: 388 tests pass; `plant_l_shape` (three lanes, five AMRs) and `plant_wide` (three lanes, six AMRs) deliver 31 boxes per 400 ticks under all four controllers with zero frozen carriers, against 31 per 400 for the two-AMR plants, so the extra crew is genuinely working. The default layout's canonical hash changes because `belt_a`/`belt_b` became a `belts` list, so all 14 goldens were regenerated deliberately; nothing was edited by hand. The viewer renderer was split at the same time (B-006) because belt rendering changed anyway: 1,203 -> 350 lines, with floor, stations, site dressing, agents and shared pieces in their own modules.
- Golden impact: all 14 traces regenerated with `scripts/make_goldens.py --force` (canonical shape change plus the new fault/lane rules).
- Impact: `world/{state,build,canonical,snapshot,invariants,privileged}.py`, `dynamics/{belts,claw,amr,masks,rewards}.py`, `disruptions/effects.py`, `observation/{history,layout,builders}.py`, `scenario/{layouts,plants}.py`, `controllers/*`, `recording/{validators,summary}.py`, `envs/pettingzoo_env.py`, `frontend/src/{model,scene,ui}`, `docs/01,04,05,06,07,08,09,10,12,15`, tests and `tests/golden/*.json`.
- Reversible: with effort (the list shape touches every consumer; the old form is in git history)

### D-033: Every navigating controller breaks stalls and honours crew capacity
- Step: 31
- Context: After step 30 only `dispatch` kept a plant moving. Measured with `scripts/diagnose.py` over 400 ticks, `fixed_roles`, `greedy_nearest` and `recovery_aware` delivered 0 boxes on every built-in plant (and 0 on `default_workflow` for the two heuristics) while every conservation invariant passed. Three causes, all structural rather than plant-specific: (1) a carrier whose DROP is masked by a full belt slot stands on `belt_load`, which is on the only approach to the staging cell, so the taker can never reach staging, the claw can never release, and the belt can never drain: a closed deadlock with no error; (2) `fixed_roles` sent every AMR above the first to the single `staging_pick` cell, so 4-6 AMR fleets parked on the one corridor; (3) `greedy_nearest` and `recovery_aware` excluded an unstocked pickup from the candidate set, so at episode start every AMR chose the same loaded infeed cell and the second blocked the first.
- Decision: Add `Controller.advance` with a shared three-tick stall breaker (first mask-true move in UP, DOWN, LEFT, RIGHT; waiting on a pickup cell for stock is not a stall) used by `fixed_roles`, `greedy_nearest` and `recovery_aware`; add `WORK_CELLS = 2` so AMRs above the first two hold their start cell in those three controllers (a carrying AMR still delivers); make both pickups always candidates so an idle crew splits by distance/pressure; and have `dispatch` reuse the shared `sidestep` helper. Update docs/08 sections 2 and 3 and T-CTL-7 in docs/12.
- Alternatives considered: Leaving the three controllers broken and documenting them as single-plant baselines (rejected: they are selectable from the viewer and the CLI, and three of four options freezing a plant is a bug, not a baseline); giving `dispatch` a per-plant special case (rejected: the causes are generic); reducing the example fleets to two AMRs (rejected: it hides the capacity limit instead of stating it).
- Reason: Measured after the change, all four controllers deliver 31 boxes in 400 ticks on all nine plants plus `default_workflow` with 0 blocked moves and 0 frozen carriers; `greedy_nearest` and `recovery_aware` go from 0 to 51 deliveries per 600 ticks on the default layout. The suite is 383 tests green (up from 320; 63 new liveness cases).
- Golden impact: the stall breaker changes trajectories on the default layout, so five traces were regenerated deliberately with `scripts/make_goldens.py --force`: `nominal_greedy_nearest` and `nominal_recovery_aware` (0 -> 51 deliveries) and `single_demand_fixed_roles`, `compound_amr_demand_fixed_roles`, `shifted_severe_fixed_roles` (same delivery counts, 54/54/57, different states because the two AMRs now sidestep). No trace was edited by hand and no other golden moved.
- Impact: `controllers/base.py`, `controllers/fixed_roles.py`, `controllers/greedy_nearest.py`, `controllers/recovery_aware.py`, `controllers/dispatch.py`, `docs/08`, `docs/12`, `tests/integration/test_liveness.py`, `tests/golden/*.json` (5 files).
- Reversible: yes (revert the controllers and regenerate; the old goldens are in git history)

### D-032: The floor builder tool strip may not shrink its buttons
- Step: 30
- Context: The product owner could not place pallets, bins, chargers or barriers in the builder. `.builder-tools` is a constrained flex column with `overflow: auto`, and its `.tool` children had no `flex: none`, so the 22 buttons shrank to fit the panel height; the prop, AMR-start and erase tools at the end of the list collapsed below a clickable size.
- Decision: Give `.tool` `flex: none` so the strip scrolls instead of squashing, and keep the tool list order unchanged.
- Alternatives considered: A separate props panel (more UI surface for the same bug class); reducing the tool count (removes features).
- Reason: Verified in a real browser: 22 tool buttons all measure at least 18 px high, a pallet, bin, charger and barrier each land on the clicked cell, and erase clears them.
- Impact: `frontend/src/styles.css`; `work/builder_props_check.py` is the new browser check.
- Reversible: yes

### D-044: Materials and an assembler that combines two raw boxes into a product
- Step: 39
- Context: The product owner asked for a Factorio-style material simulation: certain materials must be combined to make a desired material. Until now every box was identical and the claw "processed" it in one step.
- Decision: Three raw materials (wood 0, metal 1, plastic 2) arrive in a balanced cycle and three recipes combine two different raws into one product: wood+metal = crate, metal+plastic = panel, wood+plastic = bin (products 3..5). The claw releases into a new assembler buffer (capacity 4) instead of staging; one assembler step per tick consumes the two oldest raw boxes (status CONSUMED 9) and appends the product to staging (status STAGING, processed 1). A box id is global and dense; `admitted` counts raw arrivals, `combined` counts products. Raw material = `(admitted ordinal + keyed offset) % 3` (stream `material`), so consecutive arrivals always differ and the two oldest buffer boxes always combine: the line cannot jam on one material. Box records gain `material` and `shipped_tick`.
- Alternatives considered: a single recipe with a fixed pair (rejected: no choice, no material mix); combining at random (rejected: can starve forever); one buffer per material (rejected: larger change, same behaviour); product ids in a separate space (rejected: breaks the dense id contract of docs/04).
- Reason: Every scenario runs 300 ticks with zero invariant failures; a nominal 600-tick episode validates deep (V1-V15) with 38 admitted, 17 combined, 17 delivered and 15 shipped.
- Golden impact: every state hash changes (new counters, box fields, assembler and van in the canonical state); all 14 traces were regenerated on purpose with `scripts/make_goldens.py --force`.
- Impact: `catalogue/{materials,entities}.py`, `world/{state,canonical,snapshot,invariants,privileged,build}.py`, `dynamics/{demand,claw,assembly,van,tick}.py`, `recording/{schema,writer,summary,validators}.py`, `docs/04`, `tests/unit/test_materials.py`.
- Reversible: yes (the assembler is one module and one tick line)

### D-045: A delivery van removes products, and every episode reports profit and cost
- Step: 39
- Context: The shelf was a sink: products accumulated and nothing ever left the building, so the storage area did nothing. The owner asked for a final delivery stage that removes packages for good, and for a net profit and cost calculation inside each simulation.
- Decision: A delivery van visits every 90 ticks, docks for 8 ticks and takes up to 6 shelf products per visit (oldest first). A shipped box gets status SHIPPED 8 and `shipped_tick`; it never changes again, so the shelf is now a real buffer. Economics are integers in `catalogue/materials.py`: product prices 800/900/1000, feedstock 60 per raw box, operating 1 per tick, holding 2 per shelf box-tick, drop 250, rejection 40, blocked move 1, invalid action 5. `catalogue/economics.py` computes revenue, every cost line, total cost and net profit; `summary.json` carries an `economics` block and each live frame carries the same block computed from the session's accumulated holding ticks.
- Alternatives considered: removing boxes at the shelf drop cell immediately (rejected: no storage, no holding cost); a van driven by an agent (rejected: a new action space, out of scope); per-material prices only (rejected: products are what earn).
- Reason: Nominal seed 7: revenue 13,700, costs 4,254 (feedstock 2,280, holding 1,374, operating 600), profit 9,446, 15 shipped of 17 delivered.
- Golden impact: covered by D-044.
- Impact: `catalogue/{materials,economics}.py`, `dynamics/van.py`, `recording/summary.py`, `server/sessions.py`, `docs/04`, `docs/07`.
- Reversible: yes

### D-046: The shelf is drawn on real shelf cells, the van is an entity, and the UI leads with money
- Step: 39
- Context: The owner reported that delivered boxes "hang in mid air" after being placed, that the storage area did nothing, and asked for a better logo and a better UI.
- Decision: Delivered products are drawn only on `layout.cells.shelf` cells, one per cell per layer (top layer at y 0.62 + 0.32), and the count is `delivered - shipped`, so a shipped product disappears. A white delivery van with a blue stripe and one crate per loaded product is built from the shelf bounding box; it waits off the floor and slides into the dock while `van_phase` is DOCKED. Raw boxes take the colour of their material by id modulo 3 in live and replay frames alike; products use one amber colour. The Metrics panel leads with shelf stock, products made, shipments, net profit, revenue and cost and then the raw counters; the legend lists wood, metal, plastic, product, shelf stock and the van. The header and favicon use a generated isometric logo (`frontend/public/logo.png`). The design rules and the screenshot check live in the new skill `.claude/skills/ff-ui-design/SKILL.md`.
- Alternatives considered: colouring products per recipe by sending a material map in every frame (rejected: replay frames would lose it); keeping the fixed twelve meshes beside the shelf drop (rejected: they floated and never shrank); a CSS-only logo mark (rejected: the owner asked for an image).
- Reason: Screenshots at tick 600 show shelf stock 3 resting on the rack, a clean run with zero console errors, and `net profit 9,712 | revenue 14,000 | cost 4,288` in the panel.
- Golden impact: none (viewer only).
- Impact: `frontend/src/{model,scene,ui}`, `frontend/index.html`, `frontend/src/styles.css`, `frontend/public/logo.png`, `frontend/tests/state.test.ts`, `tests/e2e/test_viewer_layout.py`, `work/swarm/agents/*`, `docs/10`, `README.md`.
- Reversible: yes

### D-047: The assembler builds the most valuable pair in its buffer
- Step: 40
- Context: The owner asked for the assembler to choose the most profitable recipe it can build from its buffer, and for the product mix per recipe.
- Decision: `catalogue/materials.best_pair()` scans every pair of buffered materials, returns the pair with the highest product price, and breaks a tie with the earliest pair, so the choice is a pure function of the buffer. `dynamics/assembly.update_assembly` consumes that pair and keeps the arrival order of the remaining boxes. `World.product_counts()` reports products made per recipe; `summary.json` gains `products` and `shipped_products`; every live frame and the replay summary carry the same mix.
- Alternatives considered: choosing by box age (rejected: it leaves money on the table when the buffer holds a mixed pair); a per-recipe counter in the state vector (rejected: it lengthens the hashed vector and the observer for no gain, the mix derives from the boxes).
- Reason: A buffer of [metal, metal, wood] now makes crate 900 instead of ingot 450; on all example plants the shelf stack and the legend show crate 6, panel 5, bin 6 at tick 600.
- Golden impact: all 14 traces regenerated with `scripts/make_goldens.py --force`, because the pair choice changes the state hash.
- Impact: `catalogue/materials.py`, `dynamics/assembly.py`, `world/state.py`, `recording/summary.py`, `server/sessions.py`, `docs/04`, `docs/07`, `docs/10`.
- Reversible: yes

### D-048: The van returns every 60 ticks, and dispatch always keeps one taker
- Step: 40
- Context: The owner asked to raise net profit and shipped products. Measurement showed admissions were already perfect (51 of 51) and every raw became a product (25 of 25), so the only loss was products left on the shelf at the horizon: 21-22 of 25 shipped.
- Decision: `VAN_CYCLE_TICKS` goes from 90 to 60, so a shift ends with an empty shelf instead of a whole cycle of stock waiting. `Dispatch` reserves one taker: with a fleet no larger than the lane count the last AMR takes products to the shelf instead of every AMR supplying, so a two-lane floor with two AMRs no longer fills staging with products that nobody carries. `make_controllers` passes the AMR count to every controller as configuration, not world state.
- Alternatives considered: a second taker (rejected, docs/08: it blocks the single corridor); raising arrivals (rejected: demand is the scenario's own parameter); cutting the holding cost (rejected: it hides the cause).
- Reason: Nine example runs, total net profit 139,821 -> 171,115 credits after D-047 and D-048 (measured by `work/profit_probe.py`), total shipments 197 -> 222, and every plant ends the shift with 0 products on the shelf (was 3-4).
- Golden impact: covered by D-047.
- Impact: `catalogue/materials.py`, `controllers/{base,dispatch,registry}.py`, `docs/04`.
- Reversible: yes

### D-049: A SQLite index sits beside the runs folder
- Step: 40
- Context: B-013: the episode list re-read every manifest, summary and validation file of every run on every request.
- Decision: `recording/index.py` keeps `runs/.index.sqlite` with one row per episode (id, scenario, seeds, ticks, admitted, combined, delivered, shipped, revenue, cost, profit, events, validation, human flag, manifest mtime). A row is rebuilt only when its manifest mtime changes, deleted rows are dropped, and a save records its own row. `GET /api/episodes` reads the index and gains `scenario`, `sort` (`recent`, `profit`, `shipped`, `delivered`) and `limit`. A SQLite error falls back to the same folder scan, so the list always answers. SQLite is in the standard library; no dependency was added.
- Alternatives considered: DuckDB (rejected: an extra dependency for one table); caching rows in process (rejected: a second process would not see a save); indexing summaries only (rejected: profit and shipments need the summary columns).
- Reason: The index is derived, so deleting it loses nothing; `tests/unit/test_index.py` covers ordering, filtering, incremental refresh, deletion, self-indexing and the fallback.
- Golden impact: none (no simulation state).
- Impact: `recording/index.py`, `recording/writer.py`, `server/app.py`, `docs/07`, `docs/09`, `work/BACKLOG.md`.
- Reversible: yes

### D-050: The example runs live on the server with a measured profit
- Step: 40
- Context: The owner asked for a profit column on the example runs. A profit is a simulation result, so it cannot be a frontend constant.
- Decision: `server/examples.py` holds the nine example runs (scenario, layout, seed, controllers, theme, speed, copy). `GET /api/examples` returns them with `profit`, `revenue`, `cost_total` and `shipped`, measured once per process by recording the run headless and reading its summary, then cached. The viewer renders the cards from that list and the showroom test checks a card spec instead of a duplicated list.
- Alternatives considered: hard-coded numbers (rejected: they go stale with any rule change); measuring on every request (rejected: about a second per page load).
- Reason: `work/profit_probe.py` prints the same numbers the cards show; the endpoint answered in one request after a cold start.
- Golden impact: none.
- Impact: `server/examples.py`, `server/app.py`, `frontend/src/{api,ui/showcase}.ts`, `frontend/src/main.ts`, `docs/09`, `docs/10`.
- Reversible: yes

### D-051: Every recipe has its own colour, and the legend counts live
- Step: 40
- Context: A product used one amber colour, so a crate and a panel looked the same; the owner asked for per-recipe colours and a material legend that updates live.
- Decision: `frontend/src/scene/palette.ts` defines one colour and one label per material (wood, metal, plastic, crate, panel, bin, plank, ingot, shell). A live frame carries `box_materials` (box id to material) and `products` (mix per recipe); a replay rebuilds the same map from `boxes.parquet` and the mix from `summary.json`. The legend draws three raw chips and six product chips, with the count made so far, and the shelf stack is coloured from the same mix.
- Alternatives considered: adding materials to the privileged state vector (rejected: it lengthens the hashed vector); guessing a product colour from its box id (rejected: a product's material is not its id modulo 3).
- Reason: Screenshots at tick 600 show the legend reading crate 6, panel 5, bin 6 with a matching shelf stack, and no console errors.
- Golden impact: none (viewer only).
- Impact: `frontend/src/{api,model,scene,ui}`, `frontend/index.html`, `frontend/src/styles.css`, `frontend/tests/*`, `docs/10`.
- Reversible: yes

### D-052: Offload pads — a layout may have more than one shelf drop
- Step: 41
- Context: The owner wants factory floors where several robots deliver at once, and asked for examples with more than one offloading area. The shelf drop was a single cell in the layout, in the mask and in the drop rule.
- Decision: `LayoutSpec` gains `extra_shelf_drops` and a `shelf_drops()` accessor. A product dropped on any pad is DELIVERED into the same shelf, so the van, the counters, the economics and the privileged vector are unchanged. Two plants (`plant_hub`, `plant_express`) use two pads, and four example runs use those plants (13 runs in total). The scripted controllers still aim at the primary pad; a human may use either.
- Alternatives considered: one shelf per pad with its own stock and its own van stop (rejected: a new van model, new counters and a longer hashed vector for no gameplay the owner asked for); teaching every controller to choose the nearest pad (rejected for this pass: it changes four controllers and their goldens; logged as B-019).
- Reason: `tests/unit/test_layout_drops.py` drops a product on the second pad and checks the delivered counter; every registered layout validates; the two new plants ship 23, 26, 20 and 19 products in their example runs.
- Golden impact: none. No existing layout, rule or counter changed; the new plants are new layouts.
- Impact: `scenario/{layouts,plants,layout_validation,layout_payload}.py`, `dynamics/{masks,amr}.py`, `server/examples.py`, `frontend/src/{model/types,scene/stations}.ts`, `docs/04`, `docs/07`, `docs/09`.
- Reversible: yes

### D-053: Server guardrails — a bad command is answered, never fatal
- Step: 41
- Context: Adversarial probing (work/ADVERSARIAL.md) showed that a text speed, a text duration and a malformed frame each killed the WebSocket, that saving during play wrote a truncated episode while the run continued, and that 21 saves made several folders.
- Decision: `Session.handle` dispatches through a guarded `_dispatch`: a type error replies `bad_message`, an unexpected failure is logged and replies `internal`, and the connection stays open. Save pauses first, is idempotent per session (the second save returns the first id and writes nothing) and closes the session for edits until reset. Play and step at the horizon reply `finished`. Injection values are clamped (duration 1..600, severity into the type's range, agents 1..fleet). The episode list clamps `limit` to 1..500. A malformed JSON frame or a non-object message replies `bad_message`.
- Alternatives considered: letting a save continue the run and write a second episode later (rejected: two folders from one run, and the recorder was closed); a global exception handler in the WebSocket route only (rejected: it hides which command failed and drops the socket anyway).
- Reason: `tests/integration/test_server_abuse.py` (7 cases) plus `work/torture_api.py`: every hostile case now gets an error reply, save during play leaves `running: false`, and 21 saves return one id.
- Golden impact: none.
- Impact: `server/{sessions,app}.py`, `recording/index.py`, `tests/integration/test_server_abuse.py`, `work/ADVERSARIAL.md`.
- Reversible: yes

### D-054: Viewer guardrails — disable, confirm, clamp
- Step: 41
- Context: Every control was always enabled. A double click made two sessions, play without a session set the pill to RUNNING, and replaying a 2-robot run inside a 6-robot session threw a TypeError.
- Decision: `frontend/src/ui/controls.ts` is a pure function of the app state that decides which control is usable; `main.ts` renders it on every frame. Rules: nothing but Start without a session; Start shows "Starting…" and ignores repeats; a new run over an existing one asks for confirmation; Save pauses, writes once and stays disabled until Reset; inject values are clamped and the button has a 600 ms cooldown; Load is disabled while loading; replay stepping needs Replay mode; the agent list shows only the agents the shown state has.
- Alternatives considered: leaving the buttons live and relying on server replies (rejected: the user sees a click that does nothing, which is the failure the owner reported).
- Reason: `frontend/tests/controls.test.ts` (7 cases) and the second `work/torture_ui.py` run: 1 session on a double click, 0 enabled controls with no session, no TypeError on a mismatched replay, no horizontal scroll at 390 px.
- Golden impact: none.
- Impact: `frontend/src/{main,ui/controls,ui/panels}.ts`, `frontend/index.html`, `frontend/src/styles.css`, `frontend/tests/controls.test.ts`, `docs/10`.
- Reversible: yes

### D-055: Agent allocation — posts, a second staging pickup and a load cell on every line
- Step: 42
- Context: The owner reported that agents stand on the wrong platforms, jam and sit idle. Measurement (`scripts/diagnose.py`, `work/alloc_probe.py`) found the cause: the roster gave the posts to the lowest agent indices and parked the rest. On `plant_hub`, four of six robots never moved in 400 ticks; on `plant_dual_line`, four robots were frozen for the whole shift. Plants also had one or two supply lanes and one takeaway post for crews of four to six, so there was nothing for the extras to do, and the second offload pad could not be used at all: `LayoutSpec` listed `extra_shelf_drops` as blocked cells, so no robot could stand on a pad.
- Decision: (1) Drop `extra_shelf_drops` from the blocked-cell set, so every pad is standable. (2) `LayoutSpec` gains `staging_picks`; PICK takes the front product on any staging pickup cell, so a plant can run two takers. (3) Every shipped plant now declares two staging pickups, two pads and a load cell on every line, so its posts (`lanes + takeaway posts`) nearly match its crew. (4) `controllers/allocation.py` holds the model: a post is a pickup and a drop, the posts are the supply lanes then the staging pickups, and `roster()` matches robots to posts greedily by Manhattan distance from their start cell. (5) `dispatch` works its post, takes turns on the shared infeed and staging queues, waits up to six ticks in a queue, commits to a 25-tick detour around another post's platform, and sidesteps from a direction rotated by its agent index. `fixed_roles`, `greedy_nearest` and `recovery_aware` work their own post and drop on their own pad.
- Alternatives considered: a clock rotation of the posts over the crew (measured and rejected: on `plant_express` it lost 7 of 15 deliveries per 400 ticks, because the infeed filled while the swapped robot walked); relief robots that enter a busy post's cell (measured and rejected: the spare wandered into the corridor and supply died, 3 deliveries per 400 ticks); leaving the plants as they were (rejected: the extra robots had no post, which is the report the owner made).
- Reason: `scripts/diagnose.py --controllers dispatch` on all 11 plants at 400 ticks: 15 deliveries each (14 on `plant_express`), 0 frozen carriers, blocked moves down from 0-95 to 0-4, every goal reachable. Busy share at 600 ticks on `plant_express`: 98% of robot ticks; on `plant_compact` 98% with four robots picking and dropping; the spare crew of a large fleet (0-2 robots) waits on its bay by design. Example runs still ship 305 products (233,358 credits) against 310 (239,192) before: the floors jam less and lose a product or two on the busiest lines.
- Golden impact: none. The 14 golden traces use `default_workflow` and its single lane, single staging pickup and single pad, so their controller behaviour is unchanged.
- Impact: `controllers/{allocation(do new),base,dispatch,fixed_roles,greedy_nearest,recovery_aware}.py`, `scenario/{layouts,layout_validation,layout_payload,plants}.py`, `dynamics/{masks,amr}.py`, `observation/builders.py`, `scenario/layouts.py` (blocked set), `tests/unit/{test_allocation(do new),test_staging_picks(do new)}.py`, `tests/integration/test_liveness.py`, `work/alloc_probe.py`, `docs/04`, `docs/05`, `docs/08`, `docs/09`, `docs/12`.
- Reversible: yes
