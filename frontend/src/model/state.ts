import type { BeltState, Counters, SimState } from "./types";

export const STATE_LENGTH = 54;
export const BELT_COUNT_INDEX = 19;
export const BELTS_START = 20;
export const BELT_BLOCK = 7;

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
];

export function decodeState(state: number[]): SimState {
  if (!Array.isArray(state) || state.length < STATE_LENGTH) {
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
  const clawBase = BELTS_START + BELT_BLOCK * beltCount;
  const stagingCount = clawBase + 3;
  const amrBase = stagingCount + 3;
  const amrCount = (state.length - amrBase - 6) / 4;
  if (!Number.isInteger(amrCount) || amrCount < 1) {
    throw new Error(`state vector has an invalid AMR block, got ${state.length} entries`);
  }
  const overlayBase = amrBase + 4 * amrCount;
  return {
    tick: state[0],
    counters,
    infeedCount: state[12],
    infeedIds: state.slice(13, 19).filter((id) => id >= 0),
    belts,
    clawPhase: state[clawBase],
    clawTimer: state[clawBase + 1],
    clawHeld: state[clawBase + 2],
    stagingCount: state[stagingCount],
    stagingIds: state.slice(stagingCount + 1, stagingCount + 3).filter((id) => id >= 0),
    amrs: Array.from({ length: amrCount }, (_, index) => {
      const base = amrBase + index * 4;
      return {
        x: state[base],
        y: state[base + 1],
        carrying: state[base + 2],
        processed: state[base + 3],
      };
    }),
    graspFail: state[overlayBase],
    payloadDrop: state[overlayBase + 1],
    amrUnavail: state[overlayBase + 2],
    demandMult: state[overlayBase + 3],
    sensorMask: state[overlayBase + 4],
    activeEventCount: state[overlayBase + 5],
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
];

export function queueSize(state: SimState): number {
  const onBelts = state.belts.reduce(
    (total, belt) => total + belt.slots.filter((value) => value >= 0).length,
    0,
  );
  return state.infeedCount + onBelts + state.stagingCount;
}
