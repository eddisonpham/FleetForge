import * as THREE from "three";

import { boxesFromState, deliveredStack } from "../model/layout";
import { decodeState } from "../model/state";
import type { EventRecord, Frame, Layout, SimState } from "../model/types";
import { PALETTE, boxColor } from "./palette";

const BOX_SIZE = 0.34;
const MAX_BOXES = 90;
const DELIVERED_SLOTS = 12;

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

export class FactoryScene {
  private readonly canvas: HTMLCanvasElement;
  private readonly layout: Layout;
  private readonly renderer: THREE.WebGLRenderer;
  private readonly camera: THREE.OrthographicCamera;
  private readonly scene = new THREE.Scene();
  private readonly world = new THREE.Group();
  private readonly offsetX: number;
  private readonly offsetZ: number;

  private readonly beltAMaterials: THREE.MeshLambertMaterial[] = [];
  private readonly beltBMaterials: THREE.MeshLambertMaterial[] = [];
  private readonly clawMaterials: THREE.MeshLambertMaterial[] = [];
  private readonly carriage = new THREE.Group();
  private readonly amrGroups: THREE.Group[] = [];
  private readonly amrBodies: THREE.MeshLambertMaterial[] = [];
  private readonly amrStripes: THREE.MeshLambertMaterial[] = [];
  private readonly humanMarkers: THREE.Mesh[] = [];
  private readonly stagingMaterials: THREE.MeshLambertMaterial[] = [];
  private readonly boxMeshes = new Map<number, THREE.Mesh>();
  private readonly boxPool: THREE.Mesh[] = [];
  private readonly boxMaterials: Map<number, THREE.MeshLambertMaterial> = new Map();
  private readonly deliveredMeshes: THREE.Mesh[] = [];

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
    this.renderer.setClearColor(PALETTE.background, 1);

    this.camera = new THREE.OrthographicCamera(-12, 12, 8, -8, 0.1, 200);
    this.camera.position.set(24, 21, 24);
    this.camera.lookAt(0, 0.6, 0);

    this.scene.add(this.world);
    this.scene.add(new THREE.HemisphereLight(0xa9c2d8, 0x0a0f14, 1.05));
    const key = new THREE.DirectionalLight(0xffe6c8, 1.25);
    key.position.set(12, 22, 8);
    this.scene.add(key);
    const fill = new THREE.DirectionalLight(0x4a6c8a, 0.5);
    fill.position.set(-14, 10, -12);
    this.scene.add(fill);

