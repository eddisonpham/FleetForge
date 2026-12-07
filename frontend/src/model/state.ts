import type { Counters, SimState } from "./types";

export const STATE_LENGTH = 53;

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
  const extra = Array.isArray(state) ? state.length - STATE_LENGTH : -1;
  if (extra < 0 || extra % 4 !== 0) {
    throw new Error(
      `state vector must have ${STATE_LENGTH} + 4 per extra AMR entries, got ${state?.length}`,
    );
  }
  const counters = {} as Counters;
  COUNTER_NAMES.forEach((name, index) => {
    counters[name] = state[1 + index];
  });
  return {
    tick: state[0],
    counters,
    infeedCount: state[12],
    infeedIds: state.slice(13, 19).filter((id) => id >= 0),
    beltASpeed: state[19],
    beltAProgress: state[20],
    beltASlots: state.slice(21, 26),
    beltBSpeed: state[26],
    beltBProgress: state[27],
    beltBSlots: state.slice(28, 33),
    clawPhase: state[33],
    clawTimer: state[34],
    clawHeld: state[35],
    stagingCount: state[36],
    stagingIds: state.slice(37, 39).filter((id) => id >= 0),
    amrs: [
      { x: state[39], y: state[40], carrying: state[41], processed: state[42] },
      { x: state[43], y: state[44], carrying: state[45], processed: state[46] },
      ...Array.from({ length: extra / 4 }, (_, index) => {
        const base = STATE_LENGTH + index * 4;
        return {
          x: state[base],
          y: state[base + 1],
          carrying: state[base + 2],
          processed: state[base + 3],
        };
      }),
    ],
    graspFail: state[47],
    payloadDrop: state[48],
    amrUnavail: state[49],
    demandMult: state[50],
    sensorMask: state[51],
    activeEventCount: state[52],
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
  const beltA = state.beltASlots.filter((value) => value >= 0).length;
  const beltB = state.beltBSlots.filter((value) => value >= 0).length;
  return state.infeedCount + beltA + beltB + state.stagingCount;
}
