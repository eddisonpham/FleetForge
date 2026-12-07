/**
 * Theme: "Industrial Control Deck" — a blocky robotics console.
 * Hard edges, dark graphite surfaces, safety-orange accents, cyan telemetry, and
 * monospace labels. No gradients, no rounded corners, no soft shadows.
 */
export const PALETTE = {
  background: 0x0b1016,
  floorA: 0x161e27,
  floorB: 0x1b2530,
  grid: 0x243140,
  wall: 0x2b3948,
  belt: 0x2a333d,
  beltSlot: 0x38475a,
  beltTrim: 0xff8a1f,
  infeed: 0x7a5a1f,
  staging: 0x2c5c3f,
  shelf: 0x3a4657,
  claw: 0xc9d4e2,
  clawArm: 0xff8a1f,
  obstacle: 0x46525f,
  amr0: 0x22c3a6,
  amr1: 0x9a6bff,
  amrBody: 0x1d2833,
  boxInfeed: 0xffb020,
  boxBelt: 0x3d8bd8,
  boxHeld: 0xb07cff,
  boxStaging: 0x3fce7a,
  boxCarried: 0xff8a1f,
  boxDelivered: 0xe6edf3,
  boxDropped: 0xff4d4d,
  faultBelt: 0xff4d4d,
  faultSlow: 0xffb020,
  faultClaw: 0xffe14d,
  faultAmr: 0x9aa8b8,
  marker: 0x38d2e0,
  cyan: 0x38d2e0,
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
