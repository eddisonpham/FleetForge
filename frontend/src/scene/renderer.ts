import * as THREE from "three";

import { boxesFromState, deliveredStack } from "../model/layout";
import { decodeState } from "../model/state";
import type { EventRecord, Frame, Layout, SimState } from "../model/types";
import { PALETTE, boxColor, getTheme, type PropKind, type SceneTheme } from "./palette";

const BOX_SIZE = 0.34;
const MAX_BOXES = 90;
const DELIVERED_SLOTS = 12;
const PLATE_PAD = 2.4;

const STUD_GEO = new THREE.CylinderGeometry(0.1, 0.1, 0.08, 10);
const WHEEL_GEO = new THREE.CylinderGeometry(0.12, 0.12, 0.1, 12);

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

    this.camera = new THREE.OrthographicCamera(-12, 12, 8, -8, 0.1, 220);
    this.camera.position.set(23, 22, 23);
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
    new ResizeObserver(() => this.resize()).observe(canvas.parentElement ?? canvas);
    requestAnimationFrame(this.loop);
  }

  // -- construction ------------------------------------------------------
  private buildWorld(): void {
    this.staticGroup.clear();
    this.beltAMaterials = [];
    this.beltBMaterials = [];
    this.clawMaterials = [];
    this.stagingMaterials = [];
    this.buildPlate();
    this.buildStations();
    this.buildClaw();
    this.buildProps();
  }

  private buildPlate(): void {
    const { width, height } = this.layout.grid;
    const plateW = width + PLATE_PAD;
    const plateH = height + PLATE_PAD;
    const theme = this.theme;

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
  }

  private cell(x: number, y: number): [number, number] {
    return [x + this.offsetX, y + this.offsetZ];
  }

  private buildStations(): void {
    const cells = this.layout.cells;
    const theme = this.theme;

    const addBelt = (x: number, y: number, store: THREE.MeshLambertMaterial[]) => {
      const [wx, wz] = this.cell(x, y);
      const slabMat = material(theme.belt);
      const slab = new THREE.Mesh(new THREE.BoxGeometry(0.94, 0.2, 0.94), slabMat);
      slab.position.set(wx, 0.1, wz);
      this.staticGroup.add(slab);
      store.push(slabMat);

      const inlay = new THREE.Mesh(new THREE.BoxGeometry(0.66, 0.05, 0.2), material(theme.beltInlay));
      inlay.position.set(wx, 0.21, wz);
      this.staticGroup.add(inlay);

      for (const dz of [-0.42, 0.42]) {
        const rail = new THREE.Mesh(new THREE.BoxGeometry(0.96, 0.06, 0.1), material(theme.rail));
        rail.position.set(wx, 0.16, wz + dz);
        this.staticGroup.add(rail);
      }
    };
    for (const [x, y] of cells.belt_a) addBelt(x, y, this.beltAMaterials);
    for (const [x, y] of cells.belt_b) addBelt(x, y, this.beltBMaterials);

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

    const shelfWall = (x: number, y: number, size: [number, number, number]) => {
      const [wx, wz] = this.cell(x, y);
      this.staticGroup.add(block(size, theme.shelf, [wx, 0.86, wz]));
      this.staticGroup.add(block([size[0] + 0.06, 0.1, size[2] + 0.06], theme.rim, [wx, 1.44, wz]));
    };
    shelfWall(cells.shelf[0][0], cells.shelf[0][1], [0.14, 1.24, 5.3]);
    shelfWall(cells.shelf[cells.shelf.length - 1][0] + 1, cells.shelf[0][1], [0.14, 1.24, 5.3]);
  }

  private buildClaw(): void {
    const theme = this.theme;
    const [cx, cz] = this.cell(this.layout.cells.claw_base[0], this.layout.cells.claw_base[1]);
    const postMat = material(theme.belt);
    this.clawMaterials.push(postMat);
    for (const dx of [-0.42, 0.42]) {
      const post = new THREE.Mesh(new THREE.BoxGeometry(0.14, 1.7, 0.14), postMat);
      post.position.set(cx + dx, 0.95, cz);
      this.staticGroup.add(post);
    }
    const beamMat = material(PALETTE.clawArm);
    this.clawMaterials.push(beamMat);
    const beam = new THREE.Mesh(new THREE.BoxGeometry(1.2, 0.16, 0.22), beamMat);
    beam.position.set(cx, 1.78, cz);
    this.staticGroup.add(beam);
    this.staticGroup.add(stud(cx - 0.32, 1.89, cz, theme.rim));
    this.staticGroup.add(stud(cx + 0.32, 1.89, cz, theme.rim));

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
    const { width, height } = this.layout.grid;
    const sx = width / 2 + 0.82;
    const sz = height / 2 + 0.82;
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
      group.add(block([size, size, size], color, [0, size / 2, 0]));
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
    for (let index = 0; index < 2; index += 1) {
      const group = new THREE.Group();
      const bodyMat = material(0xfffdf8);
      const stripeMat = material(this.theme.amr[index]);
      this.amrBodies.push(bodyMat);
      this.amrStripes.push(stripeMat);

      const body = new THREE.Mesh(new THREE.BoxGeometry(0.72, 0.24, 0.72), bodyMat);
      body.position.y = 0.26;
      group.add(body);

      const deck = new THREE.Mesh(new THREE.BoxGeometry(0.58, 0.07, 0.58), stripeMat);
      deck.position.y = 0.41;
      group.add(deck);

      for (const [dx, dz] of [
        [-0.27, -0.27],
        [0.27, -0.27],
        [-0.27, 0.27],
        [0.27, 0.27],
      ]) {
        const wheel = new THREE.Mesh(WHEEL_GEO, material(0x4a3f33));
        wheel.rotation.z = Math.PI / 2;
        wheel.position.set(dx, 0.14, dz);
        group.add(wheel);
      }

      for (const dx of [-0.14, 0.14]) {
        const eye = new THREE.Mesh(new THREE.BoxGeometry(0.09, 0.09, 0.05), material(0x37302a));
        eye.position.set(dx, 0.31, 0.37);
        group.add(eye);
      }

      const beacon = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.1, 0.1), material(PALETTE.clawArm));
      beacon.position.set(0.24, 0.49, -0.24);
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
    const anchor = deliveredStack({
      counters: { delivered: DELIVERED_SLOTS },
    } as unknown as SimState);
    for (let index = 0; index < DELIVERED_SLOTS; index += 1) {
      const pose = anchor[index] ?? { x: cells.shelf[0][0], y: cells.shelf[0][1], z: 0.6 };
      const [wx, wz] = this.cell(pose.x, pose.y);
      const mesh = new THREE.Mesh(new THREE.BoxGeometry(0.3, 0.3, 0.3), material(PALETTE.boxDelivered));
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
    this.buildWorld();
    this.amrStripes[0]?.color.setHex(theme.amr[0]);
    this.amrStripes[1]?.color.setHex(theme.amr[1]);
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
    const viewHeight = Math.max(14.6, 29 / Math.max(aspect, 0.5));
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
        mesh = new THREE.Mesh(new THREE.BoxGeometry(BOX_SIZE, BOX_SIZE, BOX_SIZE), material(0xffffff));
        this.dynamicGroup.add(mesh);
      }
    }
    this.boxMeshes.set(id, mesh);
    return mesh;
  }
}
