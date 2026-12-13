import * as THREE from "three";

import { beltPaths, beltTargetName, boxesFromState, deliveredStack } from "../model/layout";
import { decodeState } from "../model/state";
import type { EventRecord, Frame, Layout, SimState } from "../model/types";
import { buildAmr, buildDelivered, buildMarker } from "./agents";
import { buildBeltRun, buildPlate, type FloorContext } from "./floor";
import { PALETTE, getTheme, materialColor, type SceneTheme } from "./palette";
import { BOX_GEO, material } from "./pieces";
import { buildEnvironment } from "./site";
import { buildClaw, buildDecorations, buildStations, buildVan, type VanParts } from "./stations";

const MAX_BOXES = 90;
const DELIVERED_SLOTS = 12;

/**
 * The Three.js scene: it owns the canvas, the camera, the render loop and the animated meshes.
 * Static geometry lives in the scene modules (floor, stations, site, agents); this class only
 * wires them together and pushes decoded state onto them.
 */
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

  private beltMaterials: THREE.MeshLambertMaterial[][] = [];
  private claws: {
    carriage: THREE.Group;
    materials: THREE.MeshLambertMaterial[];
    base: [number, number];
  }[] = [];
  private stagingMaterials: THREE.MeshLambertMaterial[] = [];
  private machineMaterials: THREE.MeshLambertMaterial[] = [];
  private readonly amrGroups: THREE.Group[] = [];
  private readonly amrBodies: THREE.MeshLambertMaterial[] = [];
  private readonly amrStripes: THREE.MeshLambertMaterial[] = [];
  private readonly humanMarkers: THREE.Mesh[] = [];
  private readonly boxMeshes = new Map<number, THREE.Mesh>();
  private readonly boxPool: THREE.Mesh[] = [];
  private readonly boxMaterials: Map<number, THREE.MeshLambertMaterial> = new Map();
  private readonly deliveredMeshes: THREE.Mesh[] = [];
  private van: VanParts | null = null;
  private readonly observer: ResizeObserver;
  private raf = 0;

  private current: SimState | null = null;
  private previous: SimState | null = null;
  private active: EventRecord[] = [];
  private controlled: string[] = [];
  private showFaults = true;
  private boxMaterialsById = new Map<number, number>();
  private productMix: Record<string, number> = {};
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
  private get floorContext(): FloorContext {
    return {
      group: this.staticGroup,
      theme: this.theme,
      offsetX: this.offsetX,
      offsetZ: this.offsetZ,
      cell: (x: number, y: number) => this.cell(x, y),
    };
  }

  private buildWorld(): void {
    this.staticGroup.clear();
    this.world.rotation.y = (this.theme.rotation * Math.PI) / 180;
    this.beltMaterials = beltPaths(this.layout).map(() => []);
    const ctx = this.floorContext;
    buildPlate(ctx);
    buildEnvironment(ctx);
    const stations = buildStations(ctx, this.layout);
    this.stagingMaterials = stations.stagingMaterials;
    this.machineMaterials = stations.machineMaterials;
    const bases =
      this.layout.claws?.map((claw) => claw.base) ??
      this.layout.cells.claw_bases ??
      [this.layout.cells.claw_base];
    this.claws = bases.map((base) => {
      const claw = buildClaw(ctx, base);
      this.staticGroup.add(claw.carriage);
      return { carriage: claw.carriage, materials: claw.materials, base };
    });
    beltPaths(this.layout).forEach((path, index) => buildBeltRun(ctx, path, this.beltMaterials[index]));
    buildDecorations(ctx);
    if (this.van) this.dynamicGroup.remove(this.van.group);
    this.van = buildVan(ctx, this.layout);
    this.dynamicGroup.add(this.van.group);
  }

  private cell(x: number, y: number): [number, number] {
    return [x + this.offsetX, y + this.offsetZ];
  }

  private buildAmrs(): void {
    const count = this.layout.amr_starts?.length ?? 2;
    for (let index = 0; index < count; index += 1) {
      const visual = buildAmr(this.theme, index);
      this.amrBodies.push(visual.body);
      this.amrStripes.push(visual.stripe);
      this.dynamicGroup.add(visual.group);
      this.amrGroups.push(visual.group);
      const marker = buildMarker();
      this.dynamicGroup.add(marker);
      this.humanMarkers.push(marker);
    }
  }

  private buildDelivered(): void {
    const meshes = buildDelivered((x, y) => this.cell(x, y));
    for (const mesh of meshes) {
      this.dynamicGroup.add(mesh);
      this.deliveredMeshes.push(mesh);
    }
  }

  // -- data --------------------------------------------------------------
  /** Box id to material, so every box draws in its own colour (live frame or replay). */
  setBoxMaterials(materials: Map<number, number>): void {
    this.boxMaterialsById = materials;
  }

  /** Products made so far per recipe, which colours the shelf stack. */
  setProductMix(mix: Record<string, number> | undefined): void {
    this.productMix = mix ?? {};
  }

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
      this.amrGroups[index]?.position.set(lerp(px, wx), 0, lerp(pz, wz));
      const marker = this.humanMarkers[index];
      if (!marker) return;
      marker.position.set(lerp(px, wx), 0.02, lerp(pz, wz));
      marker.visible = this.controlled.includes(`amr_${index}`);
    });

    this.claws.forEach((claw, index) => {
      const clawState = state.claws[index];
      if (!clawState) return;
      claw.carriage.position.x = lerp(claw.carriage.position.x, this.clawOffset(clawState.phase, clawState.held, claw.base));
      const lift = clawState.held >= 0 ? 0.02 : 0;
      claw.carriage.position.y = lerp(claw.carriage.position.y, 1.5 - lift);
    });

    this.applyBoxes(state, previous, alpha);
    this.applyDelivered(state);
    this.applyVan(state, previous, alpha);
    this.applyFaults();
  }

  private clawOffset(phase: number, held: number, base: [number, number]): number {
    const offset = base[0] + this.offsetX;
    if (phase === 1) return offset - 0.42;
    if (phase === 3) return offset + 0.42;
    if (held >= 0) return offset + 0.2;
    return offset;
  }

  private applyBoxes(state: SimState, previous: SimState | null, alpha: number): void {
    const poses = boxesFromState(state, this.layout, this.boxMaterialsById);
    const previousPoses = new Map(
      previous
        ? boxesFromState(previous, this.layout, this.boxMaterialsById).map((pose) => [pose.id, pose])
        : [],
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
      mesh.material = this.boxMaterial(materialColor(pose.material));
      mesh.visible = true;
    }
    for (const [id, mesh] of this.boxMeshes) {
      if (!seen.has(id)) mesh.visible = false;
    }
  }

  private applyDelivered(state: SimState): void {
    const stacks = deliveredStack(state, this.layout, this.productMix).slice(0, DELIVERED_SLOTS);
    this.deliveredMeshes.forEach((mesh, index) => {
      const stack = stacks[index];
      if (!stack) {
        mesh.visible = false;
        return;
      }
      const [wx, wz] = this.cell(stack.x, stack.y);
      mesh.position.set(wx, stack.z, wz);
      mesh.material = this.boxMaterial(materialColor(stack.material));
      mesh.visible = true;
    });
  }

  /** The van waits off the floor and slides in while it is docked. */
  private applyVan(state: SimState, previous: SimState | null, alpha: number): void {
    if (!this.van) return;
    const docked = state.vanPhase === 1;
    const wasDocked = (previous ?? state).vanPhase === 1;
    const from = wasDocked ? this.van.dock : this.van.away;
    const to = docked ? this.van.dock : this.van.away;
    this.van.group.position.x = from[0] + (to[0] - from[0]) * alpha;
    this.van.group.position.z = from[1] + (to[1] - from[1]) * alpha;
    this.van.crates.forEach((crate, index) => {
      crate.visible = docked && index < state.vanLoad;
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
    const beltTint = (target: string) =>
      faults.has(`belt_jam:${target}`)
        ? PALETTE.faultBelt
        : faults.has(`belt_slowdown:${target}`)
          ? PALETTE.faultSlow
          : null;
    const lines = this.beltMaterials.length;
    this.beltMaterials.forEach((materials, index) => {
      tint(materials, beltTint(beltTargetName(index, lines)));
    });
    const clawFault =
      faults.has("claw_grasp_failure:claw") || faults.has("claw_payload_drop:claw")
        ? PALETTE.faultClaw
        : null;
    this.claws.forEach((claw) => tint(claw.materials, clawFault));
    const machineFault = this.active.some((event) => event.type === "machine_breakdown")
      ? PALETTE.faultSlow
      : null;
    tint(this.machineMaterials, machineFault);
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
}
