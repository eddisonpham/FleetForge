import { describe, expect, it } from "vitest";

import { DEMOS, presetById } from "../src/ui/showcase";

const SCENARIOS = new Set([
  "nominal",
  "single_conveyor",
  "single_claw",
  "single_demand",
  "single_amr",
  "single_sensor",
  "compound_conveyor_claw",
  "compound_amr_demand",
  "shifted_severe",
  "recovery_scripted",
]);

const CONTROLLERS = new Set([
  "idle",
  "random_valid",
  "dispatch",
  "fixed_roles",
  "greedy_nearest",
  "recovery_aware",
  "human",
]);

const THEMES = new Set(["sunny", "sky", "mint", "coral", "grape", "lemon"]);

describe("demo presets", () => {
  it("ships nine unique demos across different scenarios and plants", () => {
    expect(DEMOS).toHaveLength(9);
    expect(new Set(DEMOS.map((demo) => demo.id)).size).toBe(9);
    expect(new Set(DEMOS.map((demo) => demo.scenario)).size).toBeGreaterThanOrEqual(7);
    expect(new Set(DEMOS.map((demo) => demo.layout)).size).toBe(9);
  });

  it("only references scenarios, controllers and themes that exist", () => {
    for (const demo of DEMOS) {
      expect(SCENARIOS.has(demo.scenario)).toBe(true);
      expect(THEMES.has(demo.theme)).toBe(true);
      expect(demo.seed).toBeGreaterThanOrEqual(0);
      expect(demo.seed).toBeLessThanOrEqual(999);
      for (const controller of Object.values(demo.controllers)) {
        expect(CONTROLLERS.has(controller)).toBe(true);
      }
      const agents = Object.keys(demo.controllers);
      expect(agents).toEqual(expect.arrayContaining(["amr_0", "amr_1", "claw_0"]));
      for (const agent of agents) {
        expect(agent).toMatch(/^(amr_[0-3]|claw_0)$/);
      }
      expect(demo.layout).toMatch(/^plant_/);
    }
  });

  it("looks presets up by id", () => {
    expect(presetById("first-shift")?.scenario).toBe("nominal");
    expect(presetById("nope")).toBeUndefined();
  });
});
