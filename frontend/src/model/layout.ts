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
  material: number;
  product: boolean;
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

/** Material of a raw box, from its id, when the frame carries no material map (docs/04 9.1). */
function rawMaterialOf(id: number): number {
  return id % 3;
}

/**
 * Box poses for one frame. ``materials`` maps box id to material, which the live frame sends and
 * a replay rebuilds from the episode's boxes table; without it a product cannot be told apart
 * from a raw box.
 */
export function boxesFromState(
  state: SimState,
  layout: Layout,
  materials?: Map<number, number>,
): BoxPose[] {
  const boxes: BoxPose[] = [];
  const materialOf = (id: number): number => materials?.get(id) ?? rawMaterialOf(id);
  const paths = beltPaths(layout);
  state.belts.forEach((belt, line) => {
    const path = paths[line];
    if (!path) return;
    const offset = beltOffset(belt.progress);
    belt.slots.forEach((id, slot) => {
      if (id < 0) return;
      const [x, y] = alongPath(path, slot, offset);
      const material = materialOf(id);
      boxes.push({ id, x, y, z: 0.4, status: 1, material, product: material >= 3 });
    });
  });
  const buffers = layout.cells.infeed_buffers ?? [layout.cells.infeed_buffer];
  const queues = state.infeeds ?? [];
  if (queues.length > 0) {
    queues.forEach((queue, spawn) => {
      const [ix, iy] = buffers[spawn] ?? layout.cells.infeed_buffer;
      queue.ids.forEach((id, index) => {
        const material = materialOf(id);
        boxes.push({
          id,
          x: ix + index * 0.16,
          y: iy,
          z: 0.42,
          status: 0,
          material,
          product: material >= 3,
        });
      });
    });
  } else {
    const [ix, iy] = layout.cells.infeed_buffer;
    state.infeedIds.forEach((id, index) => {
      const material = materialOf(id);
      boxes.push({
        id,
        x: ix + index * 0.16,
        y: iy,
        z: 0.42,
        status: 0,
        material,
        product: material >= 3,
      });
    });
  }
  const [sx, sy] = layout.cells.staging;
  state.stagingIds.forEach((id, index) => {
    const material = materialOf(id);
    boxes.push({
      id,
      x: sx + index * 0.16,
      y: sy,
      z: 0.44,
      status: 3,
      material,
      product: material >= 3,
    });
  });
  state.amrs.forEach((amr) => {
    if (amr.carrying >= 0) {
      const material = materialOf(amr.carrying);
      boxes.push({
        id: amr.carrying,
        x: amr.x,
        y: amr.y,
        z: 0.62,
        status: 4,
        material,
        product: material >= 3,
      });
    }
  });
  state.claws.forEach((claw, index) => {
    if (claw.held < 0) return;
    const base = layout.claws?.[index]?.base ?? layout.cells.claw_bases?.[index] ?? layout.cells.claw_base;
    const material = materialOf(claw.held);
    boxes.push({
      id: claw.held,
      x: base[0],
      y: base[1],
      z: 1.15,
      status: 2,
      material,
      product: material >= 3,
    });
  });
  state.processorStates.forEach((processor, index) => {
    if (processor.box < 0) return;
    const cell = layout.processors?.[index]?.cell;
    if (!cell) return;
    const material = materialOf(processor.box);
    boxes.push({
      id: processor.box,
      x: cell[0],
      y: cell[1],
      z: 0.52,
      status: 10,
      material,
      product: false,
    });
  });
  return boxes;
}

/** Shelf stack materials, one entry per product in recipe order (docs/04 section 9.1). */
export function stackMaterials(mix: Record<string, number> | undefined): number[] {
  const names = ["crate", "panel", "bin", "plank", "ingot", "shell"];
  const materials: number[] = [];
  names.forEach((name, index) => {
    const count = Math.max(mix?.[name] ?? 0, 0);
    for (let i = 0; i < count; i += 1) materials.push(3 + index);
  });
  return materials;
}

/** Products resting on the shelf cells: the stock the van has not taken yet. */
export function deliveredStack(
  state: SimState,
  layout: Layout,
  mix?: Record<string, number>,
): { x: number; y: number; z: number; material: number }[] {
  const stacks: { x: number; y: number; z: number; material: number }[] = [];
  const cells = layout.cells.shelf;
  if (cells.length === 0) return stacks;
  const stock = Math.min(Math.max(state.counters.delivered - state.counters.shipped, 0), 12);
  const materials = stackMaterials(mix).filter((material) => material >= 3);
  for (let index = 0; index < stock; index += 1) {
    const [x, y] = cells[index % cells.length];
    stacks.push({
      x,
      y,
      z: 0.62 + Math.floor(index / cells.length) * 0.32,
      material: materials[index] ?? 3,
    });
  }
  return stacks;
}
