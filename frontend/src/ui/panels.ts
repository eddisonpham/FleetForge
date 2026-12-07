import { CLAW_PHASES } from "../model/state";
import type { EventRecord, Frame, Hello, SimState } from "../model/types";
import { AGENT_IDS } from "../model/types";
import { byId } from "./dom";

export function renderMetrics(state: SimState, activeCount: number): void {
  const queue =
    state.infeedCount +
    state.beltASlots.filter((id) => id >= 0).length +
    state.beltBSlots.filter((id) => id >= 0).length +
    state.stagingCount;
  const rows: [string, string, boolean?][] = [
    ["queue", String(queue)],
    ["delivered", String(state.counters.delivered), true],
    ["rejected", String(state.counters.rejected)],
    ["dropped", String(state.counters.dropped)],
    ["arrivals", String(state.counters.arrivals)],
    ["exit supply", String(state.counters.exit_supply)],
    ["exit transport", String(state.counters.exit_transport)],
    ["exit transfer", String(state.counters.exit_transfer)],
    ["blocked", String(state.counters.blocked_moves)],
    ["invalid", String(state.counters.invalid_actions)],
    ["demand ×", (state.demandMult / 1000).toFixed(2)],
    ["active faults", String(activeCount), activeCount > 0],
  ];
  const list = byId<HTMLDListElement>("metrics");
  list.replaceChildren(
    ...rows.map(([label, value, hot]) => {
      const wrapper = document.createElement("div");
      const term = document.createElement("dt");
      term.textContent = label;
      const detail = document.createElement("dd");
      detail.textContent = value;
      if (hot) detail.className = "hot";
      wrapper.append(term, detail);
      return wrapper;
    }),
  );
}

export function renderAgents(
  hello: Hello | null,
  frame: Frame | null,
  state: SimState | null,
  controlled: string[],
  activeAgent: string | null,
): void {
  const container = byId<HTMLDivElement>("agent-list");
  if (!hello || !state) {
    container.textContent = "No session.";
    return;
  }
  container.replaceChildren(
    ...AGENT_IDS.map((agent) => {
      const card = document.createElement("div");
      card.className = `agent-card${activeAgent === agent ? " controlled" : ""}`;
      card.dataset.agent = agent;
      const name = document.createElement("span");
      name.className = "agent-name";
      name.textContent = agent.toUpperCase();
      const detail = document.createElement("span");
      detail.className = "agent-detail";
      detail.textContent = describe(agent, state, hello, frame);
      const status = document.createElement("span");
      status.className = "agent-detail";
      if (controlled.includes(agent)) {
        status.textContent = activeAgent === agent ? "YOU ▸" : "YOU";
      } else {
        status.textContent = hello.controllers[agent] ?? "auto";
      }
      const mask = document.createElement("div");
      mask.className = "mask";
      const values = frame?.masks?.[agent] ?? [];
      values.forEach((on, index) => {
        const cell = document.createElement("span");
        cell.textContent = String(index);
        if (on) cell.className = "on";
        mask.append(cell);
      });
      card.append(name, detail, status, mask);
      return card;
    }),
  );
}

function describe(agent: string, state: SimState, hello: Hello, frame: Frame | null): string {
  if (agent === "claw_0") {
    const held = state.clawHeld >= 0 ? `box ${state.clawHeld}` : "empty";
    return `${CLAW_PHASES[state.clawPhase] ?? "?"} t${state.clawTimer} · ${held}`;
  }
  const index = agent === "amr_0" ? 0 : 1;
  const amr = state.amrs[index];
  const action = frame?.actions?.[agent];
  const reward = frame?.rewards?.[agent];
  const act = action ? ` · a${action.action}${action.valid ? "" : "!"}` : "";
  const rew = reward !== undefined ? ` · r${reward}` : "";
  const carried = amr.carrying >= 0 ? `box ${amr.carrying}` : "empty";
  const cargo = amr.processed ? "processed" : amr.carrying >= 0 ? "raw" : "—";
  return `(${amr.x},${amr.y}) ${carried} · ${cargo}${act}${rew} · ${hello.backend}`;
}

export function renderEventLog(events: EventRecord[]): void {
  const list = byId<HTMLUListElement>("event-log");
  const badge = byId<HTMLSpanElement>("event-count");
  badge.textContent = String(events.length);
  list.replaceChildren(
    ...events
      .slice()
      .sort((a, b) => b.event_id - a.event_id)
      .slice(0, 40)
      .map((event) => {
        const item = document.createElement("li");
        if (event.source === "human") item.className = "human";
        const onset = document.createElement("span");
        onset.textContent = `T+${event.onset}`;
        const name = document.createElement("span");
        name.textContent = event.type;
        const target = document.createElement("span");
        target.className = "muted";
        target.textContent = `${event.target} · ${event.duration}t · sev ${event.severity}`;
        const source = document.createElement("span");
        source.textContent = event.source;
        item.append(onset, name, target, source);
        return item;
      }),
  );
}

export function renderTimeline(
  events: EventRecord[],
  horizon: number,
  tick: number,
): void {
  const timeline = byId<HTMLDivElement>("timeline");
  timeline.replaceChildren();
  const span = Math.max(horizon, 1);
  for (const event of events) {
    const bar = document.createElement("div");
    bar.className = "timeline-event";
    bar.style.left = `${(event.onset / span) * 100}%`;
    bar.style.width = `${Math.max((event.duration / span) * 100, 0.4)}%`;
    bar.style.top = `${event.family === "conveyor" ? 2 : event.family === "claw" ? 6 : 10}px`;
    bar.style.background =
      event.family === "conveyor"
        ? "var(--red)"
        : event.family === "claw"
          ? "var(--amber)"
          : event.family === "demand"
            ? "var(--violet)"
            : "var(--cyan)";
    timeline.append(bar);
  }
  const marker = document.createElement("div");
  marker.className = "timeline-marker";
  marker.style.left = `${(Math.min(tick, span) / span) * 100}%`;
  timeline.append(marker);
}
