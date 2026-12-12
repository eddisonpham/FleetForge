import { describe, expect, it } from "vitest";

import { beltCount, beltPaths, beltTargetName, beltTargetNames } from "../src/model/layout";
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

describe("event target names", () => {
  it("keeps belt A and belt B for a two-line floor", () => {
    expect(beltTargetNames(2)).toEqual(["belt_a", "belt_b"]);
    expect(beltTargetName(1, 2)).toBe("belt_b");
  });

  it("numbers every line of a longer chain", () => {
    expect(beltTargetNames(3)).toEqual(["belt_0", "belt_1", "belt_2"]);
    expect(beltTargetName(2, 4)).toBe("belt_2");
  });

  it("counts the lines of a layout", () => {
    expect(beltCount(bare)).toBe(2);
  });
});
