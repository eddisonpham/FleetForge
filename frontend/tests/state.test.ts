import { describe, expect, it } from "vitest";

import { boxesFromState, deliveredStack, isoProject } from "../src/model/layout";
import { CLAW_PHASES, decodeState, queueSize, STATE_LENGTH } from "../src/model/state";
import { PALETTE, boxColor } from "../src/scene/palette";
import type { Layout, SimState } from "../src/model/types";

const LAYOUT: Layout = {
  grid: { width: 20, height: 12 },
  cells: {
    infeed_buffer: [1, 5],
    infeed_pick: [2, 5],
    belt_load: [3, 5],
    belt_a: [
      [4, 5],
      [5, 5],
      [6, 5],
      [7, 5],
      [8, 5],
    ],
    belt_b: [
      [9, 5],
      [10, 5],
      [11, 5],
      [12, 5],
      [13, 5],
    ],
    claw_base: [14, 5],
    staging: [15, 5],
    staging_pick: [16, 5],
    shelf_drop: [17, 5],
    shelf: [
      [18, 3],
      [18, 4],
    ],
    obstacles: [],
  },
  constants: {},
};

function vector(): number[] {
  const state = new Array<number>(STATE_LENGTH).fill(0);
  for (const index of [13, 14, 15, 16, 17, 18, 22, 23, 24, 25, 26, 29, 30, 31, 32, 33, 38, 39]) {
    state[index] = -1;
  }
  state[0] = 7;
  state[1] = 11;
  state[5] = 3;
  state[12] = 1;
  state[13] = 101;
  state[19] = 2;
  state[20] = 1000;
  state[21] = 500;
  state[22] = 42;
  state[27] = 1000;
  state[34] = 2;
  state[36] = 42;
  state[37] = 0;
  state[40] = 4;
  state[41] = 7;
  state[42] = -1;
  state[44] = 16;
  state[45] = 7;
  state[46] = 55;
  state[48] = 1;
  state[51] = 1500;
  state[52] = 3;
  state[53] = 2;
  return state;
}

describe("decodeState", () => {
  it("maps every documented field", () => {
    const state = decodeState(vector());
    expect(state.tick).toBe(7);
    expect(state.counters.arrivals).toBe(11);
    expect(state.counters.dropped).toBe(3);
    expect(state.infeedCount).toBe(1);
    expect(state.infeedIds).toEqual([101]);
    expect(state.belts[0].slots[0]).toBe(42);
    expect(state.belts[1].slots.every((slot) => slot < 0)).toBe(true);
    expect(state.clawPhase).toBe(2);
    expect(state.clawHeld).toBe(42);
    expect(state.amrs[0]).toEqual({ x: 4, y: 7, carrying: -1, processed: 0 });
    expect(state.amrs[1].carrying).toBe(55);
    expect(state.demandMult).toBe(1500);
    expect(state.activeEventCount).toBe(2);
  });

  it("rejects a short vector", () => {
    expect(() => decodeState([1, 2, 3])).toThrow(/54/);
  });

  it("names claw phases", () => {
    expect(CLAW_PHASES[0]).toBe("IDLE");
    expect(CLAW_PHASES[4]).toBe("RELEASING");
  });

  it("counts the live queue", () => {
    expect(queueSize(decodeState(vector()))).toBe(2);
  });
});

describe("layout helpers", () => {
  it("projects isometric coordinates symmetrically", () => {
    const centre = isoProject(0, 0);
    expect(centre.sx).toBeCloseTo(0);
    expect(centre.sy).toBeCloseTo(0);
    const xAxis = isoProject(1, 0);
    const yAxis = isoProject(0, 1);
    expect(xAxis.sx).toBeGreaterThan(0);
    expect(yAxis.sx).toBeLessThan(0);
    expect(xAxis.sy).toBeCloseTo(yAxis.sy);
  });

  it("places belt boxes using the belt slots", () => {
    const state = { ...decodeState(vector()) } as SimState;
    state.belts[0].slots = [10, -1, 11, -1, -1];
    state.stagingIds = [12];
    state.infeedIds = [];
    state.amrs[1].carrying = -1;
    state.clawHeld = -1;
    const boxes = boxesFromState(state, LAYOUT);
    expect(boxes.map((box) => box.id).sort((a, b) => a - b)).toEqual([10, 11, 12]);
    expect(boxes.find((box) => box.id === 10)?.status).toBe(1);
    expect(boxes.find((box) => box.id === 12)?.status).toBe(3);
  });

  it("stacks at most twelve delivered boxes", () => {
    const state = decodeState(vector());
    state.counters.delivered = 40;
    expect(deliveredStack(state, LAYOUT)).toHaveLength(12);
  });
});

describe("palette", () => {
  it("uses distinct status colours", () => {
    const colors = new Set([0, 1, 2, 3, 4, 5, 6].map(boxColor));
    expect(colors.size).toBe(7);
    expect(boxColor(5)).toBe(PALETTE.boxDelivered);
  });
});
