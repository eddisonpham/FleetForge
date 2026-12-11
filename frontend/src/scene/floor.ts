import * as THREE from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";

import type { SceneTheme } from "./palette";
import { STUD_GEO, block, material } from "./pieces";

/** What a floor builder needs from the scene: its group, its theme and its cell mapping. */
export interface FloorContext {
  group: THREE.Group;
  theme: SceneTheme;
  offsetX: number;
  offsetZ: number;
  cell(x: number, y: number): [number, number];
}

export function buildPlate(ctx: FloorContext): void {
  const [plateW, plateH] = ctx.theme.plate;
  const theme = ctx.theme;

  ctx.group.add(block([plateW + 9, 0.16, plateH + 9], theme.apron, [0, -0.5, 0]));
  const mark = theme.apronLine;
  ctx.group.add(block([plateW + 9, 0.06, 0.14], mark, [0, -0.4, plateH / 2 + 4.2]));
  ctx.group.add(block([plateW + 9, 0.06, 0.14], mark, [0, -0.4, -plateH / 2 - 4.2]));
  ctx.group.add(block([0.14, 0.06, plateH + 9], mark, [plateW / 2 + 4.2, -0.4, 0]));
  ctx.group.add(block([0.14, 0.06, plateH + 9], mark, [-plateW / 2 - 4.2, -0.4, 0]));

  ctx.group.add(block([plateW + 0.6, 0.24, plateH + 0.6], theme.rim, [0, -0.38, 0]));
  ctx.group.add(block([plateW, 0.5, plateH], theme.baseplate, [0, -0.25, 0]));

  const spots: [number, number][] = [];
  for (let x = -plateW / 2 + 0.6; x <= plateW / 2 - 0.5; x += 1) {
    for (let z = -plateH / 2 + 0.6; z <= plateH / 2 - 0.5; z += 1) {
      spots.push([x, z]);
    }
  }
  const studs = new THREE.InstancedMesh(STUD_GEO, material(theme.stud), spots.length);
  const matrix = new THREE.Matrix4();
  spots.forEach(([x, z], index) => {
    matrix.makeTranslation(x, 0.02, z);
    studs.setMatrixAt(index, matrix);
  });
  studs.instanceMatrix.needsUpdate = true;
  ctx.group.add(studs);
  buildFloorDetail(ctx);
}

function buildFloorDetail(ctx: FloorContext): void {
  const theme = ctx.theme;
  const [plateW, plateH] = theme.plate;
  if (theme.floor === "aisle") {
    for (const dz of [-plateH / 2 + 2.1, plateH / 2 - 2.1]) {
      ctx.group.add(block([plateW - 1.4, 0.04, 0.9], theme.apronLine, [0, 0.01, dz]));
    }
    for (const dx of [-plateW / 2 + 2.1, plateW / 2 - 2.1]) {
      ctx.group.add(block([0.9, 0.04, plateH - 1.4], theme.apronLine, [dx, 0.01, 0]));
    }
    return;
  }
  if (theme.floor === "tiles") {
    for (let x = -plateW / 2 + 2; x < plateW / 2; x += 2.4) {
      ctx.group.add(block([0.05, 0.03, plateH - 1], 0xffffff, [x, 0.012, 0]));
    }
    for (let z = -plateH / 2 + 2; z < plateH / 2; z += 2.4) {
      ctx.group.add(block([plateW - 1, 0.03, 0.05], 0xffffff, [0, 0.012, z]));
    }
    return;
  }
  if (theme.floor === "patch") {
    const patches: [number, number, number, number][] = [
      [-plateW / 2 + 5, -plateH / 2 + 4.5, 5.4, 3.2],
      [plateW / 2 - 6.2, -plateH / 2 + 5.2, 4.6, 2.6],
      [plateW / 2 - 5.4, plateH / 2 - 4.4, 3.8, 2.4],
      [-plateW / 2 + 4.2, plateH / 2 - 3.8, 4.2, 2.2],
    ];
    for (const [x, z, w, d] of patches) {
      ctx.group.add(block([w, 0.03, d], 0xd9d3c6, [x, 0.012, z]));
    }
  }
}

