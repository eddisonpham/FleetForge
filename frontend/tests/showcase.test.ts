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
  "fixed_roles",
  "greedy_nearest",
  "recovery_aware",
  "human",
]);

const THEMES = new Set(["sunny", "sky", "mint", "coral", "grape", "lemon"]);

describe("demo presets", () => {
  it("ships six unique demos across different scenarios", () => {
    expect(DEMOS).toHaveLength(6);
    expect(new Set(DEMOS.map((demo) => demo.id)).size).toBe(6);
    expect(new Set(DEMOS.map((demo) => demo.scenario)).size).toBe(6);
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
      expect(Object.keys(demo.controllers).sort()).toEqual(["amr_0", "amr_1", "claw_0"]);
    }
  });

  it("looks presets up by id", () => {
    expect(presetById("first-shift")?.scenario).toBe("nominal");
    expect(presetById("nope")).toBeUndefined();
  });
});
