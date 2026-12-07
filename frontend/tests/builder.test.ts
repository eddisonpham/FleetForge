import { describe, expect, it } from "vitest";

import { blankDraft, defaultDraft, draftToLayout, validateDraft } from "../src/ui/builder";

describe("floor builder draft", () => {
  it("accepts the default floor and turns it into a layout document", () => {
    const draft = defaultDraft();
    expect(validateDraft(draft)).toEqual([]);
    const layout = draftToLayout(draft);
    expect(layout.belts?.map((belt) => belt.id)).toEqual(["belt_a", "belt_b"]);
    expect(layout.belts?.[0].path).toHaveLength(5);
    expect(layout.belts?.[1].receives_from).toBe("belt_a");
    expect(layout.cells.shelf.length).toBeGreaterThan(0);
    expect(layout.amr_starts).toHaveLength(3);
    expect(layout.props).toHaveLength(6);
    expect(layout.props?.[0].kind).toBe("pallet");

    draft.starts[3] = [16, 9];
    draft.starts[4] = [2, 6];
    draft.starts[5] = [16, 6];
    expect(validateDraft(draft)).toEqual([]);
    expect(draftToLayout(draft).amr_starts).toHaveLength(6);
  });

  it("reports every missing element on an empty floor", () => {
    const problems = validateDraft(blankDraft());
    expect(problems.some((text) => text.includes("Belt A"))).toBe(true);
    expect(problems.some((text) => text.includes("claw base"))).toBe(true);
    expect(problems.some((text) => text.includes("AMR starts"))).toBe(true);
  });

  it("requires belt B to start next to the end of belt A", () => {
    const draft = defaultDraft();
    draft.belts.belt_b = draft.belts.belt_b.map(([x, y]) => [x + 3, y]);
    const problems = validateDraft(draft);
    expect(problems.some((text) => text.includes("next to the last Belt A cell"))).toBe(true);
  });
});
