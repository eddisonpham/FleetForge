import type { Layout, SimState } from "./types";

export const CELL = 1;
export const ISO_AZIMUTH_DEG = 45;
export const ISO_ELEVATION_DEG = 35;

export function cellKey(x: number, y: number): string {
  return `${x},${y}`;
}

export function inGrid(layout: Layout, x: number, y: number): boolean {
  return x >= 0 && y >= 0 && x < layout.grid.width && y < layout.grid.height;
}

const BLOCKED = new Set<string>();

export function prepareLayout(layout: Layout): Layout {
  BLOCKED.clear();
  const cells = layout.cells;
  const blocked: [number, number][] = [
    cells.infeed_buffer,
    ...cells.belt_a,
    ...cells.belt_b,
    cells.claw_base,
    cells.staging,
    ...cells.shelf,
    ...cells.obstacles,
  ];
  for (const [x, y] of blocked) {
    BLOCKED.add(cellKey(x, y));
  }
  return layout;
}

export function isStandable(x: number, y: number): boolean {
  return !BLOCKED.has(cellKey(x, y));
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

export function boxesFromState(state: SimState): BoxPose[] {
  const boxes: BoxPose[] = [];
  const beltAOffset = beltOffset(state.beltAProgress);
  const beltBOffset = beltOffset(state.beltBProgress);
  state.beltASlots.forEach((id, slot) => {
    if (id >= 0) boxes.push({ id, x: 4 + slot + beltAOffset * 0.5, y: 5, z: 0.4, status: 1 });
  });
  state.beltBSlots.forEach((id, slot) => {
    if (id >= 0) boxes.push({ id, x: 9 + slot + beltBOffset * 0.5, y: 5, z: 0.4, status: 1 });
  });
  state.infeedIds.forEach((id, index) => {
    boxes.push({ id, x: 1, y: 5, z: 0.42 + index * 0.19, status: 0 });
  });
  state.stagingIds.forEach((id, index) => {
    boxes.push({ id, x: 15, y: 5, z: 0.44 + index * 0.2, status: 3 });
  });
  state.amrs.forEach((amr, index) => {
    if (amr.carrying >= 0) {
      boxes.push({
        id: amr.carrying,
        x: amr.x + (index === 0 ? 0 : 0),
        y: amr.y,
        z: 0.62,
        status: 4,
      });
    }
  });
  if (state.clawHeld >= 0) {
    boxes.push({ id: state.clawHeld, x: 14, y: 5, z: 1.15, status: 2 });
  }
  return boxes;
}

export function deliveredStack(state: SimState): { x: number; y: number; z: number }[] {
  const stacks: { x: number; y: number; z: number }[] = [];
  const count = Math.min(state.counters.delivered, 12);
  for (let index = 0; index < count; index += 1) {
    const column = Math.floor(index / 4);
    const row = index % 4;
    stacks.push({ x: 18 + (column % 2), y: 3 + row, z: 0.4 });
  }
  return stacks;
}
