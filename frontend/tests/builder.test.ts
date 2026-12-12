import { describe, expect, it } from "vitest";

import { blankDraft, defaultDraft, draftToLayout, validateDraft } from "../src/ui/builder";

describe("floor builder", () => {
  it("turns two painted lines into a chained layout document", () => {
    const layout = draftToLayout(defaultDraft());
    expect(layout.belts).toHaveLength(2);
    expect(layout.belts?.map((belt) => belt.id)).toEqual(["belt_0", "belt_1"]);
    expect(layout.belts?.[1].receives_from).toBe("belt_0");
    expect(layout.cells.belt_a).toEqual(layout.belts?.[0].path);
    expect(layout.cells.belt_b).toEqual(layout.belts?.[1].path);
    expect(validateDraft(defaultDraft())).toEqual([]);
  });

  it("sends three chained lines in one document", () => {
    const draft = defaultDraft();
    draft.lines[2] = [
      [9, 8],
      [9, 9],
      [10, 9],
    ];
    draft.singles.claw_base = [11, 9];
    draft.singles.staging = [12, 9];
    draft.singles.staging_pick = [11, 10];
    draft.singles.shelf_drop = [12, 10];
    const layout = draftToLayout(draft);
    expect(layout.belts).toHaveLength(3);
    expect(layout.belts?.[2]).toMatchObject({ id: "belt_2", receives_from: "belt_1" });
    expect(layout.cells.belt_b).toEqual([
      [9, 8],
      [9, 9],
      [10, 9],
    ]);
  });

  it("rejects a gap and a broken hand-off", () => {
    const draft = defaultDraft();
    draft.lines[1] = [];
    draft.lines[2] = [[19, 0]];
    expect(validateDraft(draft)).toContain("Fill conveyor 2 before conveyor 3.");
    draft.lines[1] = [[19, 11]];
    const problems = validateDraft(draft);
    expect(problems.some((text) => text.startsWith("Conveyor 2 must start"))).toBe(true);
  });

  it("starts empty and asks for a conveyor", () => {
    const problems = validateDraft(blankDraft());
    expect(problems[0]).toBe("Paint at least one conveyor cell.");
  });
});
