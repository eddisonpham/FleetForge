import * as THREE from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";

import { beltPaths, boxesFromState, deliveredStack } from "../model/layout";
import { decodeState } from "../model/state";
import type { EventRecord, Frame, Layout, SimState } from "../model/types";
import { PALETTE, boxColor, getTheme, type PropKind, type SceneTheme } from "./palette";

const BOX_SIZE = 0.34;
const MAX_BOXES = 90;
const DELIVERED_SLOTS = 12;

const STUD_GEO = new THREE.CylinderGeometry(0.1, 0.1, 0.08, 10);
const WHEEL_GEO = new THREE.CylinderGeometry(0.12, 0.12, 0.1, 12);
const BOX_GEO = new RoundedBoxGeometry(BOX_SIZE, BOX_SIZE, BOX_SIZE, 2, 0.04);

function material(color: number, options: THREE.MeshLambertMaterialParameters = {}) {
  return new THREE.MeshLambertMaterial({ color, ...options });
}

function block(
  size: [number, number, number],
  color: number,
  position: [number, number, number],
): THREE.Mesh {
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(...size), material(color));
  mesh.position.set(...position);
  return mesh;
}

function rounded(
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

function stud(x: number, y: number, z: number, color: number): THREE.Mesh {
  const mesh = new THREE.Mesh(STUD_GEO, material(color));
  mesh.position.set(x, y, z);
  return mesh;
}

export class FactoryScene {
  private readonly canvas: HTMLCanvasElement;
  private readonly layout: Layout;
  private readonly renderer: THREE.WebGLRenderer;
  private readonly camera: THREE.OrthographicCamera;
  private readonly scene = new THREE.Scene();
  private readonly world = new THREE.Group();
  private readonly staticGroup = new THREE.Group();
  private readonly dynamicGroup = new THREE.Group();
  private readonly offsetX: number;
  private readonly offsetZ: number;

  private theme: SceneTheme = getTheme("sunny");

  private beltAMaterials: THREE.MeshLambertMaterial[] = [];
  private beltBMaterials: THREE.MeshLambertMaterial[] = [];
  private clawMaterials: THREE.MeshLambertMaterial[] = [];
  private stagingMaterials: THREE.MeshLambertMaterial[] = [];
  private readonly carriage = new THREE.Group();
  private readonly amrGroups: THREE.Group[] = [];
  private readonly amrBodies: THREE.MeshLambertMaterial[] = [];
  private readonly amrStripes: THREE.MeshLambertMaterial[] = [];
  private readonly humanMarkers: THREE.Mesh[] = [];
  private readonly boxMeshes = new Map<number, THREE.Mesh>();
  private readonly boxPool: THREE.Mesh[] = [];
  private readonly boxMaterials: Map<number, THREE.MeshLambertMaterial> = new Map();
  private readonly deliveredMeshes: THREE.Mesh[] = [];
  private readonly observer: ResizeObserver;
  private raf = 0;

  private current: SimState | null = null;
  private previous: SimState | null = null;
  private active: EventRecord[] = [];
  private controlled: string[] = [];
  private showFaults = true;
  private speed = 5;
  private interpolate = false;
  private frameTime = 0;

  constructor(canvas: HTMLCanvasElement, layout: Layout) {
    this.canvas = canvas;
    this.layout = layout;
    this.offsetX = -(layout.grid.width - 1) / 2;
    this.offsetZ = -(layout.grid.height - 1) / 2;

    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.setClearColor(this.theme.sky, 1);

    this.camera = new THREE.OrthographicCamera(-12, 12, 8, -8, 0.1, 260);
    this.camera.position.set(...this.theme.camera);
    this.camera.lookAt(0, 0.3, 0);

    this.scene.add(this.world);
    this.world.add(this.staticGroup, this.dynamicGroup);
    this.scene.add(new THREE.HemisphereLight(0xffffff, 0xcfe2f0, 1.25));
    const key = new THREE.DirectionalLight(0xfff6e6, 1.05);
    key.position.set(14, 26, 12);
    this.scene.add(key);
    const fill = new THREE.DirectionalLight(0xdfeaff, 0.35);
    fill.position.set(-16, 12, -10);
    this.scene.add(fill);

    this.buildWorld();
    this.buildAmrs();
    this.buildDelivered();
    this.resize();
    this.observer = new ResizeObserver(() => this.resize());
    this.observer.observe(canvas.parentElement ?? canvas);
    this.raf = requestAnimationFrame(this.loop);
  }

  /** Stop the render loop and release the GL context (layout changes rebuild the scene). */
  dispose(): void {
    cancelAnimationFrame(this.raf);
    this.observer.disconnect();
    this.boxMaterials.clear();
    this.renderer.dispose();
  }

  // -- construction ------------------------------------------------------
  private buildWorld(): void {
    this.staticGroup.clear();
    this.world.rotation.y = (this.theme.rotation * Math.PI) / 180;
    this.beltAMaterials = [];
    this.beltBMaterials = [];
    this.clawMaterials = [];
    this.stagingMaterials = [];
    this.buildPlate();
    this.buildEnvironment();
    this.buildStations();
    this.buildClaw();
    this.buildProps();
  }

  private buildPlate(): void {
    const [plateW, plateH] = this.theme.plate;
    const theme = this.theme;

    this.staticGroup.add(block([plateW + 9, 0.16, plateH + 9], theme.apron, [0, -0.5, 0]));
    const mark = theme.apronLine;
    this.staticGroup.add(block([plateW + 9, 0.06, 0.14], mark, [0, -0.4, plateH / 2 + 4.2]));
    this.staticGroup.add(block([plateW + 9, 0.06, 0.14], mark, [0, -0.4, -plateH / 2 - 4.2]));
    this.staticGroup.add(block([0.14, 0.06, plateH + 9], mark, [plateW / 2 + 4.2, -0.4, 0]));
    this.staticGroup.add(block([0.14, 0.06, plateH + 9], mark, [-plateW / 2 - 4.2, -0.4, 0]));

    const rim = block([plateW + 0.6, 0.24, plateH + 0.6], theme.rim, [0, -0.38, 0]);
    this.staticGroup.add(rim);
    const plate = block([plateW, 0.5, plateH], theme.baseplate, [0, -0.25, 0]);
    this.staticGroup.add(plate);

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
    this.staticGroup.add(studs);
    this.buildFloorDetail();
  }

  private buildFloorDetail(): void {
    const theme = this.theme;
    const [plateW, plateH] = theme.plate;
    if (theme.floor === "aisle") {
      for (const dz of [-plateH / 2 + 2.1, plateH / 2 - 2.1]) {
        this.staticGroup.add(block([plateW - 1.4, 0.04, 0.9], theme.apronLine, [0, 0.01, dz]));
      }
      for (const dx of [-plateW / 2 + 2.1, plateW / 2 - 2.1]) {
        this.staticGroup.add(block([0.9, 0.04, plateH - 1.4], theme.apronLine, [dx, 0.01, 0]));
      }
      return;
    }
    if (theme.floor === "tiles") {
      for (let x = -plateW / 2 + 2; x < plateW / 2; x += 2.4) {
        this.staticGroup.add(block([0.05, 0.03, plateH - 1], 0xffffff, [x, 0.012, 0]));
      }
      for (let z = -plateH / 2 + 2; z < plateH / 2; z += 2.4) {
        this.staticGroup.add(block([plateW - 1, 0.03, 0.05], 0xffffff, [0, 0.012, z]));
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
        this.staticGroup.add(block([w, 0.03, d], 0xd9d3c6, [x, 0.012, z]));
      }
    }
  }

  private cell(x: number, y: number): [number, number] {
    return [x + this.offsetX, y + this.offsetZ];
  }

  private buildStations(): void {
    const cells = this.layout.cells;
    const theme = this.theme;

    beltPaths(this.layout).forEach((path, index) =>
      this.buildBeltRun(path, index === 0 ? this.beltAMaterials : this.beltBMaterials),
    );

    const pad = (
      x: number,
      y: number,
      color: number,
      height = 0.24,
      store?: THREE.MeshLambertMaterial[],
    ) => {
      const [wx, wz] = this.cell(x, y);
      const mat = material(color);
      const mesh = new THREE.Mesh(new THREE.BoxGeometry(0.94, height, 0.94), mat);
      mesh.position.set(wx, height / 2, wz);
      this.staticGroup.add(mesh);
      store?.push(mat);
      for (const dx of [-0.22, 0.22]) {
        for (const dz of [-0.22, 0.22]) {
          this.staticGroup.add(stud(wx + dx, height + 0.01, wz + dz, theme.stud));
        }
      }
      return mesh;
    };

    pad(cells.infeed_buffer[0], cells.infeed_buffer[1], theme.infeed, 0.26);
    pad(cells.infeed_pick[0], cells.infeed_pick[1], theme.infeed, 0.2);
    pad(cells.belt_load[0], cells.belt_load[1], theme.belt, 0.2);
    pad(cells.claw_base[0], cells.claw_base[1], theme.rim, 0.2);
    pad(cells.staging[0], cells.staging[1], theme.staging, 0.26, this.stagingMaterials);
    pad(cells.shelf_drop[0], cells.shelf_drop[1], theme.rim, 0.2);
    this.buildStationArchitecture(cells);

    for (const [x, y] of cells.shelf) {
      const [wx, wz] = this.cell(x, y);
      const mesh = block([0.94, 0.46, 0.94], theme.shelf, [wx, 0.23, wz]);
      this.staticGroup.add(mesh);
      this.staticGroup.add(stud(wx, 0.48, wz, theme.rim));
    }

    for (const [x, y] of cells.obstacles) {
      const [wx, wz] = this.cell(x, y);
      this.staticGroup.add(block([0.84, 0.56, 0.84], theme.obstacle, [wx, 0.28, wz]));
      this.staticGroup.add(block([0.7, 0.1, 0.7], theme.rim, [wx, 0.6, wz]));
      this.staticGroup.add(stud(wx, 0.68, wz, theme.rim));
    }

    for (const prop of this.layout.props ?? []) {
      const [wx, wz] = this.cell(prop.cell[0], prop.cell[1]);
      if (prop.kind === "pallet") {
        this.staticGroup.add(block([0.84, 0.14, 0.84], 0x9c7b52, [wx, 0.07, wz]));
        for (const dx of [-0.18, 0.18]) {
          this.staticGroup.add(block([0.34, 0.3, 0.34], 0xc9a06a, [wx + dx, 0.29, wz]));
        }
      } else if (prop.kind === "bin") {
        this.staticGroup.add(block([0.64, 0.5, 0.64], 0x4f7f8f, [wx, 0.25, wz]));
        this.staticGroup.add(block([0.7, 0.08, 0.7], 0x6fa3b3, [wx, 0.54, wz]));
        this.staticGroup.add(stud(wx, 0.6, wz, theme.rim));
      } else if (prop.kind === "charger") {
        this.staticGroup.add(block([0.3, 0.92, 0.3], 0x3d4147, [wx, 0.46, wz]));
        this.staticGroup.add(block([0.34, 0.2, 0.34], 0x6fd3a1, [wx, 0.8, wz]));
        this.staticGroup.add(block([0.5, 0.05, 0.16], 0x2c2f33, [wx + 0.24, 0.62, wz]));
      } else {
        this.staticGroup.add(block([0.8, 0.12, 0.2], 0xf1eee7, [wx, 0.06, wz]));
        this.staticGroup.add(block([0.84, 0.16, 0.12], 0xb8483c, [wx, 0.58, wz]));
        this.staticGroup.add(block([0.18, 0.16, 0.12], 0xf1eee7, [wx, 0.58, wz]));
        this.staticGroup.add(block([0.08, 0.5, 0.08], 0x7d8288, [wx - 0.32, 0.3, wz]));
        this.staticGroup.add(block([0.08, 0.5, 0.08], 0x7d8288, [wx + 0.32, 0.3, wz]));
      }
    }

    const shelfRows = cells.shelf.map(([, y]) => y);
    const shelfCols = cells.shelf.map(([x]) => x);
    const rackDepth = Math.max(...shelfRows) - Math.min(...shelfRows) + 1;
    const rackZ = (Math.min(...shelfRows) + Math.max(...shelfRows)) / 2 + this.offsetZ;
    const rackXs = [
      this.cell(Math.min(...shelfCols) - 1, 0)[0],
      this.cell(Math.max(...shelfCols) + 1, 0)[0],
    ];
    for (const wx of rackXs) {
      for (const dz of [-rackDepth / 2 + 0.2, rackDepth / 2 - 0.2]) {
        for (const dx of [-0.26, 0.26]) {
          this.staticGroup.add(block([0.07, 1.9, 0.07], PALETTE.steel, [wx + dx, 0.95, rackZ + dz]));
        }
      }
      for (const level of [0.62, 1.12, 1.62]) {
        const deck = new THREE.Mesh(
          new RoundedBoxGeometry(0.58, 0.06, rackDepth - 0.3, 2, 0.02),
          material(theme.shelf),
        );
        deck.position.set(wx, level, rackZ);
        this.staticGroup.add(deck);
      }
      this.staticGroup.add(block([0.66, 0.07, rackDepth - 0.2], PALETTE.steel, [wx, 1.93, rackZ]));
    }
  }

  /** One continuous conveyor run instead of a chain of separate blocks. */
  /** One conveyor line drawn along its ordered cell path (straight or turning). */
  private buildBeltRun(cells: [number, number][], store: THREE.MeshLambertMaterial[]): void {
    if (cells.length === 0) return;
    const theme = this.theme;
    const surface = material(theme.belt);
    store.push(surface);
    const steel = material(0x9aa0a6);
    const foot = material(0x7d8288);
    const centres = cells.map(([x, y]) => this.cell(x, y));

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
        mesh.position.set(
          horizontal ? cx : cx + across,
          height,
          horizontal ? cz + across : cz,
        );
        this.staticGroup.add(mesh);
      };

      const bed = new THREE.Mesh(new RoundedBoxGeometry(0.94, 0.18, 0.94, 2, 0.03), surface);
      bed.position.set(cx, 0.11, cz);
      this.staticGroup.add(bed);

      if (index > 0) {
        const [px, pz] = centres[index - 1];
        const flat = Math.abs(px - cx) > Math.abs(pz - cz);
        const link = new THREE.Mesh(
          new RoundedBoxGeometry(flat ? 0.3 : 0.9, 0.16, flat ? 0.9 : 0.3, 2, 0.03),
          surface,
        );
        link.position.set((cx + px) / 2, 0.1, (cz + pz) / 2);
        this.staticGroup.add(link);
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
        this.staticGroup.add(drum);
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
      this.staticGroup.add(cap);
    }
  }

  private buildStationArchitecture(cells: Layout["cells"]): void {
    const theme = this.theme;
    const [ix, iz] = this.cell(cells.infeed_buffer[0], cells.infeed_buffer[1]);
    if (theme.stationStyle === "hopper") {
      for (const dz of [-0.5, 0.5]) {
        this.staticGroup.add(block([1.0, 0.52, 0.08], theme.rail, [ix, 0.28, iz + dz]));
      }
      for (const dx of [-0.5, 0.5]) {
        this.staticGroup.add(block([0.08, 0.52, 1.0], theme.infeed, [ix + dx, 0.28, iz]));
      }
      this.staticGroup.add(block([0.52, 0.5, 0.52], theme.beltInlay, [ix, 0.26, iz]));
    } else if (theme.stationStyle === "pallet") {
      this.staticGroup.add(block([0.98, 0.08, 0.98], 0xa8a091, [ix, 0.04, iz]));
      for (const dz of [-0.34, 0, 0.34]) {
        this.staticGroup.add(block([1.0, 0.05, 0.12], 0xbcb3a2, [ix, 0.1, iz + dz]));
      }
    } else if (theme.stationStyle === "cart") {
      for (const dx of [-0.42, 0.42]) {
        for (const dz of [-0.42, 0.42]) {
          this.staticGroup.add(block([0.06, 0.62, 0.06], PALETTE.steel, [ix + dx, 0.31, iz + dz]));
        }
      }
      this.staticGroup.add(block([0.9, 0.06, 0.9], theme.beltInlay, [ix, 0.64, iz]));
      this.staticGroup.add(block([0.06, 0.06, 0.6], PALETTE.steel, [ix, 0.55, iz + 0.62]));
    }

    const [sx, sz] = this.cell(cells.staging[0], cells.staging[1]);
    if (theme.shelfStyle === "rack") {
      for (const dx of [-0.48, 0.48]) {
        for (const dz of [-0.48, 0.48]) {
          this.staticGroup.add(block([0.07, 1.2, 0.07], PALETTE.steel, [sx + dx, 0.6, sz + dz]));
        }
      }
      this.staticGroup.add(block([1.06, 0.06, 1.06], theme.rail, [sx, 1.22, sz]));
    } else if (theme.shelfStyle === "pallet") {
      this.staticGroup.add(block([1.0, 0.07, 1.0], 0xa8a091, [sx, 0.3, sz]));
      for (const dz of [-0.34, 0, 0.34]) {
        this.staticGroup.add(block([1.02, 0.05, 0.12], 0xbcb3a2, [sx, 0.35, sz + dz]));
      }
    }

    for (const [x, y] of cells.shelf) {
      const [wx, wz] = this.cell(x, y);
      if (theme.shelfStyle === "rack") {
        for (const dx of [-0.4, 0.4]) {
          this.staticGroup.add(block([0.06, 1.3, 0.06], PALETTE.steel, [wx + dx, 0.65, wz + 0.36]));
        }
      } else if (theme.shelfStyle === "pallet") {
        this.staticGroup.add(block([0.9, 0.07, 0.9], 0xa8a091, [wx, 0.5, wz]));
      }
    }
  }

  private buildClaw(): void {
    const theme = this.theme;
    const [cx, cz] = this.cell(this.layout.cells.claw_base[0], this.layout.cells.claw_base[1]);
    const postMat = material(theme.belt);
    const beamMat = material(PALETTE.clawArm);
    this.clawMaterials.push(postMat, beamMat);
    this.carriage.clear();

    if (theme.clawStyle === "jib") {
      const post = new THREE.Mesh(new THREE.BoxGeometry(0.2, 2.1, 0.2), postMat);
      post.position.set(cx - 0.52, 1.05, cz - 0.42);
      this.staticGroup.add(post);
      const arm = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.16, 1.15), beamMat);
      arm.position.set(cx - 0.52, 1.98, cz + 0.05);
      this.staticGroup.add(arm);
      const brace = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.1, 0.8), postMat);
      brace.position.set(cx - 0.52, 1.5, cz - 0.16);
      brace.rotation.x = Math.PI / 3.4;
      this.staticGroup.add(brace);
      this.staticGroup.add(stud(cx - 0.52, 2.08, cz - 0.38, theme.rim));
    } else if (theme.clawStyle === "pillar") {
      const column = new THREE.Mesh(new THREE.BoxGeometry(0.38, 2.1, 0.38), postMat);
      column.position.set(cx, 1.05, cz - 0.5);
      this.staticGroup.add(column);
      const beam = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.2, 0.95), beamMat);
      beam.position.set(cx, 2.02, cz - 0.02);
      this.staticGroup.add(beam);
      this.staticGroup.add(stud(cx, 2.14, cz - 0.44, theme.rim));
    } else {
      for (const dx of [-0.42, 0.42]) {
        const post = new THREE.Mesh(new THREE.BoxGeometry(0.14, 1.7, 0.14), postMat);
        post.position.set(cx + dx, 0.95, cz);
        this.staticGroup.add(post);
      }
      const beam = new THREE.Mesh(new THREE.BoxGeometry(1.2, 0.16, 0.22), beamMat);
      beam.position.set(cx, 1.78, cz);
      this.staticGroup.add(beam);
      this.staticGroup.add(stud(cx - 0.32, 1.89, cz, theme.rim));
      this.staticGroup.add(stud(cx + 0.32, 1.89, cz, theme.rim));
    }

    const carriageBody = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.28, 0.28), material(PALETTE.clawHead));
    this.carriage.add(carriageBody);
    for (const dx of [-0.09, 0.09]) {
      const prong = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.28, 0.06), material(theme.rim));
      prong.position.set(dx, -0.26, 0);
      this.carriage.add(prong);
    }
    this.carriage.position.set(cx, 1.5, cz);
    this.staticGroup.add(this.carriage);
  }

  private buildProps(): void {
    const [plateW, plateH] = this.theme.plate;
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
    this.theme.props.forEach((kind, index) => {
      spots.forEach(([x, z], spot) => {
        if ((spot + index) % 3 === 0) {
          this.addProp(kind, x, z, (spot + index) % 2 === 0);
        }
      });
    });
  }

  private addProp(kind: PropKind, x: number, z: number, tall: boolean): void {
    const group = new THREE.Group();
    const colors = [0xffcf4a, 0x5cc8ff, 0xff9d8a, 0xa98bff, 0x7edc9a];
    const color = colors[Math.abs(Math.round(x + z)) % colors.length];

    if (kind === "crates") {
      const size = 0.46;
      group.add(rounded([size, size, size], color, [0, size / 2, 0], 0.06));
      group.add(stud(0, size + 0.01, 0, PALETTE.claw));
      if (tall) {
        group.add(block([0.34, 0.34, 0.34], 0xfff7e6, [0.02, size + 0.18, 0.02]));
      }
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
      if (tall) {
        group.add(block([0.36, 0.3, 0.36], color, [0, 0.75, 0]));
      }
    }
    group.position.set(x, 0, z);
    this.staticGroup.add(group);
  }

  private buildAmrs(): void {
    const style = this.theme.agentStyle;
    const count = this.layout.amr_starts?.length ?? 2;
    for (let index = 0; index < count; index += 1) {
      const group = new THREE.Group();
      const bodyMat = material(0xf6f4ec);
      const stripeMat = material(this.theme.amr[index % this.theme.amr.length]);
      this.amrBodies.push(bodyMat);
      this.amrStripes.push(stripeMat);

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

      this.dynamicGroup.add(group);
      this.amrGroups.push(group);

      const marker = new THREE.Mesh(
        new THREE.RingGeometry(0.44, 0.56, 28),
        new THREE.MeshBasicMaterial({ color: PALETTE.marker, transparent: true, opacity: 0.55 }),
      );
      marker.rotation.x = -Math.PI / 2;
      marker.position.y = 0.02;
      marker.visible = false;
      this.dynamicGroup.add(marker);
      this.humanMarkers.push(marker);
    }
  }

  private buildDelivered(): void {
    const cells = this.layout.cells;
    const anchor = deliveredStack(
      { counters: { delivered: DELIVERED_SLOTS } } as unknown as SimState,
      this.layout,
    );
    for (let index = 0; index < DELIVERED_SLOTS; index += 1) {
      const pose = anchor[index] ?? { x: cells.shelf[0][0], y: cells.shelf[0][1], z: 0.6 };
      const [wx, wz] = this.cell(pose.x, pose.y);
      const mesh = new THREE.Mesh(new RoundedBoxGeometry(0.3, 0.3, 0.3, 2, 0.035), material(PALETTE.boxDelivered));
      mesh.position.set(wx, 0.62, wz);
      mesh.visible = false;
      this.dynamicGroup.add(mesh);
      this.deliveredMeshes.push(mesh);
    }
  }

  // -- data --------------------------------------------------------------
  setTheme(themeId: string): void {
    const theme = getTheme(themeId);
    if (theme.id === this.theme.id) return;
    this.theme = theme;
    this.renderer.setClearColor(theme.sky, 1);
    this.camera.position.set(...theme.camera);
    this.camera.lookAt(0, 0.3, 0);
    this.buildWorld();
    this.rebuildAmrs();
    this.resize();
  }

  private rebuildAmrs(): void {
    for (const group of this.amrGroups) this.dynamicGroup.remove(group);
    for (const marker of this.humanMarkers) this.dynamicGroup.remove(marker);
    this.amrGroups.length = 0;
    this.amrBodies.length = 0;
    this.amrStripes.length = 0;
    this.humanMarkers.length = 0;
    this.buildAmrs();
  }

  pushFrame(frame: Frame, previous: Frame | null, live: boolean): void {
    this.previous = previous ? decodeState(previous.state) : null;
    this.current = decodeState(frame.state);
    this.interpolate = live;
    this.frameTime = performance.now();
  }

  setActiveEvents(events: EventRecord[], showFaults: boolean): void {
    this.active = events;
    this.showFaults = showFaults;
  }

  setControlled(agents: string[]): void {
    this.controlled = agents;
  }

  setSpeed(speed: number): void {
    this.speed = Math.max(1, speed);
  }

  resize(): void {
    const parent = this.canvas.parentElement;
    const width = parent?.clientWidth ?? 800;
    const height = parent?.clientHeight ?? 500;
    this.renderer.setSize(width, height, false);
    const aspect = width / Math.max(height, 1);
    const viewHeight = Math.max(this.theme.viewHeight, 40 / Math.max(aspect, 0.5));
    const viewWidth = viewHeight * aspect;
    this.camera.left = -viewWidth / 2;
    this.camera.right = viewWidth / 2;
    this.camera.top = viewHeight / 2;
    this.camera.bottom = -viewHeight / 2;
    this.camera.updateProjectionMatrix();
  }

  // -- animation ---------------------------------------------------------
  private readonly loop = (): void => {
    this.raf = requestAnimationFrame(this.loop);
    const alpha =
      this.interpolate && this.previous
        ? Math.min(1, (performance.now() - this.frameTime) / (1000 / this.speed))
        : 1;
    this.apply(alpha);
    this.renderer.render(this.scene, this.camera);
  };

  private apply(alpha: number): void {
    if (!this.current) {
      return;
    }
    const state = this.current;
    const previous = this.previous;
    const lerp = (from: number, to: number) => from + (to - from) * alpha;

    state.amrs.forEach((amr, index) => {
      const [wx, wz] = this.cell(amr.x, amr.y);
      const previousAmr = previous?.amrs[index] ?? amr;
      const [px, pz] = this.cell(previousAmr.x, previousAmr.y);
      this.amrGroups[index].position.set(lerp(px, wx), 0, lerp(pz, wz));
      const marker = this.humanMarkers[index];
      marker.position.set(lerp(px, wx), 0.02, lerp(pz, wz));
      const controlledName = index === 0 ? "amr_0" : "amr_1";
      marker.visible = this.controlled.includes(controlledName);
    });

    const carriageTarget = this.clawOffset(state);
    this.carriage.position.x = lerp(this.carriage.position.x, carriageTarget);
    const lift = state.clawHeld >= 0 ? 0.02 : 0;
    this.carriage.position.y = lerp(this.carriage.position.y, 1.5 - lift);

    this.applyBoxes(state, previous, alpha);
    this.applyDelivered(state);
    this.applyFaults();
  }

  private clawOffset(state: SimState): number {
    const offset = this.layout.cells.claw_base[0] + this.offsetX;
    if (state.clawPhase === 1) return offset - 0.42;
    if (state.clawPhase === 3) return offset + 0.42;
    if (state.clawHeld >= 0) return offset + 0.2;
    return offset;
  }

  private applyBoxes(state: SimState, previous: SimState | null, alpha: number): void {
    const poses = boxesFromState(state, this.layout);
    const previousPoses = new Map(
      previous ? boxesFromState(previous, this.layout).map((pose) => [pose.id, pose]) : [],
    );
    const seen = new Set<number>();
    for (const pose of poses) {
      seen.add(pose.id);
      const mesh = this.boxMesh(pose.id);
      const [wx, wz] = this.cell(pose.x, pose.y);
      const before = previousPoses.get(pose.id);
      if (before) {
        const [bx, bz] = this.cell(before.x, before.y);
        mesh.position.set(wx + (bx - wx) * (1 - alpha), pose.z, wz + (bz - wz) * (1 - alpha));
      } else {
        mesh.position.set(wx, pose.z, wz);
      }
      mesh.material = this.boxMaterial(boxColor(pose.status));
      mesh.visible = true;
    }
    for (const [id, mesh] of this.boxMeshes) {
      if (!seen.has(id)) mesh.visible = false;
    }
  }

  private applyDelivered(state: SimState): void {
    const count = Math.min(state.counters.delivered, DELIVERED_SLOTS);
    this.deliveredMeshes.forEach((mesh, index) => {
      mesh.visible = index < count;
    });
  }

  private applyFaults(): void {
    const faults = new Set(
      this.showFaults ? this.active.map((event) => `${event.type}:${event.target}`) : [],
    );
    const tint = (materials: THREE.MeshLambertMaterial[], color: number | null) => {
      for (const mat of materials) {
        mat.emissive.setHex(color ?? 0x000000);
        mat.emissiveIntensity = color === null ? 0 : 0.5;
      }
    };
    tint(
      this.beltAMaterials,
      faults.has("belt_jam:belt_a")
        ? PALETTE.faultBelt
        : faults.has("belt_slowdown:belt_a")
          ? PALETTE.faultSlow
          : null,
    );
    tint(
      this.beltBMaterials,
      faults.has("belt_jam:belt_b")
        ? PALETTE.faultBelt
        : faults.has("belt_slowdown:belt_b")
          ? PALETTE.faultSlow
          : null,
    );
    tint(
      this.clawMaterials,
      faults.has("claw_grasp_failure:claw") || faults.has("claw_payload_drop:claw")
        ? PALETTE.faultClaw
        : null,
    );
    const amrFault = (index: number) =>
      faults.has(`amr_unavailable:amr_${index}`) ? PALETTE.faultAmr : null;
    tint([this.amrBodies[0], this.amrStripes[0]], amrFault(0));
    tint([this.amrBodies[1], this.amrStripes[1]], amrFault(1));
    tint(this.stagingMaterials, faults.has("claw_payload_drop:claw") ? PALETTE.faultSlow : null);
  }

  private boxMaterial(color: number): THREE.MeshLambertMaterial {
    const cached = this.boxMaterials.get(color);
    if (cached) return cached;
    const created = material(color, { emissive: 0x000000 });
    this.boxMaterials.set(color, created);
    return created;
  }

  private boxMesh(id: number): THREE.Mesh {
    const existing = this.boxMeshes.get(id);
    if (existing) return existing;
    let mesh = this.boxPool.pop();
    if (!mesh) {
      if (this.boxMeshes.size + this.boxPool.length >= MAX_BOXES) {
        const first = this.boxMeshes.keys().next().value as number;
        mesh = this.boxMeshes.get(first)!;
        this.boxMeshes.delete(first);
      } else {
        mesh = new THREE.Mesh(BOX_GEO, material(0xffffff));
        this.dynamicGroup.add(mesh);
      }
    }
    this.boxMeshes.set(id, mesh);
    return mesh;
  }

  // -- site dressing -----------------------------------------------------
  private buildEnvironment(): void {
    const [plateW, plateH] = this.theme.plate;
    const hx = plateW / 2;
    const hz = plateH / 2;
    switch (this.theme.environment) {
      case "yard":
        this.addFence(0, hz + 1.9, plateW + 2);
        this.addTrailer(-hx + 2.6, hz + 2.9, 0xa9a396);
        this.addTrailer(-hx + 6.8, hz + 2.9, 0x9aa5ad);
        this.addLamp(-hx - 1.2, -hz + 1.4);
        this.addLamp(hx + 1.6, -hz - 1.2);
        this.addRack(hx + 1.3, -hz + 3.4);
        this.addContainer(-hx - 1.4, -hz + 3.0, 1);
        this.addContainer(-hx - 1.4, -hz + 4.5, 0);
        break;
      case "harbour":
        this.staticGroup.add(block([plateW + 20, 0.12, 9], 0xb9d2de, [0, -0.52, -hz - 8.6]));
        this.addContainerStack(hx + 2.4, -hz + 2.6, 3);
        this.addContainerStack(hx + 2.4, -hz - 2.4, 2);
        this.addCrane(hx + 5.8, -hz + 0.8);
        for (let i = 0; i < 8; i += 1) this.addBollard(-hx + 1.2 + i * 2.2, -hz - 1.0);
        break;
      case "workshop":
        this.addCatwalk(-hx - 1.15, 0, plateH - 2.4);
        this.addRack(hx + 1.4, -hz + 2.2);
        this.addRack(hx + 1.4, hz - 2.6);
        this.addCabinet(-hx + 3.2, -hz - 1.1);
        this.addCabinet(-hx + 6.4, -hz - 1.1);
        break;
      case "docks":
        this.addDockWall(0, -hz - 1.5, plateW + 4);
        this.addTrailer(-5.2, -hz - 3.6, 0x9aa5ad);
        this.addTrailer(0, -hz - 3.6, 0xa9a396);
        this.addTrailer(5.2, -hz - 3.6, 0x8f9aa2);
        this.addContainer(-hx - 1.5, hz - 3.2, 2);
        this.addContainer(-hx - 1.5, hz - 4.8, 0);
        break;
      case "rail":
        this.addTrack(0, hz + 2.1, plateW + 8);
        this.addWagon(-4.6, hz + 2.1);
        this.addWagon(0.8, hz + 2.1);
        this.addSilo(hx - 2.4, -hz + 2.4, 0xb4b0a4);
        this.addSilo(hx - 0.4, -hz + 3.6, 0xc0bbae);
        this.addLamp(-hx - 1.5, hz - 2.2);
        this.addLamp(hx + 1.5, hz - 2.2);
        break;
      case "depot":
        this.addTank(-hx - 1.6, -hz + 2.2, 0.95, 1.7);
        this.addTank(-hx - 1.6, -hz + 4.6, 0.95, 1.7);
        this.addOffice(hx - 3.4, -hz - 1.6);
        this.addVan(-hx + 3.4, hz + 1.8);
        this.addTireStack(hx - 1.4, hz + 1.6);
        this.addLamp(-hx - 1.4, hz - 1.6);
        break;
    }
  }

  private addFence(x: number, z: number, length: number): void {
    const post = material(PALETTE.steel);
    const rail = material(0xa8a196);
    for (let i = 0; i <= length; i += 1.6) {
      const mesh = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.85, 0.08), post);
      mesh.position.set(x - length / 2 + i, 0.42, z);
      this.staticGroup.add(mesh);
    }
    for (const y of [0.34, 0.7]) {
      const bar = new THREE.Mesh(new THREE.BoxGeometry(length, 0.05, 0.05), rail);
      bar.position.set(x, y, z);
      this.staticGroup.add(bar);
    }
  }

  private addTrailer(x: number, z: number, color: number): void {
    const group = new THREE.Group();
    group.add(block([1.3, 0.16, 3.4], 0x5c5a55, [0, 0.55, 0]));
    group.add(block([1.5, 1.35, 2.9], color, [0, 1.3, 0.15]));
    group.add(block([1.4, 0.95, 0.9], 0xd8d4c8, [0, 0.95, -1.65]));
    group.add(block([1.1, 0.3, 0.06], 0x4f6570, [0, 1.15, -2.12]));
    for (const dz of [-1.6, 0.4, 1.0]) {
      for (const dx of [-0.62, 0.62]) {
        const wheel = new THREE.Mesh(
          new THREE.CylinderGeometry(0.24, 0.24, 0.14, 12),
          material(0x3f3b35),
        );
        wheel.rotation.z = Math.PI / 2;
        wheel.position.set(dx, 0.26, dz);
        group.add(wheel);
      }
    }
    group.position.set(x, 0, z);
    this.staticGroup.add(group);
  }

  private addContainer(x: number, z: number, index: number, level = 0): void {
    const colors = [0x6d7f88, 0x966f5e, 0x6f8468, 0x8b8f96];
    const color = colors[index % colors.length];
    const y = 0.3 + level * 0.6;
    const box = block([1.2, 0.56, 1.2], color, [x, y, z]);
    this.staticGroup.add(box);
    this.staticGroup.add(block([1.24, 0.06, 1.24], 0xd9d3c6, [x, y + 0.3, z]));
  }

  private addContainerStack(x: number, z: number, levels: number): void {
    for (let level = 0; level < levels; level += 1) {
      this.addContainer(x, z, level, level);
    }
  }

  private addBollard(x: number, z: number): void {
    const post = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.14, 0.55, 12), material(0x5d6368));
    post.position.set(x, 0.28, z);
    this.staticGroup.add(post);
    this.staticGroup.add(block([0.3, 0.06, 0.3], 0xd6cfc0, [x, 0.58, z]));
  }

  private addCrane(x: number, z: number): void {
    this.staticGroup.add(block([0.55, 6.2, 0.55], 0xc39a3f, [x, 3.1, z]));
    this.staticGroup.add(block([4.2, 0.3, 0.4], 0xc39a3f, [x - 1.8, 6.0, z]));
    this.staticGroup.add(block([1.4, 0.5, 0.6], 0x7d7a72, [x + 1.3, 5.9, z]));
    this.staticGroup.add(block([0.05, 2.4, 0.05], 0x4d4a45, [x - 3.4, 4.7, z]));
    this.staticGroup.add(block([0.4, 0.3, 0.4], 0x7d7a72, [x - 3.4, 3.4, z]));
  }

  private addCatwalk(x: number, z: number, depth: number): void {
    const deck = material(PALETTE.concrete);
    this.staticGroup.add(block([1.9, 0.16, depth], 0xaaa69c, [x, 2.2, z]));
    for (let dz = -depth / 2 + 0.4; dz <= depth / 2; dz += 2.4) {
      const post = new THREE.Mesh(new THREE.BoxGeometry(0.12, 2.2, 0.12), deck);
      post.position.set(x - 0.8, 1.1, z + dz);
      this.staticGroup.add(post);
    }
    for (let dz = -depth / 2; dz <= depth / 2; dz += 1.2) {
      const rail = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.9, 0.06), material(0x9c978d));
      rail.position.set(x - 0.86, 2.7, z + dz);
      this.staticGroup.add(rail);
    }
    this.staticGroup.add(block([0.06, 0.06, depth], 0x9c978d, [x - 0.86, 3.14, z]));
    for (let step = 0; step < 5; step += 1) {
      this.staticGroup.add(block([1.1, 0.18, 0.36], 0xa8a49a, [x - 2.2 + step * 0.28, 0.4 + step * 0.4, z + depth / 2 - 0.2]));
    }
  }

  private addCabinet(x: number, z: number): void {
    this.staticGroup.add(block([0.9, 1.25, 0.55], 0x8d9299, [x, 0.63, z]));
    this.staticGroup.add(block([0.96, 0.06, 0.6], 0xd8d3c6, [x, 1.3, z]));
    for (const dx of [-0.2, 0.2]) {
      this.staticGroup.add(block([0.04, 0.14, 0.03], 0x4f565c, [x + dx, 0.72, z + 0.29]));
    }
  }

  private addDockWall(x: number, z: number, length: number): void {
    this.staticGroup.add(block([length, 3.9, 0.45], 0xd7d2c6, [x, 1.95, z]));
    this.staticGroup.add(block([length + 0.6, 0.2, 2.4], 0xb9b3a5, [x, 3.95, z + 1.0]));
    for (const dx of [-5.2, 0, 5.2]) {
      this.staticGroup.add(block([2.5, 2.9, 0.1], 0x6d7378, [x + dx, 1.55, z + 0.25]));
      this.staticGroup.add(block([2.7, 0.16, 0.16], 0xc7a23f, [x + dx, 3.05, z + 0.28]));
      this.staticGroup.add(block([0.4, 0.3, 0.2], 0x3f4448, [x + dx, 0.9, z + 0.3]));
    }
  }

  private addTrack(x: number, z: number, length: number): void {
    for (let i = -length / 2; i <= length / 2; i += 1.1) {
      this.staticGroup.add(block([0.3, 0.1, 2.6], 0x8a8378, [x + i, 0.05, z]));
    }
    for (const dz of [-0.55, 0.55]) {
      this.staticGroup.add(block([length, 0.12, 0.1], 0x7d7a75, [x, 0.14, z + dz]));
    }
  }

  private addWagon(x: number, z: number): void {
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
    this.staticGroup.add(group);
  }

  private addSilo(x: number, z: number, color: number): void {
    const body = new THREE.Mesh(new THREE.CylinderGeometry(0.8, 0.8, 2.4, 18), material(color));
    body.position.set(x, 1.5, z);
    this.staticGroup.add(body);
    const cone = new THREE.Mesh(new THREE.ConeGeometry(0.82, 0.7, 18), material(0xa8a296));
    cone.position.set(x, 3.05, z);
    this.staticGroup.add(cone);
    this.staticGroup.add(block([0.12, 0.6, 0.12], 0x7d7a72, [x, 0.3, z + 0.55]));
    this.staticGroup.add(block([0.12, 0.6, 0.12], 0x7d7a72, [x, 0.3, z - 0.55]));
  }

  private addTank(x: number, z: number, radius: number, height: number): void {
    const body = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius, height, 20), material(0xc9c4b6));
    body.position.set(x, height / 2 + 0.15, z);
    this.staticGroup.add(body);
    const cap = new THREE.Mesh(new THREE.CylinderGeometry(radius * 0.7, radius, 0.3, 20), material(0xb3ae9f));
    cap.position.set(x, height + 0.3, z);
    this.staticGroup.add(cap);
    for (const dz of [-radius - 0.3, radius + 0.3]) {
      this.staticGroup.add(block([radius * 2 + 0.9, 0.5, 0.12], 0x9c968a, [x, 0.25, z + dz]));
    }
  }

  private addOffice(x: number, z: number): void {
    this.staticGroup.add(block([4.4, 2.4, 3.0], 0xd8d3c6, [x, 1.2, z]));
    this.staticGroup.add(block([4.7, 0.2, 3.3], 0x9c968a, [x, 2.5, z]));
    for (const dx of [-1.3, 0, 1.3]) {
      this.staticGroup.add(block([0.8, 0.7, 0.06], 0x6f8491, [x + dx, 1.55, z + 1.51]));
    }
    this.staticGroup.add(block([0.8, 1.7, 0.08], 0x6f665c, [x + 1.7, 0.85, z + 1.51]));
  }

  private addVan(x: number, z: number): void {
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
    this.staticGroup.add(group);
  }

  private addTireStack(x: number, z: number): void {
    for (let level = 0; level < 3; level += 1) {
      const tire = new THREE.Mesh(new THREE.TorusGeometry(0.28, 0.1, 8, 16), material(0x3d3a36));
      tire.rotation.x = Math.PI / 2;
      tire.position.set(x, 0.14 + level * 0.22, z);
      this.staticGroup.add(tire);
    }
  }

  private addRack(x: number, z: number): void {
    const post = material(0x7f8790);
    for (const dz of [-0.9, 0.9]) {
      for (const dx of [-0.45, 0.45]) {
        const beam = new THREE.Mesh(new THREE.BoxGeometry(0.08, 2.2, 0.08), post);
        beam.position.set(x + dx, 1.1, z + dz);
        this.staticGroup.add(beam);
      }
    }
    for (const y of [0.8, 1.5, 2.2]) {
      this.staticGroup.add(block([1.0, 0.07, 2.0], 0xc9a24a, [x, y, z]));
      for (let i = 0; i < 3; i += 1) {
        this.staticGroup.add(block([0.7, 0.4, 0.5], i % 2 === 0 ? 0xa98d76 : 0x8a9aa2, [x, y + 0.24, z - 0.62 + i * 0.62]));
      }
    }
  }

  private addLamp(x: number, z: number): void {
    const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.09, 3.0, 10), material(0x6d7276));
    pole.position.set(x, 1.5, z);
    this.staticGroup.add(pole);
    this.staticGroup.add(block([0.7, 0.08, 0.1], 0x6d7276, [x + 0.3, 3.0, z]));
    const head = new THREE.Mesh(new THREE.BoxGeometry(0.36, 0.14, 0.24), material(0xfff3c9, { emissive: 0xffe9a8, emissiveIntensity: 0.6 }));
    head.position.set(x + 0.6, 2.97, z);
    this.staticGroup.add(head);
  }
}
