import { describe, expect, it } from "vitest";
import {
  INJECT_DURATION,
  INJECT_SEVERITY,
  clampNumber,
  controlState,
  type ControlInput,
} from "../src/ui/controls";

const idle: ControlInput = {
  sessionId: null,
  mode: "live",
  running: false,
  tick: 0,
  horizon: 600,
  saved: false,
  replayLoaded: false,
  busy: { start: false, save: false, load: false, inject: false, control: false },
};

const withSession = (patch: Partial<ControlInput> = {}): ControlInput => ({
  ...idle,
  sessionId: "abc",
  ...patch,
});

describe("controlState", () => {
  it("offers nothing that needs a session before one exists", () => {
    const state = controlState(idle);
    expect(state.play).toBe(false);
    expect(state.pause).toBe(false);
    expect(state.step).toBe(false);
    expect(state.reset).toBe(false);
    expect(state.save).toBe(false);
    expect(state.inject).toBe(false);
    expect(state.start).toBe(true);
  });

  it("allows play and step when paused, and pause when running", () => {
    const paused = controlState(withSession({ tick: 10 }));
    expect(paused.play).toBe(true);
    expect(paused.step).toBe(true);
    expect(paused.pause).toBe(false);
    expect(paused.save).toBe(true);
    const running = controlState(withSession({ tick: 10, running: true }));
    expect(running.play).toBe(false);
    expect(running.step).toBe(false);
    expect(running.pause).toBe(true);
    expect(running.save).toBe(true);
  });

  it("stops at the horizon and after a save until reset", () => {
    const ended = controlState(withSession({ tick: 600 }));
    expect(ended.play).toBe(false);
    expect(ended.step).toBe(false);
    expect(ended.reset).toBe(true);
    const saved = controlState(withSession({ tick: 120, saved: true }));
    expect(saved.play).toBe(false);
    expect(saved.step).toBe(false);
    expect(saved.save).toBe(false);
    expect(saved.inject).toBe(false);
    expect(saved.reset).toBe(true);
  });

  it("cannot save before the first tick", () => {
    expect(controlState(withSession()).save).toBe(false);
  });

  it("blocks every control while a session is starting", () => {
    const state = controlState(
      withSession({
        tick: 20,
        busy: { start: true, save: true, load: true, inject: true, control: true },
      }),
    );
    expect(state.start).toBe(false);
    expect(state.play).toBe(false);
    expect(state.step).toBe(false);
    expect(state.pause).toBe(false);
    expect(state.save).toBe(false);
    expect(state.inject).toBe(false);
    expect(state.load).toBe(false);
    expect(state.demos).toBe(false);
  });

  it("keeps replay controls in replay mode and live controls out of it", () => {
    const replay = controlState(withSession({ mode: "replay", tick: 20 }));
    expect(replay.load).toBe(true);
    expect(replay.play).toBe(false);
    expect(replay.save).toBe(false);
    expect(replay.inject).toBe(false);
    expect(replay.control).toBe(false);
    const live = controlState(withSession({ tick: 20 }));
    expect(live.control).toBe(true);
    expect(live.speed).toBe(true);
  });
});

describe("clampNumber", () => {
  it("keeps values inside the form limits", () => {
    expect(clampNumber("0", 1, 600, 20)).toBe(1);
    expect(clampNumber("9999", 1, 600, 20)).toBe(600);
    expect(clampNumber("30", 1, 600, 20)).toBe(30);
    expect(clampNumber("-5", INJECT_SEVERITY.min, INJECT_SEVERITY.max, 500)).toBe(0);
    expect(clampNumber("abc", INJECT_DURATION.min, INJECT_DURATION.max, 20)).toBe(20);
    expect(clampNumber("", INJECT_DURATION.min, INJECT_DURATION.max, 20)).toBe(20);
    expect(clampNumber("1e9", INJECT_DURATION.min, INJECT_DURATION.max, 20)).toBe(600);
    expect(clampNumber("12.9", 1, 100, 20)).toBe(12);
  });
});
