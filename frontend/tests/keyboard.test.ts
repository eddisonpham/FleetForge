import { describe, expect, it } from "vitest";

import { AMR_KEYS, bindingFor, nextControlledAgent } from "../src/ui/keyboard";

describe("keyboard bindings", () => {
  it("maps movement keys to AMR actions", () => {
    expect(bindingFor("amr_0", "KeyW")?.action).toBe(1);
    expect(bindingFor("amr_1", "ArrowDown")?.action).toBe(2);
    expect(bindingFor("amr_0", "KeyA")?.action).toBe(3);
    expect(bindingFor("amr_0", "KeyD")?.action).toBe(4);
    expect(bindingFor("amr_0", "KeyE")?.action).toBe(5);
    expect(bindingFor("amr_0", "KeyR")?.action).toBe(6);
    expect(bindingFor("amr_0", "Space")?.action).toBe(0);
  });

  it("uses claw actions for the claw", () => {
    expect(bindingFor("claw_0", "KeyE")?.action).toBe(1);
    expect(bindingFor("claw_0", "KeyR")?.action).toBe(2);
    expect(bindingFor("claw_0", "KeyW")).toBeNull();
  });

  it("ignores unmapped keys", () => {
    expect(bindingFor("amr_0", "KeyZ")).toBeNull();
    expect(Object.keys(AMR_KEYS)).toContain("Space");
  });
});

describe("agent cycling", () => {
  it("wraps around the controlled list", () => {
    expect(nextControlledAgent(null, ["amr_0", "claw_0"])).toBe("amr_0");
    expect(nextControlledAgent("amr_0", ["amr_0", "claw_0"])).toBe("claw_0");
    expect(nextControlledAgent("claw_0", ["amr_0", "claw_0"])).toBe("amr_0");
    expect(nextControlledAgent("amr_0", [])).toBeNull();
  });
});
