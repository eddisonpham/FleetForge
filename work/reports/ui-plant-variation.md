# Viewer refresh: one plant per example run

Follow-up to the example-run drawer. The owner reviewed the six presets and reported that the
conveyor platform was identical in every run and the agents never changed.

## Causes found

1. `FactoryScene.setTheme` rebuilt the static plant but never rebuilt the AMRs. `buildAmrs` ran
   once in the constructor, so every run kept the first run's vehicle silhouette. The old code
   only recoloured the stripe materials.
2. Variation was limited to site props around one belt/aisle build. Nothing about the conveyor,
   stations, storage, floor or plant orientation differed, so every run read as the same platform.

## Change

- Theme fields added: `beltStyle` (slat, roller, trough, panel), `stationStyle` (pallet, hopper,
  cart), `shelfStyle` (pallet, rack, bin), `floor` (plain, aisle, tiles, patch), `rotation`
  (0/90/180/270 applied to the world group).
- `buildStations` now builds each conveyor cell by belt style: slat bed with inlay, roller bed
  with cylinders and legs, high-wall trough with cleats, wide panel with edge stripe.
- `buildStationArchitecture` builds the infeed and staging architecture: funnel hopper, pallet
  base or cart frame; rack frame, pallet base or plain bin storage.
- `buildFloorDetail` paints aisle loops, tile grid or concrete patches instead of one plain apron.
- `buildClaw` clears the carriage before rebuilding, so repeated theme changes do not stack prongs.
- `setTheme` now calls `rebuildAmrs`, which removes and rebuilds the AMR groups and markers with
  the new body style and colours.
- `startSession` closes the previous server session before creating a new one. Picking more than
  eight example runs used to hit the server's `MAX_SESSIONS` cap and return 409.
- Guard test `frontend/tests/themes.test.ts` asserts that every preset has a unique plant
  signature and that belt style, orientation and vehicle style vary.

## Evidence

- `npx tsc --noEmit` clean; `npx vitest run` 19 passed; production build OK; static copy OK.
- `work/check_envs.py` on a fresh server: 6 demo picks, 6 distinct canvas hashes, no page errors.
  Repeated twice on the same server with no 409 (the run before the session-close fix produced
  four 409 responses on the second pass).
- `uv run pytest` 264 passed in 33.62s; `tests/e2e` 2 passed.
- Visual review of `work/screenshots/check-*.png`: yard (green plate, slat belt, trailers, fence),
  harbour (grey-blue aisle floor, roller bed, hopper, rack storage, containers and crane),
  workshop (tiled mint floor, panel belt, cart infeed, tall racks, catwalk, plant turned 180),
  docks (sand patch floor, trough belt, roller-door wall and trailers), rail (aisle floor, trough
  belt, pallets, track, wagons, silos), depot (tiled sand floor, roller belt, cart infeed, tanks,
  office, van).

## 3D polish (same pass)

- Conveyors are built as one continuous run per belt line instead of a chain of separate cell
  blocks: single rounded bed, continuous side rails, end caps, cylindrical legs with feet, and
  style detail (cleat lane, exposed roller drums, trough walls, panel stripes).
- Cargo boxes and delivered boxes use rounded geometry, so they no longer read as raw cubes.
- Site props moved from the working grid edge onto the apron ring, so they stop cluttering the
  floor and overlapping machinery.
- Staging walls became proper three-level racks with steel uprights and rounded decks.

## Limits

- `uv run pytest` after the polish: 265 passed in 42.14s (adds the idle-session prune test).
- All variation is presentation only. The simulated cells, dynamics, masks, observations and
  state hashes are unchanged, per D-016 and D-017; layouts remain fixed by docs/04.
