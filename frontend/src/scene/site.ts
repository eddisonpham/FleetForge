import * as THREE from "three";

import { PALETTE } from "./palette";
import type { FloorContext } from "./floor";
import { block, material } from "./pieces";

/** Yard, harbour, workshop, dock, rail and depot dressing around the plate. */
export function buildEnvironment(ctx: FloorContext): void {
  const [plateW, plateH] = ctx.theme.plate;
  const hx = plateW / 2;
  const hz = plateH / 2;
  switch (ctx.theme.environment) {
    case "yard":
      addFence(ctx, 0, hz + 1.9, plateW + 2);
      addTrailer(ctx, -hx + 2.6, hz + 2.9, 0xa9a396);
      addTrailer(ctx, -hx + 6.8, hz + 2.9, 0x9aa5ad);
      addLamp(ctx, -hx - 1.2, -hz + 1.4);
      addLamp(ctx, hx + 1.6, -hz - 1.2);
      addRack(ctx, hx + 1.3, -hz + 3.4);
      addContainer(ctx, -hx - 1.4, -hz + 3.0, 1);
      addContainer(ctx, -hx - 1.4, -hz + 4.5, 0);
      break;
    case "harbour":
      ctx.group.add(block([plateW + 20, 0.12, 9], 0xb9d2de, [0, -0.52, -hz - 8.6]));
      addContainerStack(ctx, hx + 2.4, -hz + 2.6, 3);
      addContainerStack(ctx, hx + 2.4, -hz - 2.4, 2);
      addCrane(ctx, hx + 5.8, -hz + 0.8);
      for (let i = 0; i < 8; i += 1) addBollard(ctx, -hx + 1.2 + i * 2.2, -hz - 1.0);
      break;
    case "workshop":
      addCatwalk(ctx, -hx - 1.15, 0, plateH - 2.4);
      addRack(ctx, hx + 1.4, -hz + 2.2);
      addRack(ctx, hx + 1.4, hz - 2.6);
      addCabinet(ctx, -hx + 3.2, -hz - 1.1);
      addCabinet(ctx, -hx + 6.4, -hz - 1.1);
      break;
    case "docks":
      addDockWall(ctx, 0, -hz - 1.5, plateW + 4);
      addTrailer(ctx, -5.2, -hz - 3.6, 0x9aa5ad);
      addTrailer(ctx, 0, -hz - 3.6, 0xa9a396);
      addTrailer(ctx, 5.2, -hz - 3.6, 0x8f9aa2);
      addContainer(ctx, -hx - 1.5, hz - 3.2, 2);
      addContainer(ctx, -hx - 1.5, hz - 4.8, 0);
      break;
    case "rail":
      addTrack(ctx, 0, hz + 2.1, plateW + 8);
      addWagon(ctx, -4.6, hz + 2.1);
      addWagon(ctx, 0.8, hz + 2.1);
      addSilo(ctx, hx - 2.4, -hz + 2.4, 0xb4b0a4);
      addSilo(ctx, hx - 0.4, -hz + 3.6, 0xc0bbae);
      addLamp(ctx, -hx - 1.5, hz - 2.2);
      addLamp(ctx, hx + 1.5, hz - 2.2);
      break;
    case "depot":
      addTank(ctx, -hx - 1.6, -hz + 2.2, 0.95, 1.7);
      addTank(ctx, -hx - 1.6, -hz + 4.6, 0.95, 1.7);
      addOffice(ctx, hx - 3.4, -hz - 1.6);
      addVan(ctx, -hx + 3.4, hz + 1.8);
      addTireStack(ctx, hx - 1.4, hz + 1.6);
      addLamp(ctx, -hx - 1.4, hz - 1.6);
      break;
  }
}

