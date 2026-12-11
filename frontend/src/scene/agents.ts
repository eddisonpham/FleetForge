import * as THREE from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";

import type { Layout } from "../model/types";
import { PALETTE, type SceneTheme } from "./palette";
import { WHEEL_GEO, material } from "./pieces";

export interface AmrVisual {
  group: THREE.Group;
  body: THREE.MeshLambertMaterial;
  stripe: THREE.MeshLambertMaterial;
}

/** One AMR body in the theme's vehicle style, with its stripe and beacon. */
export function buildAmr(theme: SceneTheme, index: number): AmrVisual {
  const style = theme.agentStyle;
  const group = new THREE.Group();
  const bodyMat = material(0xf6f4ec);
  const stripeMat = material(theme.amr[index % theme.amr.length]);

  let wheels: [number, number][] = [
    [-0.27, -0.27],
    [0.27, -0.27],
    [-0.27, 0.27],
    [0.27, 0.27],
  ];
  let beaconY = 0.49;

  if (style === "tugger") {
    const body = new THREE.Mesh(new THREE.BoxGeometry(0.56, 0.2, 0.92), bodyMat);
    body.position.y = 0.24;
    group.add(body);
    const deck = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.06, 0.5), stripeMat);
    deck.position.set(0, 0.37, 0.18);
    group.add(deck);
    const cab = new THREE.Mesh(new THREE.BoxGeometry(0.44, 0.34, 0.28), bodyMat);
    cab.position.set(0, 0.5, -0.28);
    group.add(cab);
    const roof = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.06, 0.34), stripeMat);
    roof.position.set(0, 0.69, -0.28);
    group.add(roof);
    const hitch = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.1, 0.12), material(PALETTE.steel));
    hitch.position.set(0, 0.2, 0.5);
    group.add(hitch);
    wheels = [
      [-0.24, -0.3],
      [0.24, -0.3],
      [-0.24, 0.3],
      [0.24, 0.3],
    ];
    beaconY = 0.78;
  } else if (style === "forklift") {
    const body = new THREE.Mesh(new THREE.BoxGeometry(0.64, 0.3, 0.68), bodyMat);
    body.position.y = 0.3;
    group.add(body);
    const cab = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.34, 0.4), bodyMat);
    cab.position.set(0, 0.62, -0.14);
    group.add(cab);
    const roof = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.05, 0.44), stripeMat);
    roof.position.set(0, 0.82, -0.14);
    group.add(roof);
    for (const dx of [-0.2, 0.2]) {
      const mast = new THREE.Mesh(new THREE.BoxGeometry(0.07, 1.0, 0.07), material(PALETTE.steel));
      mast.position.set(dx, 0.78, 0.34);
      group.add(mast);
    }
    const crossbar = new THREE.Mesh(new THREE.BoxGeometry(0.48, 0.06, 0.08), material(PALETTE.steel));
    crossbar.position.set(0, 1.22, 0.34);
    group.add(crossbar);
    for (const dx of [-0.18, 0.18]) {
      const fork = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.05, 0.42), material(PALETTE.steel));
      fork.position.set(dx, 0.14, 0.44);
      group.add(fork);
    }
    wheels = [
      [-0.26, -0.22],
      [0.26, -0.22],
      [-0.26, 0.22],
      [0.26, 0.22],
    ];
    beaconY = 0.9;
  } else {
    const body = new THREE.Mesh(new THREE.BoxGeometry(0.72, 0.24, 0.72), bodyMat);
    body.position.y = 0.26;
    group.add(body);
    const deck = new THREE.Mesh(new THREE.BoxGeometry(0.58, 0.07, 0.58), stripeMat);
    deck.position.y = 0.41;
    group.add(deck);
  }

  for (const [dx, dz] of wheels) {
    const wheel = new THREE.Mesh(WHEEL_GEO, material(0x4a3f33));
    wheel.rotation.z = Math.PI / 2;
    wheel.position.set(dx, 0.14, dz);
    group.add(wheel);
  }

  for (const dx of [-0.13, 0.13]) {
    const eye = new THREE.Mesh(new THREE.BoxGeometry(0.09, 0.09, 0.05), material(0x37302a));
    eye.position.set(dx, 0.36, 0.36);
    group.add(eye);
  }

  const beacon = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.1, 0.1), material(PALETTE.clawArm));
  beacon.position.set(0.22, beaconY, -0.24);
  group.add(beacon);

  const shadow = new THREE.Mesh(
    new THREE.CircleGeometry(0.44, 20),
    new THREE.MeshBasicMaterial({ color: PALETTE.shadow, transparent: true, opacity: 0.14 }),
  );
  shadow.rotation.x = -Math.PI / 2;
  shadow.position.y = 0.015;
  group.add(shadow);

  return { group, body: bodyMat, stripe: stripeMat };
}

/** The ring that marks an agent under human control. */
export function buildMarker(): THREE.Mesh {
  const marker = new THREE.Mesh(
    new THREE.RingGeometry(0.44, 0.56, 28),
    new THREE.MeshBasicMaterial({ color: PALETTE.marker, transparent: true, opacity: 0.55 }),
  );
  marker.rotation.x = -Math.PI / 2;
  marker.position.y = 0.02;
  marker.visible = false;
  return marker;
}

/** The stack of delivered boxes beside the shelf drop, one mesh per slot. */
export function buildDelivered(layout: Layout, cell: (x: number, y: number) => [number, number]): THREE.Mesh[] {
  const meshes: THREE.Mesh[] = [];
  const [dx, dy] = layout.cells.shelf_drop;
  for (let index = 0; index < 12; index += 1) {
    const column = Math.floor(index / 4);
    const row = index % 4;
    const [wx, wz] = cell(dx + (column % 2), dy + row);
    const mesh = new THREE.Mesh(
      new RoundedBoxGeometry(0.3, 0.3, 0.3, 2, 0.035),
      material(PALETTE.boxDelivered),
    );
    mesh.position.set(wx + 0.35, 0.62, wz + 0.5);
    mesh.visible = false;
    meshes.push(mesh);
  }
  return meshes;
}
