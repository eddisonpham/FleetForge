/**
 * Control guardrails: which button is usable right now (docs/10).
 *
 * Pure so the rules are testable without a browser. main.ts renders the result, so the viewer
 * never offers an action the server would ignore.
 */

export interface BusyFlags {
  start: boolean;
  save: boolean;
  load: boolean;
  inject: boolean;
  control: boolean;
}

export interface ControlInput {
  sessionId: string | null;
  mode: "live" | "replay";
  running: boolean;
  tick: number;
  horizon: number;
  /** True after the episode is saved: the run must be reset before it can advance. */
  saved: boolean;
  replayLoaded: boolean;
  busy: BusyFlags;
}

export interface ControlState {
  play: boolean;
  pause: boolean;
  step: boolean;
  reset: boolean;
  save: boolean;
  start: boolean;
  inject: boolean;
  load: boolean;
  control: boolean;
  speed: boolean;
  demos: boolean;
}

/** How long the inject button stays quiet after one injection, in milliseconds. */
export const INJECT_COOLDOWN_MS = 600;

/** Limits of the inject form, so a hostile value never reaches the server. */
export const INJECT_DURATION = { min: 1, max: 600 };
export const INJECT_SEVERITY = { min: 0, max: 1000 };

export function controlState(input: ControlInput): ControlState {
  const live = input.mode === "live";
  const hasSession = input.sessionId !== null;
  const atEnd = input.tick >= input.horizon;
  const canAdvance = hasSession && live && !atEnd && !input.saved && !input.busy.start;
  return {
    play: canAdvance && !input.running,
    pause: hasSession && live && input.running,
    step: canAdvance && !input.running,
    reset: hasSession && live && !input.busy.start,
    save: hasSession && live && input.tick > 0 && !input.saved && !input.busy.save,
    start: !input.busy.start,
    inject: hasSession && live && !atEnd && !input.saved && !input.busy.inject,
    load: !input.busy.load,
    control: hasSession && live && !input.busy.control,
    speed: hasSession && live,
    demos: !input.busy.start,
  };
}

/** Clamp a number typed into the inject form; empty or invalid text falls back. */
export function clampNumber(raw: string, min: number, max: number, fallback: number): number {
  if (raw.trim() === "") return fallback;
  const value = Number(raw);
  if (!Number.isFinite(value)) return fallback;
  return Math.min(max, Math.max(min, Math.trunc(value)));
}