    this.buildFloor();
    this.buildStations();
    this.buildClaw();
    this.buildAmrs();
    this.buildDelivered();
    this.resize();
    new ResizeObserver(() => this.resize()).observe(canvas.parentElement ?? canvas);
    requestAnimationFrame(this.loop);
  }

  // -- construction ------------------------------------------------------
  private buildFloor(): void {
    const { width, height } = this.layout.grid;
    const base = block([width, 0.3, height], PALETTE.floorA, [0, -0.15, 0]);
    this.world.add(base);

    const points: number[] = [];
    for (let x = 0; x <= width; x += 1) {
      const px = x - width / 2;
      points.push(px, 0.01, -height / 2, px, 0.01, height / 2);
    }
    for (let y = 0; y <= height; y += 1) {
      const pz = y - height / 2;
      points.push(-width / 2, 0.01, pz, width / 2, 0.01, pz);
    }
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.Float32BufferAttribute(points, 3));
    const grid = new THREE.LineSegments(
      geometry,
      new THREE.LineBasicMaterial({ color: PALETTE.grid, transparent: true, opacity: 0.7 }),
    );
    this.world.add(grid);

    const wallColor = PALETTE.wall;
    const walls: [number, number, number, number, number, number][] = [
      [width, 0.45, 0.25, 0, 0.12, -height / 2 - 0.12],
      [width, 0.45, 0.25, 0, 0.12, height / 2 + 0.12],
      [0.25, 0.45, height, -width / 2 - 0.12, 0.12, 0],
      [0.25, 0.45, height, width / 2 + 0.12, 0.12, 0],
    ];
    for (const [sx, sy, sz, px, py, pz] of walls) {
      this.world.add(block([sx, sy, sz], wallColor, [px, py, pz]));
    }
  }

  private cell(x: number, y: number): [number, number] {
    return [x + this.offsetX, y + this.offsetZ];
  }

  private buildStations(): void {
    const cells = this.layout.cells;
    const addBelt = (x: number, y: number, store: THREE.MeshLambertMaterial[]) => {
      const [wx, wz] = this.cell(x, y);
      const mat = material(PALETTE.belt);
      const slab = new THREE.Mesh(new THREE.BoxGeometry(0.94, 0.16, 0.94), mat);
      slab.position.set(wx, 0.14, wz);
      this.world.add(slab);
      store.push(mat);
      const slot = new THREE.Mesh(
        new THREE.BoxGeometry(0.78, 0.03, 0.1),
        material(PALETTE.beltSlot),
      );
      slot.position.set(wx, 0.235, wz);
      this.world.add(slot);
      for (const dz of [-0.45, 0.45]) {
        const rail = new THREE.Mesh(
          new THREE.BoxGeometry(0.94, 0.06, 0.06),
          material(PALETTE.beltTrim),
        );
        rail.position.set(wx, 0.24, wz + dz);
        this.world.add(rail);
      }
    };
    for (const [x, y] of cells.belt_a) addBelt(x, y, this.beltAMaterials);
    for (const [x, y] of cells.belt_b) addBelt(x, y, this.beltBMaterials);

    const pad = (
      x: number,
      y: number,
      color: number,
      height = 0.22,
      store?: THREE.MeshLambertMaterial[],
    ) => {
      const [wx, wz] = this.cell(x, y);
      const mat = material(color);
      const mesh = new THREE.Mesh(new THREE.BoxGeometry(0.94, height, 0.94), mat);
      mesh.position.set(wx, height / 2, wz);
      this.world.add(mesh);
      store?.push(mat);
      return mesh;
    };

    pad(cells.infeed_buffer[0], cells.infeed_buffer[1], PALETTE.infeed);
    pad(cells.infeed_pick[0], cells.infeed_pick[1], PALETTE.infeed, 0.14);
    pad(cells.belt_load[0], cells.belt_load[1], PALETTE.belt, 0.16);
    pad(cells.claw_base[0], cells.claw_base[1], 0x22303c, 0.2);
    pad(cells.staging[0], cells.staging[1], PALETTE.staging, 0.2, this.stagingMaterials);
    pad(cells.shelf_drop[0], cells.shelf_drop[1], 0x283543, 0.16);

    for (const [x, y] of cells.shelf) pad(x, y, 0x22303c, 0.42);

    for (const [x, y] of cells.obstacles) {
      const [wx, wz] = this.cell(x, y);
      this.world.add(block([0.86, 0.62, 0.86], PALETTE.obstacle, [wx, 0.31, wz]));
      this.world.add(block([0.92, 0.08, 0.92], 0x5c6a78, [wx, 0.65, wz]));
    }

    const shelfWall = (x: number, y: number, size: [number, number, number]) => {
      const [wx, wz] = this.cell(x, y);
      this.world.add(block(size, 0x33404f, [wx, 0.9, wz]));
    };
    shelfWall(cells.shelf[0][0], cells.shelf[0][1], [0.12, 1.2, 5.3]);
    shelfWall(cells.shelf[cells.shelf.length - 1][0] + 1, cells.shelf[0][1], [0.12, 1.2, 5.3]);
  }

  private buildClaw(): void {
    const [cx, cz] = this.cell(this.layout.cells.claw_base[0], this.layout.cells.claw_base[1]);
    const postMat = material(PALETTE.claw);
    this.clawMaterials.push(postMat);
    for (const dx of [-0.42, 0.42]) {
      const post = new THREE.Mesh(new THREE.BoxGeometry(0.12, 1.7, 0.12), postMat);
      post.position.set(cx + dx, 0.95, cz);
      this.world.add(post);
    }
    const beamMat = material(PALETTE.clawArm);
    this.clawMaterials.push(beamMat);
    const beam = new THREE.Mesh(new THREE.BoxGeometry(1.1, 0.14, 0.18), beamMat);
    beam.position.set(cx, 1.8, cz);
    this.world.add(beam);

    const carriageBody = new THREE.Mesh(
      new THREE.BoxGeometry(0.26, 0.26, 0.26),
      material(PALETTE.clawArm),
    );
    this.carriage.add(carriageBody);
    for (const dx of [-0.09, 0.09]) {
      const prong = new THREE.Mesh(
        new THREE.BoxGeometry(0.05, 0.28, 0.05),
        material(PALETTE.claw),
      );
      prong.position.set(dx, -0.26, 0);
      this.carriage.add(prong);
    }
    this.carriage.position.set(cx, 1.5, cz);
    this.world.add(this.carriage);
  }

  private buildAmrs(): void {
    for (let index = 0; index < 2; index += 1) {
      const group = new THREE.Group();
      const bodyMat = material(PALETTE.amrBody);
      const stripeMat = material(index === 0 ? PALETTE.amr0 : PALETTE.amr1);
      this.amrBodies.push(bodyMat);
      this.amrStripes.push(stripeMat);
      const body = new THREE.Mesh(new THREE.BoxGeometry(0.7, 0.22, 0.7), bodyMat);
      body.position.y = 0.18;
      group.add(body);
      const deck = new THREE.Mesh(new THREE.BoxGeometry(0.6, 0.08, 0.6), material(0x101820));
      deck.position.y = 0.33;
      group.add(deck);
      const stripe = new THREE.Mesh(new THREE.BoxGeometry(0.72, 0.07, 0.12), stripeMat);
      stripe.position.set(0, 0.24, 0.26);
      group.add(stripe);
      const mast = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.26, 0.06), material(PALETTE.clawArm));
      mast.position.set(0.24, 0.47, -0.24);
      group.add(mast);
      const beacon = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.08, 0.08), material(PALETTE.cyan));
      beacon.position.set(0.24, 0.62, -0.24);
      group.add(beacon);
      group.add(
        new THREE.LineSegments(
          new THREE.EdgesGeometry(new THREE.BoxGeometry(0.7, 0.22, 0.7)),
          new THREE.LineBasicMaterial({ color: 0x05080b }),
        ),
      ).position.y = 0.18;
      this.world.add(group);
      this.amrGroups.push(group);

      const marker = new THREE.Mesh(
        new THREE.BoxGeometry(0.9, 0.02, 0.9),
        new THREE.MeshBasicMaterial({ color: PALETTE.marker, transparent: true, opacity: 0.35 }),
      );
      marker.visible = false;
      this.world.add(marker);
      this.humanMarkers.push(marker);
    }
  }

  private buildDelivered(): void {
    const cells = this.layout.cells;
    const anchor = deliveredStack({
      counters: { delivered: DELIVERED_SLOTS },
    } as unknown as SimState);
    for (let index = 0; index < DELIVERED_SLOTS; index += 1) {
      const pose = anchor[index] ?? { x: cells.shelf[0][0], y: cells.shelf[0][1], z: 0.4 };
      const [wx, wz] = this.cell(pose.x, pose.y);
      const mesh = new THREE.Mesh(
        new THREE.BoxGeometry(0.3, 0.3, 0.3),
        material(PALETTE.boxDelivered),
      );
      mesh.position.set(wx, 0.55, wz);
      mesh.visible = false;
      this.world.add(mesh);
      this.deliveredMeshes.push(mesh);
    }
  }

  // -- data --------------------------------------------------------------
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
    const viewHeight = 12.6;
    const viewWidth = viewHeight * aspect;
    this.camera.left = -viewWidth / 2;
    this.camera.right = viewWidth / 2;
    this.camera.top = viewHeight / 2;
    this.camera.bottom = -viewHeight / 2;
    this.camera.updateProjectionMatrix();
  }

  // -- animation ---------------------------------------------------------
  private readonly loop = (): void => {
    requestAnimationFrame(this.loop);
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
      marker.position.set(lerp(px, wx), 0.72, lerp(pz, wz));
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
    const poses = boxesFromState(state);
    const previousPoses = new Map(previous ? boxesFromState(previous).map((pose) => [pose.id, pose]) : []);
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
        mat.emissiveIntensity = color === null ? 0 : 0.55;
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
    tint(
      this.stagingMaterials,
      faults.has("claw_payload_drop:claw") ? PALETTE.faultSlow : null,
    );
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
        mesh = new THREE.Mesh(new THREE.BoxGeometry(BOX_SIZE, BOX_SIZE, BOX_SIZE), material(0xffffff));
        this.world.add(mesh);
      }
    }
    this.boxMeshes.set(id, mesh);
    return mesh;
  }
}
