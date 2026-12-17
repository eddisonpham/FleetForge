/** Human wording for ids that appear in the simulation payloads. */

const SCENARIOS: Record<string, string> = {
  nominal: "Nominal",
  single_conveyor: "Conveyor faults",
  single_claw: "Claw faults",
  single_demand: "Demand surge",
  single_amr: "AMR outage",
  single_sensor: "Sensor dropout",
  compound_conveyor_claw: "Conveyor and claw faults",
  compound_amr_demand: "AMR outage and demand",
  shifted_severe: "Severe shift",
  recovery_scripted: "Recovery drill",
};

const CONTROLLERS: Record<string, string> = {
  idle: "idle",
  random_valid: "random valid",
  fixed_roles: "fixed roles",
  greedy_nearest: "nearest first",
  recovery_aware: "recovery aware",
  pibt: "cooperative",
  human: "manual",
};

const EVENTS: Record<string, string> = {
  belt_slowdown: "belt slowdown",
  belt_jam: "belt jam",
  claw_grasp_failure: "claw grasp failure",
  claw_payload_drop: "payload drop",
  amr_unavailable: "AMR unavailable",
  demand_surge: "demand surge",
  sensor_dropout: "sensor dropout",
};

const TIERS: Record<string, string> = {
  nominal: "nominal",
  single: "single fault",
  compound: "compound",
  scripted: "scripted",
  shifted: "shifted",
};

const CLAW_PHASES = ["idle", "acquiring", "holding", "transferring", "releasing"];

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
  if (agent.startsWith("amr_")) return `AMR ${Number(agent.split("_")[1]) + 1}`;
  if (agent === "claw_0") return "Claw";
  return agent;
}
