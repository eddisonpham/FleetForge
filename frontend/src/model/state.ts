import type { BeltState, Counters, SimState } from "./types";

/** Length of a two-line, two-AMR, one-claw, one-spawn vector (the default floor). */
export const STATE_LENGTH = 70;
export const BELT_COUNT_INDEX = 21;
export const BELTS_START = 22;
export const BELT_BLOCK = 7;
const STAGING_CAPACITY = 2;
const SPAWN_BLOCK = 7;
const VAN_TAIL = 3;

const COUNTER_NAMES: (keyof Counters)[] = [
  "arrivals",
  "admitted",
  "rejected",
  "delivered",
  "dropped",
  "grasp_failures",
  "blocked_moves",
  "invalid_actions",
  "exit_supply",
  "exit_transport",
  "exit_transfer",
  "combined",
  "shipped",
];

/** Optional second and later claw stations are described in the tail, not the legacy prefix. */
export function decodeState(state: number[]): SimState {
  if (!Array.isArray(state) || state.length < BELTS_START + 1) {
    throw new Error(`state vector must have at least ${STATE_LENGTH} entries, got ${state?.length}`);
  }
  const counters = {} as Counters;
  COUNTER_NAMES.forEach((name, index) => {
    counters[name] = state[1 + index];
  });
  const beltCount = state[BELT_COUNT_INDEX];
  const belts: BeltState[] = Array.from({ length: beltCount }, (_, index) => {
    const base = BELTS_START + BELT_BLOCK * index;
    return {
      speed: state[base],
      progress: state[base + 1],
      slots: state.slice(base + 2, base + BELT_BLOCK),
    };
  });
  let cursor = BELTS_START + BELT_BLOCK * beltCount;
  const stagingCount = state[cursor++];
  const stagingIds = state.slice(cursor, cursor + STAGING_CAPACITY).filter((id) => id >= 0);
  cursor += STAGING_CAPACITY;

  const amrCount = state[cursor++];
  const amrs = Array.from({ length: amrCount }, (_, index) => {
    const base = cursor + index * 4;
    return {
      x: state[base],
      y: state[base + 1],
      carrying: state[base + 2],
      processed: state[base + 3],
    };
  });
  cursor += 4 * amrCount;

  const clawCount = state[cursor++];
  const claws = Array.from({ length: clawCount }, (_, index) => {
    const base = cursor + index * 3;
    return { phase: state[base], timer: state[base + 1], held: state[base + 2] };
  });
  cursor += 3 * clawCount;

  const processorCount = state[cursor++];
  const processors = Array.from({ length: processorCount }, (_, index) => {
    const base = cursor + index * 3;
    return { state: state[base], box: state[base + 1], timer: state[base + 2] };
  });
  cursor += 3 * processorCount;

  const spawnCount = state[cursor++];
  const infeeds = Array.from({ length: spawnCount }, (_, index) => {
    const base = cursor + index * SPAWN_BLOCK;
    const count = state[base];
    const ids = state.slice(base + 1, base + SPAWN_BLOCK).filter((id) => id >= 0);
    return { count, ids };
  });
  cursor += SPAWN_BLOCK * spawnCount;

  const overlayBase = cursor;
  const vanBase = state.length - VAN_TAIL;
  const first = claws[0] ?? { phase: 0, timer: 0, held: -1 };
  return {
    tick: state[0],
    counters,
    infeedCount: infeeds.reduce((total, queue) => total + queue.count, 0),
    infeedIds: state.slice(15, 21).filter((id) => id >= 0),
    infeeds,
    belts,
    claws,
    processorStates: processors,
    clawPhase: first.phase,
    clawTimer: first.timer,
    clawHeld: first.held,
    stagingCount,
    stagingIds,
    amrs,
    graspFail: state[overlayBase],
    payloadDrop: state[overlayBase + 1],
    amrUnavail: state[overlayBase + 2],
    demandMult: state[overlayBase + 3],
    sensorMask: state[overlayBase + 4],
    activeEventCount: state[overlayBase + 5],
    vanPhase: state[vanBase],
    vanTimer: state[vanBase + 1],
    vanLoad: state[vanBase + 2],
  };
}

export const CLAW_PHASES = ["IDLE", "ACQUIRING", "HOLDING", "TRANSFERRING", "RELEASING"];

export const BOX_STATUS = [
  "INFEED",
  "ON_BELT",
  "HELD",
  "STAGING",
  "CARRIED",
  "DELIVERED",
  "DROPPED",
  "ASSEMBLING",
  "SHIPPED",
  "CONSUMED",
  "REFINING",
];

export const MATERIAL_NAMES = [
  "wood",
  "metal",
  "plastic",
  "crate",
  "panel",
  "bin",
  "plank",
  "ingot",
  "shell",
];

/** Raw materials cycle with the box id (docs/04 section 9.1). */
export function rawMaterial(id: number): number {
  return ((id % 3) + 3) % 3;
}

/** Products in storage: everything delivered but not yet taken by the van. */
export function shelfStock(state: SimState): number {
  return Math.max(state.counters.delivered - state.counters.shipped, 0);
}

export function queueSize(state: SimState): number {
  const onBelts = state.belts.reduce(
    (total, belt) => total + belt.slots.filter((value) => value >= 0).length,
    0,
  );
  return state.infeedCount + onBelts + state.stagingCount;
}
