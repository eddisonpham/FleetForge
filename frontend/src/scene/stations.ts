import * as THREE from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";

import type { Layout } from "../model/types";
import { PALETTE } from "./palette";
import type { FloorContext } from "./floor";
import { block, material, stud } from "./pieces";

export interface StationParts {
  stagingMaterials: THREE.MeshLambertMaterial[];
  machineMaterials: THREE.MeshLambertMaterial[];
}

function pad(
  ctx: FloorContext,
  x: number,
  y: number,
  color: number,
  height = 0.24,
  store?: THREE.MeshLambertMaterial[],
): void {
  const [wx, wz] = ctx.cell(x, y);
  const mat = material(color);
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(0.94, height, 0.94), mat);
  mesh.position.set(wx, height / 2, wz);
  ctx.group.add(mesh);
  store?.push(mat);
  for (const dx of [-0.22, 0.22]) {
    for (const dz of [-0.22, 0.22]) {
      ctx.group.add(stud(wx + dx, height + 0.01, wz + dz, ctx.theme.stud));
    }
  }
}

/** Station pads, shelf cells, obstacles, layout props and the rack that frames the shelf. */
export function buildStations(ctx: FloorContext, layout: Layout): StationParts {
  const cells = layout.cells;
  const theme = ctx.theme;
  const stagingMaterials: THREE.MeshLambertMaterial[] = [];
  const machineMaterials: THREE.MeshLambertMaterial[] = [];
  const seen = new Set<string>();
  const place = (
    cell: [number, number],
    color: number,
    height = 0.2,
    store?: THREE.MeshLambertMaterial[],
  ): void => {
    const name = `${cell[0]},${cell[1]}`;
    if (seen.has(name)) return;
    seen.add(name);
    pad(ctx, cell[0], cell[1], color, height, store);
  };

  for (const cell of cells.infeed_buffers ?? [cells.infeed_buffer]) place(cell, theme.infeed, 0.26);
  for (const cell of cells.infeed_picks ?? [cells.infeed_pick]) place(cell, theme.infeed, 0.2);
  for (const cell of cells.belt_loads ?? [cells.belt_load]) place(cell, theme.belt, 0.2);
  for (const cell of cells.claw_bases ?? [cells.claw_base]) place(cell, theme.rim, 0.2);
  place(cells.staging, theme.staging, 0.26, stagingMaterials);
  for (const cell of cells.staging_picks ?? [cells.staging_pick]) place(cell, theme.staging, 0.18);
  for (const cell of cells.shelf_drops ?? [cells.shelf_drop]) place(cell, theme.rim, 0.2);
  buildStationArchitecture(ctx, cells);
  for (const processor of layout.processors ?? []) {
    buildMachine(ctx, processor.cell, machineMaterials);
  }

  for (const [x, y] of cells.shelf) {
    const [wx, wz] = ctx.cell(x, y);
    ctx.group.add(block([0.94, 0.46, 0.94], theme.shelf, [wx, 0.23, wz]));
    ctx.group.add(stud(wx, 0.48, wz, theme.rim));
  }

  for (const [x, y] of cells.obstacles) {
    const [wx, wz] = ctx.cell(x, y);
    ctx.group.add(block([0.84, 0.56, 0.84], theme.obstacle, [wx, 0.28, wz]));
    ctx.group.add(block([0.7, 0.1, 0.7], theme.rim, [wx, 0.6, wz]));
    ctx.group.add(stud(wx, 0.68, wz, theme.rim));
  }

  for (const prop of layout.props ?? []) {
    addProp(ctx, prop.kind, prop.cell);
  }

  const shelfRows = cells.shelf.map(([, y]) => y);
  const shelfCols = cells.shelf.map(([x]) => x);
  const rackDepth = Math.max(...shelfRows) - Math.min(...shelfRows) + 1;
  const rackZ = (Math.min(...shelfRows) + Math.max(...shelfRows)) / 2 + ctx.offsetZ;
  const rackXs = [
    ctx.cell(Math.min(...shelfCols) - 1, 0)[0],
    ctx.cell(Math.max(...shelfCols) + 1, 0)[0],
  ];
  for (const wx of rackXs) {
    for (const dz of [-rackDepth / 2 + 0.2, rackDepth / 2 - 0.2]) {
      for (const dx of [-0.26, 0.26]) {
        ctx.group.add(block([0.07, 1.9, 0.07], PALETTE.steel, [wx + dx, 0.95, rackZ + dz]));
      }
    }
    for (const level of [0.62, 1.12, 1.62]) {
      const deck = new THREE.Mesh(
        new RoundedBoxGeometry(0.58, 0.06, rackDepth - 0.3, 2, 0.02),
        material(theme.shelf),
      );
      deck.position.set(wx, level, rackZ);
      ctx.group.add(deck);
    }
    ctx.group.add(block([0.66, 0.07, rackDepth - 0.2], PALETTE.steel, [wx, 1.93, rackZ]));
  }
  return { stagingMaterials, machineMaterials };
}

