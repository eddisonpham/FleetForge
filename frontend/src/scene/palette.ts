/**
 * Theme: "Brick yard" — a soft, bright toy-factory look.
 * Pastel baseplates, glossy primary-colour bricks, cream trim and chunky studs.
 */

export type ThemeId = "sunny" | "sky" | "mint" | "coral" | "grape" | "lemon";
export type PropKind = "crates" | "barrels" | "cones" | "planters" | "lamps" | "drums";

export interface SceneTheme {
  id: ThemeId;
  label: string;
  sky: number;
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
  props: PropKind[];
}

export const THEMES: Record<ThemeId, SceneTheme> = {
  sunny: {
    id: "sunny",
    label: "Sunny yard",
    sky: 0xeaf6fd,
    baseplate: 0xb7e4ae,
    stud: 0xcaf0c2,
    rim: 0xfff7e6,
    belt: 0x6cc7ff,
    beltInlay: 0x9cdcff,
    rail: 0xffcf4a,
    infeed: 0xffd75e,
    staging: 0x7edc9a,
    shelf: 0xb9a6ff,
    obstacle: 0xff9d8a,
    amr: [0x2fd0b0, 0xa98bff],
    props: ["crates", "planters", "cones"],
  },
  sky: {
    id: "sky",
    label: "Harbour deck",
    sky: 0xe6f4ff,
    baseplate: 0xbcdcff,
    stud: 0xd3e9ff,
    rim: 0xfff8e8,
    belt: 0x5fb9f5,
    beltInlay: 0x9ad4ff,
    rail: 0xffb347,
    infeed: 0xffce5c,
    staging: 0x76dca8,
    shelf: 0xa9b6ff,
    obstacle: 0xffa08c,
    amr: [0x35c9d8, 0x8f9bff],
    props: ["barrels", "crates", "lamps"],
  },
  mint: {
    id: "mint",
    label: "Mint workshop",
    sky: 0xeafaf4,
    baseplate: 0xb9e8d3,
    stud: 0xd0f2e2,
    rim: 0xfffaee,
    belt: 0x63c9e8,
    beltInlay: 0x9fe0f4,
    rail: 0xffd166,
    infeed: 0xffd873,
    staging: 0x6fdf9c,
    shelf: 0xc3a9ff,
    obstacle: 0xff9f9f,
    amr: [0x36d3a4, 0x9b8cff],
    props: ["planters", "crates", "cones"],
  },
  coral: {
    id: "coral",
    label: "Coral docks",
    sky: 0xfff1ec,
    baseplate: 0xffd5c6,
    stud: 0xffe4d9,
    rim: 0xfffaf1,
    belt: 0x74c7f2,
    beltInlay: 0xa9ddf7,
    rail: 0xffc04d,
    infeed: 0xffd36b,
    staging: 0x7fdaa0,
    shelf: 0xb7a2ff,
    obstacle: 0xff8f7a,
    amr: [0x33cfb2, 0xa585ff],
    props: ["crates", "barrels", "lamps"],
  },
  grape: {
    id: "grape",
    label: "Twilight bay",
    sky: 0xf2f0ff,
    baseplate: 0xdcd7ff,
    stud: 0xe9e5ff,
    rim: 0xfff9f0,
    belt: 0x7ec3f7,
    beltInlay: 0xaedcff,
    rail: 0xffc857,
    infeed: 0xffd36b,
    staging: 0x83d9a5,
    shelf: 0xc0a5ff,
    obstacle: 0xffa2b8,
    amr: [0x42cfc2, 0xb18cff],
    props: ["lamps", "planters", "barrels"],
  },
  lemon: {
    id: "lemon",
    label: "Lemon depot",
    sky: 0xfffbea,
    baseplate: 0xffedb0,
    stud: 0xfff6ce,
    rim: 0xfffdf5,
    belt: 0x6fc8f0,
    beltInlay: 0xa8ddf6,
    rail: 0xffb64d,
    infeed: 0xffcf52,
    staging: 0x82db9c,
    shelf: 0xbca6ff,
    obstacle: 0xff9c86,
    amr: [0x30cdb4, 0xa187ff],
    props: ["drums", "cones", "crates"],
  },
};

export function getTheme(id: string): SceneTheme {
  return THEMES[id as ThemeId] ?? THEMES.sunny;
}

export const PALETTE = {
  claw: 0xfffdf7,
  clawArm: 0xffc93c,
  clawHead: 0xff8a76,
  boxInfeed: 0xff8a76,
  boxBelt: 0xfff3d6,
  boxHeld: 0xb394ff,
  boxStaging: 0xffd75e,
  boxCarried: 0xffa45c,
  boxDelivered: 0xff7b9c,
  boxDropped: 0xff5d5d,
  faultBelt: 0xff5f5f,
  faultSlow: 0xffb020,
  faultClaw: 0xffe14d,
  faultAmr: 0xb9b2a6,
  marker: 0x2f9bff,
  shadow: 0x4a3f33,
} as const;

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
