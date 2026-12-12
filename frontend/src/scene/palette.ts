/**
 * Scene themes. The simulated floor plan is fixed by the world spec, so themes
 * vary how the plant is built and dressed: conveyor construction, station and
 * shelf architecture, floor treatment, plant orientation, site props, vehicles
 * and camera. None of this feeds the simulation.
 */

export type ThemeId = "sunny" | "sky" | "mint" | "coral" | "grape" | "lemon";
export type PropKind = "crates" | "barrels" | "cones" | "planters" | "lamps" | "drums";
export type EnvironmentId = "yard" | "harbour" | "workshop" | "docks" | "rail" | "depot";
export type AgentStyle = "flatbed" | "tugger" | "forklift";
export type ClawStyle = "gantry" | "jib" | "pillar";
export type BeltStyle = "slat" | "roller" | "trough" | "panel";
export type StationStyle = "pad" | "hopper" | "pallet" | "cart";
export type ShelfStyle = "bin" | "pallet" | "rack";
export type FloorStyle = "plain" | "aisle" | "tiles" | "patch";

export interface SceneTheme {
  id: ThemeId;
  label: string;
  environment: EnvironmentId;
  sky: number;
  apron: number;
  apronLine: number;
  plate: [number, number];
  viewHeight: number;
  camera: [number, number, number];
  rotation: number;
  baseplate: number;
  stud: number;
  rim: number;
  belt: number;
  beltInlay: number;
  rail: number;
  infeed: number;
  staging: number;
  shelf: number;
  obstacle: number;
  amr: [number, number];
  agentStyle: AgentStyle;
  clawStyle: ClawStyle;
  beltStyle: BeltStyle;
  stationStyle: StationStyle;
  shelfStyle: ShelfStyle;
  floor: FloorStyle;
  props: PropKind[];
}

export const THEMES: Record<ThemeId, SceneTheme> = {
  sunny: {
    id: "sunny",
    label: "Sunny yard",
    environment: "yard",
    sky: 0xf2f7f4,
    apron: 0xe7eee6,
    apronLine: 0xd7e2d5,
    plate: [24, 16],
    viewHeight: 18.6,
    camera: [25, 24, 27],
    rotation: 0,
    baseplate: 0xc3dcc3,
    stud: 0xd2e7d2,
    rim: 0xf7f5ee,
    belt: 0x5b9fc4,
    beltInlay: 0x8fbcd5,
    rail: 0xd9a83f,
    infeed: 0xd9b45c,
    staging: 0x74b98c,
    shelf: 0x9a92c9,
    obstacle: 0xc98d7e,
    amr: [0x2f9e8f, 0x6f77b8],
    agentStyle: "flatbed",
    clawStyle: "gantry",
    beltStyle: "slat",
    stationStyle: "pallet",
    shelfStyle: "pallet",
    floor: "plain",
    props: ["crates", "planters", "cones"],
  },
  sky: {
    id: "sky",
    label: "Harbour deck",
    environment: "harbour",
    sky: 0xeef4f9,
    apron: 0xdfe6ea,
    apronLine: 0xcfd9de,
    plate: [26, 16],
    viewHeight: 19.4,
    camera: [29, 23, 21],
    rotation: 90,
    baseplate: 0xbfd3dd,
    stud: 0xd0e1e9,
    rim: 0xf7f5ee,
    belt: 0x4f95bd,
    beltInlay: 0x86b5cf,
    rail: 0xd39a3a,
    infeed: 0xd2a94e,
    staging: 0x6caf86,
    shelf: 0x8f95c2,
    obstacle: 0xc48a7b,
    amr: [0x2c93a6, 0x7279b4],
    agentStyle: "tugger",
    clawStyle: "jib",
    beltStyle: "roller",
    stationStyle: "hopper",
    shelfStyle: "rack",
    floor: "aisle",
    props: ["barrels", "crates", "lamps"],
  },
  mint: {
    id: "mint",
    label: "Mint workshop",
    environment: "workshop",
    sky: 0xf1f7f3,
    apron: 0xe6ede7,
    apronLine: 0xd5e1d8,
    plate: [24, 16],
    viewHeight: 19.0,
    camera: [22, 26, 25],
    rotation: 180,
    baseplate: 0xc2dccc,
    stud: 0xd3e9db,
    rim: 0xf8f6ef,
    belt: 0x4f9fb4,
    beltInlay: 0x86c2cf,
    rail: 0xd6a544,
    infeed: 0xd8ae55,
    staging: 0x6db784,
    shelf: 0x938fc4,
    obstacle: 0xc78f84,
    amr: [0x2e9f83, 0x7079bd],
    agentStyle: "forklift",
    clawStyle: "gantry",
    beltStyle: "panel",
    stationStyle: "cart",
    shelfStyle: "bin",
    floor: "tiles",
    props: ["planters", "crates", "cones"],
  },
  coral: {
    id: "coral",
    label: "Coral docks",
    environment: "docks",
    sky: 0xf8f2ee,
    apron: 0xeae3dd,
    apronLine: 0xdcd2ca,
    plate: [26, 18],
    viewHeight: 20.0,
    camera: [28, 24, 27],
    rotation: 270,
    baseplate: 0xd9cfc4,
    stud: 0xe7ddd2,
    rim: 0xf8f4ec,
    belt: 0x4f9abd,
    beltInlay: 0x86b9cf,
    rail: 0xd19a3c,
    infeed: 0xd4a950,
    staging: 0x6caf85,
    shelf: 0x9291c0,
    obstacle: 0xc28576,
    amr: [0x2e968b, 0x6f76b5],
    agentStyle: "tugger",
    clawStyle: "pillar",
    beltStyle: "trough",
    stationStyle: "hopper",
    shelfStyle: "rack",
    floor: "patch",
    props: ["crates", "barrels", "lamps"],
  },
  grape: {
    id: "grape",
    label: "Twilight bay",
    environment: "rail",
    sky: 0xeef0f5,
    apron: 0xe2e3ea,
    apronLine: 0xd1d3dc,
    plate: [26, 16],
    viewHeight: 19.4,
    camera: [24, 27, 23],
    rotation: 90,
    baseplate: 0xc6c6d6,
    stud: 0xd6d6e4,
    rim: 0xf7f4ec,
    belt: 0x4f94b7,
    beltInlay: 0x86b4cc,
    rail: 0xcf9a3f,
    infeed: 0xd2a94f,
    staging: 0x6cb083,
    shelf: 0x938bc2,
    obstacle: 0xc2868f,
    amr: [0x2f9897, 0x7570ba],
    agentStyle: "flatbed",
    clawStyle: "jib",
    beltStyle: "trough",
    stationStyle: "pallet",
    shelfStyle: "bin",
    floor: "aisle",
    props: ["lamps", "planters", "barrels"],
  },
  lemon: {
    id: "lemon",
    label: "Lemon depot",
    environment: "depot",
    sky: 0xf7f5ec,
    apron: 0xebe8da,
    apronLine: 0xdbd7c6,
    plate: [24, 16],
    viewHeight: 18.8,
    camera: [26, 23, 28],
    rotation: 180,
    baseplate: 0xd8d5b7,
    stud: 0xe6e3c8,
    rim: 0xf8f6ee,
    belt: 0x5097b4,
    beltInlay: 0x86b7cc,
    rail: 0xcf9a3f,
    infeed: 0xd4ab51,
    staging: 0x6caf84,
    shelf: 0x918fc0,
    obstacle: 0xc38a7c,
    amr: [0x2d9a8a, 0x7277b6],
    agentStyle: "forklift",
    clawStyle: "pillar",
    beltStyle: "roller",
    stationStyle: "cart",
    shelfStyle: "pallet",
    floor: "tiles",
    props: ["drums", "cones", "crates"],
  },
};