function addFence(ctx: FloorContext, x: number, z: number, length: number): void {
  const post = material(PALETTE.steel);
  const rail = material(0xa8a196);
  for (let i = 0; i <= length; i += 1.6) {
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.85, 0.08), post);
    mesh.position.set(x - length / 2 + i, 0.42, z);
    ctx.group.add(mesh);
  }
  for (const y of [0.34, 0.7]) {
    const bar = new THREE.Mesh(new THREE.BoxGeometry(length, 0.05, 0.05), rail);
    bar.position.set(x, y, z);
    ctx.group.add(bar);
  }
}

function addTrailer(ctx: FloorContext, x: number, z: number, color: number): void {
  const group = new THREE.Group();
  group.add(block([1.3, 0.16, 3.4], 0x5c5a55, [0, 0.55, 0]));
  group.add(block([1.5, 1.35, 2.9], color, [0, 1.3, 0.15]));
  group.add(block([1.4, 0.95, 0.9], 0xd8d4c8, [0, 0.95, -1.65]));
  group.add(block([1.1, 0.3, 0.06], 0x4f6570, [0, 1.15, -2.12]));
  for (const dz of [-1.6, 0.4, 1.0]) {
    for (const dx of [-0.62, 0.62]) {
      const wheel = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.24, 0.14, 12), material(0x3f3b35));
      wheel.rotation.z = Math.PI / 2;
      wheel.position.set(dx, 0.26, dz);
      group.add(wheel);
    }
  }
  group.position.set(x, 0, z);
  ctx.group.add(group);
}

function addContainer(ctx: FloorContext, x: number, z: number, index: number, level = 0): void {
  const colors = [0x6d7f88, 0x966f5e, 0x6f8468, 0x8b8f96];
  const y = 0.3 + level * 0.6;
  ctx.group.add(block([1.2, 0.56, 1.2], colors[index % colors.length], [x, y, z]));
  ctx.group.add(block([1.24, 0.06, 1.24], 0xd9d3c6, [x, y + 0.3, z]));
}

function addContainerStack(ctx: FloorContext, x: number, z: number, levels: number): void {
  for (let level = 0; level < levels; level += 1) {
    addContainer(ctx, x, z, level, level);
  }
}

function addBollard(ctx: FloorContext, x: number, z: number): void {
  const post = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.14, 0.55, 12), material(0x5d6368));
  post.position.set(x, 0.28, z);
  ctx.group.add(post);
  ctx.group.add(block([0.3, 0.06, 0.3], 0xd6cfc0, [x, 0.58, z]));
}

function addCrane(ctx: FloorContext, x: number, z: number): void {
  ctx.group.add(block([0.55, 6.2, 0.55], 0xc39a3f, [x, 3.1, z]));
  ctx.group.add(block([4.2, 0.3, 0.4], 0xc39a3f, [x - 1.8, 6.0, z]));
  ctx.group.add(block([1.4, 0.5, 0.6], 0x7d7a72, [x + 1.3, 5.9, z]));
  ctx.group.add(block([0.05, 2.4, 0.05], 0x4d4a45, [x - 3.4, 4.7, z]));
  ctx.group.add(block([0.4, 0.3, 0.4], 0x7d7a72, [x - 3.4, 3.4, z]));
}

function addCatwalk(ctx: FloorContext, x: number, z: number, depth: number): void {
  const deck = material(PALETTE.concrete);
  ctx.group.add(block([1.9, 0.16, depth], 0xaaa69c, [x, 2.2, z]));
  for (let dz = -depth / 2 + 0.4; dz <= depth / 2; dz += 2.4) {
    const post = new THREE.Mesh(new THREE.BoxGeometry(0.12, 2.2, 0.12), deck);
    post.position.set(x - 0.8, 1.1, z + dz);
    ctx.group.add(post);
  }
  for (let dz = -depth / 2; dz <= depth / 2; dz += 1.2) {
    const rail = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.9, 0.06), material(0x9c978d));
    rail.position.set(x - 0.86, 2.7, z + dz);
    ctx.group.add(rail);
  }
  ctx.group.add(block([0.06, 0.06, depth], 0x9c978d, [x - 0.86, 3.14, z]));
  for (let step = 0; step < 5; step += 1) {
    ctx.group.add(
      block([1.1, 0.18, 0.36], 0xa8a49a, [x - 2.2 + step * 0.28, 0.4 + step * 0.4, z + depth / 2 - 0.2]),
    );
  }
}