/** A refiner machine: dark base, warm housing and a status lamp on top. */
function buildMachine(
  ctx: FloorContext,
  cell: [number, number],
  store: THREE.MeshLambertMaterial[],
): void {
  const [wx, wz] = ctx.cell(cell[0], cell[1]);
  ctx.group.add(block([0.86, 0.18, 0.86], 0x3d4147, [wx, 0.09, wz]));
  const housing = material(0xd98b4a);
  store.push(housing);
  const body = new THREE.Mesh(new RoundedBoxGeometry(0.7, 0.62, 0.7, 2, 0.05), housing);
  body.position.set(wx, 0.5, wz);
  ctx.group.add(body);
  ctx.group.add(block([0.5, 0.12, 0.5], 0xffd08a, [wx, 0.88, wz]));
  const lamp = material(0x6fd3a1);
  store.push(lamp);
  const light = new THREE.Mesh(new THREE.SphereGeometry(0.09, 12, 10), lamp);
  light.position.set(wx + 0.24, 0.98, wz + 0.24);
  ctx.group.add(light);
  ctx.group.add(block([0.2, 0.34, 0.2], 0x7d8288, [wx - 0.26, 1.0, wz - 0.26]));
}

function buildStationArchitecture(ctx: FloorContext, cells: Layout["cells"]): void {
  const theme = ctx.theme;
  const [ix, iz] = ctx.cell(cells.infeed_buffer[0], cells.infeed_buffer[1]);
  if (theme.stationStyle === "hopper") {
    for (const dz of [-0.5, 0.5]) {
      ctx.group.add(block([1.0, 0.52, 0.08], theme.rail, [ix, 0.28, iz + dz]));
    }
    for (const dx of [-0.5, 0.5]) {
      ctx.group.add(block([0.08, 0.52, 1.0], theme.infeed, [ix + dx, 0.28, iz]));
    }
    ctx.group.add(block([0.52, 0.5, 0.52], theme.beltInlay, [ix, 0.26, iz]));
  } else if (theme.stationStyle === "pallet") {
    ctx.group.add(block([0.98, 0.08, 0.98], 0xa8a091, [ix, 0.04, iz]));
    for (const dz of [-0.34, 0, 0.34]) {
      ctx.group.add(block([1.0, 0.05, 0.12], 0xbcb3a2, [ix, 0.1, iz + dz]));
    }
  } else if (theme.stationStyle === "cart") {
    for (const dx of [-0.42, 0.42]) {
      for (const dz of [-0.42, 0.42]) {
        ctx.group.add(block([0.06, 0.62, 0.06], PALETTE.steel, [ix + dx, 0.31, iz + dz]));
      }
    }
    ctx.group.add(block([0.9, 0.06, 0.9], theme.beltInlay, [ix, 0.64, iz]));
    ctx.group.add(block([0.06, 0.06, 0.6], PALETTE.steel, [ix, 0.55, iz + 0.62]));
  }

  const [sx, sz] = ctx.cell(cells.staging[0], cells.staging[1]);
  if (theme.shelfStyle === "rack") {
    for (const dx of [-0.48, 0.48]) {
      for (const dz of [-0.48, 0.48]) {
        ctx.group.add(block([0.07, 1.2, 0.07], PALETTE.steel, [sx + dx, 0.6, sz + dz]));
      }
    }
    ctx.group.add(block([1.06, 0.06, 1.06], theme.rail, [sx, 1.22, sz]));
  } else if (theme.shelfStyle === "pallet") {
    ctx.group.add(block([1.0, 0.07, 1.0], 0xa8a091, [sx, 0.3, sz]));
    for (const dz of [-0.34, 0, 0.34]) {
      ctx.group.add(block([1.02, 0.05, 0.12], 0xbcb3a2, [sx, 0.35, sz + dz]));
    }
  }

  for (const [x, y] of cells.shelf) {
    const [wx, wz] = ctx.cell(x, y);
    if (theme.shelfStyle === "rack") {
      for (const dx of [-0.4, 0.4]) {
        ctx.group.add(block([0.06, 1.3, 0.06], PALETTE.steel, [wx + dx, 0.65, wz + 0.36]));
      }
    } else if (theme.shelfStyle === "pallet") {
      ctx.group.add(block([0.9, 0.07, 0.9], 0xa8a091, [wx, 0.5, wz]));
    }
  }
}

