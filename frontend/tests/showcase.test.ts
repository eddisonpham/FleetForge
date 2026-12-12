import { describe, expect, it } from "vitest";

import type { ExampleRun } from "../src/model/types";
import { cardSpec, profitLabel } from "../src/ui/showcase";

function demo(overrides: Partial<ExampleRun> = {}): ExampleRun {
  return {
    id: "first-shift",
    title: "Nominal baseline",
    blurb: "Calm line.",
    badge: "Baseline",
    scenario: "nominal",
    seed: 7,
    layout: "plant_l_shape",
    theme: "sunny",
    speed: 5,
    controllers: { amr_0: "dispatch", amr_1: "dispatch", claw_0: "fixed_roles" },
    profit: 13268,
    revenue: 17000,
    cost_total: 3732,
    shipped: 17,
    ...overrides,
  };
}

describe("example run cards", () => {
  it("shows the measured profit, revenue, cost and shipments", () => {
    const spec = cardSpec(demo());
    expect(spec.profit).toBe("13,268 cr profit");
    expect(spec.detail).toContain("17,000");
    expect(spec.detail).toContain("3,732");
    expect(spec.detail).toContain("17 products shipped");
    expect(spec.title).toBe("Nominal baseline");
    expect(spec.tone).toBe("sunny");
  });

  it("formats a loss with a minus sign", () => {
    expect(profitLabel(-4200)).toBe("-4,200 cr profit");
  });

  it("keeps a run's id, badge and blurb on the card", () => {
    const spec = cardSpec(demo({ id: "dock-rush", badge: "Layout", blurb: "Long inbound run." }));
    expect(spec.id).toBe("dock-rush");
    expect(spec.badge).toBe("Layout");
    expect(spec.blurb).toBe("Long inbound run.");
  });
});