function addCabinet(ctx: FloorContext, x: number, z: number): void {
  ctx.group.add(block([0.9, 1.25, 0.55], 0x8d9299, [x, 0.63, z]));
  ctx.group.add(block([0.96, 0.06, 0.6], 0xd8d3c6, [x, 1.3, z]));
  for (const dx of [-0.2, 0.2]) {
    ctx.group.add(block([0.04, 0.14, 0.03], 0x4f565c, [x + dx, 0.72, z + 0.29]));
  }
}

function addDockWall(ctx: FloorContext, x: number, z: number, length: number): void {
  ctx.group.add(block([length, 3.9, 0.45], 0xd7d2c6, [x, 1.95, z]));
  ctx.group.add(block([length + 0.6, 0.2, 2.4], 0xb9b3a5, [x, 3.95, z + 1.0]));
  for (const dx of [-5.2, 0, 5.2]) {
    ctx.group.add(block([2.5, 2.9, 0.1], 0x6d7378, [x + dx, 1.55, z + 0.25]));
    ctx.group.add(block([2.7, 0.16, 0.16], 0xc7a23f, [x + dx, 3.05, z + 0.28]));
    ctx.group.add(block([0.4, 0.3, 0.2], 0x3f4448, [x + dx, 0.9, z + 0.3]));
  }
}

function addTrack(ctx: FloorContext, x: number, z: number, length: number): void {
  for (let i = -length / 2; i <= length / 2; i += 1.1) {
    ctx.group.add(block([0.3, 0.1, 2.6], 0x8a8378, [x + i, 0.05, z]));
  }
  for (const dz of [-0.55, 0.55]) {
    ctx.group.add(block([length, 0.12, 0.1], 0x7d7a75, [x, 0.14, z + dz]));
  }
}

function addWagon(ctx: FloorContext, x: number, z: number): void {
  const group = new THREE.Group();
  group.add(block([1.5, 0.2, 3.1], 0x5a5751, [0, 0.55, 0]));
  group.add(block([1.35, 0.18, 2.9], 0x8b867b, [0, 0.72, 0]));
  group.add(block([1.15, 1.1, 1.5], 0x6d7f88, [0, 1.36, 0.55]));
  for (const dz of [-1.0, 1.0]) {
    for (const dx of [-0.66, 0.66]) {
      const wheel = new THREE.Mesh(new THREE.CylinderGeometry(0.26, 0.26, 0.12, 12), material(0x4a4640));
      wheel.rotation.z = Math.PI / 2;
      wheel.position.set(dx, 0.3, dz);
      group.add(wheel);
    }
  }
  group.position.set(x, 0, z);
  ctx.group.add(group);
}

function addSilo(ctx: FloorContext, x: number, z: number, color: number): void {
  const body = new THREE.Mesh(new THREE.CylinderGeometry(0.8, 0.8, 2.4, 18), material(color));
  body.position.set(x, 1.5, z);
  ctx.group.add(body);
  const cone = new THREE.Mesh(new THREE.ConeGeometry(0.82, 0.7, 18), material(0xa8a296));
  cone.position.set(x, 3.05, z);
  ctx.group.add(cone);
  ctx.group.add(block([0.12, 0.6, 0.12], 0x7d7a72, [x, 0.3, z + 0.55]));
  ctx.group.add(block([0.12, 0.6, 0.12], 0x7d7a72, [x, 0.3, z - 0.55]));
}