export function getTheme(id: string): SceneTheme {
  return THEMES[id as ThemeId] ?? THEMES.sunny;
}

export const PALETTE = {
  claw: 0xf9f7f0,
  clawArm: 0xd9a63c,
  clawHead: 0xc97f70,
  boxInfeed: 0xd98a78,
  boxBelt: 0xe8dcc0,
  boxHeld: 0x9a8cc4,
  boxStaging: 0xd2ab52,
  boxCarried: 0xc98f5e,
  boxDelivered: 0xc97890,
  boxDropped: 0xc9605c,
  faultBelt: 0xd65454,
  faultSlow: 0xd28f2a,
  faultClaw: 0xd9c243,
  faultAmr: 0xa9a49a,
  marker: 0x2f7fd4,
  shadow: 0x3f3a33,
  steel: 0x9aa3aa,
  concrete: 0xb9b4aa,
} as const;

/** One colour per material, so a product looks the same in the scene, the legend and a table. */
export const MATERIAL_COLORS: Record<number, number> = {
  0: 0xb07a52, // wood
  1: 0x8fa3b8, // metal
  2: 0x7fb79a, // plastic
  3: 0xd9a13a, // crate
  4: 0x8f7ad0, // panel
  5: 0x3aa7a0, // bin
  6: 0xc2708f, // plank
  7: 0x5f6b7a, // ingot
  8: 0xe07b4f, // shell
};

/** Material names in catalogue order: three raw materials, then six products. */
export const MATERIAL_LABELS: Record<number, string> = {
  0: "wood",
  1: "metal",
  2: "plastic",
  3: "crate",
  4: "panel",
  5: "bin",
  6: "plank",
  7: "ingot",
  8: "shell",
};

export const RAW_MATERIALS = [0, 1, 2] as const;
export const PRODUCT_MATERIALS = [3, 4, 5, 6, 7, 8] as const;
export const RAW_COLORS = [0xb07a52, 0x8fa3b8, 0x7fb79a] as const;

/** Colour of a material; anything unknown falls back to a neutral box. */
export function materialColor(material: number): number {
  return MATERIAL_COLORS[material] ?? PALETTE.boxBelt;
}

/** CSS colour of a material, for the legend chips. */
export function cssMaterialColor(material: number): string {
  return `#${materialColor(material).toString(16).padStart(6, "0")}`;
}

export function boxColor(status: number): number {
  switch (status) {
    case 0:
      return PALETTE.boxInfeed;
    case 1:
      return PALETTE.boxBelt;
    case 2:
      return PALETTE.boxHeld;
    case 3:
      return PALETTE.boxStaging;
    case 4:
      return PALETTE.boxCarried;
    case 5:
      return PALETTE.boxDelivered;
    case 6:
      return PALETTE.boxDropped;
    default:
      return PALETTE.boxDelivered;
  }
}