export interface VanParts {
  group: THREE.Group;
  crates: THREE.Mesh[];
  dock: [number, number];
  away: [number, number];
}

/** The delivery van parked beside the shelf, with one crate per load slot. */
export function buildVan(ctx: FloorContext, layout: Layout): VanParts {
  const cells = layout.cells.shelf;
  const maxX = cells.length > 0 ? Math.max(...cells.map(([x]) => x)) : layout.cells.shelf_drop[0];
  const ys = cells.length > 0 ? cells.map(([, y]) => y) : [layout.cells.shelf_drop[1]];
  const midY = (Math.min(...ys) + Math.max(...ys)) / 2;
  const group = new THREE.Group();

  const body = new THREE.Mesh(new THREE.BoxGeometry(1.5, 0.62, 0.94), material(0xf3f1e8));
  body.position.set(0, 0.52, 0);
  group.add(body);
  const cargo = new THREE.Mesh(new THREE.BoxGeometry(0.96, 0.4, 0.8), material(0xdfe6ea));
  cargo.position.set(0.18, 0.86, 0);
  group.add(cargo);
  const cab = new THREE.Mesh(new THREE.BoxGeometry(0.52, 0.5, 0.9), material(PALETTE.steel));
  cab.position.set(-0.74, 0.5, 0);
  group.add(cab);
  const glass = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.24, 0.72), material(0x9fd0e6));
  glass.position.set(-1.0, 0.6, 0);
  group.add(glass);
  const stripe = new THREE.Mesh(new THREE.BoxGeometry(1.56, 0.1, 0.98), material(0x2f6fd4));
  stripe.position.set(0, 0.34, 0);
  group.add(stripe);
  for (const dx of [-0.72, 0.1, 0.58]) {
    for (const dz of [-0.44, 0.44]) {
      const wheel = new THREE.Mesh(
        new THREE.CylinderGeometry(0.2, 0.2, 0.12, 14),
        material(0x3b3f44),
      );
      wheel.rotation.x = Math.PI / 2;
      wheel.position.set(dx, 0.2, dz);
      group.add(wheel);
    }
  }

  const crates: THREE.Mesh[] = [];
  for (let index = 0; index < 6; index += 1) {
    const crate = new THREE.Mesh(
      new RoundedBoxGeometry(0.26, 0.26, 0.26, 2, 0.03),
      material(PALETTE.boxDelivered),
    );
    crate.position.set(0.4 - (index % 3) * 0.3, 1.08, index < 3 ? -0.18 : 0.18);
    crate.visible = false;
    group.add(crate);
    crates.push(crate);
  }

  const [dockX, dockZ] = ctx.cell(maxX + 1.4, midY);
  const [awayX, awayZ] = ctx.cell(maxX + 6.0, midY);
  group.position.set(awayX, 0, awayZ);
  return { group, crates, dock: [dockX, dockZ], away: [awayX, awayZ] };
}

