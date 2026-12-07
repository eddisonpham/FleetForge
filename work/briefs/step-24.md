# Step 24 brief: Custom-layout sessions and the floor builder

## Goal
Let the owner paint a floor in the viewer and run a real session on it, with the floor recorded and
replayable.

## Spec sections
docs/04 (grid, stations, belts, limits), docs/09 (session request, ws payload), docs/07 (recording,
replay, fixed 53-integer privileged schema), docs/10 (viewer), D-018/D-019.

## Files
- `src/fleetforge/scenario/layouts.py`: `layout_to_dict`, `layout_from_dict`, `register_layout`,
  `register_episode_layout`.
- `src/fleetforge/server/protocol.py`, `server/sessions.py`: optional `layout` in the request.
- `src/fleetforge/recording/{writer,reader,validators}.py`, `replay/exact.py`: persist and re-register
  the layout; validators use the episode layout.
- `src/fleetforge/world/privileged.py`: fixed-length slots.
- `frontend/src/ui/builder.ts` (new), `index.html`, `styles.css`, `main.ts`, `model/types.ts`,
  `model/layout.ts`, `scene/renderer.ts`.

## Interfaces
`POST /api/sessions {..., "layout": {grid, cells, belts, amr_starts}}` -> `hello.layout` carries
`custom-<sha10>`; episode folder gains `layout.json` and `manifest.layout_id`.

## Pre-mortem
- Ambiguity: what a builder floor is allowed to contain. v1 limits apply (D-019); the builder
  validates locally and the server re-validates, so a bad floor is rejected twice, never half-run.
- Determinism: layout stays out of canonical state and hashes; only the privilege vector pads slots
  (D-021).
- Privilege: no changes; ground truth remains behind the existing boundary.
- Scope: builder is a view over the step 23 layout model, not a new simulator feature.
- Performance: grid is 240 DOM buttons; scene rebuild only when the layout id changes.

## Tests
`frontend/tests/builder.test.ts` (default floor valid, empty floor reports missing cells, hand-off
rule), `tests/integration/test_server.py::test_custom_layout_round_trip` (register, run, save,
re-register, replay; 53-integer frame), `work/builder_check.py` browser walkthrough.

## Gate
`uv run pytest`, `npx tsc --noEmit && npx vitest run && npm run build` + copy, `work/walkthrough.py`,
`work/builder_check.py`, `work/check_envs.py`, `ruff check src tests`, `mypy`.