function addTank(ctx: FloorContext, x: number, z: number, radius: number, height: number): void {
  const body = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius, height, 20), material(0xc9c4b6));
  body.position.set(x, height / 2 + 0.15, z);
  ctx.group.add(body);
  const cap = new THREE.Mesh(
    new THREE.CylinderGeometry(radius * 0.7, radius, 0.3, 20),
    material(0xb3ae9f),
  );
  cap.position.set(x, height + 0.3, z);
  ctx.group.add(cap);
  for (const dz of [-radius - 0.3, radius + 0.3]) {
    ctx.group.add(block([radius * 2 + 0.9, 0.5, 0.12], 0x9c968a, [x, 0.25, z + dz]));
  }
}

function addOffice(ctx: FloorContext, x: number, z: number): void {
  ctx.group.add(block([4.4, 2.4, 3.0], 0xd8d3c6, [x, 1.2, z]));
  ctx.group.add(block([4.7, 0.2, 3.3], 0x9c968a, [x, 2.5, z]));
  for (const dx of [-1.3, 0, 1.3]) {
    ctx.group.add(block([0.8, 0.7, 0.06], 0x6f8491, [x + dx, 1.55, z + 1.51]));
  }
  ctx.group.add(block([0.8, 1.7, 0.08], 0x6f665c, [x + 1.7, 0.85, z + 1.51]));
}

function addVan(ctx: FloorContext, x: number, z: number): void {
  const group = new THREE.Group();
  group.add(block([1.5, 1.5, 2.4], 0xe2ddd0, [0, 1.1, 0.2]));
  group.add(block([1.4, 0.9, 0.9], 0xd6d0c2, [0, 0.85, -1.5]));
  group.add(block([1.2, 0.35, 0.06], 0x54656f, [0, 1.05, -1.96]));
  for (const dz of [-1.35, 0.75]) {
    for (const dx of [-0.68, 0.68]) {
      const wheel = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.22, 0.12, 12), material(0x44403a));
      wheel.rotation.z = Math.PI / 2;
      wheel.position.set(dx, 0.24, dz);
      group.add(wheel);
    }
  }
  group.position.set(x, 0, z);
  ctx.group.add(group);
}

function addTireStack(ctx: FloorContext, x: number, z: number): void {
  for (let level = 0; level < 3; level += 1) {
    const tire = new THREE.Mesh(new THREE.TorusGeometry(0.28, 0.1, 8, 16), material(0x3d3a36));
    tire.rotation.x = Math.PI / 2;
    tire.position.set(x, 0.14 + level * 0.22, z);
    ctx.group.add(tire);
  }
}

function addRack(ctx: FloorContext, x: number, z: number): void {
  const post = material(0x7f8790);
  for (const dz of [-0.9, 0.9]) {
    for (const dx of [-0.45, 0.45]) {
      const beam = new THREE.Mesh(new THREE.BoxGeometry(0.08, 2.2, 0.08), post);
      beam.position.set(x + dx, 1.1, z + dz);
      ctx.group.add(beam);
    }
  }
  for (const y of [0.8, 1.5, 2.2]) {
    ctx.group.add(block([1.0, 0.07, 2.0], 0xc9a24a, [x, y, z]));
    for (let i = 0; i < 3; i += 1) {
      ctx.group.add(block([0.7, 0.4, 0.5], i % 2 === 0 ? 0xa98d76 : 0x8a9aa2, [x, y + 0.24, z - 0.62 + i * 0.62]));
    }
  }
}

function addLamp(ctx: FloorContext, x: number, z: number): void {
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.09, 3.0, 10), material(0x6d7276));
  pole.position.set(x, 1.5, z);
  ctx.group.add(pole);
  ctx.group.add(block([0.7, 0.08, 0.1], 0x6d7276, [x + 0.3, 3.0, z]));
  const head = new THREE.Mesh(
    new THREE.BoxGeometry(0.36, 0.14, 0.24),
    material(0xfff3c9, { emissive: 0xffe9a8, emissiveIntensity: 0.6 }),
  );
  head.position.set(x + 0.6, 2.97, z);
  ctx.group.add(head);
}