export function addProp(ctx: FloorContext, kind: string, cell: [number, number]): void {
  const [wx, wz] = ctx.cell(cell[0], cell[1]);
  const theme = ctx.theme;
  if (kind === "pallet") {
    ctx.group.add(block([0.84, 0.14, 0.84], 0x9c7b52, [wx, 0.07, wz]));
    for (const dx of [-0.18, 0.18]) {
      ctx.group.add(block([0.34, 0.3, 0.34], 0xc9a06a, [wx + dx, 0.29, wz]));
    }
  } else if (kind === "bin") {
    ctx.group.add(block([0.64, 0.5, 0.64], 0x4f7f8f, [wx, 0.25, wz]));
    ctx.group.add(block([0.7, 0.08, 0.7], 0x6fa3b3, [wx, 0.54, wz]));
    ctx.group.add(stud(wx, 0.6, wz, theme.rim));
  } else if (kind === "charger") {
    ctx.group.add(block([0.3, 0.92, 0.3], 0x3d4147, [wx, 0.46, wz]));
    ctx.group.add(block([0.34, 0.2, 0.34], 0x6fd3a1, [wx, 0.8, wz]));
    ctx.group.add(block([0.5, 0.05, 0.16], 0x2c2f33, [wx + 0.24, 0.62, wz]));
  } else {
    ctx.group.add(block([0.8, 0.12, 0.2], 0xf1eee7, [wx, 0.06, wz]));
    ctx.group.add(block([0.84, 0.16, 0.12], 0xb8483c, [wx, 0.58, wz]));
    ctx.group.add(block([0.18, 0.16, 0.12], 0xf1eee7, [wx, 0.58, wz]));
    ctx.group.add(block([0.08, 0.5, 0.08], 0x7d8288, [wx - 0.32, 0.3, wz]));
    ctx.group.add(block([0.08, 0.5, 0.08], 0x7d8288, [wx + 0.32, 0.3, wz]));
  }
}

const PROP_COLORS = [0xffcf4a, 0x5cc8ff, 0xff9d8a, 0xa98bff, 0x7edc9a];

/** Decorative crates, barrels, cones and lamps around the plate, one family per theme. */
export function buildDecorations(ctx: FloorContext): void {
  const [plateW, plateH] = ctx.theme.plate;
  const sx = plateW / 2 + 2.4;
  const sz = plateH / 2 + 2.4;
  const spots: [number, number][] = [
    [-sx, -sz],
    [sx, -sz],
    [-sx, sz],
    [sx, sz],
    [-sx, 0],
    [sx, 0],
  ];
  ctx.theme.props.forEach((kind, index) => {
    spots.forEach(([x, z], spot) => {
      if ((spot + index) % 3 === 0) {
        addDecor(ctx, kind, x, z, (spot + index) % 2 === 0);
      }
    });
  });
}

function addDecor(ctx: FloorContext, kind: string, x: number, z: number, tall: boolean): void {
  const group = new THREE.Group();
  const color = PROP_COLORS[Math.abs(Math.round(x + z)) % PROP_COLORS.length];
  if (kind === "crates") {
    const size = 0.46;
    group.add(roundedMesh([size, size, size], color, [0, size / 2, 0], 0.06));
    group.add(stud(0, size + 0.01, 0, PALETTE.claw));
    if (tall) group.add(block([0.34, 0.34, 0.34], 0xfff7e6, [0.02, size + 0.18, 0.02]));
  } else if (kind === "barrels") {
    const barrel = new THREE.Mesh(new THREE.CylinderGeometry(0.26, 0.26, 0.55, 16), material(color));
    barrel.position.y = 0.28;
    group.add(barrel);
    const band = new THREE.Mesh(new THREE.CylinderGeometry(0.27, 0.27, 0.1, 16), material(0xfff7e6));
    band.position.y = 0.34;
    group.add(band);
    if (tall) {
      const second = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.24, 0.4, 16), material(0xff9d8a));
      second.position.y = 0.72;
      group.add(second);
    }
  } else if (kind === "cones") {
    const cone = new THREE.Mesh(new THREE.ConeGeometry(0.26, 0.5, 14), material(0xff9d6a));
    cone.position.y = 0.25;
    group.add(cone);
    const stripe = new THREE.Mesh(new THREE.CylinderGeometry(0.15, 0.19, 0.08, 14), material(0xfff7e6));
    stripe.position.y = 0.25;
    group.add(stripe);
  } else if (kind === "planters") {
    group.add(block([0.4, 0.28, 0.4], 0xffb98a, [0, 0.14, 0]));
    group.add(block([0.14, 0.2, 0.14], 0xc7a06a, [0, 0.36, 0]));
    group.add(block([0.5, 0.36, 0.5], 0x79d98e, [0, 0.62, 0]));
    group.add(stud(0, 0.82, 0, 0x9ee6ab));
  } else if (kind === "lamps") {
    const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 1.05, 10), material(0x8d8378));
    pole.position.y = 0.52;
    group.add(pole);
    group.add(block([0.28, 0.24, 0.28], 0xfff2b8, [0, 1.14, 0]));
    group.add(block([0.36, 0.08, 0.36], 0x8d8378, [0, 1.3, 0]));
  } else {
    const drum = new THREE.Mesh(new THREE.CylinderGeometry(0.3, 0.3, 0.62, 16), material(0x7ec3f7));
    drum.position.y = 0.31;
    group.add(drum);
    const stripe = new THREE.Mesh(new THREE.CylinderGeometry(0.31, 0.31, 0.12, 16), material(0xffd75e));
    stripe.position.y = 0.3;
    group.add(stripe);
    if (tall) group.add(block([0.36, 0.3, 0.36], color, [0, 0.75, 0]));
  }
  group.position.set(x, 0, z);
  ctx.group.add(group);
}

