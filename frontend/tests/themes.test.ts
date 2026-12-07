import { describe, expect, it } from "vitest";

import { getTheme } from "../src/scene/palette";
import { DEMOS } from "../src/ui/showcase";

describe("example runs", () => {
  it("runs every example on a different simulated plant", () => {
    expect(new Set(DEMOS.map((demo) => demo.layout)).size).toBe(DEMOS.length);
  });

  it("varies conveyor, orientation and vehicle style across runs", () => {
    const themes = DEMOS.map((demo) => getTheme(demo.theme));
    expect(new Set(themes.map((theme) => theme.beltStyle)).size).toBeGreaterThanOrEqual(3);
    expect(new Set(themes.map((theme) => theme.rotation)).size).toBeGreaterThanOrEqual(3);
    expect(new Set(themes.map((theme) => theme.agentStyle)).size).toBe(3);
    expect(new Set(DEMOS.map((demo) => demo.theme)).size).toBe(6);
  });
});
