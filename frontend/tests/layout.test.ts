import { describe, expect, it } from "vitest";

import { beltPaths } from "../src/model/layout";
import type { Layout } from "../src/model/types";

const cells: Layout["cells"] = {
  infeed_buffer: [1, 1],
  infeed_pick: [2, 1],
  belt_load: [3, 1],
  belt_a: [
    [4, 1],
    [5, 1],
  ],
  belt_b: [
    [5, 2],
    [5, 3],
  ],
  claw_base: [6, 3],
  staging: [7, 3],
  staging_pick: [8, 3],
  shelf_drop: [9, 3],
  shelf: [[18, 3]],
  obstacles: [],
};

const bare = { grid: { width: 20, height: 12 }, cells, constants: {} } as Layout;

describe("beltPaths", () => {
  it("uses the authoritative belt list when present", () => {
    const layout: Layout = {
      ...bare,
      belts: [
        { id: "belt_a", path: [[4, 1], [5, 1], [5, 2]], receives_from: null },
        { id: "belt_b", path: [[5, 3], [6, 3]], receives_from: "belt_a" },
      ],
    };
    expect(beltPaths(layout)).toEqual([
      [[4, 1], [5, 1], [5, 2]],
      [[5, 3], [6, 3]],
    ]);
  });

  it("falls back to cells for older payloads and drops empty lines", () => {
    expect(beltPaths(bare)).toEqual([cells.belt_a, cells.belt_b]);
    const single = { ...bare, cells: { ...cells, belt_b: [] } } as Layout;
    expect(beltPaths(single)).toEqual([cells.belt_a]);
  });
});
