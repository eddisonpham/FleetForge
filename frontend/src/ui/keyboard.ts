export interface KeyBinding {
  action: number;
  label: string;
}

/** AMR_ACTIONS: NOOP 0, UP 1, DOWN 2, LEFT 3, RIGHT 4, PICK 5, DROP 6. */
export const AMR_KEYS: Record<string, KeyBinding> = {
  KeyW: { action: 1, label: "up" },
  ArrowUp: { action: 1, label: "up" },
  KeyS: { action: 2, label: "down" },
  ArrowDown: { action: 2, label: "down" },
  KeyA: { action: 3, label: "left" },
  ArrowLeft: { action: 3, label: "left" },
  KeyD: { action: 4, label: "right" },
  ArrowRight: { action: 4, label: "right" },
  KeyE: { action: 5, label: "pick" },
  KeyR: { action: 6, label: "drop" },
  Space: { action: 0, label: "wait" },
};

export const CLAW_KEYS: Record<string, KeyBinding> = {
  KeyE: { action: 1, label: "pick" },
  KeyR: { action: 2, label: "release" },
  Space: { action: 0, label: "wait" },
};

export function bindingFor(agent: string, code: string): KeyBinding | null {
  const table = agent.startsWith("claw") ? CLAW_KEYS : AMR_KEYS;
  return table[code] ?? null;
}

export function nextControlledAgent(
  current: string | null,
  controlled: string[],
): string | null {
  if (controlled.length === 0) return null;
  if (current === null) return controlled[0];
  const index = controlled.indexOf(current);
  return controlled[(index + 1) % controlled.length];
}

export function isTypingTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  const tag = target.tagName;
  return tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA" || target.isContentEditable;
}
