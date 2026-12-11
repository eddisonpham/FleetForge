import * as THREE from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";

export const BOX_SIZE = 0.34;
export const STUD_GEO = new THREE.CylinderGeometry(0.1, 0.1, 0.08, 10);
export const WHEEL_GEO = new THREE.CylinderGeometry(0.12, 0.12, 0.1, 12);
export const BOX_GEO = new RoundedBoxGeometry(BOX_SIZE, BOX_SIZE, BOX_SIZE, 2, 0.04);

export function material(
  color: number,
  options: THREE.MeshLambertMaterialParameters = {},
): THREE.MeshLambertMaterial {
  return new THREE.MeshLambertMaterial({ color, ...options });
}

export function block(
  size: [number, number, number],
  color: number,
  position: [number, number, number],
): THREE.Mesh {
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(...size), material(color));
  mesh.position.set(...position);
  return mesh;
}

export function rounded(
  size: [number, number, number],
  color: number,
  position: [number, number, number],
  radius = 0.05,
): THREE.Mesh {
  const mesh = new THREE.Mesh(
    new RoundedBoxGeometry(size[0], size[1], size[2], 2, Math.min(radius, size[0] / 3)),
    material(color),
  );
  mesh.position.set(...position);
  return mesh;
}

export function stud(x: number, y: number, z: number, color: number): THREE.Mesh {
  const mesh = new THREE.Mesh(STUD_GEO, material(color));
  mesh.position.set(x, y, z);
  return mesh;
}
