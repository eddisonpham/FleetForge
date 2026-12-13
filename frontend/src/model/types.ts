export const AGENT_IDS = ["amr_0", "amr_1", "claw_0"] as const;
export type AgentId = (typeof AGENT_IDS)[number];

export interface Counters {
  arrivals: number;
  admitted: number;
  rejected: number;
  delivered: number;
  dropped: number;
  grasp_failures: number;
  blocked_moves: number;
  invalid_actions: number;
  exit_supply: number;
  exit_transport: number;
  exit_transfer: number;
  combined: number;
  shipped: number;
}

export interface Economics {
  revenue: number;
  costs: Record<string, number>;
  cost_total: number;
  profit: number;
  profit_per_1000_ticks: number;
}

export interface BeltState {
  speed: number;
  progress: number;
  slots: number[];
}

export interface ClawState {
  phase: number;
  timer: number;
  held: number;
}

export interface ProcessorState {
  state: number;
  box: number;
  timer: number;
}

export interface InfeedState {
  count: number;
  ids: number[];
}

export interface SimState {
  tick: number;
  counters: Counters;
  infeedCount: number;
  infeedIds: number[];
  infeeds: InfeedState[];
  belts: BeltState[];
  claws: ClawState[];
  processorStates: ProcessorState[];
  clawPhase: number;
  clawTimer: number;
  clawHeld: number;
  stagingCount: number;
  stagingIds: number[];
  amrs: { x: number; y: number; carrying: number; processed: number }[];
  graspFail: number;
  payloadDrop: number;
  amrUnavail: number;
  demandMult: number;
  sensorMask: number;
  activeEventCount: number;
  vanPhase: number;
  vanTimer: number;
  vanLoad: number;
}

export interface Layout {
  id?: string;
  grid: { width: number; height: number };
  cells: {
    infeed_buffer: [number, number];
    infeed_pick: [number, number];
    infeed_buffers?: [number, number][];
    infeed_picks?: [number, number][];
    belt_load: [number, number];
    belt_loads?: [number, number][];
    belt_a: [number, number][];
    belt_b: [number, number][];
    claw_base: [number, number];
    claw_bases?: [number, number][];
    staging: [number, number];
    staging_pick: [number, number];
    staging_picks?: [number, number][];
    shelf_drop: [number, number];
    shelf_drops?: [number, number][];
    shelf: [number, number][];
    obstacles: [number, number][];
  };
  constants: Record<string, number>;
  belts?: {
    id: string;
    path: [number, number][];
    receives_from: string | null;
    merge_from?: string[];
  }[];
  claws?: { id: string; base: [number, number]; belt: number }[];
  claw_belt?: number;
  processors?: { id: string; cell: [number, number]; belt: number; ticks: number }[];
  amr_starts?: [number, number][];
  props?: { kind: string; cell: [number, number] }[];
}

export interface EventRecord {
  event_id: number;
  type: string;
  family: string;
  target: string;
  target_index: number;
  onset: number;
  end: number;
  duration: number;
  severity: number;
  params: string;
  source: string;
  recovery: string;
}

export interface AgentAction {
  action: number;
  executed: number;
  valid: boolean;
  source: string;
}

export interface Frame {
  type: "frame";
  economics?: Economics;
  products?: Record<string, number>;
  box_materials?: Record<string, number>;
  tick: number;
  state: number[];
  active_events: number[];
  events_new: EventRecord[];
  actions: Record<string, AgentAction>;
  rewards: Record<string, number>;
  masks: Record<string, boolean[]>;
  done: boolean;
}

export interface Hello {
  type: "hello";
  session_id: string;
  layout: Layout;
  scenario: {
    name: string;
    tier: string;
    horizon: number;
    observation_level: number;
    seeds: Record<string, number>;
    hash: string;
  };
  agents: string[];
  controllers: Record<string, string>;
  human_agents: string[];
  speed: number;
  human_wait: boolean;
  backend: string;
  assumptions_note: string;
}

export interface ScenarioSummary {
  name: string;
  tier: string;
  description: string;
}

export interface EpisodeSummary {
  episode_id: string;
  scenario: string;
  ticks: number;
  delivered: number;
  events: number;
  validation_ok: boolean;
  profit?: number;
  revenue?: number;
  cost_total?: number;
  shipped?: number;
  combined?: number;
  admitted?: number;
}

export interface ExampleRun {
  id: string;
  title: string;
  blurb: string;
  badge: string;
  scenario: string;
  seed: number;
  layout: string;
  theme: string;
  speed: number;
  controllers: Record<string, string>;
  profit: number;
  revenue: number;
  cost_total: number;
  shipped: number;
}

export interface ReplayFrame {
  tick: number;
  state: number[];
  active_events: number[];
  actions: Record<string, AgentAction & { reward?: number }>;
}