function roundedMesh(
  size: [number, number, number],
  color: number,
  position: [number, number, number],
  radius: number,
): THREE.Mesh {
  const mesh = new THREE.Mesh(
    new RoundedBoxGeometry(size[0], size[1], size[2], 2, radius),
    material(color),
  );
  mesh.position.set(...position);
  return mesh;
}

export interface ClawParts {
  carriage: THREE.Group;
  materials: THREE.MeshLambertMaterial[];
}

/** The claw gantry plus its moving carriage, placed over one claw base. */
export function buildClaw(ctx: FloorContext, base: [number, number]): ClawParts {
  const theme = ctx.theme;
  const [cx, cz] = ctx.cell(base[0], base[1]);
  const postMat = material(theme.belt);
  const beamMat = material(PALETTE.clawArm);
  const materials = [postMat, beamMat];
  const carriage = new THREE.Group();

  if (theme.clawStyle === "jib") {
    const post = new THREE.Mesh(new THREE.BoxGeometry(0.2, 2.1, 0.2), postMat);
    post.position.set(cx - 0.52, 1.05, cz - 0.42);
    ctx.group.add(post);
    const arm = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.16, 1.15), beamMat);
    arm.position.set(cx - 0.52, 1.98, cz + 0.05);
    ctx.group.add(arm);
    const brace = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.1, 0.8), postMat);
    brace.position.set(cx - 0.52, 1.5, cz - 0.16);
    brace.rotation.x = Math.PI / 3.4;
    ctx.group.add(brace);
    ctx.group.add(stud(cx - 0.52, 2.08, cz - 0.38, theme.rim));
  } else if (theme.clawStyle === "pillar") {
    const column = new THREE.Mesh(new THREE.BoxGeometry(0.38, 2.1, 0.38), postMat);
    column.position.set(cx, 1.05, cz - 0.5);
    ctx.group.add(column);
    const beam = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.2, 0.95), beamMat);
    beam.position.set(cx, 2.02, cz - 0.02);
    ctx.group.add(beam);
    ctx.group.add(stud(cx, 2.14, cz - 0.44, theme.rim));
  } else {
    for (const dx of [-0.42, 0.42]) {
      const post = new THREE.Mesh(new THREE.BoxGeometry(0.14, 1.7, 0.14), postMat);
      post.position.set(cx + dx, 0.95, cz);
      ctx.group.add(post);
    }
    const beam = new THREE.Mesh(new THREE.BoxGeometry(1.2, 0.16, 0.22), beamMat);
    beam.position.set(cx, 1.78, cz);
    ctx.group.add(beam);
    ctx.group.add(stud(cx - 0.32, 1.89, cz, theme.rim));
    ctx.group.add(stud(cx + 0.32, 1.89, cz, theme.rim));
  }

  const carriageBody = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.28, 0.28), material(PALETTE.clawHead));
  carriage.add(carriageBody);
  for (const dx of [-0.09, 0.09]) {
    const prong = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.28, 0.06), material(theme.rim));
    prong.position.set(dx, -0.26, 0);
    carriage.add(prong);
  }
  carriage.position.set(cx, 1.5, cz);
  return { carriage, materials };
}
