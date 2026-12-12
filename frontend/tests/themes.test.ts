import { describe, expect, it } from "vitest";

import { MATERIAL_COLORS, PRODUCT_MATERIALS, RAW_MATERIALS, THEMES, getTheme } from "../src/scene/palette";

describe("example plants and themes", () => {
  it("varies conveyor, orientation and vehicle style across themes", () => {
    const themes = Object.values(THEMES);
    expect(new Set(themes.map((theme) => theme.beltStyle)).size).toBeGreaterThanOrEqual(3);
    expect(new Set(themes.map((theme) => theme.rotation)).size).toBeGreaterThanOrEqual(3);
    expect(new Set(themes.map((theme) => theme.agentStyle)).size).toBe(3);
    expect(themes).toHaveLength(6);
  });

  it("falls back to the sunny theme for an unknown id", () => {
    expect(getTheme("nope").id).toBe("sunny");
  });
});

describe("materials", () => {
  it("gives every material its own colour", () => {
    const colours = [...RAW_MATERIALS, ...PRODUCT_MATERIALS].map(
      (material) => MATERIAL_COLORS[material],
    );
    expect(new Set(colours).size).toBe(9);
  });
});