/** One conveyor line drawn along its ordered cell path (straight or turning). */
export function buildBeltRun(
  ctx: FloorContext,
  cells: [number, number][],
  store: THREE.MeshLambertMaterial[],
): void {
  if (cells.length === 0) return;
  const theme = ctx.theme;
  const surface = material(theme.belt);
  store.push(surface);
  const steel = material(0x9aa0a6);
  const foot = material(0x7d8288);
  const centres = cells.map(([x, y]) => ctx.cell(x, y));

  centres.forEach(([cx, cz], index) => {
    const prev = centres[index - 1] ?? centres[index + 1] ?? centres[index];
    const next = centres[index + 1] ?? centres[index - 1] ?? centres[index];
    const horizontal = Math.abs(next[0] - prev[0]) >= Math.abs(next[1] - prev[1]);
    const size = (along: number, across: number, height: number): [number, number, number] =>
      horizontal ? [along, height, across] : [across, height, along];
    const put = (
      geometry: [number, number, number],
      mat: THREE.MeshLambertMaterial,
      across = 0,
      height = 0,
    ) => {
      const mesh = new THREE.Mesh(new RoundedBoxGeometry(...geometry, 2, 0.02), mat);
      mesh.position.set(horizontal ? cx : cx + across, height, horizontal ? cz + across : cz);
      ctx.group.add(mesh);
    };

    const bed = new THREE.Mesh(new RoundedBoxGeometry(0.94, 0.18, 0.94, 2, 0.03), surface);
    bed.position.set(cx, 0.11, cz);
    ctx.group.add(bed);

    if (index > 0) {
      const [px, pz] = centres[index - 1];
      const flat = Math.abs(px - cx) > Math.abs(pz - cz);
      const link = new THREE.Mesh(
        new RoundedBoxGeometry(flat ? 0.3 : 0.9, 0.16, flat ? 0.9 : 0.3, 2, 0.03),
        surface,
      );
      link.position.set((cx + px) / 2, 0.1, (cz + pz) / 2);
      ctx.group.add(link);
    }

    for (const side of [-1, 1]) {
      put(size(0.94, 0.06, 0.15), steel, side * 0.5, 0.2);
    }
    if (index % 2 === 0) {
      for (const side of [-0.34, 0.34]) {
        put(size(0.08, 0.08, 0.2), foot, side, 0.02);
        put(size(0.2, 0.2, 0.04), foot, side, -0.08);
      }
    }

    if (theme.beltStyle === "roller") {
      const drum = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 0.8, 14), steel);
      if (horizontal) drum.rotation.x = Math.PI / 2;
      else drum.rotation.z = Math.PI / 2;
      drum.position.set(cx, 0.18, cz);
      ctx.group.add(drum);
      return;
    }
    if (theme.beltStyle === "trough") {
      for (const side of [-0.33, 0.33]) {
        put(size(0.94, 0.1, 0.26), material(theme.rail), side, 0.24);
      }
      put(size(0.11, 0.5, 0.05), material(theme.beltInlay), 0, 0.215);
      return;
    }
    if (theme.beltStyle === "panel") {
      for (const side of [-0.38, 0.38]) {
        put(size(0.76, 0.06, 0.05), material(theme.beltInlay), side, 0.212);
      }
      put(size(0.12, 0.82, 0.04), material(theme.rail), 0, 0.212);
      return;
    }
    put(size(0.7, 0.26, 0.04), material(theme.beltInlay), 0, 0.205);
    put(size(0.1, 0.72, 0.035), material(theme.beltInlay), 0, 0.21);
  });

  for (const end of [centres[0], centres[centres.length - 1]]) {
    const [ex, ez] = end;
    const cap = new THREE.Mesh(new RoundedBoxGeometry(0.1, 0.34, 0.98, 2, 0.025), steel);
    cap.position.set(ex, 0.19, ez);
    ctx.group.add(cap);
  }
}
