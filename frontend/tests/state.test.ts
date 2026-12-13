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

/** A two-line, two-AMR, one-claw, one-spawn vector: 70 entries (docs/09 section 3). */
function vector(): number[] {
  const state = new Array<number>(STATE_LENGTH).fill(0);
  for (const index of [16, 17, 18, 19, 20, 25, 26, 27, 28, 31, 32, 33, 34, 35, 41, 42, 45, 46, 50, 56, 57, 58, 59, 60]) {
    state[index] = -1;
  }
  state[0] = 7;
  state[1] = 11;
  state[5] = 3;
  state[14] = 1;
  state[15] = 101;
  state[21] = 2;
  state[22] = 1000;
  state[23] = 500;
  state[24] = 42;
  state[29] = 1000;
  state[36] = 0;
  state[37] = -1;
  state[38] = -1;
  state[39] = 2;
  state[40] = 4;
  state[41] = 7;
  state[42] = -1;
  state[43] = 0;
  state[44] = 9;
  state[45] = 9;
  state[46] = 55;
  state[47] = 0;
  state[48] = 1;
  state[49] = 2;
  state[50] = 0;
  state[51] = 42;
  state[52] = 0;
  state[53] = 1;
  state[54] = 1;
  state[55] = 101;
  state[64] = 1500;
  state[66] = 2;
  state[67] = 1;
  state[68] = 44;
  state[69] = 3;
  return state;
}

describe("decodeState", () => {
  it("maps every documented field", () => {
    const state = decodeState(vector());
    expect(state.tick).toBe(7);
    expect(state.counters.arrivals).toBe(11);
    expect(state.counters.dropped).toBe(3);
    expect(state.counters.combined).toBe(0);
    expect(state.counters.shipped).toBe(0);
    expect(state.infeedCount).toBe(1);
    expect(state.infeedIds).toEqual([101]);
    expect(state.belts[0].slots[0]).toBe(42);
    expect(state.belts[1].slots.every((slot) => slot < 0)).toBe(true);
    expect(state.claws).toHaveLength(1);
    expect(state.claws[0].phase).toBe(2);
    expect(state.clawPhase).toBe(2);
    expect(state.clawHeld).toBe(42);
    expect(state.infeeds[0]).toEqual({ count: 1, ids: [101] });
    expect(state.processorStates).toHaveLength(0);
    expect(state.amrs[0]).toEqual({ x: 4, y: 7, carrying: -1, processed: 0 });
    expect(state.amrs[1].carrying).toBe(55);
    expect(state.demandMult).toBe(1500);
    expect(state.activeEventCount).toBe(2);
    expect(state.vanPhase).toBe(1);
    expect(state.vanTimer).toBe(44);
    expect(state.vanLoad).toBe(3);
  });

  it("rejects a short vector", () => {
    expect(() => decodeState([1, 2, 3])).toThrow(/70/);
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
    state.claws[0].held = -1;
    state.infeeds = [];
    const boxes = boxesFromState(state, LAYOUT, new Map([[12, 3]]));
    expect(boxes.map((box) => box.id).sort((a, b) => a - b)).toEqual([10, 11, 12]);
    expect(boxes.find((box) => box.id === 10)?.status).toBe(1);
    expect(boxes.find((box) => box.id === 12)?.status).toBe(3);
    expect(boxes.find((box) => box.id === 12)?.product).toBe(true);
    expect(boxes.find((box) => box.id === 12)?.material).toBe(3);
    expect(boxes.find((box) => box.id === 10)?.material).toBe(10 % 3);
  });

  it("stacks at most twelve delivered boxes on the shelf cells", () => {
    const state = decodeState(vector());
    state.counters.delivered = 40;
    const stacks = deliveredStack(state, LAYOUT);
    expect(stacks).toHaveLength(12);
    const cells = new Set(stacks.map((stack) => `${stack.x},${stack.y}`));
    expect([...cells].every((cell) => LAYOUT.cells.shelf.some(([x, y]) => `${x},${y}` === cell))).toBe(
      true,
    );
    expect(stacks[0].z).toBeLessThan(stacks[6].z);
  });

  it("empties the shelf as the van ships", () => {
    const state = decodeState(vector());
    state.counters.delivered = 10;
    state.counters.shipped = 8;
    expect(deliveredStack(state, LAYOUT)).toHaveLength(2);
  });
});

describe("palette", () => {
  it("uses distinct status colours", () => {
    const colors = new Set([0, 1, 2, 3, 4, 5, 6].map(boxColor));
    expect(colors.size).toBe(7);
    expect(boxColor(5)).toBe(PALETTE.boxDelivered);
  });
});
