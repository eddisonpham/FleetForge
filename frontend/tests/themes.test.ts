import { describe, expect, it } from "vitest";

import { getTheme } from "../src/scene/palette";
import { DEMOS } from "../src/ui/showcase";

describe("example runs", () => {
  it("builds every run from a different plant configuration", () => {
    const signatures = DEMOS.map((demo) => {
      const theme = getTheme(demo.theme);
      return [
        theme.environment,
        theme.beltStyle,
        theme.stationStyle,
        theme.shelfStyle,
        theme.floor,
        theme.rotation,
        theme.agentStyle,
        theme.clawStyle,
      ].join("|");
    });
    expect(new Set(signatures).size).toBe(DEMOS.length);
  });

  it("varies conveyor, orientation and vehicle style across runs", () => {
    const themes = DEMOS.map((demo) => getTheme(demo.theme));
    expect(new Set(themes.map((theme) => theme.beltStyle)).size).toBeGreaterThanOrEqual(3);
    expect(new Set(themes.map((theme) => theme.rotation)).size).toBeGreaterThanOrEqual(3);
    expect(new Set(themes.map((theme) => theme.agentStyle)).size).toBe(3);
  });
});
