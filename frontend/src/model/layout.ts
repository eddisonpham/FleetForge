import type { Layout, SimState } from "./types";

export const ISO_AZIMUTH_DEG = 45;
export const ISO_ELEVATION_DEG = 35;

/** Ordered conveyor paths, preferring the authoritative belt list (B-005 ready). */
export function beltPaths(layout: Layout): [number, number][][] {
  if (layout.belts && layout.belts.length > 0) {
    return layout.belts.map((belt) => belt.path);
  }
  return [layout.cells.belt_a, layout.cells.belt_b].filter((path) => path.length > 0);
}

/** Number of conveyor lines in a layout. */
export function beltCount(layout: Layout): number {
  return beltPaths(layout).length;
}

/**
 * Event target name of a conveyor line, matching fleetforge.catalogue.targets:
 * belt_a and belt_b for a two-line floor, belt_0..belt_n-1 otherwise.
 */
export function beltTargetName(index: number, count: number): string {
  if (count === 2) return index === 0 ? "belt_a" : "belt_b";
  return `belt_${index}`;
}

/** Event target names of every conveyor line, in chain order. */
export function beltTargetNames(count: number): string[] {
  return Array.from({ length: count }, (_, index) => beltTargetName(index, count));
}

export interface Projected {
  sx: number;
  sy: number;
}

/** Isometric projection used by tests and the DOM labels (screen units, y down). */
export function isoProject(x: number, y: number, z = 0): Projected {
  const azimuth = (ISO_AZIMUTH_DEG * Math.PI) / 180;
  const elevation = (ISO_ELEVATION_DEG * Math.PI) / 180;
  const sx = (x - y) * Math.cos(azimuth);
  const sy = (x + y) * Math.sin(azimuth) * Math.sin(elevation) - z * Math.cos(elevation);
  return { sx, sy };
}

export interface BoxPose {
  id: number;
  x: number;
  y: number;
  z: number;
  status: number;
}

/** Layer a position along a belt using its progress accumulator (0..2000). */
export function beltOffset(progress: number): number {
  return Math.min(Math.max(progress, 0), 2000) / 2000;
}

/** Interpolate a slot position along a layout's ordered belt path. */
function alongPath(path: [number, number][], slot: number, offset: number): [number, number] {
  if (path.length === 0) return [0, 0];
  const last = path.length - 1;
  const position = Math.min(slot + offset * 0.5, last);
  const base = Math.min(Math.floor(position), last);
  const next = Math.min(base + 1, last);
  const fraction = position - base;
  const [ax, ay] = path[base];
  const [bx, by] = path[next];
  return [ax + (bx - ax) * fraction, ay + (by - ay) * fraction];
}

export function boxesFromState(state: SimState, layout: Layout): BoxPose[] {
  const boxes: BoxPose[] = [];
  const paths = beltPaths(layout);
  state.belts.forEach((belt, line) => {
    const path = paths[line];
    if (!path) return;
    const offset = beltOffset(belt.progress);
    belt.slots.forEach((id, slot) => {
      if (id < 0) return;
      const [x, y] = alongPath(path, slot, offset);
      boxes.push({ id, x, y, z: 0.4, status: 1 });
    });
  });
  const [ix, iy] = layout.cells.infeed_buffer;
  state.infeedIds.forEach((id, index) => {
    boxes.push({ id, x: ix + index * 0.16, y: iy, z: 0.42, status: 0 });
  });
  const [sx, sy] = layout.cells.staging;
  state.stagingIds.forEach((id, index) => {
    boxes.push({ id, x: sx + index * 0.16, y: sy, z: 0.44, status: 3 });
  });
  state.amrs.forEach((amr) => {
    if (amr.carrying >= 0) {
      boxes.push({ id: amr.carrying, x: amr.x, y: amr.y, z: 0.62, status: 4 });
    }
  });
  if (state.clawHeld >= 0) {
    const [cx, cy] = layout.cells.claw_base;
    boxes.push({ id: state.clawHeld, x: cx, y: cy, z: 1.15, status: 2 });
  }
  return boxes;
}

export function deliveredStack(
  state: SimState,
  layout: Layout,
): { x: number; y: number; z: number }[] {
  const stacks: { x: number; y: number; z: number }[] = [];
  const count = Math.min(state.counters.delivered, 12);
  const [dx, dy] = layout.cells.shelf_drop;
  for (let index = 0; index < count; index += 1) {
    const column = Math.floor(index / 4);
    const row = index % 4;
    stacks.push({ x: dx + (column % 2) + 0.35, y: dy + row + 0.5, z: 0.4 });
  }
  return stacks;
}
