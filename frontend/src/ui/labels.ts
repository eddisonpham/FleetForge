/** Human wording for ids that appear in the simulation payloads. */

const SCENARIOS: Record<string, string> = {
  nominal: "Calm shift",
  single_conveyor: "Conveyor trouble",
  single_claw: "Claw drill",
  single_demand: "Demand wave",
  single_amr: "One robot down",
  single_sensor: "Blind sensor",
  compound_conveyor_claw: "Belts and claw",
  compound_amr_demand: "Robot outage rush",
  shifted_severe: "Peak week",
  recovery_scripted: "Recovery run",
};

const CONTROLLERS: Record<string, string> = {
  idle: "idle",
  random_valid: "wander",
  fixed_roles: "crew",
  greedy_nearest: "nearest first",
  recovery_aware: "cautious",
  human: "you",
};

const EVENTS: Record<string, string> = {
  belt_slowdown: "belt slows down",
  belt_jam: "belt jam",
  claw_grasp_failure: "claw misses",
  claw_payload_drop: "box slips",
  amr_unavailable: "robot offline",
  demand_surge: "demand surge",
  sensor_dropout: "sensor glitch",
};

const TIERS: Record<string, string> = {
  nominal: "calm",
  single: "one fault",
  compound: "mixed faults",
  scripted: "scripted",
  shifted: "shifted",
};

const CLAW_PHASES = ["waiting", "gripping", "holding", "moving", "letting go"];

export function humanize(id: string): string {
  const known = SCENARIOS[id];
  if (known) return known;
  const text = id.replace(/[_-]+/g, " ").trim();
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function scenarioLabel(name: string, tier: string): string {
  return `${humanize(name)} · ${tierLabel(tier)}`;
}

export function tierLabel(tier: string): string {
  return TIERS[tier] ?? tier;
}

export function controllerLabel(id: string | undefined): string {
  if (!id) return "auto";
  return CONTROLLERS[id] ?? id.replace(/_/g, " ");
}

export function eventLabel(type: string): string {
  return EVENTS[type] ?? type.replace(/_/g, " ");
}

export function clawPhaseLabel(phase: number): string {
  return CLAW_PHASES[phase] ?? "unknown";
}

export const MASK_LABELS: Record<string, string[]> = {
  amr: ["wait", "up", "down", "left", "right", "pick", "drop"],
  claw: ["wait", "pick", "release"],
};

export const MASK_GLYPHS: Record<string, string[]> = {
  amr: ["·", "↑", "↓", "←", "→", "E", "R"],
  claw: ["·", "E", "R"],
};

export function maskLabels(agent: string): string[] {
  return agent.startsWith("claw") ? MASK_LABELS.claw : MASK_LABELS.amr;
}

export function maskGlyphs(agent: string): string[] {
  return agent.startsWith("claw") ? MASK_GLYPHS.claw : MASK_GLYPHS.amr;
}

export function agentLabel(agent: string): string {
  if (agent === "amr_0") return "AMR 1";
  if (agent === "amr_1") return "AMR 2";
  if (agent === "claw_0") return "Claw";
  return agent;
}
